# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""The always-on part: decides what the lights should be doing right now and
makes it so. It drives the controller directly in manual mode, so the
controller's own clock and timers never matter.

What wins, highest first:
  1. Flash                 (security flash, a webhook alert or a score
                            celebration; timed, then everything below resumes)
  1b. Severe weather alert (NWS warning; only while the lights are on unless
                            it's set to turn them on; never during a music show)
  2. Manual on/off         (holds until the next scheduled change)
  3. Weather rule          (only while a rule has the lights on, and only if
                            its priority beats that rule's priority)
  4. Scheduled rules       (highest priority; ties go to the first listed)
Brightness/speed slider changes apply on top of 2-4 until the next
scheduled change.

- Checks every few seconds; only sends a command when the target changes.
- After a reboot or outage it catches up to whatever should be on right now.
- Failed commands retry with backoff (30s, 60s, 2m, then every 5m).
- Once a day it sends the correct local time to the controller.
"""
import hashlib
import itertools
import json
import logging
import os
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .api import TrimlightAPI, TrimlightError
from .runtime import Runtime
from .catalog import cloud_safe
from .safety import _same_effect
from .schedule import Effect, add_real, ts
from .triggers import FLASH_MAX_S, FLASH_MIN_S, PRESETS, AlertWatch
from .weather import WeatherService

log = logging.getLogger("eaveluxos")
VERIFY_EVERY = 300  # seconds between read-backs of the controllers
# 4.36: while Trimlight's cloud can't be read, the controllers' switches are
# checked over the home network instead, this often (light: the switch only;
# reads every 5 minutes all night once made a controller stop answering, Nov 17)
LAN_WATCH_EVERY = 600
# 4.45.33: an on or off sent over the home network is only written to the
# connection; the controller doesn't answer it. So it is asked afterwards what
# it has: this many seconds after the command, and again after each time the
# command had to be sent again. Still wrong at the last one: the command goes
# through Trimlight's cloud as well, and it is asked once more after that.
# 4.45.41: 5 seconds after each one sent, and what is sent again goes 5
# seconds after the answer (lanlink.GAP). Sooner either way, the question
# itself kept Chris's controller from taking it (Dec 30).
CONFIRM_AT = (5.0, 10.0, 15.0)
CONFIRM_AFTER_CLOUD = 10.0
CONFIRM_REDO_MAX, CONFIRM_REDO_WINDOW = 2, 600      # the pattern sent again after a late "on": this often at most
# 4.45.35: after a round that ended with the controller still refusing, the
# next ones (the regular check puts the lights back every five minutes) only
# ask, for this long; then a full round again. A person's own press always
# gets a full round.
CONFIRM_QUIET = 1800
CONFIRM_WELL_AFTER = 30.0        # once a run: what a controller reports when well, this long after a confirmed "on"
OFFLINE_VERIFY_EVERY = 60    # 4.15: while one is offline
# Which event wins when two happen at once (3.16.1). A severe weather warning
# sits at 2: above webhook alerts and score celebrations, below the security
# flash (and alerts marked urgent, like an alarm).
FLASH_RANK = {"security": 3, "urgent": 3, "countdown": 2, "alert": 1, "automation": 1, "score": 0}   # countdown: 4.41
ALERT_RANK = 2
MAX_HELD = 8


def effect_fp(obj) -> str | None:
    """A short fingerprint of a pattern as sent or as reported back."""
    if not isinstance(obj, dict) or not obj:
        return None
    try:
        return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]
    except (TypeError, ValueError):
        return None


def effect_matches(current, sent) -> bool | None:
    """Is the controller showing what this app sent? `current` is the
    controller's currentEffect ("Device current running effect" in
    Trimlight's API; its id is -1 while a preview runs), `sent` what was sent
    (with "id" when a saved pattern was run by id). None when it can't be
    told: the controller didn't report it, or nothing was sent."""
    if not isinstance(current, dict) or not current or not isinstance(sent, dict):
        return None
    cid, sid = current.get("id"), sent.get("id")
    if sid is not None and cid is not None:
        return cid == sid
    if cid is not None and cid >= 0 and sid is None:
        return False                 # a saved pattern runs, but this app sent a preview
    try:
        # 4.45.14: through the cloud, a newer animation (17-22) is shown as its
        # stand-in, so that is what the controller reports back
        return _same_effect(current, sent) or _same_effect(current, cloud_safe(sent))
    except (TypeError, AttributeError):
        return None


SWITCH_WORD = {0: "off", 1: "on", 2: "in Timer mode (the controller's own timers)"}


def _brief_effect(e) -> str:
    """A pattern in a few words, for the log (4.28.2)."""
    if not isinstance(e, dict) or not e:
        return "none"
    out = []
    for k, w in (("id", "id"), ("category", "kind"), ("mode", "animation"), ("speed", "speed"), ("brightness", "brightness")):
        if e.get(k) is not None:
            out.append(f"{w} {e[k]}")
    px = [p for p in e.get("pixels") or [] if isinstance(p, dict) and p.get("count")]
    if px:
        out.append("colors " + " ".join(f"#{int(p.get('color') or 0):06X}x{p.get('count')}" + ("(off)" if p.get("disable") else "")
                                         for p in px[:8]) + (" ..." if len(px) > 8 else ""))
    return ", ".join(out) or "an empty pattern"


def _check_state(c: dict, now=None) -> str:
    """4.45.33: what Home is told about an on/off check. One that never
    finished (the app's settings were saved meanwhile, say) isn't
    "checking" for good, and one that failed isn't shown all night: the
    regular check has read the controller several times by then."""
    age = (time.time() if now is None else now) - (c.get("at") or 0)
    st = c.get("state")
    if (st == "checking" and age > 90) or (st == "failed" and age > 1800):
        return "unknown"
    return st


def _switch_sources(d: dict) -> str:
    """4.34.1: whose word the switch is: Trimlight's cloud, and the controller
    itself over the home network when it was asked (Chris's log, Nov 28-29:
    "now on" every 12 minutes; were the lights really on?)."""
    if "lan_switch_raw" not in d:
        return ""
    cloud = SWITCH_WORD.get(d.get("cloud_switch_raw"), d.get("cloud_switch_raw"))
    lan = d["lan_switch_raw"]
    if lan not in (0, 1, 2):
        return f" (Trimlight's cloud said {cloud}; the controller didn't answer over the home network.)"
    return f" (Trimlight's cloud said {cloud}; the controller itself, over the home network, {SWITCH_WORD[lan]}.)"


def _brief_seen(seen) -> str:
    """A read-back as kept by the "changed outside" check, for the log."""
    try:
        sw, eff = json.loads(seen) if seen else (None, None)
    except (TypeError, ValueError):
        return str(seen)
    bits = [] if sw is None else [{0: "off", 1: "on", 2: "timer"}.get(sw, f"switch {sw}")]
    if eff is not None:
        bits.append(_brief_effect(eff))
    return "; ".join(bits) or "nothing"


@dataclass
class Target:
    key: str
    on: bool
    effect: object = None
    levels: dict = field(default_factory=dict)
    reason: str = "schedule"     # flash | manual | weather | schedule
    source: str | None = None    # rule or weather-rule name
    until: datetime | None = None
    delegated: bool = False      # the controller runs this night from its own timer
    weather_match: str | None = None  # best-matching weather rule (shown even when it doesn't win)
    adjusted: bool = False       # slider levels set by hand apply to this target
    hands_off: bool = False      # a music show: the controller's music mode runs the lights
    curve: tuple | None = None   # night curve now (3.18): (kelvin or None, level %)
    parts: dict | None = None    # 4.8: each controller's own: deviceId -> {"on", "effect", "rule", "manual", "until"}
    part_keys: dict | None = None  # 4.8: deviceId -> what that controller shows, as a key (unchanged: not sent again)


from . import lanlink, newer  # noqa: E402
from .commandgate import BUTTON, HOUSEKEEPING, SCHEDULE, CommandGate  # noqa: E402


class Superseded(newer.Newer):
    """An order to the lights was replaced by a newer one while it went out (4.45.20)."""


class Yield(Exception):
    """The read-back gave way to a button press; it's done again soon (4.45.20)."""


class Controller:
    def __init__(self, cfg, api: TrimlightAPI, weather: WeatherService | None = None, safety=None, data_dir=None):
        self.cfg = cfg
        self.api = api
        self.lan = None                       # localmode.Commands when the server sets it (4.4)
        self.lan_state: dict = {}             # deviceId -> 0/1 last sent over the home network (4.5.1)
        self.lan_sent: dict = {}              # deviceId -> {"switch", "pattern"}: which last went over the home network
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.wake = threading.Event()         # wakes the loop early (stop, a flash starting)
        self.devices: list[dict] = []
        self.account: list[dict] = []          # every controller on the account, run here or not (4.5)
        self.saved: dict[str, dict] = {}      # deviceId -> {name lower: effect dict}
        self.override = None                  # {"on": bool, "effect": key, "since": dt}
        # 4.8: a manual choice for one controller: deviceId -> {"on", "effect",
        # "obj", "since", "wkey"}; it ends when that controller's schedule changes.
        self.dev_override: dict = {}
        self._dov_seq = itertools.count(1)
        self.adjust: dict = {}                # slider levels {"brightness": n, "speed": n}
        self.flash = None                     # the flash showing: {"until", "eff", "label", "kind", "rank", "since"}
        self.flash_held: list = []            # longer flashes a shorter one interrupted; they resume after it
        self.dismissed_path = os.path.join(str(data_dir), "alert-dismissed.json") if data_dir else None
        # The day the holiday was announced, kept across restarts (3.19.1).
        self.noted_path = os.path.join(str(data_dir), "holiday-noted.txt") if data_dir else None
        self.alert_dismissed: dict = self._load_dismissed()   # warning name (lower) -> when dismissed (epoch)
        self.music = None                     # music show from the button: {"until": dt | None, "since": dt}
        # 4.45.39: controllers a music show may have left in music mode, each
        # with whether a pattern has been tried on it since (_leave_music)
        self.after_music: dict[str, bool] = {}
        # 4.45.41: controllers that haven't said "on" since a music show. Chris's
        # refused "on" over the home network 4 times of 5 then (Dec 31), and
        # took it through Trimlight's cloud both times: see _confirm_act.
        self.since_show: set = set()
        self.end_show = None                  # 4.45.39 (server): ends a show from this computer still winding down
        self.holiday_noted = None             # the day the morning holiday note was written (3.19)
        self.music_skipped = None             # key of a show night stopped early (don't restart it)
        self.last_on = None                   # last pattern turned on by hand (for the On button)
        self.sched_key = None
        self.applied_key = None
        self.applied_parts: dict = {}         # 4.8: deviceId -> part key last sent, while applied_key holds
        self.fail_count = 0
        self.next_try = 0.0
        self.last_error = None
        self.read_error = None                # the last read-back's failure (alerts: code 12006)
        self.last_clock_sync = None
        self.status_cache = {"at": 0.0, "data": []}
        self.events = deque(maxlen=150)
        self.stale = None                # 4.45.16: see set_stale
        if weather is None and cfg.weather["enabled"]:
            w = cfg.weather
            weather = WeatherService(cfg.loc.lat, cfg.loc.lon, w["use"], w["check_minutes"], w["contact"])
        self.weather = weather
        self.wx_alerts = self._make_alerts(cfg)
        self.safety = safety                  # SafetyNet or None
        self.weather_match = None             # name of the matching weather rule, for display
        self.known_on = False                 # True once we've switched the controller on
        self.apply_lock = CommandGate()       # one thing at a time for the controllers, buttons first (4.45.19)
        self.change_gen = 0                   # counts every new wish for the lights (_kick)
        self.last_verify = 0.0
        self.mismatches = 0
        # 4.36: the home-network check while the cloud can't be read
        self.lan_watch_at = 0.0
        self.lan_wrong = 0
        self.lan_watch = {}                   # device id: {"at", "switch", "want"}
        self.lan_watch_thread = None
        self.lan_wrong_key = None
        # 4.45.33: each on/off over the home network, checked with the controller
        self.switch_check = {}                # device id: {"want", "state", "says", "sent", "at"}
        # 4.45.34: is a music show from this computer running on any controller?
        # (the app sets it: music from this computer, and Music zones)
        self.show_running = None
        self.confirm_redo = []                # when the pattern was sent again after a late "on"
        self.confirm_failed = {}              # 4.45.35: device id: (state, when) a full round ended refused
        self.confirm_well_logged = set()      # devices whose report when well is in this run's log
        self.read_error_since = None          # when Trimlight's cloud stopped being readable (for the log)
        self._strip_cache = (None, None)
        self.cfg_gen = 0                      # bumps on every settings reload (cache key)
        # Bumps whenever something asks for the target to be sent again (new
        # settings, a stopped show, a restore). A send that was already in
        # flight only records itself as applied if this didn't change while it
        # ran; otherwise it would overwrite the request and the new settings
        # would never be sent.
        self.apply_gen = 0
        self.sent_effect: dict = {}           # deviceId -> what was last sent (for the pattern check)
        # 4.16.6: what Trimlight's cloud last reported for the parts sent over
        # the home network (its view of those stays put while this app runs
        # them; a change means the controller restarted or someone else set it)
        self.cloud_seen: dict = {}
        self.cloud_moving: dict = {}          # a changed report waiting for the next read-back to confirm it
        self.cloud_switch: dict = {}          # 4.29.1: deviceId -> the switch Trimlight's cloud last reported
        self.pattern_mismatches = 0
        self.pattern_restored = None          # target key restored for a pattern change, until a reading matches
        # How each controller reports back a pattern this app sent, when that
        # differs from what was sent (learned once, kept across restarts, so a
        # restart doesn't "restore" a pattern that never changed). 3.15.
        self.reported_path = os.path.join(str(data_dir), "reported-patterns.json") if data_dir else None
        self.reported = self._load_reported()
        self.runtime = Runtime(data_dir, tz=lambda: self.cfg.loc.tz)    # hours on per month; follows a changed time zone
        from .nightlog import NightLog
        self.nightlog = NightLog(data_dir) if data_dir else None       # 4.42: what showed each night, for the recap
        self.pattern_unverified = set()       # target keys the controller doesn't report back as sent
        self.offline: set = set()             # 4.15: controllers the cloud said were offline at the last read-back
        # 4.15: what the lights were doing, kept across app restarts (smart recovery)
        self.state_path = os.path.join(str(data_dir), "lights-state.json") if data_dir else None
        self._state_text = None
        self.recovered = None                 # what a restart brought back, for Activity and Home
        self._restore_state()

    # --- 4.15: smart recovery after the app restarts or the computer loses power ----
    RESTORE_WITHIN = 24 * 3600    # older saved state is ignored
    TRUST_SENT = 1800             # what was sent counts as showing for this long (checked at once)

    @staticmethod
    def _ser(o):
        """A choice made by hand, as JSON; None for a preview of an unsaved
        pattern (its pattern isn't saved anywhere to bring back)."""
        if not o or o.get("obj") is not None:
            return None
        since = o.get("since")
        return {k: v for k, v in {**o, "since": since.isoformat() if hasattr(since, "isoformat") else since,
                                  "restore": None}.items() if k not in ("obj", "restore", "n", "keep_on")}

    def _save_state(self):
        if not self.state_path:
            return
        with self.lock:
            m = self.music
            fl = self.flash
            data = {
                "sched_key": self.sched_key,
                "override": self._ser(self.override),
                "dev_override": {d: x for d, o in self.dev_override.items() if (x := self._ser(o))},
                "adjust": self.adjust or {},
                # a show from a button, a webhook or a show night; not one from this computer's page (it's gone)
                "music": {"until": m["until"].isoformat() if m.get("until") else None, "by": m.get("by")}
                if m and not str(m.get("by") or "").startswith("lan:") else None,
                "flash": {"until": fl["until"].isoformat(), "label": fl.get("label"), "kind": fl.get("kind"), "rank": fl.get("rank")}
                if fl and fl.get("eff") is None else None,             # the security flash (its pattern is in the settings)
                "applied_key": self.applied_key, "applied_parts": self.applied_parts, "known_on": self.known_on,
                "sent_effect": self.sent_effect, "last_on": self.last_on,
                # Review #2 (4.16.3): which way each went, so the check after a
                # restart looks where it was sent (the cloud doesn't hear about
                # the home network)
                "lan_sent": {d: sorted(w) for d, w in self.lan_sent.items()}, "lan_state": dict(self.lan_state),
            }
        try:
            text = json.dumps(data, sort_keys=True, default=str)
        except (TypeError, ValueError):
            return
        if text == self._state_text:
            return
        tmp = self.state_path + f".{os.getpid()}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(json.dumps({**json.loads(text), "saved_at": time.time()}))
            os.replace(tmp, self.state_path)
        except OSError as e:
            # 4.45.35 (a second program's audit of 4.45.32, EL32-04): this was
            # remembered as saved before it was written. After one failed
            # write (a full disk, a file held by a virus scanner) the same
            # state was never tried again, and a restart read an older one.
            log.debug("Couldn't save the lights' state: %s", e)
            try:
                os.unlink(tmp)
            except OSError:
                pass
            return
        self._state_text = text

    def _restore_state(self):
        if not self.state_path or not os.path.isfile(self.state_path):
            return
        try:
            with open(self.state_path, encoding="utf-8") as f:
                d = json.load(f)
            age = time.time() - float(d.get("saved_at") or 0)
        except (OSError, ValueError, TypeError):
            return
        if not 0 <= age <= self.RESTORE_WITHIN:
            return
        now, brought = time.time(), []

        def back(o):
            if not isinstance(o, dict) or (o.get("expires") and o["expires"] < now):
                return None
            o = dict(o)
            try:
                o["since"] = datetime.fromisoformat(o["since"]) if o.get("since") else self.cfg.loc.now()
            except (TypeError, ValueError):
                o["since"] = self.cfg.loc.now()
            if o.get("on") and o.get("effect") and o["effect"] not in self.cfg.effects:
                return None                        # its pattern was deleted meanwhile
            o["obj"] = None
            return o
        try:
            self.sched_key = d.get("sched_key")        # so a scheduled change while the app was off still ends a choice by hand
            ov = back(d.get("override"))
            if ov:
                self.override = ov
                brought.append("your choice for every controller" if ov["on"] else "Off, chosen by hand")
            for dev, o in (d.get("dev_override") or {}).items():
                o = back(o)
                if o:
                    o["n"] = next(self._dov_seq)
                    self.dev_override[dev] = o
            if self.dev_override:
                brought.append("each controller's own choice")
            if isinstance(d.get("adjust"), dict):
                self.adjust = d["adjust"]
            m = d.get("music")
            if isinstance(m, dict):
                until = datetime.fromisoformat(m["until"]) if m.get("until") else None
                if until is None or ts(until) > now:
                    self.music = {"since": self.cfg.loc.now(), "until": until, "by": m.get("by")}
                    brought.append("the music show")
            fl = d.get("flash")
            if isinstance(fl, dict) and fl.get("until") and self.cfg.security["effect"]:
                until = datetime.fromisoformat(fl["until"])
                if ts(until) > now:
                    self.flash = {"until": until, "eff": None, "label": fl.get("label"), "kind": fl.get("kind") or "security",
                                  "rank": fl.get("rank", 3), "since": now}
                    brought.append(fl.get("label") or "the security flash")
            self.last_on = d.get("last_on") if d.get("last_on") in self.cfg.effects else None
            if age <= self.TRUST_SENT and d.get("applied_key"):
                # What was sent a moment ago is most likely still showing: don't
                # send it again (no restart of its motion, no extra commands),
                # but check at once, and act on the first difference found.
                self.applied_key = d["applied_key"]
                self.applied_parts = d.get("applied_parts") or {}
                self.known_on = bool(d.get("known_on"))
                self.sent_effect = d.get("sent_effect") or {}
                self.lan_sent = {str(k): {w for w in v if w in ("switch", "pattern")}
                                 for k, v in (d.get("lan_sent") or {}).items() if isinstance(v, list)}
                self.lan_sent = {k: v for k, v in self.lan_sent.items() if v}
                self.lan_state = {str(k): v for k, v in (d.get("lan_state") or {}).items() if v in (0, 1)}
                self.mismatches = 1
                self.pattern_mismatches = 1
                self.last_verify = 0.0
        except (TypeError, ValueError, KeyError) as e:
            log.info("Couldn't bring back the lights' state from before the restart: %s", e)
            return
        self.recovered = brought
        if brought:
            self.note("After the restart, brought back: " + ", ".join(brought) + ".")

    @staticmethod
    def _make_alerts(cfg, old=None):
        """The NWS warning checker; keeps what `old` already knows when the
        location is the same, so changing a setting doesn't drop an alert
        that's showing until the next check (3.16.1)."""
        a = cfg.weather_alerts
        if not a["enabled"]:
            return None
        w = AlertWatch(cfg.loc.lat, cfg.loc.lon, a["groups"], cfg.weather.get("contact", ""))
        if old is not None:
            w.adopt(old)
        return w

    def _load_dismissed(self) -> dict:
        if not self.dismissed_path:
            return {}
        try:
            with open(self.dismissed_path, encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, ValueError):
            return {}
        cut = time.time() - 7 * 86400          # a warning lasts days at most
        return {str(k): float(v) for k, v in (raw.items() if isinstance(raw, dict) else [])
                if isinstance(v, (int, float)) and v > cut}

    def _save_dismissed(self):
        if not self.dismissed_path:
            return
        try:
            tmp = self.dismissed_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.alert_dismissed, f)
            os.replace(tmp, self.dismissed_path)
        except OSError as e:
            log.warning("Couldn't save dismissed weather alerts: %s", e)

    def _alert_effect(self):
        key = self.cfg.weather_alerts["effect"]
        if key in self.cfg.effects:
            return self.cfg.effects[key]
        eff = Effect.from_config("_alert", PRESETS.get(key) or PRESETS["severe"], self.cfg.gamma)
        eff.label = (PRESETS.get(key) or PRESETS["severe"])["label"]
        return eff

    def active_alert(self, now=None):
        """The weather warning to show now, if any. A dismissed warning stays
        dismissed by name while the Weather Service keeps updating it (each
        update has a new id); once it's gone, a new one shows again."""
        if not (self.wx_alerts and self.cfg.weather_alerts["enabled"]):
            return None
        now = now or self.cfg.loc.now()
        live = [a for a in self.wx_alerts.active(now) if a["event"].lower() not in self.alert_dismissed]
        order = list(self.cfg.weather_alerts["groups"])
        live.sort(key=lambda a: order.index(a["group"]) if a["group"] in order else 99)
        return live[0] if live else None

    def _invalidate(self):
        """Send the target again on the next pass, in full. Lock held."""
        self.applied_key = None
        self.applied_parts = {}
        self.known_on = False
        self.apply_gen += 1
        self._kick()

    def refresh_devices(self):
        """Controllers changed (added, removed, ports or names edited): list
        them again and send the target to every one, switch-on included."""
        with self.lock:
            self.devices = []
            self.last_verify = 0.0
            self._invalidate()

    # ------------------------------------------------------------ logging
    def note(self, msg: str, level=logging.INFO, private: bool = False):
        """private (4.45.16): says who is or isn't home; not shown to Viewers."""
        log.log(level, msg)
        now = self.cfg.loc.now()
        ev = {"t": now.isoformat(), "label": now.strftime("%b %d, %I:%M %p").replace(" 0", " "), "msg": msg,
              "level": logging.getLevelName(level).lower()}
        if private:
            ev["private"] = True
        self.events.appendleft(ev)

    # ------------------------------------------------------------ devices
    def _devices_cache(self):
        return os.path.join(os.path.dirname(self.state_path), "controllers.json") if self.state_path else None

    def _ensure_devices(self):
        if self.devices:
            return
        cache = self._devices_cache()
        api = self.api
        # 4.45.20: which Trimlight account the list is from, kept with it.
        # A list kept before the keys were changed belonged to the other
        # account's controllers; with the cloud down it was still used.
        account = hashlib.sha256(str(getattr(self.cfg, "client_id", "") or "").encode()).hexdigest()[:16]
        try:
            found = api.list_devices()
        except TrimlightError as e:
            # 4.17: no internet (or Trimlight's cloud down) when the app starts:
            # with Local mode on, the controllers listed last time are enough to
            # run the lights over the home network.
            found = None
            if self.lan is not None and cache and os.path.isfile(cache):
                try:
                    with open(cache, encoding="utf-8") as f:
                        found = [d for d in json.load(f) if isinstance(d, dict) and isinstance(d.get("deviceId"), str)
                                 # (one kept by a version before 4.45.20 names no account: used as before)
                                 and d.get("account") in (None, account)]
                except (OSError, ValueError):
                    found = None
            if not found:
                raise
            if not getattr(self, "_cache_noted", False):
                self._cache_noted = True
                self.note(f"Trimlight's cloud can't be reached ({e}). Running the lights over your home network with "
                          "the controllers it listed last time.", logging.WARNING)
            self.devices_from_cache = True
        else:
            self.devices_from_cache = False
            self._cache_noted = False
            if cache:
                try:
                    keep = [{**{k: d.get(k) for k in ("deviceId", "name", "fwVersionName") if k in d}, "account": account}
                            for d in found]
                    tmp = cache + f".{os.getpid()}.tmp"
                    with open(tmp, "w", encoding="utf-8") as f:
                        json.dump(keep, f)
                    os.replace(tmp, cache)
                except OSError:
                    pass
        if api is not self.api:
            # 4.45.20: the Trimlight keys were changed while this list was on
            # its way; it's the other account's. Listed again on the next pass
            # (as a failure, so nothing is taken as sent to controllers not listed).
            raise TrimlightError("The Trimlight keys changed while the controllers were being listed; listing them again.")
        self.account = list(found)
        if self.cfg.devices:
            wanted = set(self.cfg.devices)
            chosen = [d for d in found if d.get("deviceId") in wanted]
            missing = wanted - {d.get("deviceId") for d in chosen}
            if missing:
                self.note(f"These device IDs aren't on your account: {', '.join(sorted(missing))}", logging.WARNING)
        else:
            chosen = found
        if not chosen:
            raise TrimlightError("No Trimlight controllers found on this account.")
        self.devices = chosen
        self.known_on = False   # a controller new to this list hasn't been switched on yet
        if not self.devices_from_cache:
            # 4.45.32 (Chris's log, Dec 23, 8:08 PM): Quit had handed the
            # lights to the controller's own timers; the app was started
            # again hours after its last change, so it set the lights at
            # once, over the home network, before it had read anything from
            # Trimlight's cloud. Not knowing the cloud still had Timer mode,
            # it didn't tell it (the 4.29.1 rule in _switch). The list just
            # read says what the cloud has for each controller: it is known
            # from the first command on. (A later, fuller read replaces it.)
            # 4.45.33: that this was why the lights stayed off that evening
            # was a guess, and Dec 24 (8:43 AM: the same, with the cloud not
            # in Timer mode) showed it wasn't the whole story: see
            # _confirm_step. Also (a second program's audit of 4.45.32,
            # EL32-08): a list read again replaces what an older one said,
            # where setdefault kept the older value.
            for d in chosen:
                if d.get("switchState") in (0, 1, 2):
                    self.cloud_switch[d.get("deviceId")] = d.get("switchState")
        self.note("Controlling: " + ", ".join(f"{d.get('name')} ({d.get('deviceId')})" for d in chosen))

    def _saved_effect(self, dev_id: str, effect, refresh=False) -> dict:
        lib = self.saved.get(dev_id)
        want_name = (effect.saved_name or "").strip().lower()

        def find(lib):
            if effect.saved_id is not None:
                return next((e for e in lib.values() if e.get("id") == effect.saved_id), None)
            return lib.get(want_name)

        if lib is None or refresh or find(lib) is None:
            detail = self.api.get_device(dev_id, self.cfg.loc.now())
            lib = {str(e.get("name", "")).strip().lower(): e for e in detail.get("effects", [])}
            self.saved[dev_id] = lib
        found = find(lib)
        if found is None:
            what = f"id {effect.saved_id}" if effect.saved_id is not None else f"named '{effect.saved_name}'"
            raise TrimlightError(f"No saved pattern {what} on this controller. "
                                 "Open Patterns \u203a In the Trimlight app to see what's saved.")
        return found

    @staticmethod
    def _payload_from_saved(e: dict) -> dict:
        p = {"category": e.get("category", 1), "mode": e.get("mode", 0),
             "speed": e.get("speed", 100), "brightness": e.get("brightness", 200)}
        if e.get("category") == 0:
            p["pixelLen"] = e.get("pixelLen", 30)
            p["reverse"] = bool(e.get("reverse", False))
        else:
            p["pixels"] = e.get("pixels", [])
        return p

    def base_levels(self, effect) -> dict:
        """The effect's own brightness/speed, if known without a network call."""
        if effect is None:
            return {}
        if effect.kind == "split":
            first = next((p for p in list(effect.parts.values()) + [effect.rest] if p is not None), None)
            return self.base_levels(first)
        if effect.kind != "saved":
            return {"brightness": effect.payload["brightness"], "speed": effect.payload["speed"]}
        want = (effect.saved_name or "").strip().lower()
        for lib in self.saved.values():
            for e in lib.values():
                # By id when the pattern names one (as _saved_effect does), else by
                # name; an id-only pattern used to match any pattern with no name.
                if (e.get("id") == effect.saved_id) if effect.saved_id is not None else \
                        (want and str(e.get("name", "")).strip().lower() == want):
                    return {"brightness": e.get("brightness"), "speed": e.get("speed")}
        return {}

    # ------------------------------------------------------------ actions
    def _switch(self, dev: str, state: int):
        """On (1) and off (0) over the home network when that's set up and
        works (4.4), else through Trimlight's cloud. Timer mode (2) always
        goes through the cloud."""
        if state in (0, 1) and self.lan is not None and self.lan.power(dev, state == 1):
            self._sent(dev, "switch", True)
            self.lan_state[dev] = state
            # 4.29.1 (Chris's log, Nov 27, 11:11 to 11:51 PM): after the lights
            # were handed to the controller's own timers (Quit), Trimlight's
            # cloud still had Timer mode, as it never hears about a switch over
            # the home network. Its regular reads (which also set the clock)
            # put the controller back into Timer mode, and its own timers or
            # calendar turned the lights on, every few minutes. So when the
            # cloud still has Timer mode, tell it the switch too (the switch
            # only: never a pattern or a timer).
            # 4.33.1 (Chris's log, Nov 28, 12:00 to 12:30 AM): in that cycle
            # the cloud also reported a plain "on" ("before off; now on")
            # and kept turning the lights back on. So lights off also tells a
            # cloud that still has them on: an "off" can't race a pattern.
            # An "on" the cloud hasn't heard of is normal and left alone.
            had = self.cloud_switch.get(dev)
            if had == 2 or (state == 0 and had == 1):
                try:
                    self.api.set_switch(dev, state)
                    self.cloud_switch[dev] = state
                    log.info("Also told Trimlight's cloud the lights are %s (it still had them %s).", SWITCH_WORD[state],
                             SWITCH_WORD.get(had, had))
                except TrimlightError as e:
                    log.info("Couldn't tell Trimlight's cloud the lights are %s: %s", SWITCH_WORD[state], e)
            self._confirm_later(dev, state)
            return
        self._sent(dev, "switch", False)
        self._lan_superseded(dev)
        self._confirm_dropped(dev)
        self._cloud_switch(dev, state)

    def _cloud_switch(self, dev: str, state: int):
        """4.45.41: through Trimlight's cloud, with the same room as over the
        home network: not next to a question, and none right after it."""
        gap, noted = getattr(self.lan, "gap_left", None), getattr(self.lan, "noted", None)
        left = gap(dev, "power") if gap is not None else 0.0
        if left > 0:
            newer.wait(left)
        self.api.set_switch(dev, state)
        if noted is not None:
            noted(dev)

    # 4.45.33 (Chris's log and what he saw: Dec 19 10:05 PM, Dec 23 8:08 PM,
    # Dec 24 8:43 and 8:49 AM): "Over the home network: lights on" was in the
    # log, Home said on, and the lights were dark until he pressed Run the
    # schedule. That line only ever meant the command was written to the
    # connection: the controller doesn't answer an on or off, and nothing
    # asked it afterwards. Why it didn't act those four times isn't known
    # (the same command worked minutes later, and on every ordinary night).
    # So, whatever the cause: after each on/off sent this way the controller
    # is asked what it has. Wrong: the same command again, twice; then
    # through Trimlight's cloud as well. Each step is in the log.
    def _confirm_dropped(self, dev: str):
        moved = getattr(self.lan, "power_moved_on", None)
        if moved is not None:
            moved(dev)
        self.switch_check.pop(dev, None)

    def _confirm_later(self, dev: str, state: int, step: int = 0, sent: int = 1, pg=None, delay=None):
        lan = self.lan
        timer, gens = getattr(lan, "timer", None), getattr(lan, "power_sent", None)
        if timer is None or gens is None or not hasattr(lan, "switch_why"):
            return
        if pg is None:
            pg = gens.get(dev)
            was = self.confirm_failed.get(dev)
            if was is not None and (was[0] != state or time.time() - was[1] > CONFIRM_QUIET):
                self.confirm_failed.pop(dev, None)
                was = None
            self.switch_check[dev] = {"want": state, "state": "checking", "says": None, "sent": 1, "at": time.time(),
                                      "began": time.time(), "quiet": was is not None}
        if delay is None:
            delay = CONFIRM_AT[step] - (CONFIRM_AT[step - 1] if step else 0.0)
        tm = timer(delay, self._confirm_run, args=(dev, state, step, sent, pg))
        tm.daemon = True
        tm.start()

    def _confirm_run(self, dev, state, step, sent, pg, said=None):
        """said: (what the controller answered,), when only the sending is left."""
        try:
            if said is not None:
                self._confirm_act(dev, state, step, sent, pg, said[0])
            else:
                self._confirm_step(dev, state, step, sent, pg)
        except Exception:                   # (a thread of its own: never silently)
            log.exception("Checking the lights over the home network failed")

    def _confirm_stale(self, dev, pg) -> bool:
        lan = self.lan
        return lan is None or self.stop_event.is_set() or getattr(lan, "pgen", {}).get(dev) != pg

    def _confirm_mark(self, dev, pg, **kw):
        cur = self.switch_check.get(dev)
        if cur is not None and not self._confirm_stale(dev, pg):
            self.switch_check[dev] = {**cur, **kw, "at": time.time()}

    def _confirm_step(self, dev, state, step, sent, pg):
        """step: 0, 1, 2 (CONFIRM_AT), then 3: after Trimlight's cloud was told."""
        if self._confirm_stale(dev, pg):
            return                          # a newer on/off (or Quit's hand-over) was sent: its own check follows
        lan, name, word = self.lan, self._dev_name(dev), SWITCH_WORD[state]
        # 4.45.34 (Chris's log, Dec 24, 3:57 and 4:12 PM, on 4.45.33): he
        # started a Music zones show a few seconds after an "on". The show
        # holds the controller's one connection; this check asked anyway
        # (only music from this computer was looked at, not Music zones),
        # got no answer, set the home network aside for five minutes and
        # sent "on" through Trimlight's cloud in the middle of the show.
        # During any music show nothing is asked and nothing is sent: when
        # the show ends, the schedule sets the lights again and that is
        # checked.
        why_not = self._confirm_show(dev)
        if why_not:
            self._confirm_mark(dev, pg, state="unknown")
            log.info("%s wasn't asked whether its lights are %s: %s.", name, word, why_not)
            return
        began = time.monotonic()
        # 4.45.35: the first two questions are asked once each, with no second
        # try on the spot (see localmode.ask_once: that held the connection
        # while the pattern was due again). Unanswered, it is asked again at
        # the next check. The last question, and the one after Trimlight's
        # cloud was told, are asked twice, 12 seconds apart, as before.
        once = getattr(lan, "ask_once", None) if step < len(CONFIRM_AT) - 1 else None
        sw, why = once(dev) if once is not None else lan.switch_why(dev)    # (not under the gate: it can wait)
        if self._confirm_stale(dev, pg):
            return
        if sw != state and self._confirm_show(dev):
            # the show started while it was being asked
            forgive = getattr(lan, "forgive", None)
            if sw is None and forgive is not None and forgive(dev, began):
                log.info("%s didn't answer because a music show took its connection just then; the home network is "
                         "fine.", name)
            self._confirm_mark(dev, pg, state="unknown", says=sw)
            return
        if sw is None and why == "ignored":
            log.info("%s didn't answer when asked whether its lights are %s; asking again.", name, word)
            self._confirm_later(dev, state, step + 1, sent, pg)
            return
        after_cloud = step >= len(CONFIRM_AT)
        quiet = bool((self.switch_check.get(dev) or {}).get("quiet"))
        if sw == state:
            self._confirm_mark(dev, pg, state="confirmed", says=sw, sent=sent)
            if state == 1:
                self.since_show.discard(dev)
            refused = self.confirm_failed.pop(dev, None)
            if refused is not None:
                log.warning("%s now says its lights are %s. It had refused since %s.", name, word,
                            self._clock(refused[1]))
                if state == 1:
                    self._came_on_late(dev, name, pg)
                return
            if sent == 1 and not after_cloud:
                log.info("%s confirmed its lights are %s.", name, word)
                if state == 1 and dev not in self.confirm_well_logged:
                    # once a run, for comparing with a refusal's report
                    self.confirm_well_logged.add(dev)
                    timer = getattr(lan, "timer", None)
                    if timer is not None:               # (after the pattern has been sent again, 8 and 16 seconds on)
                        tm = timer(CONFIRM_WELL_AFTER, self._confirm_well, args=(dev, name, pg))
                        tm.daemon = True
                        tm.start()
                return
            log.warning("%s now says its lights are %s (after %s).", name, word,
                        f"sending it {sent} time{'' if sent == 1 else 's'} over the home network" + (" and once through Trimlight's cloud"
                                                                           if after_cloud else ""))
            if state == 1:
                self._came_on_late(dev, name, pg)
            return
        if after_cloud and sw is not None and state == 1 and dev in self.since_show:
            # after a music show the cloud went first: now as at any other time
            self.since_show.discard(dev)
            step, after_cloud = 0, False
        if after_cloud:
            self._confirm_mark(dev, pg, state="unknown" if sw is None else "failed", says=sw, sent=sent)
            if sw is None:
                log.warning("%s couldn't be asked whether its lights are %s after Trimlight's cloud was told (%s); the "
                            "regular check reads it next.", name, word,
                            "it didn't answer" if why == "silent" else "the connection was in use")
            else:
                self.confirm_failed[dev] = (state, time.time())
                self.note(f"{name} still says its lights are {SWITCH_WORD.get(sw, sw)}, though \"{word}\" was sent {sent} "
                          "times over the home network and once through Trimlight's cloud. Check the controller "
                          "(its power, and the Trimlight app). The app keeps asking it, and tries all of this again "
                          "in half an hour or when you press a pattern or Run the schedule.", logging.WARNING)
                self._confirm_report(dev, name, "While refusing", said=True)
            self.last_verify = min(self.last_verify, time.time() - VERIFY_EVERY + 30)
            return
        if quiet and sw is not None:
            # 4.45.35 (Chris's log, Dec 25, 4:42-5:27 PM): nine rounds in 41
            # minutes, each "on" three times and once through the cloud, and
            # the controller refused every one. Sending more didn't help, so
            # after a refused round the next ones only ask.
            self._confirm_mark(dev, pg, state="failed", says=sw, sent=sent)
            log.info("%s still says its lights are %s after \"%s\" (it has refused since %s; not sent again for now).",
                     name, SWITCH_WORD.get(sw, sw), word, self._clock(self.confirm_failed[dev][1])
                     if dev in self.confirm_failed else "earlier")
            return
        last = step == len(CONFIRM_AT) - 1
        if sw is None and why == "busy":
            # a show from this computer holds the connection, it's in use, or the
            # home network is set aside after a failure: nothing learned
            if not last:
                self._confirm_later(dev, state, step + 1, sent, pg)
            else:
                self._confirm_mark(dev, pg, state="unknown")
                log.info("%s couldn't be asked whether its lights are %s (the home network was in use or set aside).",
                         name, word)
            return
        # 4.45.41: what goes next waits until the question is out of the way.
        # On its own timer: a press meanwhile isn't kept waiting for this.
        # tried: it has been sent again and still says otherwise (the page
        # says "Checking" until then).
        self._confirm_mark(dev, pg, state="checking", says=sw, tried=sent > 1)
        gap = getattr(lan, "gap_left", None)
        left = gap(dev, "power") if gap is not None else 0.0
        if left > 0:
            tm = lan.timer(left, self._confirm_run, args=(dev, state, step, sent, pg, (sw,)))
            tm.daemon = True
            tm.start()
            return
        self._confirm_act(dev, state, step, sent, pg, sw)

    def _confirm_act(self, dev, state, step, sent, pg, sw):
        """The controller said sw, not state (None: no answer): send it again,
        or through Trimlight's cloud."""
        if self._confirm_stale(dev, pg):
            return
        lan, name, word = self.lan, self._dev_name(dev), SWITCH_WORD[state]
        last = step == len(CONFIRM_AT) - 1
        if sw is not None and not last and not (state == 1 and dev in self.since_show):
            # It answered, and has something else: the same command once more.
            with self.apply_lock.turn(SCHEDULE, "the on/off check"):
                if self._confirm_stale(dev, pg) or self._confirm_show(dev):
                    return
                again = lan.power_again(dev, state == 1, pg)
            if self._confirm_stale(dev, pg):
                return
            if again:
                self._confirm_mark(dev, pg, state="checking", says=sw, sent=sent + 1)
                log.warning("%s says its lights are %s, %d seconds after \"%s\" was sent over the home network: sent "
                            "it again.", name, SWITCH_WORD.get(sw, sw), self._confirm_age(dev), word)
                if sent == 1:
                    # 4.45.40: at the first sign, from that very answer (often
                    # a round is cut short by the next press: Dec 29, 3:20 PM)
                    self._confirm_report(dev, name, "While saying otherwise", said=True)
                self._confirm_later(dev, state, step + 1, sent + 1, pg)
                return
            if lan.blocked():
                # a show from this computer started meanwhile: left alone
                self._confirm_mark(dev, pg, state="unknown", says=sw)
                return
            if lan.usable(dev):
                # the connection was in use just then: asked again at the next one
                self._confirm_later(dev, state, step + 1, sent, pg)
                return
        # It didn't answer at all (asked twice, 12 seconds apart: localmode._do),
        # it has answered with something else three times, or the command
        # couldn't be sent again: through Trimlight's cloud as well.
        said = "didn't answer when asked" if sw is None else f"says its lights are {SWITCH_WORD.get(sw, sw)}"
        with self.apply_lock.turn(SCHEDULE, "the on/off check"):
            if self._confirm_stale(dev, pg) or self._confirm_show(dev):
                return
            try:
                self._cloud_switch(dev, state)
                self.cloud_switch[dev] = state
            except TrimlightError as e:
                if sw is not None and not last and state == 1 and dev in self.since_show:
                    # no internet: over the home network again, as at any other time
                    self.since_show.discard(dev)
                    tm = lan.timer(0, self._confirm_run, args=(dev, state, step, sent, pg, (sw,)))
                    tm.daemon = True
                    tm.start()
                    return
                self._confirm_mark(dev, pg, state="failed", says=sw, sent=sent)
                self.note(f"{name} {said} after \"{word}\" was sent over the home network, and Trimlight's cloud "
                          f"couldn't be told either ({e}).", logging.WARNING)
                self.last_verify = min(self.last_verify, time.time() - VERIFY_EVERY + 30)
                return
        self._confirm_mark(dev, pg, state="checking", says=sw, sent=sent)
        log.warning("%s %s, %d seconds after \"%s\" was sent over the home network (%d time%s): sent it through "
                    "Trimlight's cloud as well.", name, said, self._confirm_age(dev), word, sent, "" if sent == 1 else "s")
        self._confirm_later(dev, state, len(CONFIRM_AT), sent, pg, delay=CONFIRM_AFTER_CLOUD)

    def _confirm_show(self, dev=None) -> str:
        """Why nothing may be asked of, or sent to, this controller by the
        on/off check right now ("" when it may). A music show has the lights
        and may hold the controller's connection; or the app has stepped
        back for another reason.

        4.45.37 (a second program's audit of 4.45.36, EL36-04): only a show
        started with the Music button (self.music) and shows from this
        computer were looked at. A music show from the schedule, a paused
        schedule and settings that can't run a schedule are hands-off too
        (Target.hands_off), without self.music: a check queued just before
        one of them began could send "on" again into it. And (EL36-05) a
        Music zones show on one controller counted for every controller;
        it now counts for its own."""
        if self.music:
            return "a music show is running"
        try:
            with self.lock:
                t = self._target(commit=False)
            if t.hands_off:
                return ("the schedule is paused" if t.reason == "paused" else "a music show is running")
        except Exception:               # (what the lights should be can't be worked out: nothing is sent on a guess)
            log.debug("the on/off check couldn't read the target", exc_info=True)
            return "what the lights should be isn't known just now"
        running = self.show_running
        try:
            return "a music show is running" if running is not None and running(dev) else ""
        except Exception:               # (the app's own check must never break this one)
            return ""

    def _confirm_report(self, dev, name, when: str, said: bool = False):
        """One line: what the controller reports about itself (4.45.35).
        said (4.45.40): from the answer it has just given to "on or off?",
        not from a new read, which a refusing controller left unanswered."""
        brief = getattr(self.lan, "said_brief" if said else "state_brief", None)
        try:
            text = brief(dev) if brief is not None else None
        except Exception:
            text = None
        if text:
            log.info("%s, %s reports: %s", when, name, text)

    def _confirm_well(self, dev, name, pg):
        try:
            if not self._confirm_stale(dev, pg) and not self._confirm_show(dev):
                self._confirm_report(dev, name, "For comparison, with its lights on and well")
            else:
                self.confirm_well_logged.discard(dev)       # not this time: at the next confirmed "on"
        except Exception:
            log.exception("Reading the controller's report failed")

    def _clock(self, at: float) -> str:
        try:
            return time.strftime("%I:%M %p", time.localtime(at)).lstrip("0")
        except (OverflowError, OSError, ValueError):
            return "earlier"

    def _confirm_age(self, dev) -> int:
        return round(time.time() - (self.switch_check.get(dev) or {}).get("began", time.time()))

    def _came_on_late(self, dev: str, name: str, pg):
        """4.45.41: a live pattern is sent again by itself, never with
        another "on" before it (that is what kept the lights off: see
        localmode._again_after_on). Any other goes as before."""
        with self.apply_lock.turn(SCHEDULE, "the on/off check"):
            if self._confirm_stale(dev, pg) or self._confirm_show(dev):
                return
            sent, again = self.sent_effect.get(dev), getattr(self.lan, "look_again", None)
            if (self.switch_check.get(dev) or {}).get("dark"):
                return                      # it went dark when its colors were sent again: "on" stays the last word
            if again is not None and isinstance(sent, dict) and "id" not in sent and "pattern" in self.lan_sent.get(dev, ()):
                again(dev, dict(sent), late=True)
                return
        self._confirm_pattern_again(name)

    def went_dark(self, dev: str):
        """4.45.41: the controller had confirmed "on" and says off when its
        colors were due again (localmode._again_after_on). "On" alone goes
        again, checked as before, and no colors after it; once for each on,
        so it can't go round."""
        with self.apply_lock.turn(SCHEDULE, "the on/off check"):
            cur, pg = self.switch_check.get(dev) or {}, getattr(self.lan, "power_sent", {}).get(dev)
            if cur.get("want") != 1 or cur.get("state") != "confirmed" or self._confirm_stale(dev, pg):
                return                      # (still being checked, or already given up on: that has it)
            if cur.get("dark"):
                self._confirm_mark(dev, pg, state="failed", says=0)
                self.note(f"{self._dev_name(dev)} says its lights are off again, after \"on\" was sent once more. Press the "
                          "pattern again, or Run the schedule.", logging.WARNING)
                return
            self.lan.superseded(dev)        # (nor the colors still waiting)
            self._confirm_mark(dev, pg, state="checking", says=0, dark=True)
        log.warning("%s had confirmed its lights are on and now says they are off.", self._dev_name(dev))
        self._confirm_run(dev, 1, 0, 1, pg)

    def _confirm_pattern_again(self, name: str):
        """The lights came on late: a pattern sent after the first "on" went
        to a controller that was still off, so all of it is sent again (as
        Run the schedule does). Not during a music show, and not over and
        over if a controller keeps doing this."""
        now = time.time()
        with self.lock:
            self.confirm_redo = [x for x in self.confirm_redo if now - x < CONFIRM_REDO_WINDOW]
            if self.music or self.applied_key is None or len(self.confirm_redo) >= CONFIRM_REDO_MAX:
                return
            self.confirm_redo.append(now)
            self._invalidate()
        log.info("Sending the pattern again, as %s came on late.", name)
        self.wake.set()

    def _lan_superseded(self, dev: str):
        """Sent through the cloud: a pattern pending a re-send over the home
        network (after "on", 4.34.5) mustn't follow it."""
        sup = getattr(self.lan, "superseded", None)
        if sup is not None:
            sup(dev)

    def _show_saved(self, dev: str, pid: int):
        if self.lan is not None and self.lan.show(dev, pid):
            self._sent(dev, "pattern", True)
            return
        self._sent(dev, "pattern", False)
        self._lan_superseded(dev)
        self.api.run_saved_effect(dev, pid)

    def _sent(self, dev: str, what: str, local: bool):
        """Note which way the on/off ("switch") and the pattern last went
        (4.4.1). Each is checked where it was sent: the cloud doesn't hear
        about a change made over the home network, so after a local "on" and
        a pattern through the cloud, the cloud still says off."""
        got = self.lan_sent.setdefault(dev, set())
        (got.add if local else got.discard)(what)
        if not got:
            self.lan_sent.pop(dev, None)
        self.cloud_seen.pop(dev, None)        # 4.16.6: the next read-back is the new baseline
        self.cloud_moving.pop(dev, None)
        if what == "pattern" and local:
            self.after_music.pop(dev, None)   # 4.45.39: a pattern over the home network ends music mode

    def _fade(self, dev: str, old, new, seconds: float) -> bool:
        """4.19: a fade over the home network before the new pattern (or the
        switch-off) is sent; nothing (False) when it can't be done that way."""
        from . import transitions
        if not seconds or self.lan is None or not hasattr(self.lan, "fade"):
            return False
        # Review #2 (4.19): controllers fade one after another (one
        # command at a time), so together they take the fade's length
        n = max(1, len(self.devices))
        fr = transitions.frames(old, new, max(1.0, seconds / n) if n > 1 else seconds)
        if fr:
            gen = getattr(self, "change_gen", 0)
            try:
                self.lan.fade(dev, fr, 1 / transitions.FPS, cancel=lambda: getattr(self, "change_gen", 0) != gen)
            except newer.Newer:
                raise                       # 4.45.21: dropped for something newer, not a fade that failed
            except Exception as e:          # a fade never stops the change itself
                log.warning("Fade on %s failed: %s", dev, e)
        return bool(fr)

    # --- Studio (4.20): play a show's keyframes on the lights ---------------------
    show_stop = None
    show_state = None

    def play_show(self, patterns: list, hold: float, fade: float, sleep=None) -> dict:
        """Each keyframe (a pattern's settings) for `hold` seconds, faded
        into from the one before, once through; then the last one stays as a
        10-minute preview. A button pressed meanwhile (or Stop) ends it."""
        import threading as _th
        effs = [Effect.from_config(f"studio_preview_{i}", p, self.cfg.gamma) for i, p in enumerate(patterns)]
        self.stop_show()
        stop = _th.Event()
        self.show_stop = stop
        self.show_state = {"step": 0, "steps": len(effs), "since": time.time()}
        sleep = sleep or stop.wait

        def run():
            prev, mine = None, None
            try:
                for i, e in enumerate(effs):
                    if stop.is_set():
                        return
                    if prev is not None and fade and self.lan is not None:
                        with self.apply_lock.turn(SCHEDULE, "a fade"):
                            for d in self.devices:
                                self._fade(d["deviceId"], prev, dict(e.payload), fade)
                    if stop.is_set():
                        return
                    # Review #1 (4.20): a button pressed during the fade wins.
                    # 4.45.20: checked and acted on in one step (manual), not
                    # looked at here and acted on a moment later.
                    mine = self.manual(True, obj=e, expires_min=10, unless_newer_than=mine,
                                       keep_on=mine is not None)      # (it sends it)
                    if mine is None:
                        return
                    self.show_state = {**(self.show_state or {}), "step": i + 1}
                    prev = dict(e.payload)
                    if i < len(effs) - 1:
                        end = time.monotonic() + hold
                        while time.monotonic() < end:
                            if stop.is_set() or getattr(self, "change_gen", 0) != mine:
                                return              # a button was pressed: it's theirs now
                            sleep(min(0.25, max(0.0, end - time.monotonic())))
            except Exception as ex:                 # a show never takes the scheduler down
                log.warning("Studio show stopped: %s", ex)
            finally:
                if self.show_stop is stop:
                    self.show_state = None
        _th.Thread(target=run, daemon=True, name="studio-show").start()
        return {"ok": True, "steps": len(effs)}

    def stop_show(self):
        if self.show_stop is not None:
            self.show_stop.set()
        self.show_stop, self.show_state = None, None

    def sync_now(self) -> dict:
        """4.21: start every controller's pattern again at the same moment,
        so moving patterns line up across the house (over the home network)."""
        if self.lan is None or not hasattr(self.lan, "preview_many"):
            raise ValueError("Starting the controllers together goes over the home network: turn on Local mode commands.")
        with self.apply_lock:
            items = [(d["deviceId"], self.sent_effect[d["deviceId"]]) for d in self.devices
                     if isinstance(self.sent_effect.get(d["deviceId"]), dict)
                     and self.sent_effect[d["deviceId"]].get("category") in (0, 1)]
            if len(items) < 2:
                raise ValueError("Two or more controllers showing this app's patterns are needed to start them together.")
            done = self.lan.preview_many([(dev, {k: v for k, v in p.items() if k != "id"}) for dev, p in items])
            for dev in done:
                self._sent(dev, "pattern", True)
        self.note(f"Started {len(done)} controllers together." if done else "Couldn't reach the controllers over the home network.")
        return {"started": len(done), "of": len(items)}

    def try_fade(self, key: str, seconds: float) -> dict:
        """4.19: Schedule › Fades › Try it: fade from what's showing to this
        pattern, which then shows for 15 minutes (like other Try buttons)."""
        eff = self.cfg.effects.get(key)
        if eff is None or eff.kind != "custom":
            raise ValueError("Choose one of your own patterns: only they can fade.")
        if self.lan is None:
            raise ValueError("Fades go over the home network: turn on Local mode commands first.")
        with self.lock:
            wish = self.change_gen
        with self.apply_lock:
            self._ensure_devices()
            for d in self.devices:
                dev = d["deviceId"]
                self._fade(dev, self.sent_effect.get(dev) if self.known_on else None, dict(eff.payload), seconds)
        # 4.45.20: a button pressed while it faded (Off, another pattern) ended
        # the fade, and then this showed the pattern being tried over that choice
        if self.manual(True, key, expires_min=15, unless_newer_than=wish) is None:
            return {"ok": False, "superseded": True}
        return {"ok": True}

    def _apply(self, on: bool, effect, levels: dict | None = None, timer_off: bool = False, delegated: bool = False,
               skip=frozenset(), fade: float = 0, wish=None):
        """timer_off: when off, use Timer mode (safety net) instead of Off.
        4.45.39: a controller a music show may have left in music mode
        (after_music) is shown a pattern before it goes off (_leave_music).
        delegated: lights on, run by the controller's own timer (Timer mode).
        Returns whether the controllers are now switched on by this app; the
        caller records it (with applied_key) under the lock."""
        self._ensure_devices()
        levels = levels or {}
        if delegated:
            for d in self.devices:
                self._confirm_dropped(d["deviceId"])
                self._cloud_switch(d["deviceId"], 2)
                self.sent_effect.pop(d["deviceId"], None)   # the controller's timer picks the pattern
            self.status_cache["at"] = 0.0
            return False
        some_off = False
        for i, d in enumerate(self.devices):
            # 4.45.20: with more than one controller, a button pressed while
            # the first was being sent to waited for the rest of an order it
            # had replaced. Between controllers (never part-way through one)
            # the older order stops, and the newer one is sent to them all.
            if i and wish is not None and (self.apply_gen, self.change_gen) != wish:
                raise Superseded()
            dev = d["deviceId"]
            if dev in skip:
                # 4.8: this controller already shows its part (only another
                # controller's rule changed); sending it again would only
                # restart its motion and add commands.
                some_off = some_off or not on or (effect is not None and effect.for_device(dev) is None)
                continue
            prev = self.sent_effect.pop(dev, None)
            was_on = self.known_on
            part = effect.for_device(dev) if on and effect is not None else effect
            if not on or (effect is not None and effect.kind == "split" and part is None):
                # A split pattern can leave a controller off (3.17).
                if fade and was_on:
                    self._fade(dev, prev, None, fade)       # 4.19: fade out first
                tried = self.after_music.get(dev)       # (.get, .pop: a preview on another thread can clear it)
                if tried is not None:
                    if self.lan is None or (not tried and self.lan_state.get(dev) == 0):
                        # Nothing to do that way, or (at the first "off" after
                        # the show) a controller this app had switched off and
                        # left off: it wasn't in the show, and a pattern would
                        # only flash it.
                        self.after_music.pop(dev, None)
                    else:
                        self.after_music[dev] = True
                        self._leave_music(dev)      # (stays listed until a pattern does get there)
                self._switch(dev, 2 if timer_off else 0)
                some_off = True
                continue
            effect_d = part
            # A split pattern's parts keep their own speed, and a brightness
            # set by a rule or the slider scales each part by the same ratio,
            # so upstairs stays dimmer than the garage (3.17.1).
            lv = levels if effect.kind != "split" else {k: v for k, v in levels.items() if k == "brightness"}
            if effect.part_levels is not None:
                lv = dict(effect.part_levels.get(dev) or {})    # 4.8: this controller's own rule's levels
            # (switch-on is skipped when we already turned it on; effect calls follow)
            live, first, relight = None, False, False
            # 4.45.41: a flash, or the schedule again, seconds after "on": its
            # live pattern could undo that "on", so "on" goes again after it.
            just_on = getattr(self.lan, "just_on", None)
            # Not with a countdown's last seconds: "on" with each made midnight
            # 3 seconds late (Dec 31).
            again = bool(self.known_on and just_on is not None and not effect.quick and just_on(dev))
            # It refused the last "on": with the next pattern, once more. On
            # Dec 31 from 11:50 PM a countdown's patterns went to dark lights.
            check = self.switch_check.get(dev) or {}
            refused = check.get("want") == 1 and check.get("state") == "failed" and not effect.quick
            if again:
                fade = 0                        # (its frames are live patterns too)
            if again and (effect.kind == "split" or (effect_d.kind == "saved" and not lv)):
                again = False                   # (only a live pattern does that)
            if not self.known_on or (effect.kind == "split") or again or refused:
                if effect.kind != "split" and not fade and not (effect_d.kind == "saved" and not lv):
                    live, first = self._pattern_first(dev, effect_d, lv, again and not refused)
                self._switch(dev, 1)
                if live is None and (first or (fade and effect.kind != "split")) and "switch" in self.lan_sent.get(dev, ()):
                    relight = True              # "on" again after the live pattern below
                    if not fade:
                        newer.wait(lanlink.ON_TAKES)
            if live is not None and "switch" in self.lan_sent.get(dev, ()):
                self.lan.look_again(dev, live)
                self.sent_effect[dev] = live
                continue
            if effect_d.kind == "saved" and not lv:
                saved = self._saved_effect(dev, effect_d)
                self._show_saved(dev, int(saved.get("id")))
                self.sent_effect[dev] = {**self._payload_from_saved(saved), "id": int(saved.get("id"))}
            else:
                payload = (self._payload_from_saved(self._saved_effect(dev, effect_d))
                           if effect_d.kind == "saved" else dict(effect_d.payload))
                if effect.kind == "split" and lv and effect.part_levels is None:
                    base = self.base_levels(effect).get("brightness") or 255
                    payload["brightness"] = max(1, min(255, round(payload.get("brightness", 255) * lv["brightness"] / max(1, base))))
                else:
                    payload.update(lv)
                if fade and effect.kind != "split":
                    # 4.19: from what was showing (or from dark, when the lights just came on)
                    faded = self._fade(dev, prev if was_on else None, payload, fade)
                    if relight and not faded:
                        newer.wait(lanlink.ON_TAKES)
                # 4.4.2: the same as a pattern saved on the controller? Show
                # that one over the home network, by its number.
                pid = (self.lan.show_like(dev, payload, name=getattr(effect_d, "label", None))
                       if self.lan is not None and effect.kind != "split" and not first else None)      # (holds() has said)
                if pid:
                    self._sent(dev, "pattern", True)
                    self.sent_effect[dev] = {**payload, "id": pid}
                    if relight:                 # (the fade's frames were live patterns)
                        self._switch(dev, 1)
                    continue
                # 4.6: otherwise shown live over the home network, as the
                # Trimlight app previews; the cloud only when that can't be done.
                if self.lan is not None and effect.kind != "split" and (
                        self.lan.preview(dev, payload, again=False) if relight else self.lan.preview(dev, payload)):
                    self._sent(dev, "pattern", True)
                    self.sent_effect[dev] = payload
                    if relight:
                        self._switch(dev, 1)
                        if "switch" in self.lan_sent.get(dev, ()) and hasattr(self.lan, "look_again"):
                            self.lan.look_again(dev, payload)
                    continue
                # 4.23: the cloud lists animations 0-16 only; api.py shows a
                # newer one as its closest older one until the home network answers
                self._lan_superseded(dev)            # 4.34.5: no re-send over the home network after this
                self.api.preview_effect(dev, payload)
                self._sent(dev, "pattern", False)       # this one went through the cloud
                self.sent_effect[dev] = payload
                if relight:
                    self._switch(dev, 1)
        self.status_cache["at"] = 0.0
        return on and not some_off          # "all switched on": else the next pattern switches each one on

    # 4.45.41 (Chris, Dec 30: Off, then Flyers, and the lights stayed dark on
    # 8 of 11 presses): "on" went first and a live pattern a moment after it,
    # and the controller dropped the "on". Sent before "on" (test versions 1
    # to 3), it was ignored: the controller doesn't take a pattern while its
    # lights are off (4 times of 4 on Dec 31), and came on in the last one it
    # had, for 9 seconds. "On", the pattern, then "on" again lit it 5 times of
    # 5 (Dec 30, the app's own retries). So that order when the lights are
    # off; the pattern, then "on", when the controller has said they are on.
    # Not for a pattern saved on the controller, shown by its number: that has
    # worked after "on" every time, and it survives a power cut.
    def _pattern_first(self, dev: str, effect_d, lv: dict, just_on: bool):
        """Before "on": (what was shown live over the home network, or None;
        whether "on" goes again after the pattern)."""
        if not hasattr(self.lan, "look_again"):
            return None, False
        c = self.switch_check.get(dev) or {}
        lit = just_on or (c.get("want") == 1 and c.get("state") == "confirmed"
                          and getattr(self.lan, "said_at", {}).get(dev, (0, 1))[1] == 1)        # (not off since)
        try:
            payload = {**(self._payload_from_saved(self._saved_effect(dev, effect_d)) if effect_d.kind == "saved"
                          else effect_d.payload), **lv}
            if self.lan.holds(dev, payload):
                return None, False
            if not lit or not self.lan.preview(dev, payload):
                return None, True
        except newer.Newer:
            raise
        except Exception as e:              # "on" must go whatever happens; the usual way then says what's wrong
            log.debug("the pattern couldn't go before \"on\": %s", e)
            return None, False
        self._sent(dev, "pattern", True)
        return payload, False

    # 4.45.39 (Chris's log, four shows of four: Dec 25 12:45 PM, Dec 27 11:34 AM
    # and 12:02 PM, Dec 28 3:29 PM): a music show that ended with the lights
    # going off left the controller in music mode, and within a minute
    # Trimlight's cloud could no longer read it ("unable to identify effect
    # boundary"), until the next "on" and pattern hours later. "Off" alone,
    # sent seven more times on Dec 28, never cleared it; a pattern did, each
    # time. So when the lights go off after a show, a pattern goes first:
    # the one the On button would show, live over the home network (nothing
    # is saved, nothing goes through the cloud). It shows for about a second.
    #
    # A second program's review of 4.45.39 (EL39-01): when that pattern
    # couldn't be shown, "off" went all the same (as it must) and the app
    # forgot the controller was still in music mode. It is now kept, for each
    # controller by itself, until a pattern does reach it over the home
    # network: the next "on", or the next "off" (Off pressed again, Run the
    # schedule), which tries the pattern again first. Nothing is tried later
    # by itself: lights that are off don't flash minutes afterwards.
    #
    # 4.45.40 (the same review, EL39-03): a pattern saved on the controller
    # is shown by its number, which the app learns from Trimlight's cloud:
    # the one thing that can't be read at exactly this moment, if the app was
    # restarted since. So when tonight's pattern can't be shown that way, the
    # first pattern the app holds in full itself is shown in its place.
    def _leave_music(self, dev: str):
        effects, done, tried, why = self.cfg.effects, False, False, "there is no pattern to show"
        try:
            first = [self.default_on_effect(dev)]
        except Exception:            # (no patterns at all)
            first = []
        for key in dict.fromkeys(first + [k for k, e in effects.items() if e.kind != "saved"]):
            try:
                part = effects[key].for_device(dev)
                if part is None:
                    continue         # (a split pattern with this controller off)
                done = self.lan is not None and (
                    self.lan.show(dev, int(self._saved_effect(dev, part).get("id"))) if part.kind == "saved"
                    else self.lan.preview(dev, dict(part.payload)))
                tried = True
                break                # sent, or the home network isn't there: another pattern changes nothing
            except Exception as e:   # it can't be read just now: the next one; "off" is sent whatever happens
                why = str(e)
        if not tried:
            log.info("After the music show, no pattern could be shown before \"off\" (%s). "
                     "It is tried again at the next \"off\"; the next \"on\" does it too.", why)
            return
        if not done:
            log.info("After the music show, no pattern could be shown over the home network before \"off\". "
                     "It is tried again at the next \"off\"; the next \"on\" does it too.")
            return
        self._sent(dev, "pattern", True)
        log.info("After the music show a pattern was shown for a moment before \"off\", so the controller "
                 "leaves music mode (Trimlight's cloud couldn't read it otherwise).")

    def _safety_ready(self) -> bool:
        """Leave the controller in Timer mode between windows only when every
        controller holds a verified copy of the coming nights."""
        if not (self.safety and self.cfg.safety["enabled"] and self.devices):
            return False
        today = self.cfg.loc.now().date()
        return all(self.safety.ready(d["deviceId"], today) for d in self.devices)

    def _weather_pick(self, window):
        """(rule, match): the highest-priority matching weather rule if it
        outranks the window's rule, and the name of the best match (for
        display). Reads only; never changes state."""
        if not (self.weather and self.cfg.weather_rules):
            return None, None
        cur = self.weather.current()
        if not cur["fresh"]:
            return None, None
        for wr in sorted(self.cfg.weather_rules, key=lambda r: (-r.priority, r.order)):
            if wr.matches(cur["tags"], cur["temp_f"]):
                return (wr if window and wr.priority > window.rule.priority else None), wr.name
        return None, None

    def _target(self, commit: bool = True) -> Target:
        """What the lights should be doing now. Only the scheduler (and the
        actions that call tick) commit the transitions found on the way
        (a flash or preview ending, manual settings ending at a scheduled
        change); status reads pass commit=False and change nothing."""
        now = self.cfg.loc.now()
        sch = self.cfg.schedule
        override, adjust, flash, held, notes = self.override, self.adjust, self.flash, self.flash_held, []
        devs = [d["deviceId"] for d in self.devices]
        # Review #2 (4.8): a choice for a controller this app no longer runs is
        # kept for when it does, but doesn't count now; it made every night
        # "each controller on its own" (no handing nights to the controllers'
        # timers) until the app restarted.
        dov = {dev: o for dev, o in self.dev_override.items() if dev in devs}
        kept = {dev: o for dev, o in self.dev_override.items() if dev not in devs}
        ws = None
        if devs and (sch.per_controller or dov or len(devs) > 1):
            # 4.8: each controller follows its own rules (and its own manual
            # choice). When they all agree, it's one window, as before.
            ws = {dev: sch.for_controller(dev).active_window(now) for dev in devs}
            wkeys = {dev: (x.key if x else "off") for dev, x in ws.items()}
            for dev in list(dov):
                if dev not in wkeys:
                    continue                      # not run right now; kept for when it is
                if dov[dev].get("expires") and time.time() > dov[dev]["expires"]:
                    r = dov[dev].get("restore")
                    if r and r.get("wkey") == wkeys[dev] and not (r.get("expires") and time.time() > r["expires"]):
                        # 4.11: an automation's flash on one controller ends;
                        # back to the choice it covered (Review #3).
                        notes.append(f"Flash ended on {self._dev_name(dev)}; back to what it showed.")
                        dov[dev] = {**r, "n": next(self._dov_seq)}
                    else:
                        notes.append(f"Preview ended on {self._dev_name(dev)}; back on the schedule.")
                        dov.pop(dev)
                elif dov[dev].get("wkey") != wkeys[dev]:
                    notes.append(f"Scheduled change reached for {self._dev_name(dev)}, so its manual setting ended.")
                    dov.pop(dev)
            if len(set(wkeys.values())) == 1:
                w = ws[devs[0]]
                sched_key = wkeys[devs[0]]
            else:
                w = None
                sched_key = "multi|" + "|".join(f"{dev}={k}" for dev, k in sorted(wkeys.items()))
        else:
            # Before the controllers are known (the first pass after starting),
            # only rules for all of them count: a rule for one controller must
            # never reach the others, even once.
            w = (sch.for_controller("\0") if sch.per_controller else sch).active_window(now)
            sched_key = w.key if w else "off"
        if sched_key != self.sched_key:
            # The first check after startup isn't a scheduled *change*; don't
            # throw away something the user set in the app's first seconds.
            if self.sched_key is not None:
                if override or adjust:
                    notes.append("Scheduled change reached, so manual settings ended.")
                override, adjust = None, {}

        alert_on = False

        def done(t: Target) -> Target:
            if alert_on:
                # A severe weather alert replaces whatever is on (or turns the
                # lights on, if set to), but never interrupts a music show.
                alert = self.active_alert(now)
                if alert and not t.hands_off and (t.on or self.cfg.weather_alerts["turn_on"]):
                    t = Target(f"alert|{alert['id']}", True, self._alert_effect(), {}, "alert", alert["event"],
                               alert["ends"].astimezone(now.tzinfo) if alert["ends"] else None,
                               weather_match=t.weather_match)
            t.adjusted = bool(adjust) and t.reason not in ("flash", "alert") and t.on
            if ws is not None and t.part_keys is None and t.reason in ("schedule", "weather") \
                    and not t.delegated and t.key != "off|timer":
                # 4.8: one window for all: each controller's part is the same,
                # under the same key a controller's own window would have, so
                # moving to (or from) different rules sends only what changed.
                t.part_keys = {dev: t.key for dev in ws}
            if commit:
                self.sched_key = sched_key
                self.override, self.adjust, self.flash, self.flash_held = override, adjust, flash, held
                self.dev_override = {**kept, **dov}
                self.weather_match = t.weather_match
                for n in notes:
                    self.note(n)
            return t

        # 1. flash (security flash, webhook alert, score celebration). When
        # one ends, a longer one it interrupted carries on.
        while flash:
            # The security pattern can be cleared or replaced in settings while a
            # flash runs; with none left, end the flash instead of failing
            # every pass (and every status read) until it would have ended.
            eff = flash.get("eff") or self.cfg.effects.get(self.cfg.security["effect"] or "")
            label = flash.get("label") or "Security flash"
            if eff is not None and ts(now) < ts(flash["until"]):
                # (since: until is in whole seconds, the same for two of a countdown's steps close together)
                return done(Target(f"flash|{flash['until'].isoformat()}|{flash.get('since')}|{label}", True, eff, {}, "flash", label,
                                   flash["until"]))
            notes.append(f"{label} ended." if eff is not None
                         else f"{label} ended: no flash pattern is set up any more.")
            live = [f for f in held if ts(now) < ts(f["until"])]
            flash = max(live, key=lambda f: (f.get("rank", 3), f.get("since", 0))) if live else None
            held = [f for f in live if f is not flash]
            if flash:
                notes.append(f"Back to {flash.get('label') or 'Security flash'}.")
        # 1b. severe weather alert: applied by done() over whatever comes
        # below (music show excepted).
        alert_on = True

        # 2. music show (button, then show nights): this app steps aside
        music, skipped = self.music, self.music_skipped
        if music and music.get("until") and ts(now) >= ts(music["until"]):
            music = None
            notes.append("Music show ended; back on the schedule.")
        show_w = None
        msched = self.cfg.music.get("schedule")
        if msched is not None:
            show_w = msched.active_window(now)
            if show_w is not None and show_w.key == skipped:
                show_w = None
        if music:
            t = Target(f"music|button|{music['since'].isoformat()}", True, None, {}, "music", "Music show",
                       music.get("until"), hands_off=True)
        elif show_w is not None:
            t = Target(f"music|{show_w.key}", True, None, {}, "music", show_w.rule.name, show_w.end, hands_off=True)
        else:
            t = None
        if commit:
            self.music = music
        if t is not None:
            return done(t)

        # 3. manual
        if override and override.get("expires") and time.time() > override["expires"]:
            r = override.get("restore")
            if r and not (r.get("expires") and time.time() > r["expires"]):
                notes.append("Preview ended; back to what showed before.")      # 4.16
                override = r
            else:
                notes.append("Mood follow ended (no word from the listening page); back on the schedule."
                             if override.get("mood") else "Preview ended; back on the schedule.")
                override, adjust = None, {}
        if override:
            o = override
            eff = (o.get("obj") or self.cfg.effects.get(o.get("effect"))) if o["on"] else None
            if o["on"] and eff is None:  # pattern was deleted
                override = None
            else:
                lv = json.dumps(adjust, sort_keys=True)
                return done(Target(f"manual|{o['on']}|{o.get('effect')}|{o['since'].isoformat()}|{lv}",
                                   o["on"], eff, dict(adjust) if o["on"] else {}, "manual"))
        # 4.16.6: the schedule paused (until it's resumed): this app leaves the
        # lights as they are. A choice by hand (above) and a flash still work.
        pz = getattr(self.cfg, "paused", None)
        if pz:
            return done(Target(f"paused|{pz.get('since')}", bool(self.known_on), None, {}, "paused",
                               "Schedule paused", hands_off=True))
        # 4.45.16: the saved settings can't run a schedule any more (the last
        # pattern was deleted, the Trimlight keys removed). The settings this
        # scheduler holds are the ones from before, so it steps back as when
        # paused, as it would after a restart, in place of running on with
        # patterns and rules that were deleted. See set_stale.
        if self.stale:
            return done(Target(f"stale|{self.stale}", bool(self.known_on), None, {}, "paused",
                               "Setup isn't finished", hands_off=True))
        if ws is not None and (dov or len({(x.key if x else "off") for x in ws.values()}) > 1):
            return done(self._each_own(ws, dov, now, adjust))
        if not w:
            _, match = self._weather_pick(None)
            return done(Target("off|timer" if self._safety_ready() else "off", False, weather_match=match))
        # 4. weather / 5. schedule, with rotation
        wr, match, rule, eff, step, levels, reason, cv = self._scheduled(w, now, adjust)
        # Hand plain scheduled nights to the controller's own timer (safety
        # net), so the lights still go OFF if this app dies mid-evening. Only
        # when entering the window from armed-off (or already handed over):
        # switching to Timer mode part-way through a night is avoided because
        # it isn't confirmed that the controller re-lights immediately.
        if not wr and not adjust and not w.rule.curve:      # a curve needs the app to change it
            entry_end = self._delegation_end(w, eff, now)
            prev = self.applied_key or ""
            if entry_end and ts(now) < ts(entry_end) - 120 and (prev == "off|timer" or prev.startswith(w.key + "|timer")):
                return done(Target(f"{w.key}|timer|{step}", True, eff, levels, "schedule", rule.name, w.end,
                                   delegated=True, weather_match=match))
        key = f"{w.key}|{reason}|{rule.name}|{step}|{json.dumps(levels, sort_keys=True)}" + (f"|k{cv[0]}" if cv else "")
        return done(Target(key, True, eff, levels, reason, rule.name, w.end, weather_match=match, curve=cv))

    def _scheduled(self, w, now, adjust):
        """What window w shows now: (weather rule or None, best weather
        match, the rule in charge, pattern, rotation step, levels, reason,
        night curve now). Shared by one window for all controllers and by
        each controller's own (4.8)."""
        wr, match = self._weather_pick(w)
        rule = wr or w.rule
        eff, step = rule.pick(w.start, now)   # the weather rule's own rotation, or the schedule's
        if wr is not None and getattr(wr, "temperature", False):
            # 4.19: the temperature as a color (a new one every 5 °F)
            from .weatherlook import temperature_effect
            eff = temperature_effect(self.weather.current().get("temp_f"), self.cfg.gamma)
        # A weather rule keeps the scheduled rule's levels (e.g. late-night dim)
        # unless it sets its own.
        levels = {**w.rule.levels, **(wr.levels if wr else {}), **adjust}
        reason = "weather" if wr else "schedule"
        cv = None
        if w.rule.curve:
            # Night curve (3.18): whites and brightness change through the
            # night in 10-minute steps; a brightness set by hand still wins.
            # Each step sends the pattern again, which restarts its motion,
            # so a moving pattern steps every 30 minutes, not every 10. A
            # weather pattern keeps its own whites (snow white stays snow
            # white) and follows only the curve's brightness (3.18.2).
            from .circadian import STEP_MIN, STEP_MOVING, curve_at, curve_levels, moves, with_white
            k, lvl = curve_at(w.rule.curve, w, now, self.cfg.loc, STEP_MOVING if moves(eff) else STEP_MIN)
            if wr:
                k = None
            eff = with_white(eff, k, self.cfg.gamma)
            if "brightness" not in adjust:
                levels = curve_levels(self.base_levels(eff).get("brightness"), levels, lvl)
            cv = (k, lvl)
        return wr, match, rule, eff, step, levels, reason, cv

    def _dev_name(self, dev: str) -> str:
        return next((str(d.get("name") or dev) for d in self.devices + self.account if d.get("deviceId") == dev), dev)

    def _each_own(self, ws: dict, dov: dict, now, adjust) -> Target:
        """4.8: the controllers follow different rules (or one has its own
        manual choice). Each one's pattern, with its own rule's brightness
        and speed, is put together as a split pattern and sent the way Split
        by controller is: one controller can be off while another is on.
        The controller's own timer isn't handed the night (each controller's
        night is different), so the app runs it, as for a night curve."""
        parts, levels_of, info, keys, reasons, ends, match = {}, {}, {}, [], set(), [], None
        for dev, wd in sorted(ws.items()):
            o = dov.get(dev)
            if o is not None:
                eff = (o.get("obj") or self.cfg.effects.get(o.get("effect"))) if o["on"] else None
                eff, _ = self._own_part(eff, dev, {})
                parts[dev], levels_of[dev] = eff, {}
                info[dev] = {"on": eff is not None, "effect": eff.label if eff else None, "rule": None,
                             "manual": True, "until": wd.end if wd else None,
                             **({"private": True} if o.get("private") else {})}
                keys.append(f"{dev}=manual|{o['on']}|{o.get('effect')}|{o['since'].isoformat()}|{o.get('n', 0)}")
                reasons.add("manual")
                if wd:
                    ends.append(wd.end)
                continue
            if wd is None:
                parts[dev], levels_of[dev] = None, {}
                info[dev] = {"on": False, "effect": None, "rule": None, "manual": False, "until": None}
                keys.append(f"{dev}=off")
                continue
            wr, m, rule, eff, step, lv, reason, cv = self._scheduled(wd, now, adjust)
            match = match or m
            eff, lv = self._own_part(eff, dev, lv)
            parts[dev], levels_of[dev] = eff, lv
            info[dev] = {"on": eff is not None, "effect": eff.label if eff else None, "rule": rule.name,
                         "manual": False, "until": wd.end}
            keys.append(f"{dev}={wd.key}|{reason}|{rule.name}|{step}|{json.dumps(lv, sort_keys=True)}"
                        + (f"|k{cv[0]}" if cv else ""))
            reasons.add(reason)
            ends.append(wd.end)
        if match is None:
            _, match = self._weather_pick(None)
        pkeys = dict(k.split("=", 1) for k in keys)
        if all(p is None for p in parts.values()):
            return Target("multi|" + "|".join(keys), False, weather_match=match, parts=info, part_keys=pkeys)
        label = " \u00b7 ".join(f"{self._dev_name(dev)}: {p.label if p else 'off'}" for dev, p in parts.items())
        eff = Effect("each", label, "split", parts=parts, rest=None, part_levels=levels_of)
        eff.payload = {"parts": {dev: (p.kind, p.payload, p.saved_name, p.saved_id, levels_of[dev]) if p else None
                                 for dev, p in parts.items()}}
        reason = "manual" if "manual" in reasons else "weather" if "weather" in reasons else "schedule"
        rules = sorted({i["rule"] for i in info.values() if i["rule"]})
        return Target("multi|" + "|".join(keys), True, eff, {}, reason, " \u00b7 ".join(rules) or None,
                      min(ends, key=ts) if ends else None, weather_match=match, parts=info, part_keys=pkeys)

    def _own_part(self, eff, dev: str, lv: dict):
        """A split pattern chosen for one controller (by its rule or by
        hand) is that controller's part of it, and a brightness the rule sets
        scales the part as Split by controller does (3.17.1); its speed stays
        the part's own. Returns (pattern or None for off, levels)."""
        if eff is None or eff.kind != "split":
            return eff, lv
        part = eff.for_device(dev)
        out = {}
        if part is not None and "brightness" in lv:
            base = self.base_levels(eff).get("brightness") or 255
            own = self.base_levels(part).get("brightness") or 255
            out["brightness"] = max(1, min(255, round(own * lv["brightness"] / max(1, base))))
        return part, out

    def _delegation_end(self, w, eff, now):
        """When the controller holds a verified timer entry matching this
        window and pattern, return when that entry ends (real time); else None."""
        if not self._safety_ready():
            return None
        if len(w.rule.effects) > 1 and not w.rule.nightly:
            return None  # minute-by-minute rotation needs the app
        off = timedelta(minutes=getattr(self.api, "clock_offset_min", 0) or 0)
        start = w.start + off
        last = start.replace(hour=23, minute=59, second=0, microsecond=0)
        end = min(w.end + off, last)
        want = {"date": f"{start.month:02d}-{start.day:02d}", "on": start.strftime("%H:%M"),
                "off": end.strftime("%H:%M"), "pattern": eff.label}
        with self.safety.lock:
            for d in self.devices:
                if want not in (self.safety.state["devices"].get(d["deviceId"], {}).get("entries") or []):
                    return None
        return end - off

    def tick(self, maintenance: bool = True):
        """One scheduling pass. Network calls happen under apply_lock only, so
        status reads (which need just self.lock) never wait on the cloud.
        maintenance=False (buttons, settings changes): just send the lights;
        the read-back and safety-net copy (a dozen cloud calls) are left to
        the scheduler's own pass a few seconds later, so a button press never
        waits on them."""
        with self.apply_lock.turn(SCHEDULE if maintenance else BUTTON, "the schedule" if maintenance else "a change"):
            if not self.devices and time.time() >= self.next_try:
                # 4.8: each controller's own rules need to know them first. Not
                # while waiting out a failure (review #1): that asked the cloud
                # every pass instead of backing off.
                try:
                    self._ensure_devices()
                except TrimlightError:
                    pass                         # sending below fails the same way and backs off
            with self.lock:
                t = self._target()
                due = t.key != self.applied_key and time.time() >= self.next_try
                gen = self.apply_gen
                wish = self.change_gen
                skip = frozenset(dev for dev, k in (t.part_keys or {}).items()
                                 if self.applied_key is not None and self.applied_parts.get(dev) == k)
            if t.hands_off and self.safety:
                self.safety.hold()           # and none for 15 minutes after it (4.2.1)
            if due and t.hands_off:
                # A music show: send nothing, so the controller's music mode
                # isn't interrupted. What it shows afterward is unknown, so the
                # next pattern is sent in full.
                # 4.45.37 (EL36-04): and an on/off check still under way ends here
                for d in list(self.switch_check):
                    self._confirm_dropped(d)
                if t.reason == "music":
                    self.after_music.update((d["deviceId"], False) for d in self.devices)      # 4.45.39: see _leave_music
                    self.since_show.update(d["deviceId"] for d in self.devices)
                with self.lock:
                    if self.apply_gen == gen:
                        self.applied_key = t.key
                        self.applied_parts = {}
                    self.known_on = False
                    self.fail_count = 0
                    self.last_error = None
                self.note(f"The saved settings can't run the schedule ({t.key[6:]}): this app leaves the lights as "
                          "they are until that's fixed." if t.key.startswith("stale|") else
                          "Schedule paused: this app leaves the lights as they are until the schedule is resumed."
                          if t.reason == "paused" else
                          f"Music show: this app is leaving the lights to the controller's music mode [{t.source}]")
                return
            if t.hands_off:
                return                       # no checks or timer copies during a show either
            if due:
                try:
                    # 4.19: the schedule's own changes fade (not a choice made
                    # now, a flash, a restore, or the first send after a start)
                    fade = (getattr(self.cfg, "fade_seconds", 0) if t.reason in ("schedule", "weather")
                            and self.applied_key is not None and not t.delegated else 0)
                    # 4.45.41: not a show's next look (Studio). "On" with each
                    # one waited 5 seconds after the check of the last.
                    if t.reason == "manual" and not (self.override or {}).get("keep_on"):
                        # 4.21.1 (review #2): a choice by hand always sends the
                        # on/off itself, not just the pattern: the lights may
                        # have been turned off (or on) outside this app since
                        self.known_on = False
                    # 4.45.21: a wait before a second try (12 s when the
                    # controller ignored the first) ends at once when a newer
                    # order is asked for, in place of holding it up
                    if self.after_music and self.end_show is not None:
                        # 4.45.39: Off (or a pattern) chosen on Home during a
                        # show from this computer. The show still held the one
                        # connection the controller takes, so the change went
                        # through Trimlight's cloud and music mode was left on.
                        self.end_show()
                    with newer.scope(lambda: (self.apply_gen, self.change_gen) != (gen, wish)):
                        switched_on = self._apply(t.on, t.effect, t.levels, timer_off=t.key == "off|timer",
                                                  delegated=t.delegated, skip=skip, fade=fade, wish=(gen, wish))
                    with self.lock:
                        if self.apply_gen == gen:
                            self.applied_key = t.key
                            self.applied_parts = dict(t.part_keys or {})
                            self.known_on = switched_on
                        # else: new settings (or a resend request) arrived while
                        # this was being sent; leave applied_key unset so the
                        # next pass sends what they say.
                        self.fail_count = 0
                        self.last_error = None
                        self.mismatches = 0
                        self.last_verify = time.time() - VERIFY_EVERY + 30  # confirm soon
                    lv = "".join(f", {k} {v}" for k, v in t.levels.items())
                    what = (f"on ({t.effect.label}{lv}), run by the controller's own timer" if t.delegated
                            else f"on ({t.effect.label}{lv})" if t.on else ("off (backup timer armed)" if t.key == "off|timer" else "off"))
                    # 4.41: a countdown's steps (one every 30 seconds, then every
                    # second) aren't each noted: its start and end are
                    if not (t.reason == "flash" and (self.flash or {}).get("kind") == "countdown"
                            and (self.flash or {}).get("noted")):
                        # 4.45.41 (Chris, Dec 30): "Lights on" stood in Activity while they were dark
                        self.note(f"Sent: lights {what} [{t.source or t.reason}]")
                        if t.reason == "flash" and self.flash is not None:
                            self.flash["noted"] = True
                except newer.Newer:              # Superseded too: between controllers, or in a wait before a second try
                    with self.lock:                  # part of an older order went out: the newer one in full, now
                        self.applied_key, self.applied_parts, self.known_on = None, {}, False
                    self.wake.set()
                except TrimlightError as e:
                    with self.lock:
                        self.known_on = False
                        replaced = self.change_gen != wish or self.apply_gen != gen
                        if not replaced:
                            self.fail_count += 1
                            wait = min(300, 30 * 2 ** (self.fail_count - 1))
                            self.next_try = time.time() + wait
                        self.last_error = str(e)
                    # 4.45.19: a button pressed while this send was failing
                    # had cleared the wait; the failure then set it again, so
                    # the new choice waited 30 seconds or more behind a send
                    # it had replaced (tests/repro_min_stale_failure_delay.py)
                    self.note(f"Couldn't reach the lights: {e}. " + ("A newer change is sent next." if replaced
                                                                    else f"Retrying in {wait}s."), logging.WARNING)
                except Exception as e:
                    # 4.45.23: anything else that went wrong while sending (a
                    # saved pattern Trimlight listed without a number, say)
                    # left the scheduler trying again every few seconds with
                    # a page of error in the log each time, and nothing on
                    # Home. It now waits like any other failure and says so.
                    # A button's own press still gets the error itself.
                    with self.lock:
                        self.known_on = False
                        self.fail_count += 1
                        wait = min(300, 30 * 2 ** (self.fail_count - 1))
                        self.next_try = time.time() + wait
                        self.last_error = f"Something unexpected went wrong sending to the lights: {e}"
                    log.exception("Unexpected trouble sending to the lights")
                    self.note(f"{self.last_error}. Retrying in {wait}s.", logging.WARNING)
                    if not maintenance:
                        raise
        if maintenance:
            # 4.45.19: its own turn, after anyone waiting with a button or the
            # schedule. It used to run inside the turn above, so a button
            # press waited behind the read-back. What the lights should be
            # is worked out again: never the read-back of a target since replaced.
            with self.apply_lock.turn(HOUSEKEEPING, "the read-back"):
                with self.lock:
                    t = self._target(commit=False)
                if not t.hands_off:
                    self._maintenance(t)
                    self._holiday_morning()

    HOLIDAY_MORNING = 6      # o'clock: the holiday's playlist is announced (3.19)

    def holiday_today(self, now=None) -> dict | None:
        """Today's holiday whose lights run tonight (the schedule's own pick,
        so a game day or a higher rule tonight wins): name, playlist, from."""
        now = now or self.cfg.loc.now()
        for p in self.cfg.schedule.day_plans(now.date()):
            if getattr(p.rule, "holiday", None):
                on = p.start.strftime("%I:%M %p").lstrip("0")
                off = getattr(p.rule.only_dates, "offset", None)
                k = (off(now.date()) or 0) if off else 0
                # Review #2 (4.18.1): the days around a birthday aren't the day itself
                around = "" if not k else (f"in {-k} day{'s' if k < -1 else ''}" if k < 0 else f"{k} day{'s' if k > 1 else ''} ago")
                return {"name": p.rule.holiday, "around": around, "playlist": p.effect_label(), "on": on,
                        "patterns": [e.label for e in p.rule.effects], "season": bool(getattr(p.rule, "season", False))}
        return None

    def _holiday_morning(self):
        """On a holiday's morning, load its playlist for tonight: say so in
        the log and on Home (the schedule already has it; 3.19)."""
        now = self.cfg.loc.now()
        if self.holiday_noted is None and self.noted_path:
            try:
                with open(self.noted_path, encoding="utf-8") as f:
                    self.holiday_noted = date.fromisoformat(f.read().strip())
            except (OSError, ValueError):
                self.holiday_noted = date.min
        if now.hour < self.HOLIDAY_MORNING or self.holiday_noted == now.date():
            return
        self.holiday_noted = now.date()
        if self.noted_path:
            try:
                with open(self.noted_path, "w", encoding="utf-8") as f:
                    f.write(now.date().isoformat())
            except OSError as e:
                log.warning("Couldn't save the holiday note day: %s", e)
        h = self.holiday_today(now)
        if h:
            lead = "It's" if h.get("season") else "Today is"          # 4.45.11: "It's Lent", not "Today is Lent"
            self.note(f"Tonight: the lights for {h['name']} ({h['around']}) are {h['playlist']}, from {h['on']}." if h.get("around")
                      else f"{lead} {h['name']}: tonight's lights are {h['playlist']}, from {h['on']}.")

    def _safety_step(self, now_ts: float):
        """Keep the controller's copy of the coming nights current (daily, and
        whenever settings change). Runs under apply_lock, like all writes."""
        if not self.safety or not self.devices:
            return
        ids = [d["deviceId"] for d in self.devices]
        now = self.cfg.loc.now()
        # A sync is a dozen cloud calls under the command lock. Don't start one
        # right before a scheduled on/off; it runs on the next pass after it.
        nxt = self.cfg.schedule.next_change(now)
        if nxt is not None and ts(nxt) - ts(now) < 180:
            return
        if not self.cfg.safety["enabled"]:
            self.safety.clear_halt()      # off and on again clears a halt (4.2.1)
        # Never write next to a music show (the button's, a show night or the
        # local link: tick() holds it while one runs) or local-link use.
        if self.safety.held():
            return
        if not self.cfg.safety["enabled"]:
            if now_ts >= self.safety.retry_at and not self.safety.remove(self.api, ids, now, self.note):
                self.safety.retry_at = now_ts + 1800  # don't retry (and back up) every few seconds
            return
        off = getattr(self.api, "clock_offset_min", 0)
        if self.cfg.schedule.per_controller:      # 4.8: each controller's own nights
            h = {dev: self.safety.plan_hash(*self.safety.plan(self.cfg, now, off, dev)) for dev in ids}
        else:
            h = self.safety.plan_hash(*self.safety.plan(self.cfg, now, off))
        if self.safety.due(ids, h, now.date(), now_ts):
            was = self._safety_ready()
            self.safety.sync(self.api, self.cfg, ids, now, self.note)
            if self._safety_ready() != was:
                with self.lock:
                    self._invalidate()  # switch between Off and Timer mode

    def _read_devices(self) -> list[dict]:
        """Ask every controller for its state (this also sends it today's time)."""
        out, gone = [], None
        for i, d in enumerate(self.devices):
            # 4.45.20: between controllers, a button press waiting goes first.
            # Only reading here, so nothing is left half-done.
            if i and self.apply_lock.button_waiting():
                raise Yield()
            try:
                det = self.api.get_device(d["deviceId"], self.cfg.loc.now())
            except TrimlightError as e:
                # 4.43.2 review #1: one controller the cloud calls offline
                # (12003) stopped the check of every one, and was never
                # marked offline, so no "Controller offline" alert came
                # (tests/repro_min_one_offline_stops_check.py). It's offline
                # now, and the others are still checked.
                if not e.offline:
                    raise
                gone = gone or e
                out.append({"name": d.get("name") or d["deviceId"], "id": d["deviceId"], "online": False,
                            "switch_raw": None, "effect_raw": None, "cloud_switch_raw": None, "switch": "",
                            "firmware": None, "unreachable": True})
                continue
            if self.safety:
                msg = self.safety.check_live(d["deviceId"], det)
                if msg:
                    self.note(f"{det.get('name', d.get('name'))}: {msg}", logging.WARNING)
                    with self.lock:   # leave Timer mode now; don't wait for the next sync
                        self._invalidate()
            self.saved[d["deviceId"]] = {str(e.get("name", "")).strip().lower(): e for e in det.get("effects", [])}
            self.cloud_switch[d["deviceId"]] = det.get("switchState")
            out.append({"name": det.get("name", d.get("name")), "id": d["deviceId"],
                        "online": det.get("connectivity") == 1, "switch_raw": det.get("switchState"),
                        "effect_raw": det.get("currentEffect"), "cloud_switch_raw": det.get("switchState"),
                        "switch": {0: "off", 1: "on", 2: "timer"}.get(det.get("switchState"), "?"),
                        "firmware": det.get("fwVersionName")})
        if gone is not None and all(x.get("unreachable") for x in out):
            raise gone          # none answered: as before (the home-network check takes over)
        return out

    def _maintenance(self, t):
        """Every few minutes (and at least daily, for the clock): read the
        controllers back. If one isn't in the state we set (power blip, someone
        used the Trimlight app), restore it: the switch (on, off, Timer) and,
        while this app runs the lights, the pattern showing. Two readings in a
        row must disagree before acting, so a lagging cloud report can't cause
        flapping."""
        now = time.time()
        today = self.cfg.loc.now().date()
        with self.lock:
            wish = (self.apply_gen, self.change_gen)
        self._safety_step(now)
        # 4.15: while a controller is offline (a power cut), look every minute
        every = OFFLINE_VERIFY_EVERY if self.offline else VERIFY_EVERY
        if not self.devices or (now - self.last_verify < every and self.last_clock_sync == today):
            return
        before = self.last_verify
        self.last_verify = now
        # 4.45.21: the read-back only reads, so its waits before a second
        # try give way to a button press or any newer order (it used to give
        # way only between controllers: with one controller, never)
        def give_way():
            return self.apply_lock.button_waiting() or (self.apply_gen, self.change_gen) != wish
        try:
            with newer.scope(give_way):
                snap = self._read_devices()
        except (Yield, newer.Newer):
            self.last_verify = before            # not read: due again on the next pass
            self.wake.set()
            return
        except TrimlightError as e:
            log.debug("controller check failed: %s", e)
            # 4.45.35 (Chris's, Dec 25: Trimlight's cloud couldn't read his
            # controller from 12:55 to 4:48 PM, and what it answered was
            # never in the log): said when it starts and when its text changes
            if str(e) != self.read_error:
                if self.read_error is None:
                    self.read_error_since = time.time()
                log.info("Trimlight's cloud couldn't be read for the regular check: %s", e)
            self.read_error = str(e)
            self._lan_watch(t, now)
            return
        with self.lock:
            if (self.apply_gen, self.change_gen) != wish:
                # 4.45.19: the lights were asked for something else while this
                # was read: it's a picture of before, even if the same
                # choice has come round again. Kept for the page, not judged.
                self.status_cache = {"at": now, "data": snap}
                return
            self.lan_wrong = 0
        if self.read_error is not None:
            log.info("Trimlight's cloud can be read again (it couldn't from %s).",
                     self._clock(self.read_error_since) if self.read_error_since else "earlier")
        self.read_error = None
        self.read_error_since = None
        if getattr(self, "devices_from_cache", False):
            self.devices_from_cache = False
            self._cache_noted = False
            self.note("Trimlight's cloud answers again.")
        self.last_clock_sync = today
        # 4.4: a controller set over the home network is checked there too;
        # Trimlight's cloud may not have caught up with it yet.
        # 4.5.1: only when the cloud disagrees with what was sent. Reading
        # every 5 minutes, all night, meant hundreds of full reads (each also
        # sets the controller's clock); on Nov 17 the controller stopped
        # answering reads at 2:56 AM after hours of them.
        for d in snap:
            if ("switch" in self.lan_sent.get(d["id"], ()) and self.lan is not None
                    and d["switch_raw"] != self.lan_state.get(d["id"])):
                try:
                    with newer.scope(give_way):
                        sw = self.lan.switch(d["id"])
                except newer.Newer:
                    self.last_verify = before    # 4.45.21: as above; all of it again on the next pass
                    self.wake.set()
                    return
                d["lan_switch_raw"] = sw          # 4.34.1: for the log (None: it didn't answer)
                if sw in (0, 1, 2):           # 4.16.6: 2 is its own Timer mode (Nov 21 capture)
                    d["switch_raw"], d["switch"] = sw, ("off", "on", "timer")[sw]     # Home shows it too (4.4.1)
        restored = None
        # Review #1 (4.15): a controller back online after a power cut is set
        # again at once, whatever it shows (it may have come back off, or in
        # the controller's own default), instead of waiting for two read-backs.
        # Review #1 (4.16.6): a short power cut between two read-backs (Chris,
        # Nov 21: out 77 seconds) was never seen as offline, and with the
        # switch and pattern sent over the home network the cloud's report
        # was ignored. A controller that restarts reports its state to the
        # cloud again, so a change in that report for the parts this app sent
        # over the home network means something outside changed them.
        moved = []
        for d in snap:
            parts = set(self.lan_sent.get(d["id"], ()))
            if not parts or not d["online"]:
                continue
            # 4.28.2 (Chris's log, Nov 27): while the lights are off (or the
            # controller's own timers run them), the pattern isn't showing
            # and is sent again when they come on: only the switch counts.
            # Its report used to change after lights off and set the lights
            # off again (11:01 AM; Nov 26, 11:29 to 11:47 PM).
            # (the switch's state as sent over the home network, or as the
            # cloud reports it when the switch last went through the cloud)
            if (self.lan_state.get(d["id"]) if "switch" in parts else d["switch_raw"]) != 1:
                parts.discard("pattern")
                if not parts:
                    continue
            seen = json.dumps([d["switch_raw"] if "switch" in parts else None,
                               d.get("effect_raw") if "pattern" in parts else None], sort_keys=True, default=str)
            base = self.cloud_seen.get(d["id"])
            # Review #1 (4.18.1, Chris's log Nov 22 16:48): a LAN send isn't
            # heard by the cloud, so the first read-back after one can still
            # show the old state; when the cloud catches up, its report is what
            # this app sent. That's not a change from outside.
            # 4.28.2 (Chris's log, Nov 27: lights on 4:48 PM, "changed outside"
            # 4:54; each send was sent again about 6 minutes 40 seconds later):
            # the cloud describes a pattern sent over the home network in its
            # own way (an id of -1, fewer details), so its catching up didn't
            # count as matching. A report that can only be the pattern sent,
            # described differently (the same kind and animation, no other
            # saved pattern), counts too. Another saved pattern, another
            # animation or another switch state is still a change from outside.
            caught_up = (("switch" not in parts or d["switch_raw"] == self.lan_state.get(d["id"]))
                         and ("pattern" not in parts or self._reports_sent(d.get("effect_raw"), self.sent_effect.get(d["id"]))))
            if base is None or base == seen or caught_up:
                self.cloud_seen[d["id"]] = seen
                self.cloud_moving.pop(d["id"], None)
            elif self.cloud_moving.get(d["id"]) == seen:
                # the same new report twice in a row (a single odd report
                # isn't enough, as for the switch below): act on it
                moved.append(d)
                log.info("What Trimlight's cloud reported for %s: before %s; now %s; sent over the home network: %s.%s",
                         d["name"], _brief_seen(base), _brief_seen(seen),
                         _brief_effect(self.sent_effect.get(d["id"])) if "pattern" in parts else
                         {0: "off", 1: "on", 2: "timer"}.get(self.lan_state.get(d["id"]), "?"), _switch_sources(d))
                self.cloud_seen[d["id"]] = seen
                self.cloud_moving.pop(d["id"], None)
            else:
                self.cloud_moving[d["id"]] = seen
                self.last_verify = now - VERIFY_EVERY + 60          # look again in a minute
        back = [d["name"] for d in snap if d["online"] and d["id"] in self.offline]
        self.offline = {d["id"] for d in snap if not d["online"]}
        if back:
            with self.lock:
                self.mismatches = self.pattern_mismatches = 0
                self._invalidate()
            self.note(f"{', '.join(map(str, back))} is back online (after a power cut?). Setting its lights again.",
                      logging.WARNING)
        with self.lock:
            self.status_cache = {"at": now, "data": snap}
            if t.key != self.applied_key:
                return
            if moved and not back and not t.delegated and not getattr(t, "music", None):
                self.mismatches = self.pattern_mismatches = 0
                self._invalidate()
                restored = ", ".join(str(d["name"]) for d in moved)
            else:
                want = 2 if t.delegated else 1 if t.on else (2 if t.key == "off|timer" else 0)

                def want_for(d):            # a split pattern can leave a controller off (3.17)
                    if want == 1 and t.effect is not None and t.effect.kind == "split" and t.effect.for_device(d["id"]) is None:
                        return 0
                    return want
                wrong = [d for d in snap if d["online"] and d["switch_raw"] != want_for(d)]
                self.mismatches = self.mismatches + 1 if wrong else 0
                if self.mismatches >= 2:
                    self.mismatches = 0
                    self.pattern_mismatches = 0
                    self._invalidate()
                    restored = ", ".join(str(d["name"]) for d in wrong)
                    for d in wrong:       # 4.29.1: what was seen, in the log
                        log.info("%s should be %s: Trimlight's cloud reported %s%s.", d["name"], SWITCH_WORD.get(want_for(d), want_for(d)),
                                 SWITCH_WORD.get(d.get("cloud_switch_raw"), d.get("cloud_switch_raw")),
                                 f"; the controller itself, over the home network, {SWITCH_WORD.get(d['switch_raw'], d['switch_raw'])}"
                                 if d["switch_raw"] != d.get("cloud_switch_raw") else "")
                elif not wrong and not any("pattern" in self.lan_sent.get(d["id"], ()) for d in snap):
                    restored = self._check_pattern(t, snap)   # (the cloud's view of the pattern lags local commands)
        self._save_reported()
        if restored:
            self.note(f"{restored} was changed outside this app (power blip or the Trimlight app). Restoring it.",
                      logging.WARNING)

    def _lan_watch(self, t, now: float):
        """4.36: Trimlight's cloud can't be read (the internet or Trimlight's
        servers are down), so nothing else would notice the lights being
        changed. Ask each controller itself, over the home network, whether
        it's on or off; two wrong answers in a row (as for the cloud check)
        and the lights are set again. Only the switch: the controller doesn't
        say which pattern it shows."""
        if self.lan is None or now - self.lan_watch_at < LAN_WATCH_EVERY:
            return
        if self.lan_watch_thread is not None and self.lan_watch_thread.is_alive():
            return                          # the last one is still asking
        with self.lock:
            if t.key != self.applied_key or t.delegated or getattr(t, "music", None) or t.key == "off|timer":
                return                      # not settled, or the controller's own timers run it
            wish = (self.apply_gen, self.change_gen)
        self.lan_watch_at = now
        # Review (4.36): on its own thread. A controller that connects but
        # doesn't answer holds a read about 9 seconds; on the scheduler's
        # thread, two of them held the 11:00 PM off ~18 seconds
        # (tests/repro_min_lanwatch_stall.py).
        self.lan_watch_thread = threading.Thread(target=self._lan_watch_run, args=(t, now, wish), name="lan-watch", daemon=True)
        self.lan_watch_thread.start()

    def _lan_watch_run(self, t, now: float, wish=None):
        try:
            # 4.45.21: it holds the one connection to the controller while it
            # waits to ask again; a newer order ends that wait (its answer
            # would be dropped as stale anyway)
            with newer.scope(lambda: wish is not None and (self.apply_gen, self.change_gen) != wish):
                self._lan_watch_ask(t, now, wish)
        except newer.Newer:
            pass
        except Exception:                   # (a thread of its own: never silently)
            log.exception("The home-network check failed")

    def _lan_watch_ask(self, t, now: float, wish=None):
        wrong = []
        with self.lock:
            wish = (self.apply_gen, self.change_gen) if wish is None else wish
        for d in list(self.devices):
            dev = d["deviceId"]
            want = 1 if t.on else 0
            if want == 1 and t.effect is not None and t.effect.kind == "split" and t.effect.for_device(dev) is None:
                want = 0
            sw = self.lan.switch(dev)
            self.lan_watch[dev] = {"at": now, "switch": sw, "want": want}
            if sw is not None and sw != want:
                wrong.append((d.get("name") or dev, sw, want))
        with self.lock:
            if t.key != self.applied_key or (self.apply_gen, self.change_gen) != wish:
                return                      # the lights moved on while it asked (4.45.19: even if they came back): stale
            # review (4.36): counted per target, so a wrong answer before the
            # lights changed doesn't make the first one after it the second
            if self.lan_wrong_key != t.key:
                self.lan_wrong, self.lan_wrong_key = 0, t.key
            self.lan_wrong = self.lan_wrong + 1 if wrong else 0
            restore = self.lan_wrong >= 2           # decided under the lock (the cloud check resets it)
            if restore:
                self.lan_wrong = 0
                self._invalidate()
        if wrong:
            log.info("Over the home network (Trimlight's cloud can't be read): %s.", "; ".join(
                f"{n} is {SWITCH_WORD.get(s, s)}, should be {SWITCH_WORD.get(w, w)}" for n, s, w in wrong))
        if restore:
            self.note(f"{', '.join(str(n) for n, _, _ in wrong)} was changed outside this app (the controller itself "
                      "said so over the home network; Trimlight's cloud can't be reached). Restoring it.", logging.WARNING)

    def _plans_all(self, d) -> list:
        """[(plan, controller names or None for all)] for windows starting on
        date d. With rules for some controllers only (4.8), each controller's
        own nights together, a window shared by all of them listed once."""
        sch = self.cfg.schedule
        devs = [(x["deviceId"], str(x.get("name") or x["deviceId"])) for x in list(self.devices)]
        if not sch.per_controller or not devs:
            return [(p, None) for p in sch.day_plans(d)]
        got = {}
        for dev, name in devs:
            for p in sch.for_controller(dev).day_plans(d):
                got.setdefault((p.rule.name, ts(p.start), ts(p.end)), (p, []))[1].append(name)
        out = sorted(got.values(), key=lambda x: (ts(x[0].start), ts(x[0].end)))
        return [(p, None if len(names) == len(devs) else names) for p, names in out]

    def _tonight(self, now: datetime, fmt) -> list[dict]:
        """Home's "Tonight" timeline (3.15): what the schedule does in the
        next 24 hours (sunset, on, a switch to another rule, off), with
        minutes from now worked out here, so a phone's own clock can't skew
        the countdown."""
        sch, loc = self.cfg.schedule, self.cfg.loc
        horizon = ts(now) + 24 * 3600
        seen, plans, whose = set(), [], {}
        for dd in (now.date() - timedelta(days=1), now.date(), now.date() + timedelta(days=1)):
            for p, names in self._plans_all(dd):
                k = (ts(p.start), ts(p.end), p.rule.name)
                if k not in seen and ts(p.end) > ts(now) and ts(p.start) < horizon:
                    seen.add(k)
                    plans.append(p)
                    whose[id(p)] = f" ({', '.join(names)})" if names else ""
        plans.sort(key=lambda p: ts(p.start))
        ev = []
        for dd in (now.date(), now.date() + timedelta(days=1)):
            ss = loc.sun(dd).get("sunset")
            if ss and ts(now) < ts(ss) < horizon:
                ev.append((ts(ss), "sunset", ss, "Sunset"))
                break
        for i, p in enumerate(plans):
            prev_end = ts(plans[i - 1].end) if i else None
            what = (f"{p.rule.name}: {p.effect_label()}" if p.effect_label() != p.rule.name else p.rule.name) + whose[id(p)]
            if ts(p.start) > ts(now):
                ev.append((ts(p.start), "switch" if prev_end == ts(p.start) else "on", p.start, what))
            if not (i + 1 < len(plans) and ts(plans[i + 1].start) == ts(p.end)) and ts(p.end) < horizon:
                ev.append((ts(p.end), "off", p.end, p.rule.name + whose[id(p)]))
        ev.sort(key=lambda e: e[0])
        return [{"kind": k, "at": fmt(at), "day": at.strftime("%a") if at.date() != now.date() else None,
                 "in_min": max(0, round((t0 - ts(now)) / 60)), "text": text} for t0, k, at, text in ev[:6]]

    def _load_reported(self) -> dict:
        if not self.reported_path:
            return {}
        try:
            with open(self.reported_path, encoding="utf-8") as f:
                raw = json.load(f)
            return {str(k): [str(x) for x in v][:3] for k, v in raw.items()
                    if isinstance(v, list)} if isinstance(raw, dict) else {}
        except (OSError, ValueError, AttributeError, TypeError):
            return {}

    @staticmethod
    def _learnable(sent, current) -> bool:
        """Only a report that's clearly the same pattern, described a little
        differently, may be learned (3.15.1). Never another saved pattern
        (a different id), another kind (built-in vs custom colors) or another
        animation: those are real changes, made in the Trimlight app, and
        learning one would stop them ever being undone."""
        if not (isinstance(sent, dict) and isinstance(current, dict)):
            return False
        cid, sid = current.get("id"), sent.get("id")
        if cid is not None and cid >= 0 and cid != sid:
            return False                                   # a different saved pattern runs
        for k in ("category", "mode"):
            if k in sent and k in current and sent[k] != current[k]:
                return False
        return True

    def _learn_reported(self, sent, current):
        """Remember that the controller reports `sent` back as `current`."""
        if not self._learnable(sent, current):
            return False
        s, c = effect_fp(sent), effect_fp(current)
        if not (s and c):
            return False
        seen = self.reported.setdefault(s, [])
        if c not in seen:
            seen.insert(0, c)
            del seen[3:]
        while len(self.reported) > 300:                    # oldest first (dicts keep insertion order)
            self.reported.pop(next(iter(self.reported)))
        self._reported_dirty = True                        # saved after the lock is released
        return True

    def _save_reported(self):
        """Write the learned reports (outside self.lock: a slow disk mustn't
        hold up the status page)."""
        if not (self.reported_path and getattr(self, "_reported_dirty", False)):
            return
        with self.lock:
            body = json.dumps(self.reported)
            self._reported_dirty = False
        try:
            tmp = self.reported_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(body)
            os.replace(tmp, self.reported_path)
        except OSError as e:
            log.debug("couldn't save reported patterns: %s", e)

    def _matches(self, current, sent):
        ok = effect_matches(current, sent)
        if ok is False and effect_fp(current) in self.reported.get(effect_fp(sent) or "", ()):
            return True                                     # how this controller reports this pattern
        return ok

    def _reports_sent(self, current, sent) -> bool:
        """4.28.2: could the cloud's report be the pattern this app sent over
        the home network, described the cloud's own way? Yes when it matches
        (or matches how this controller was learned to report it), or when
        it's the same kind and animation and no other saved pattern. A
        different saved pattern, a preview where a saved pattern was shown,
        or no pattern reported at all (a controller starting up after a
        power cut) is a change from outside."""
        ok = self._matches(current, sent)
        if ok is True:
            return True
        if not (isinstance(current, dict) and current and isinstance(sent, dict)):
            return False
        cid, sid = current.get("id"), sent.get("id")
        if sid is not None and cid is not None and cid != sid:
            return False
        return self._learnable(sent, current)

    def _check_pattern(self, t, snap) -> str | None:
        """The switch is right; is the pattern? (Someone chose another one in
        the Trimlight app, or a power cut dropped an unsaved preview.) Returns
        the names to report when it's being restored. Lock held.

        A controller that reports a pattern differently from how it was sent
        would otherwise be "restored" every few minutes all night. So after a
        restore, if the reading still never matches what was just sent, the
        pattern isn't checked again for this target (the switch still is)."""
        if not t.on or t.delegated or t.key in self.pattern_unverified:
            self.pattern_mismatches = 0
            return None
        verdicts = [(d, self._matches(d.get("effect_raw"), self.sent_effect.get(d["id"])))
                    for d in snap if d["online"] and d["id"] in self.sent_effect]
        wrong = [d for d, ok in verdicts if ok is False]
        if any(ok for _, ok in verdicts) and not wrong:
            self.pattern_restored = None          # confirmed: a later change is a real one
        self.pattern_mismatches = self.pattern_mismatches + 1 if wrong else 0
        if self.pattern_mismatches < 2:
            return None
        self.pattern_mismatches = 0
        if self.pattern_restored == t.key:
            # Just restored, and it still reads differently: that's how the
            # controller reports this pattern. Learn it (kept across restarts)
            # and go on checking against it, so a real change is still caught.
            if all(self._learn_reported(self.sent_effect.get(d["id"]), d.get("effect_raw")) for d in wrong):
                self.pattern_restored = "learned|" + t.key
                self.note("Learned how the controller reports this pattern back; it won't be resent for that "
                          "again, also after a restart.", logging.INFO)
                return None
        if self.pattern_restored in (t.key, "learned|" + t.key):
            if len(self.pattern_unverified) > 500:   # one entry per night or pattern; keep it small
                self.pattern_unverified.clear()
            self.pattern_unverified.add(t.key)
            self.pattern_restored = None
            self.note("The controller doesn't report this pattern back exactly as it was sent, so only its "
                      "on/off state is checked until the next change.", logging.INFO)
            return None
        self.pattern_restored = t.key
        self._invalidate()
        return ", ".join(f"{d['name']}'s pattern" for d in wrong)

    def _kick(self):
        self.change_gen += 1                                    # 4.19: ends a fade under way; 4.45.19: marks a newer wish
        self.next_try = 0.0
        self.fail_count = 0

    def manual(self, on: bool, effect_key: str | None = None, obj=None, expires_min: int | None = None,
               device: str | None = None, unless_newer_than: int | None = None, keep_on: bool = False):
        """obj: an unsaved Effect to try out (pattern designer, built-in
        browser, bulb finder). expires_min: previews end by themselves, so a
        forgotten bulb-finder highlight can't replace the lights all night.
        device (4.8): for that one controller only (Home's controller cards);
        without it, for all of them, and any one controller's choice ends.
        keep_on (4.45.41): the lights are on by the show this belongs to, so
        only the pattern is sent."""
        if device is not None:
            return self.manual_one(device, on, effect_key)
        with self.lock:
            self.confirm_failed.clear()       # 4.45.35: a person's press gets a full round of the on/off check
            if on and obj is None and effect_key not in self.cfg.effects:
                raise ValueError(f"Unknown pattern '{effect_key}'")
            # 4.45.20 (a show's next step, a fade's pattern): only if nothing
            # has been asked of the lights since unless_newer_than was read.
            # Looked at and acted on under the one lock, so a button pressed
            # in between can't be written over. None: it wasn't done.
            if unless_newer_than is not None and self.change_gen != unless_newer_than:
                return None
            if not expires_min:
                # Review #3 (4.8): a preview (Try, the bulb finder) ends by
                # itself and leaves each controller's own choice as it was.
                self.dev_override = {}
            self._end_music("a pattern was chosen")
            # Choosing On, Off or a pattern by hand during a weather alert
            # means "not now": dismiss it, so the choice actually shows (3.16.1).
            if self._target(commit=False).reason == "alert":
                a = self.active_alert()
                if a:
                    self.alert_dismissed[a["event"].lower()] = time.time()
                    self._save_dismissed()
                    self.note(f"Weather alert dismissed by a manual change: {a['event']}")
            if on and obj is None:
                self.last_on = effect_key
            key = effect_key if obj is None else f"_try:{obj.label}:{hash(json.dumps(obj.payload, sort_keys=True))}"
            prev = self.override
            if prev and prev.get("obj") is not None and prev.get("expires"):
                prev = prev.get("restore")              # 4.16: what the first preview covered
            if not on and obj is None and (self.flash or self.flash_held):
                # 4.21.1 (review #3): Off pressed during a flash (security,
                # a score, an automation) turns the lights off now, instead
                # of waiting out the flash (up to 10 minutes)
                self.note(f"{(self.flash or {}).get('label') or 'Flash'} ended: Lights off was chosen.")
                self.flash, self.flash_held = None, []
            self.override = {"on": on, "effect": key, "obj": obj, "since": self.cfg.loc.now(),
                             "expires": time.time() + expires_min * 60 if expires_min else None,
                             **({"keep_on": True} if keep_on else {}),
                             **({"restore": prev} if obj is not None and expires_min and prev else {})}
            self.adjust = {}
            # 4.21.1 (review #4): a choice by hand is always sent, even the same
            # one again within the same second (Off pressed twice because the
            # lights didn't go off the first time)
            self.applied_key = None
            self._kick()
            wish = self.change_gen
        self.tick(maintenance=False)
        return wish

    def manual_one(self, dev: str, on: bool | None, effect_key: str | None = None, obj=None,
                   expires_min: int | None = None):
        """4.8: On, Off or a pattern for one controller; on=None puts it back
        on the schedule. It lasts until that controller's schedule changes
        (its rule starts or ends), as a choice for all of them does. A choice
        for all of them made earlier ends: that controller leaves it, and the
        others go back to the schedule, so the top of Home says what's on."""
        with self.lock:
            self.confirm_failed.clear()       # 4.45.35: a person's press gets a full round of the on/off check
            if dev not in [d["deviceId"] for d in self.devices]:
                raise ValueError("This app doesn't run that controller. Turn it on under Setup \u203a Lights & "
                                 "controller \u203a Controlled by this app.")
            if on and obj is None and effect_key not in self.cfg.effects:
                raise ValueError(f"Unknown pattern '{effect_key}'")
            self._end_music("a pattern was chosen")
            if self._target(commit=False).reason == "alert":
                a = self.active_alert()
                if a:
                    self.alert_dismissed[a["event"].lower()] = time.time()
                    self._save_dismissed()
                    self.note(f"Weather alert dismissed by a manual change: {a['event']}")
            if self.override:
                # Review #1 (4.10): a choice for all of them becomes each other
                # controller's own (an Off by hand stays off), rather than ending
                # for all; it ends for each when that one's schedule changes.
                o, now = self.override, self.cfg.loc.now()
                for other in [d["deviceId"] for d in self.devices]:
                    if other == dev or other in self.dev_override:
                        continue
                    ow = self.cfg.schedule.for_controller(other).active_window(now)
                    self.dev_override[other] = {"on": bool(o["on"]), "effect": o.get("effect") if o["on"] else None,
                                                "obj": o.get("obj") if o["on"] else None, "since": now,
                                                "wkey": ow.key if ow else "off", "expires": o.get("expires"),
                                                "n": next(self._dov_seq)}
                self.override, self.adjust = None, {}
            name = self._dev_name(dev)
            if on is None:
                if self.dev_override.pop(dev, None) is not None:
                    self.note(f"{name}: back on the schedule.")
            else:
                w = self.cfg.schedule.for_controller(dev).active_window(self.cfg.loc.now())
                self.dev_override[dev] = {"on": bool(on), "effect": effect_key if on and obj is None else None,
                                          "obj": obj if on else None,
                                          "since": self.cfg.loc.now(), "wkey": w.key if w else "off",
                                          # 4.10: a preview (the House tab's finder) ends by itself
                                          "expires": time.time() + expires_min * 60 if expires_min else None,
                                          # each choice its own key, so the finder moving is sent
                                          "n": next(self._dov_seq)}
                if on and obj is None:
                    self.last_on = effect_key
            self._kick()
        self.tick(maintenance=False)

    def flash_one(self, dev: str, obj, seconds: int, private: bool = False):
        """4.11: an automation's flash on one controller. Like the finder's
        preview, it ends by itself; then that controller goes back to the
        choice it covered (its own, or one made for all of them), or to the
        schedule if there was none or the schedule has changed since."""
        with self.lock:
            prev = self.dev_override.get(dev)
            if prev is None and self.override:
                o, now = self.override, self.cfg.loc.now()
                w = self.cfg.schedule.for_controller(dev).active_window(now)
                prev = {"on": bool(o["on"]), "effect": o.get("effect") if o["on"] else None,
                        "obj": o.get("obj") if o["on"] else None, "since": now,
                        "wkey": w.key if w else "off", "expires": o.get("expires"), "auto": o.get("auto")}
            if prev and prev.get("obj") is not None and prev.get("expires"):
                # 4.16: a preview after a preview (the finder moving, calibration
                # frames) covers what the first one covered, not the first one
                prev = prev.get("restore")
            prev = dict(prev) if prev else None
        self.manual_one(dev, True, obj=obj, expires_min=seconds / 60)     # sends; not under the lock
        with self.lock:
            e = self.dev_override.get(dev)
            if e is not None and e.get("obj") is obj:
                if prev is not None:
                    e["restore"] = prev
                if private:
                    e["private"] = True       # 4.45.28: see start_flash

    def end_preview(self, dev: str | None = None):
        """4.16: end a preview now (calibration done, the finder closed): back
        to the choice it covered, or to the schedule if there was none."""
        with self.lock:
            if dev:
                e = self.dev_override.get(dev)
                if e is None or e.get("obj") is None:
                    return
                r = e.get("restore")
                if r:
                    self.dev_override[dev] = {**r, "n": next(self._dov_seq)}
                else:
                    self.dev_override.pop(dev, None)
            else:
                o = self.override
                if o is None or o.get("obj") is None:
                    return
                self.override = o.get("restore")
            self._kick()
        self.note(f"Preview ended{' on ' + self._dev_name(dev) if dev else ''}; back to what showed before.")
        self.tick(maintenance=False)

    def mark_automation(self, dev: str | None):
        """4.11: the choice just made was an automation's, not one made by
        hand, so a later automation may replace it (Review #4)."""
        with self.lock:
            o = self.dev_override.get(dev) if dev else self.override
            if o is not None:
                o["auto"] = True

    def mood_set(self, effect_key: str, expires_min: int) -> str:
        """Mood follow's pattern (3.18.2). It shows like a pattern chosen by
        hand that ends by itself, but it ranks below everything the user or
        the house decided: it never dismisses a weather alert (the alert
        stays on top), never ends a music show, and never replaces a pattern
        chosen by hand (it waits until that one ends). Returns "set",
        "same" (the pattern already on; its end pushed back) or "manual"
        (a pattern chosen by hand is on; nothing changed)."""
        with self.lock:
            if effect_key not in self.cfg.effects:
                raise ValueError(f"Unknown pattern '{effect_key}'")
            o = self.override
            if o and not o.get("mood") and not (o.get("expires") and time.time() > o["expires"]):
                return "manual"
            if o and o.get("mood") and o.get("effect") == effect_key:
                o["expires"] = time.time() + expires_min * 60
                return "same"
            self.override = {"on": True, "effect": effect_key, "obj": None, "since": self.cfg.loc.now(),
                             "expires": time.time() + expires_min * 60, "mood": True}
            self.adjust = {}
            self._kick()
        self.tick(maintenance=False)
        return "set"

    def mood_end(self) -> bool:
        """Mood follow stopped: end its pattern, and only its pattern. A
        pattern chosen by hand since then stays (3.18.2)."""
        with self.lock:
            if not (self.override and self.override.get("mood")):
                return False
            self.override, self.adjust = None, {}
            self._kick()
        self.tick(maintenance=False)
        return True

    def default_on_effect(self, dev: str | None = None) -> str:
        """The pattern the On button uses: tonight's scheduled one (the window
        now, or the next one within a week), else the last pattern turned on
        by hand, else Warm white, else the first pattern."""
        effects = self.cfg.effects
        if not effects:
            raise ValueError("There are no patterns yet. Add one on the Patterns tab.")
        now = self.cfg.loc.now()
        sch = self.cfg.schedule.for_controller(dev)     # 4.8: that controller's own, when asked for one
        w = sch.active_window(now)
        if w is None:
            for k in range(8):
                ahead = [p for p in sch.day_plans(now.date() + timedelta(days=k)) if ts(p.end) > ts(now)]
                if ahead:
                    w = ahead[0].window
                    break
        if w is not None:
            at = now if ts(now) >= ts(w.start) else w.start
            eff, _ = w.rule.pick(w.start, at)
            key = next((k for k, v in effects.items() if v is eff), None)
            if key:
                return key
        if self.last_on in effects:
            return self.last_on
        return "warm_white" if "warm_white" in effects else next(iter(effects))

    def resume(self, force: bool = False):
        """Back to the schedule. A show night is part of the schedule: it isn't
        ended, and one skipped tonight (a pattern was chosen, or the show was
        stopped) comes back. A show from the Music button isn't, so it ends.
        force (the Schedule tab's "Run the schedule"): also end a security
        flash, and send the scheduled lights to the controller again in full,
        even if this app thinks they're already showing. That undoes changes
        made in the Trimlight Edge app, which this app can't see."""
        with self.lock:
            self.confirm_failed.clear()       # 4.45.35: a person's press gets a full round of the on/off check
            changed = False
            if force and self.flash:
                self.note(f"{self.flash.get('label') or 'Security flash'} stopped.")
                self.flash, self.flash_held = None, []
            if self.music:
                self.music = None
                self.note("Music show stopped (back to the schedule).")
                changed = True
            msched = self.cfg.music.get("schedule")
            w = msched.active_window(self.cfg.loc.now()) if msched is not None else None
            if w is not None and self.music_skipped == w.key:
                self.music_skipped = None
                self.note(f"Back to tonight's music show [{w.rule.name}].")
                changed = True
            if changed:
                self._invalidate()
            if force:
                self.note("Running the schedule: the scheduled lights were sent to the controller again.")
            elif self.override or self.adjust or self.dev_override:
                self.note("Back on the schedule.")
            self.override = None
            self.adjust = {}
            self.dev_override = {}
            if force:
                self._invalidate()
            self._kick()
        self.tick(maintenance=False)

    def set_levels(self, brightness=None, speed=None):
        with self.lock:
            t = self._target()
            if not t.on:
                raise ValueError("The lights are off, so there's nothing to adjust.")
            if t.reason == "flash":
                raise ValueError("Brightness and speed can't be changed during a security flash.")
            if t.reason == "music":
                raise ValueError("During a music show, brightness is set in the Trimlight app's music mode.")
            for k, v in (("brightness", brightness), ("speed", speed)):
                if v is not None:
                    v = int(v)
                    if not 0 <= v <= 255:
                        raise ValueError(f"{k} must be 0-255")
                    self.adjust[k] = v
            self._kick()
        self.tick(maintenance=False)

    # ------------------------------------------------------------ music
    def _end_music(self, why: str) -> bool:
        """Stop a running show (the button's, or tonight's show night). Lock held."""
        now = self.cfg.loc.now()
        ended = False
        if self.music:
            self.music = None
            ended = True
        msched = self.cfg.music.get("schedule")
        w = msched.active_window(now) if msched is not None else None
        if w is not None and w.key != self.music_skipped:
            self.music_skipped = w.key           # this one show night only
            ended = True
        if ended:
            self.note(f"Music show stopped ({why}); back on the schedule.")
        return ended

    def _music_status(self, t, now, fmt) -> dict:
        msched = self.cfg.music.get("schedule")
        nxt = None
        if msched is not None:
            for k in range(0, 35):
                for p in msched.day_plans(now.date() + timedelta(days=k)):
                    if ts(p.start) > ts(now) and p.window.key != self.music_skipped:
                        nxt = p
                        break
                if nxt:
                    break
        return {"active": t.reason == "music", "source": t.source if t.reason == "music" else None,
                "scheduled": t.reason == "music" and not t.key.startswith("music|button|"),
                "until": fmt(t.until) if t.reason == "music" and t.until else None,
                "minutes": self.cfg.music["minutes"], "shows": len(self.cfg.music["shows"]),
                "next": {"name": nxt.window.rule.name, "start": fmt(nxt.start), "end": fmt(nxt.end),
                         "day": nxt.start.strftime("%a %b %d").replace(" 0", " ")} if nxt else None}

    def other_show_on(self, by: str | None = None) -> str | None:
        """The name of a music show running now that wasn't started by `by` (a prefix)
        (a show from the button, a webhook or a show night), or None (4.1.4)."""
        with self.lock:
            now = self.cfg.loc.now()
            m = self.music
            if m and not (m.get("until") and ts(now) >= ts(m["until"])):
                return None if by is not None and str(m.get("by") or "").startswith(by) else "A music show"
            msched = self.cfg.music.get("schedule")
            w = msched.active_window(now) if msched is not None else None
            if w is not None and w.key != self.music_skipped:
                return f"Show night \u201c{w.rule.name}\u201d"
            return None

    def start_music(self, minutes: int | None = None, by: str | None = None):
        """Step aside so the controller's music mode can run: until stopped,
        or for `minutes`. 0 or None with until_stopped means no end time."""
        with self.lock:
            if self.flash:
                raise ValueError(f"{self.flash.get('label') or 'A security flash'} is running. Stop it first.")
            now = self.cfg.loc.now()
            until = None
            if minutes:
                minutes = max(5, min(6 * 60, int(minutes)))
                until = add_real(now, timedelta(minutes=minutes))
            self.music = {"since": now, "until": until, "by": by}   # by: "lan" for music from this computer (4.1)
            self.override, self.adjust = None, {}
            self._kick()
            self.note("Music show started " + (f"for {minutes} min." if until else "(until stopped)."))
        self.tick(maintenance=False)

    def stop_music(self):
        with self.lock:
            self._end_music("stopped")
            self._invalidate()                   # send the scheduled pattern in full
        self.tick(maintenance=False)

    def start_flash(self, minutes: int | None = None, seconds: int | None = None, effect=None,
                    label: str | None = None, kind: str = "security", only_if_on: bool = False, quiet: bool = False,
                    private: bool = False) -> bool:
        """Flash a pattern for a while, then everything returns to normal.
        private (4.45.28): started by someone arriving or leaving; its name
        and pattern are not sent to a Viewer (server.viewer_view).
        effect: an Effect (a webhook's pattern, color or zone; a score
        celebration), or None for the security flash pattern. only_if_on:
        skip it when the lights are off (score celebrations in daylight) or a
        music show runs. Returns whether it started."""
        if effect is None and not self.cfg.security["effect"]:
            raise ValueError("No security flash is set up. Choose a pattern for it on the Schedule screen.")
        if seconds is not None:
            secs = max(FLASH_MIN_S, min(FLASH_MAX_S, int(seconds)))
        else:
            secs = 60 * max(1, min(240, int(minutes or self.cfg.security["minutes"])))
        label = (label or ("Security flash" if effect is None else f"Flash: {effect.label}"))[:80]
        rank = FLASH_RANK.get(kind, 1)
        with self.lock:
            t = self._target(commit=False)
            cur = self.flash if t.reason == "flash" else None

            def skip(why):
                self.note(f"{label} skipped: {why}.")
                return False
            if t.hands_off and t.reason == "paused":
                if rank < FLASH_RANK["security"]:          # 4.16.6: automations wait; the security flash still runs
                    return skip("the schedule is paused")
            elif t.hands_off:
                # Any pattern sent now knocks the controller out of music mode,
                # which this app can't switch back on (3.16.1). Only something
                # urgent ends the show; the rest wait it out.
                if rank < FLASH_RANK["security"]:
                    return skip("a music show is on")
                self._end_music(label.lower())
            elif only_if_on and not t.on:
                return skip("the lights are off")
            if t.reason == "alert" and rank < ALERT_RANK:
                return skip(f"the {t.source} alert is showing")
            if cur is not None and cur.get("rank", 3) > rank:
                return skip(f"{cur.get('label') or 'Security flash'} is on")
            until = add_real(self.cfg.loc.now(), timedelta(seconds=secs))
            extended = cur is not None and (cur.get("label") or "Security flash") == label
            held = [f for f in self.flash_held if (f.get("label") or "Security flash") != label]
            if cur is not None and not extended and ts(cur["until"]) > ts(until):
                held.append(cur)            # resumes when this shorter one ends
            self.flash_held = held[-MAX_HELD:]
            self.flash = {"until": until, "eff": effect, "label": label, "kind": kind, "rank": rank, "since": time.time(),
                          **({"private": True} if private else {}),
                          **({"noted": True} if extended and cur.get("noted") else {})}
            self._kick()
            took = f"{secs // 60} min" if secs % 60 == 0 else f"{secs} s"
            if not (quiet and extended):       # 4.41: a countdown's steps: one note, not one a step
                self.note(f"{label} {'extended' if extended else 'started'} for {took}.")
        self.wake.set()
        self.tick(maintenance=False)
        return True

    def stop_flash(self):
        with self.lock:
            if self.flash:
                self.note(f"{self.flash.get('label') or 'Security flash'} stopped.")
            self.flash, self.flash_held = None, []
            self._kick()
        self.tick(maintenance=False)

    def dismiss_alert(self) -> bool:
        """Put the lights back for the weather alert showing now (it stays
        dismissed; a new alert shows again)."""
        with self.lock:
            a = self.active_alert()
            if not a:
                return False
            self.alert_dismissed[a["event"].lower()] = time.time()
            self._save_dismissed()
            self._kick()
            self.note(f"Weather alert dismissed: {a['event']}")
        self.tick(maintenance=False)
        return True

    def set_stale(self, why: str | None):
        """4.45.16: the saved settings no longer build (why), so the ones
        held here are out of date; None when they build again (reload)."""
        with self.lock:
            if self.stale != why:
                self.stale = why
                self._invalidate()

    def reload(self, cfg, api=None):
        """Swap in new settings (and credentials) without restarting."""
        with self.lock:
            old = self.cfg
            self.cfg = cfg
            self.stale = None
            self.cfg_gen += 1
            if api is not None:
                self.api = api
                self.devices, self.saved = [], {}
            if cfg.devices != old.devices:
                self.devices = []
            wa, wb = cfg.weather_alerts, old.weather_alerts
            if (cfg.loc.lat, cfg.loc.lon, wa["enabled"], wa["groups"], cfg.weather.get("contact")) != \
                    (old.loc.lat, old.loc.lon, wb["enabled"], wb["groups"], old.weather.get("contact")):
                self.wx_alerts = self._make_alerts(cfg, self.wx_alerts)
            if (cfg.loc.lat, cfg.loc.lon, cfg.weather) != (old.loc.lat, old.loc.lon, old.weather) or not cfg.weather["enabled"]:
                w = cfg.weather
                self.weather = (WeatherService(cfg.loc.lat, cfg.loc.lon, w["use"], w["check_minutes"], w["contact"])
                                if w["enabled"] else None)
            self._invalidate()        # re-apply whatever the new settings say
            self.pattern_unverified.clear()   # and check the patterns again
            self.status_cache["at"] = 0.0
        self.tick(maintenance=False)

    # ------------------------------------------------------------ loop
    def run_forever(self):
        self.note("Scheduler started.")
        wt = None
        while not self.stop_event.is_set():
            if wt is None or not wt.is_alive():   # (re)start it, e.g. after a cancelled port move
                wt = threading.Thread(target=self._weather_loop, daemon=True, name="weather")
                wt.start()
            try:
                self.tick()
            except Exception:  # never let the loop die
                log.exception("Unexpected error in scheduler loop")
            try:
                self.runtime.add(self.lights_on())
            except Exception:
                log.exception("Runtime count failed")
            try:
                self._night_add()
            except Exception:
                log.exception("The nights' record failed")
            try:
                self._save_state()            # 4.15: for the next start (smart recovery)
            except Exception:
                log.exception("Saving the lights' state failed")
            # Wake when a flash ends (a 15-second celebration shouldn't last
            # a whole check interval), or when something new starts.
            wait = self.cfg.interval
            with self.lock:
                f = self.flash
                if f:
                    left = (f["until"] - self.cfg.loc.now()).total_seconds()
                    wait = max(0.5, min(wait, left + 0.3))
                # 4.39: a street show changes on the minute, at every house at once
                if self._street_now():
                    from . import schedule as _sch
                    wait = max(0.5, min(wait, 60.15 - (time.time() + _sch.street_offset()) % 60))
            end = time.monotonic() + wait
            while not (self.stop_event.is_set() or self.wake.is_set()):
                left = end - time.monotonic()
                if left <= 0:
                    break
                self.stop_event.wait(min(0.5, left))
            self.wake.clear()
        self.runtime.save()
        if self.nightlog is not None:
            self.nightlog.save()
        self._save_state()

    def _street_now(self) -> bool:
        """A street show is what the schedule shows now (lock held)."""
        try:
            t = self._target(commit=False)
        except Exception:
            return False
        if not t.on or t.reason != "schedule":
            return False
        rule = next((r for r in self.cfg.schedule.rules if r.name == t.source), None)
        return bool(rule is not None and getattr(rule, "street", False))

    def _night_add(self):
        """4.42: what shows now, for the nights' record (the season recap)."""
        if self.nightlog is None:
            return
        with self.lock:
            t = self._target(commit=False)
            shown = t.hands_off or (t.on and self.applied_key == t.key)
        if not shown:
            key = label = None
        elif t.hands_off:
            key, label = "_music", "Music show"
        elif t.effect is not None:
            key, label = t.effect.key, t.effect.label
        else:
            key = label = None
        self.nightlog.add(self.cfg.loc.now(), key, label, cap=max(120.0, 3.0 * self.cfg.interval))

    def lights_on(self) -> bool:
        """On as far as this app knows: the scheduled or chosen state was sent
        and it's an on state, or a music show runs."""
        with self.lock:
            t = self._target(commit=False)
            return bool(t.hands_off or (t.on and self.applied_key == t.key))

    # ------------------------------------------------------------ status
    def device_status(self, max_age=None):
        """Last controller readings from the background check (no network here)."""
        return [{k: v for k, v in d.items() if k not in ("switch_raw", "effect_raw")} for d in self.status_cache["data"]]

    def _prune_dismissed(self, wa):
        """Forget a dismissed warning once the Weather Service no longer lists
        it, so the next one of its kind shows. Only after a good check."""
        if not self.alert_dismissed or not wa.fresh():
            return
        names = {a["event"].lower() for a in wa.active(self.cfg.loc.now())}
        with self.lock:
            gone = [k for k in self.alert_dismissed if k not in names]
            for k in gone:
                del self.alert_dismissed[k]
            if gone:
                self._save_dismissed()

    def _alert_status(self, now, fmt, t):
        if not self.wx_alerts:
            return None
        a = self.active_alert(now)
        st = self.wx_alerts.state()
        return {"event": a["event"] if a else None, "headline": a["headline"] if a else None,
                "until": (lambda e: fmt(e) + ("" if e.date() == now.date() else e.strftime(" %a %b %d").replace(" 0", " ")))(
                    a["ends"].astimezone(now.tzinfo)) if a and a["ends"] else None,
                "showing": t.reason == "alert", "error": st["error"], "checked": bool(st["checked"])}

    def _weather_loop(self):
        while not self.stop_event.is_set():
            w, wa = self.weather, self.wx_alerts
            if w:
                try:
                    w.refresh()
                except Exception:
                    log.exception("weather check failed")
            if wa:
                try:
                    wa.refresh()
                    self._prune_dismissed(wa)
                except Exception:
                    log.exception("weather alert check failed")
            self.stop_event.wait(30)

    def status(self) -> dict:
        loc, sch = self.cfg.loc, self.cfg.schedule
        devices = self.device_status()
        now = loc.now()
        fmt = lambda dt: dt.strftime("%-I:%M %p") if dt else None
        try:
            fmt(now)
        except ValueError:  # Windows strftime has no %-I
            fmt = lambda dt: dt.strftime("%I:%M %p").lstrip("0") if dt else None
        midnight = now.replace(hour=0, minute=0, second=0)

        def mins(dt):
            return round((dt - midnight).total_seconds() / 60) if dt else None

        sun = loc.sun(now.date())
        with self.lock:
            t = self._target(commit=False)   # a status read changes nothing
            override = t.reason == "manual"
            adjusted = t.adjusted
            synced = t.key == self.applied_key
            err = self.last_error
            wmatch = t.weather_match
        w = sch.active_window(now)
        days = []
        for i in range(8):
            d = now.date() + timedelta(days=i)
            s = loc.sun(d)
            wins = [{"on": fmt(p.start), "off": fmt(p.end), "rule": p.rule.name, "effect": p.effect_label(),
                     **({"controllers": names} if names else {})} for p, names in self._plans_all(d)]
            first = wins[0] if wins else {}
            days.append({"date": d.isoformat(), "dow": d.strftime("%a"), "label": d.strftime("%b %d").replace(" 0", " "),
                         "sunrise": fmt(s["sunrise"]), "sunset": fmt(s["sunset"]),
                         "abbr": s["noon"].tzname() if s["noon"] else "", "windows": wins,
                         **{k: first.get(k) for k in ("on", "off", "rule", "effect")}})
        # Day bar: sample what the schedule has on every 5 minutes today
        # (memoized per minute and per settings, since it's ~300 lookups).
        memo_key = (now.date(), now.hour, now.minute, self.cfg_gen)  # id() can be reused after GC
        strip, seg = [], None
        cached_key, cached = self._strip_cache
        rng = [] if cached_key == memo_key else range(0, 1441, 5)
        if cached_key == memo_key:
            strip = cached
        for m in rng:
            at = midnight + timedelta(minutes=m)
            aw = None
            if m < 1440:
                # 4.8: with rules for some controllers, the first controller that's on
                aw = sch.active_window(at) if not sch.per_controller or not self.devices else next(
                    (x for d in list(self.devices) if (x := sch.for_controller(d["deviceId"]).active_window(at))), None)
            name = aw.rule.name if aw else None
            if seg and seg["rule"] != name:
                seg["end"] = m
                strip.append(seg)
                seg = None
            if name and not seg:
                seg = {"start": m, "end": m, "rule": name}
        self._strip_cache = (memo_key, strip)
        nxt = sch.next_change(now)
        tonight = self._tonight(now, fmt)
        base = self.base_levels(t.effect)
        levels = {**base, **t.levels} if t.on else {}
        rot = None
        if t.on and t.reason in ("schedule", "weather"):
            rule = next((r for r in (self.cfg.weather_rules if t.reason == "weather" else sch.rules)
                         if r.name == t.source), None)
            if rule and len(rule.effects) > 1:
                rot = {"labels": [e.label for e in rule.effects], "minutes": rule.rotate_minutes,
                       "nightly": bool(getattr(rule, "nightly", False)),
                       "each": list(rule.rotate_each) if getattr(rule, "rotate_each", None) else None,
                       "street": bool(getattr(rule, "street", False))}
        wx = None
        if self.weather:
            cur = self.weather.current()
            wx = {"summary": cur["summary"], "fresh": cur["fresh"], "error": cur.get("error"),
                  "match": wmatch, "active": t.reason == "weather"}
        return {
            "now": now.isoformat(), "now_label": fmt(now), "now_min": mins(now), "tz": now.tzname(),
            "target": {"on": t.on, "effect": t.effect.label if t.effect else None,
                       "effect_key": t.effect.key if t.effect else None,
                       "reason": t.reason, "source": t.source, "applied": synced, "delegated": t.delegated,
                       "until": fmt(t.until),
                       "curve": {"kelvin": t.curve[0], "level": t.curve[1]} if t.curve else None,
                       # 4.8: what each controller shows, when they differ
                       "parts": {dev: {**p, "until": fmt(p["until"])} for dev, p in t.parts.items()} if t.parts else None},
            "levels": {"brightness": levels.get("brightness"), "speed": levels.get("speed"), "adjusted": adjusted},
            "rotation": rot, "weather": wx,
            "flash": {"available": bool(self.cfg.security["effect"]), "minutes": self.cfg.security["minutes"],
                      "active": t.reason == "flash", "until": fmt(t.until) if t.reason == "flash" else None,
                      "label": t.source if t.reason == "flash" else None,
                      "private": bool(t.reason == "flash" and (self.flash or {}).get("private"))},
            "alert": self._alert_status(now, fmt, t),
            "holiday": self.holiday_today(now),
            "override": override,
            "music": self._music_status(t, now, fmt),
            "window": {"rule": w.rule.name, "start": fmt(w.start), "end": fmt(w.end)} if w else None,
            "next_change": fmt(nxt), "next_change_day": nxt.strftime("%a") if nxt and nxt.date() != now.date() else None,
            "sun": {k: fmt(v) for k, v in sun.items()},
            "sun_min": {k: mins(v) for k, v in sun.items()},
            "strip": strip, "days": days, "error": err, "tonight": tonight,
            "effects": [{"key": e.key, "label": e.label, "swatches": e.swatches()} for e in self.cfg.effects.values()],
            "devices": devices, "events": list(self.events)[:40],
            # 4.45.33: each on/off over the home network, as the controller itself then said
            "switch_check": {dev: {**{k: c.get(k) for k in ("want", "says", "sent", "tried")}, "state": _check_state(c)}
                             for dev, c in list(self.switch_check.items())},
            # 4.17: no internet: running over the home network
            "cloud_down": bool(getattr(self, "devices_from_cache", False)
                               or (self.read_error and self.lan is not None and "Network error" in self.read_error)),
        }
