# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Config, effects and the rules engine.

A rule says: on these dates / days, lights go on at <time> and off at <time>.
A time is either a clock time ("23:30", "11:30 pm") or a sun event with an
optional offset in minutes ("sunset", "sunset + 15", "sunrise - 30",
"dusk", "dawn"). If the off time is at or before the on time, the off time is
taken from the NEXT day, so "on = sunset, off = sunrise" uses tomorrow's real
sunrise.

When several rules cover the same moment, the highest priority wins; ties go
to the rule listed first. Default priorities: rules with dates 200, everyday
rules 100, weather rules 150. Manual control and the security flash sit above
all of them.
"""
import hashlib
import os
import re
import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .sun import sun_times


class ConfigError(Exception):
    pass


# ---------------------------------------------------------------- instants
# Python compares and subtracts two datetimes that share a tzinfo by their
# wall-clock reading and ignores `fold`, so on the night clocks fall back
# 01:15 EST would sort before 01:30 EDT. Every comparison, duration and
# "plus N minutes" on real moments goes through these instead.
def ts(dt: datetime) -> float:
    """The real moment, as a POSIX timestamp."""
    return dt.timestamp()


def add_real(dt: datetime, delta: timedelta) -> datetime:
    """dt plus elapsed time (not plus wall-clock time), in dt's zone."""
    return (dt.astimezone(timezone.utc) + delta).astimezone(dt.tzinfo)


def normalize(dt: datetime) -> datetime:
    """Map a wall time that doesn't exist (spring forward) onto the real
    moment it names, with the zone's correct offset."""
    return dt.astimezone(timezone.utc).astimezone(dt.tzinfo)


# ---------------------------------------------------------------- time exprs
_SUN_RE = re.compile(r"^(sunrise|sunset|dawn|dusk)\s*(?:([+-])\s*(\d+)\s*(?:m|min|mins|minutes)?)?$", re.I)
_CLOCK_RE = re.compile(r"^(\d{1,2}):(\d{2})\s*(am|pm)?$", re.I)


@dataclass(frozen=True)
class TimeExpr:
    text: str
    sun_event: str | None = None
    offset_min: int = 0
    clock: time | None = None

    @classmethod
    def parse(cls, text: str) -> "TimeExpr":
        s = str(text).strip()
        m = _SUN_RE.match(s)
        if m:
            off = int(m.group(3) or 0) * (-1 if m.group(2) == "-" else 1)
            return cls(s, sun_event=m.group(1).lower(), offset_min=off)
        m = _CLOCK_RE.match(s)
        if m:
            h, mi, ap = int(m.group(1)), int(m.group(2)), (m.group(3) or "").lower()
            if ap:
                if not 1 <= h <= 12:
                    raise ConfigError(f"'{s}': hour must be 1-12 with am/pm")
                h = (h % 12) + (12 if ap == "pm" else 0)
            if h == 24 and mi == 0:
                h, mi = 0, 0  # "24:00" means midnight
            if not (0 <= h <= 23 and 0 <= mi <= 59):
                raise ConfigError(f"'{s}' is not a valid time")
            return cls(s, clock=time(h, mi))
        raise ConfigError(f"Can't read time '{s}'. Use e.g. '23:30', '11:30 pm', 'sunset', 'sunset + 15', 'sunrise - 30', 'dusk'.")

    def resolve(self, d: date, loc) -> datetime | None:
        if self.clock is not None:
            # zoneinfo picks the right offset for that date (EST vs EDT). In
            # the repeated hour (fold 0) this is the first 01:30; a time
            # skipped by spring forward is moved to the moment it names.
            return normalize(datetime.combine(d, self.clock, tzinfo=loc.tz))
        base = loc.sun(d)[self.sun_event]
        if base is None:
            return None
        return add_real(base, timedelta(minutes=self.offset_min))


# ---------------------------------------------------------------- location
def make_tz(name: str, dst_mode: str = "auto"):
    """auto: follow the official rules for the zone (recommended).
    on / off: hold daylight or standard time all year, for people whose
    controller, area or preference doesn't follow the rules."""
    zone = ZoneInfo(name)
    if dst_mode == "auto":
        return zone
    samples = [datetime(2026, 1, 15, 12, tzinfo=zone), datetime(2026, 7, 15, 12, tzinfo=zone)]
    offs = sorted(samples, key=lambda d: d.utcoffset())
    std, dst = offs[0], offs[-1]
    base = std.utcoffset()
    if dst_mode == "on":
        off = base + timedelta(hours=1)
        label = dst.tzname() if dst.utcoffset() == off else f"{std.tzname()}+1"
    else:
        off, label = base, std.tzname()
    return timezone(off, label)


def tz_info(name: str) -> dict:
    """Facts about a zone for the Date & Time screen."""
    zone = ZoneInfo(name)
    now = datetime.now(zone)
    std = min((datetime(now.year, m, 15, 12, tzinfo=zone) for m in (1, 7)), key=lambda d: d.utcoffset())
    has_dst = any(datetime(now.year, m, 15, 12, tzinfo=zone).dst() for m in range(1, 13))
    nxt = None
    if has_dst:  # find the next offset change, hour by hour then minute by minute
        t, off = now.replace(minute=0, second=0, microsecond=0), now.utcoffset()
        for _ in range(24 * 370):
            t2 = (t.astimezone(timezone.utc) + timedelta(hours=1)).astimezone(zone)
            if t2.utcoffset() != off:
                lo = t.astimezone(timezone.utc)
                for _ in range(60):
                    lo += timedelta(minutes=1)
                    if lo.astimezone(zone).utcoffset() != off:
                        break
                nxt = lo.astimezone(zone)
                before = (lo - timedelta(minutes=1)).astimezone(zone)
                nxt = {"at": nxt.isoformat(), "from": before.tzname(), "to": nxt.tzname(),
                       "clock_from": (before + timedelta(minutes=1)).strftime("%H:%M"), "clock_to": nxt.strftime("%H:%M")}
                break
            t = t2
    return {"name": name, "has_dst": has_dst, "in_dst_now": bool(now.dst()), "abbr_now": now.tzname(),
            "std_abbr": std.tzname(), "next_change": nxt}


@dataclass
class Location:
    lat: float
    lon: float
    tz: object
    tz_name: str = "America/New_York"
    dst_mode: str = "auto"

    def sun(self, d: date) -> dict:
        return sun_times(d, self.lat, self.lon, self.tz)

    def now(self) -> datetime:
        return datetime.now(self.tz).replace(microsecond=0)


# ---------------------------------------------------------------- effects
MAX_PER_COLOR = 90  # bulbs per sequence slot (Trimlight Edge user guide)


# ---------------------------------------------------------------- gamma (3.8)
# LEDs are linear: a channel at 128 is half the light. Screens and color
# pickers aren't (sRGB is gamma-encoded), so a color picked on screen looks
# washed out and too pale on the lights. Gamma correction sends
# 255 * (value / 255) ** gamma per channel instead, so the lights look like the
# screen. Off by default; 2.2 to 2.8 suits most LEDs.
GAMMA_MIN, GAMMA_MAX, GAMMA_DEFAULT = 1.0, 3.5, 2.2


def gamma_correct(rgb: int, gamma: float | None) -> int:
    """Correct a 0xRRGGBB color. A channel that was on stays at least 1, so
    dim colors keep their hue instead of dropping a channel to 0."""
    if not gamma or gamma == 1:
        return rgb
    out = 0
    for shift in (16, 8, 0):
        v = (rgb >> shift) & 0xFF
        c = round(255 * (v / 255) ** gamma)
        out |= (max(1, c) if v else 0) << shift
    return out


def color_gamma(raw: dict) -> float | None:
    """The gamma to use from settings["color"], or None when it's off."""
    c = raw.get("color") or {}
    if not isinstance(c, dict):
        raise ConfigError("Color correction settings are malformed.")
    if not c.get("enabled"):
        return None
    try:
        g = float(c.get("gamma", GAMMA_DEFAULT))
    except (TypeError, ValueError):
        raise ConfigError("Gamma must be a number.") from None
    if not GAMMA_MIN <= g <= GAMMA_MAX:
        raise ConfigError(f"Gamma must be {GAMMA_MIN} to {GAMMA_MAX}.")
    return g


def _hex_to_int(h: str) -> int:
    s = str(h).strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        raise ConfigError(f"Color '{h}' should look like #FF8800")
    return int(s, 16)


@dataclass
class Effect:
    key: str
    label: str
    kind: str                    # "saved" | "builtin" | "custom" | "split"
    saved_name: str | None = None
    saved_id: int | None = None
    payload: dict = field(default_factory=dict)
    colors: list = field(default_factory=list)   # as designed (before gamma)
    # "split" (3.17): a different pattern on each controller. parts maps a
    # controller id to its Effect, or None for "off on that controller";
    # controllers not named get `rest` (by default the first pattern that's on).
    parts: dict = field(default_factory=dict)
    rest: object = None
    # 4.8: when each controller follows its own rule or its own manual
    # choice, the parts are put together as a split, and each part carries
    # its own rule's brightness and speed (None for a split pattern).
    part_levels: dict | None = None

    def for_device(self, dev_id: str):
        """The pattern this controller shows (None = this controller off)."""
        if self.kind != "split":
            return self
        return self.parts.get(dev_id, self.rest)

    @classmethod
    def from_config(cls, key: str, c: dict, gamma: float | None = None) -> "Effect":
        """gamma: correct custom colors for the LEDs (see gamma_correct),
        unless the pattern asks for exact colors (for example one brought
        over from the Trimlight app, whose values were tuned on the lights)."""
        if not isinstance(c, dict):
            raise ConfigError(f"effects.{key}: a pattern must be an object")
        if c.get("exact_colors"):
            gamma = None
        label = c.get("label")
        if label is None:                             # (a pattern saved with no label keeps working)
            label = key.replace("_", " ").capitalize()
        label = _text(label, f"effects.{key}", "label")
        speed = int(c.get("speed", 100))
        bright = int(c.get("brightness", 200))
        for name, v, lo, hi in (("speed", speed, 0, 255), ("brightness", bright, 0, 255)):
            if not lo <= v <= hi:
                raise ConfigError(f"effects.{key}: {name} must be {lo}-{hi}")
        if "split" in c:
            sp = c["split"]
            if not isinstance(sp, dict) or not 1 <= len(sp) <= 20 or not all(
                    isinstance(k, str) and 1 <= len(k) <= 80 and isinstance(v, str) for k, v in sp.items()):
                raise ConfigError(f"effects.{key}: split needs a pattern (or \"off\") for each controller")
            # Parts are linked to the other patterns by build_config (link_splits).
            rest = c.get("rest")
            if rest is not None and not isinstance(rest, str):
                raise ConfigError(f"effects.{key}: rest must be a pattern name or \"off\"")
            return cls(key, label, "split", payload={"split": dict(sp), "rest": rest})
        if "saved" in c or "saved_id" in c:
            return cls(key, label, "saved", saved_name=c.get("saved"),
                       saved_id=int(c["saved_id"]) if "saved_id" in c else None)
        if "builtin" in c:
            mode = int(c["builtin"])
            if not 0 <= mode <= 179:
                raise ConfigError(f"effects.{key}: builtin must be 0-179")
            pl = int(c.get("pixel_len", 30))
            if not 1 <= pl <= 90:
                raise ConfigError(f"effects.{key}: pixel_len must be 1-90")
            return cls(key, label, "builtin", payload={
                "category": 0, "mode": mode, "speed": speed, "brightness": bright,
                "pixelLen": pl, "reverse": bool(c.get("reverse", False))})
        if "colors" in c:
            colors = c["colors"]
            if not isinstance(colors, list):          # 4.45.23: "x" or {"x": 1} was read as one color
                raise ConfigError(f"effects.{key}: colors must be a list")
            if not 1 <= len(colors) <= 30:
                raise ConfigError(f"effects.{key}: give 1-30 colors")
            counts = c.get("counts") or [3] * len(colors)
            if len(counts) != len(colors):
                raise ConfigError(f"effects.{key}: counts must have one number per color")
            mode = int(c.get("custom_mode", 0))
            if not 0 <= mode <= 22:               # 4.23: 17-22, the newer Trimlight Edge animations
                raise ConfigError(f"effects.{key}: custom_mode must be 0-22")
            pixels = []
            for i, (col, n) in enumerate(zip(colors, counts)):
                # Trimlight's user guide: each of the 30 slots holds up to 90 bulbs.
                if not 1 <= int(n) <= MAX_PER_COLOR:
                    raise ConfigError(f"effects.{key}: each count must be 1-{MAX_PER_COLOR}")
                # "off" is the Trimlight app's zoning "X": those bulbs stay dark and
                # are skipped by any movement (API field "disable"). Black ("BK")
                # is different: it's a dark color that moves with the pattern.
                zone_off = str(col).strip().lower() in ("off", "x")
                pixels.append({"index": i, "count": int(n), "color": 0 if zone_off else gamma_correct(_hex_to_int(col), gamma),
                               "disable": zone_off})
            return cls(key, label, "custom", payload={
                "category": 1, "mode": mode, "speed": speed, "brightness": bright, "pixels": pixels},
                colors=["off" if str(col).strip().lower() in ("off", "x") else "#" + str(col).strip().lstrip("#").upper()
                        for col in colors])
        raise ConfigError(f"effects.{key}: needs one of saved / saved_id / builtin / colors")

    def swatches(self) -> list[str]:
        """Colors as designed (what the screen shows), not as sent."""
        if self.kind == "split":
            out = []
            for e in list(self.parts.values()) + [self.rest]:
                for c in (e.swatches() if e is not None else []):
                    if c not in out:
                        out.append(c)
            return out[:30]
        if self.kind == "custom":
            return list(self.colors) or ["off" if p["disable"] else f"#{p['color']:06X}" for p in self.payload["pixels"]]
        return []


def link_splits(effects: dict):
    """Point each "split" pattern's parts at the patterns they name, and give
    it a payload that changes when any part does (the safety net's change
    check and the "already showing" key read it)."""
    for e in effects.values():
        if e.kind != "split":
            continue
        sp, rest = e.payload["split"], e.payload["rest"]

        def part(name, where):
            if name == "off":
                return None
            p = effects.get(name)
            if p is None:
                raise ConfigError(f"effects.{e.key}: {where} uses pattern '{name}', which doesn't exist")
            if p.kind == "split":
                raise ConfigError(f"effects.{e.key}: a split pattern can't contain another split pattern")
            return p
        e.parts = {dev: part(k, f"controller {dev}") for dev, k in sp.items()}
        # A controller the split doesn't name (one added later, or a file
        # from another home) shows the first pattern that's on, unless the
        # split says otherwise; never the whole house dark by surprise.
        e.rest = part(rest, "the other controllers") if rest is not None else \
            next((p for p in e.parts.values() if p is not None), None)
        if all(p is None for p in list(e.parts.values()) + [e.rest]):
            raise ConfigError(f"effects.{e.key}: a split pattern needs at least one controller on")
        e.payload = {"split": dict(sp), "rest": rest,
                     "parts": {d: (p.kind, p.payload, p.saved_name, p.saved_id) if p else None
                               for d, p in sorted(e.parts.items())},
                     "rest_part": (e.rest.kind, e.rest.payload, e.rest.saved_name, e.rest.saved_id) if e.rest else None}


# ---------------------------------------------------------------- rules
_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_DAY_ALIASES = {"all": _DAYS, "everyday": _DAYS, "weekdays": _DAYS[:5], "weekends": _DAYS[5:]}


def _parse_md(s: str, where: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\d{1,2})-(\d{1,2})\s*", s)
    if not m:
        raise ConfigError(f"{where}: date '{s}' should be MM-DD")
    mo, dy = int(m.group(1)), int(m.group(2))
    try:
        date(2024, mo, dy)  # leap year, so 02-29 is allowed
    except ValueError:
        raise ConfigError(f"{where}: '{s}' isn't a real date") from None
    return mo, dy


# A window whose off time comes before its on time continues into the next
# day ("sunset to 00:30"), but never for longer than this. Without the limit, a
# morning rule like "06:00 to sunrise" would run 06:00 to the NEXT day's
# sunrise (about 23 hours) on summer days when sunrise is before 06:00; now it
# simply doesn't run those days, the same as when it's already light out.
MAX_WINDOW_HOURS = 20
DEFAULT_PRIORITY_DATED = 200
DEFAULT_PRIORITY_DAILY = 100
DEFAULT_PRIORITY_WEATHER = 150


NAME_MAX = 200


def _pattern_key(k) -> None:
    """4.45.25: a pattern's key (what rules and buttons call it by) is 1 to
    200 characters of text with no control characters, and not "__proto__",
    which a browser reads as something else. The pages make keys from a
    pattern's name (letters, digits and _), so none of theirs is refused;
    an empty or 5,000-character one sent by a program was taken and saved."""
    if not isinstance(k, str) or not 1 <= len(k) <= NAME_MAX or k == "__proto__" or any(ord(ch) < 32 or ord(ch) == 127 for ch in k):
        raise ConfigError("A pattern's key is 1 to 200 characters of text.")


def _text(v, where: str, what: str = "name") -> str:
    """4.45.23: a name or label is text. Anything else was taken (a list, a
    number, 5,000 characters), saved, and shown on every screen; two rules
    named 3 and "x" stopped the scheduler on a house with two controllers
    (their names are sorted). Nothing the app's own pages send is refused:
    they only ever send text, far shorter than this."""
    if not isinstance(v, str):
        raise ConfigError(f"{where}: the {what} must be text")
    if len(v) > NAME_MAX:
        raise ConfigError(f"{where}: the {what} is too long (up to {NAME_MAX} characters)")
    return v


def _levels(c: dict, where: str) -> dict:
    """Optional brightness/speed overrides on a rule (0-255)."""
    out = {}
    for k in ("brightness", "speed"):
        if k in c:
            v = int(c[k])
            if not 0 <= v <= 255:
                raise ConfigError(f"{where}: {k} must be 0-255")
            out[k] = v
    return out


def _effect_list(c: dict, effects: dict, where: str) -> list:
    raw = c.get("effect")
    names = raw if isinstance(raw, list) else [raw]
    if not names or any(n is None for n in names):
        raise ConfigError(f"{where}: missing 'effect'")
    out = []
    for n in names:
        if n not in effects:
            raise ConfigError(f"{where}: effect '{n}' isn't defined under [effects]")
        out.append(effects[n])
    return out


def _rotate(c: dict, n_effects: int, where: str) -> int:
    if n_effects > 1 and str(c.get("rotate", "")).lower() == "nightly":
        return 0
    r = int(c.get("rotate_minutes", 0) or 0)
    if n_effects > 1 and r < 1 and c.get("rotate_each") is None:
        raise ConfigError(f"{where}: several patterns are listed, so set rotate_minutes (1 or more), "
                          f"rotate_each (minutes for each pattern) or rotate = \"nightly\"")
    return r if n_effects > 1 else 0


MAX_EACH_MINUTES = 1440


def _rotate_each(c: dict, n_effects: int, where: str) -> tuple | None:
    """A playlist: how many minutes each pattern shows, in order (rotate_each).
    None when the rule doesn't use one."""
    v = c.get("rotate_each")
    if v is None or n_effects < 2:
        return None
    if str(c.get("rotate", "")).lower() == "nightly":
        raise ConfigError(f"{where}: choose either a different pattern each night or minutes for each pattern, not both")
    if not isinstance(v, (list, tuple)) or len(v) != n_effects:
        raise ConfigError(f"{where}: rotate_each needs one number of minutes for each of the {n_effects} patterns")
    out = []
    for m in v:
        try:
            m = int(m)
        except (TypeError, ValueError):
            raise ConfigError(f"{where}: rotate_each must be whole minutes") from None
        if not 1 <= m <= MAX_EACH_MINUTES:
            raise ConfigError(f"{where}: each pattern's time must be 1 to {MAX_EACH_MINUTES} minutes")
        out.append(m)
    return tuple(out)


# 4.39: what every house's street-show rotation counts from
STREET_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
# ...on internet time: this computer's clock plus this (seconds; set by the
# app from its clock check, clocksync.py), so houses whose clocks drift
# still change together (tests/repro_min_street_clock.py)
street_offset = lambda: 0.0      # noqa: E731


def _pick_timed(effects: list, every: int, each, window_start: datetime, now: datetime):
    """(effect, step) for timed rotation: the same time for each pattern
    (every), or a playlist with its own time per pattern (each). step only
    ever grows during a window, so it changes exactly when the pattern should."""
    elapsed = max(0, int((ts(now) - ts(window_start)) // 60))
    if each:
        cycle, pos = divmod(elapsed, sum(each))
        acc = 0
        for i, m in enumerate(each):
            acc += m
            if pos < acc:
                return effects[i], cycle * len(effects) + i
    if not every:
        return effects[0], 0
    step = elapsed // every
    return effects[step % len(effects)], step


def _rotation_label(effects: list, every: int, each, nightly: bool) -> str:
    if nightly:
        return " / ".join(e.label for e in effects) + " (a different one each night)"
    if each:
        return " / ".join(f"{e.label} {m} min" for e, m in zip(effects, each)) + " (in turn)"
    return " / ".join(e.label for e in effects) + f" (every {every} min)"


@dataclass
class Window:
    rule: "Rule"
    start: datetime
    end: datetime

    @property
    def key(self) -> str:
        return f"on|{self.rule.name}|{self.start.isoformat()}"

    def covers(self, now: datetime) -> bool:
        return ts(self.start) <= ts(now) < ts(self.end)



@dataclass
class Rule:
    name: str
    on: TimeExpr
    off: TimeExpr
    effects: list
    priority: int
    order: int
    rotate_minutes: int = 0
    levels: dict = field(default_factory=dict)
    date_start: tuple[int, int] | None = None
    date_end: tuple[int, int] | None = None
    weekdays: frozenset = frozenset(range(7))
    only_dates: frozenset | None = None      # game-day rules: just these dates (3.15); holidays (3.19): any `in`-able set
    holiday: str | None = None               # holiday rules (3.19): the holiday's name
    season: bool = False                     # 4.45.11: Advent, Lent: "It's Lent", not "Today is Lent"
    curve: list | None = None                # night curve (3.18): [(TimeExpr, kelvin|None, level %)]
    controllers: frozenset | None = None     # 4.8: the controllers this rule runs (None: all of them)
    game_key: str | None = None              # 4.25: game-time lights: the team, so they end with the game
    game_after: int = 0                      # 4.25: minutes they stay on after the game ends
    ask_key: str | None = None               # 4.45.10 "Ask me first": the team; runs only on a night answered yes
    ask_name: str = ""                       # 4.45.10: the team's name, for the question

    @property
    def effect(self):
        return self.effects[0]

    nightly: bool = False

    rotate_each: tuple | None = None
    street: bool = False                     # 4.39: in time with the neighbors (see from_config)

    @property
    def effect_label(self) -> str:
        if len(self.effects) == 1:
            return self.effects[0].label
        return _rotation_label(self.effects, self.rotate_minutes, self.rotate_each, self.nightly)

    def night_index(self, night: date) -> int:
        """For nightly rotation: which pattern a night gets. Counts only the
        nights this rule runs (its days of the week), from the first night of
        its date range (or Jan 1), so the order holds even for "Fri and Sat"."""
        anchor = None
        if self.date_start:
            mo, dy = self.date_start
            for y in (night.year, night.year - 1):
                try:
                    cand = date(y, mo, dy)
                except ValueError:  # Feb 29 in a non-leap year
                    cand = date(y, mo, 28)
                if cand <= night:
                    anchor = cand
                    break
        if anchor is None:
            anchor = date(night.year, 1, 1)
        nights = sum(1 for k in range((night - anchor).days) if self.applies_on(anchor + timedelta(days=k)))
        return nights % len(self.effects)

    def pick(self, window_start: datetime, now: datetime):
        """(effect, step) to show now for a window that started at window_start.
        step changes whenever the pattern should change."""
        if len(self.effects) == 1:
            return self.effects[0], 0
        if self.nightly:
            i = self.night_index(window_start.date())
            return self.effects[i], f"n{window_start.date().isoformat()}"
        if self.street:
            return _pick_timed(self.effects, self.rotate_minutes, self.rotate_each, STREET_EPOCH,
                               now + timedelta(seconds=street_offset()))
        return _pick_timed(self.effects, self.rotate_minutes, self.rotate_each, window_start, now)

    @classmethod
    def from_config(cls, i: int, c: dict, effects: dict) -> "Rule":
        if not isinstance(c, dict):
            raise ConfigError(f"Rule {i + 1} must be an object")
        name = _text(c.get("name", "") if c.get("name") is not None else "", f"Rule {i + 1}") or f"Rule {i + 1}"
        where = f"rule '{name}'"
        for k in ("on", "off", "effect"):
            if k not in c:
                raise ConfigError(f"{where}: missing '{k}'")
        effs = _effect_list(c, effects, where)
        ds = de = None
        if c.get("dates"):
            parts = str(c["dates"]).split("..")
            ds = _parse_md(parts[0], where)
            de = _parse_md(parts[1], where) if len(parts) > 1 else ds
        days = c.get("days", "all")
        if isinstance(days, str):
            days = _DAY_ALIASES.get(days.lower())
            if days is None:
                raise ConfigError(f"{where}: days should be all / weekdays / weekends or a list like ['fri','sat']")
        wd = set()
        for dname in days:
            dn = str(dname).lower()[:3]
            if dn not in _DAYS:
                raise ConfigError(f"{where}: unknown day '{dname}'")
            wd.add(_DAYS.index(dn))
        prio = int(c.get("priority", DEFAULT_PRIORITY_DATED if ds else DEFAULT_PRIORITY_DAILY))
        rule = cls(name, TimeExpr.parse(c["on"]), TimeExpr.parse(c["off"]), effs, prio, i,
                   _rotate(c, len(effs), where), _levels(c, where), ds, de, frozenset(wd))
        rule.nightly = len(effs) > 1 and str(c.get("rotate", "")).lower() == "nightly"
        rule.rotate_each = _rotate_each(c, len(effs), where)
        # 4.39: a street show: the rotation counts from a moment every house
        # shares (midnight UTC, Jan 1 1970), not from tonight's start, so
        # every house playing the same show is on the same step
        st = c.get("street", False)
        if not isinstance(st, bool):
            raise ConfigError(f"{where}: street is true or false")
        rule.street = st and len(effs) > 1 and not rule.nightly
        from .circadian import parse_curve
        rule.curve = parse_curve(c, where)
        cs = c.get("controllers")
        if cs is not None:
            # 4.8: a rule for some controllers only. An empty list is refused,
            # not taken as "none": a rule that runs nothing is a mistake.
            if not isinstance(cs, list) or not cs or not all(isinstance(x, str) and 1 <= len(x) <= 80 for x in cs) \
                    or len(cs) > 20:
                raise ConfigError(f"{where}: controllers should list one or more controllers")
            rule.controllers = frozenset(cs)
        return rule

    def applies_on(self, d: date) -> bool:
        if self.only_dates is not None:
            return d in self.only_dates
        if d.weekday() not in self.weekdays:
            return False
        if self.date_start is None:
            return True
        md = (d.month, d.day)
        if self.date_start <= self.date_end:
            return self.date_start <= md <= self.date_end
        return md >= self.date_start or md <= self.date_end  # wraps New Year

    def live_state(self, d: date) -> tuple:
        """What a game rule's window on date d depends on besides the rule and
        the date: when the game ended, and the answer for a rule that asks."""
        from .gameday import ANSWERS, ENDED
        iso = d.isoformat()
        return (ENDED.get((self.game_key, iso)), ANSWERS.get((self.ask_key, iso)))

    def window(self, d: date, loc: Location, ignore_ask: bool = False) -> Window | None:
        """The on/off window that STARTS on local date d. 4.45.10: a game rule
        that asks first has none until that night is answered yes (ignore_ask:
        the window it would have, for the question itself)."""
        if not self.applies_on(d):
            return None
        if self.ask_key and not ignore_ask:
            from .gameday import ANSWERS
            if ANSWERS.get((self.ask_key, d.isoformat())) is not True:
                return None
        start = self.on.resolve(d, loc)
        if start is None:
            return None
        end = self.off.resolve(d, loc)
        if end is None or ts(end) <= ts(start):
            end = self.off.resolve(d + timedelta(days=1), loc)
            if end is not None and ts(end) - ts(start) > MAX_WINDOW_HOURS * 3600:
                return None
        if end is None or ts(end) <= ts(start):
            return None
        if self.game_key:
            # 4.25: game-time lights end when the game does (plus their minutes after)
            from .gameday import ENDED
            done = ENDED.get((self.game_key, d.isoformat()))
            if done is not None and done + self.game_after * 60 < ts(end):
                end = datetime.fromtimestamp(done + self.game_after * 60, start.tzinfo)
                if ts(end) <= ts(start):
                    return None
        return Window(self, start, end)


@dataclass
class Plan:
    """A stretch [start, end) during which `window` is the one running."""
    window: Window
    start: datetime
    end: datetime

    @property
    def rule(self) -> "Rule":
        return self.window.rule

    def effect_label(self) -> str:
        r = self.window.rule
        return r.pick(self.window.start, self.window.start)[0].label if r.nightly else r.effect_label


_MISSING = object()


def _rank(w: Window):
    return (-w.rule.priority, w.rule.order)


def away_shift(seed: str, d: date, edge: str, minutes: int) -> int:
    """Away mode (3.15): how many minutes (-minutes..+minutes) to move one
    night's on or off time. Looks random from night to night, but the same
    night always gets the same shift, so a restart can't move tonight's off
    time or make the lights blink. Every rule moves by the same amount on a
    night, so rules that meet still meet (a game night and the everyday rule
    shifted apart made a 6-minute switch back between them)."""
    h = hashlib.sha256(f"{seed}|{d.isoformat()}|{edge}".encode()).digest()
    return int.from_bytes(h[:4], "big") % (2 * minutes + 1) - minutes


class Schedule:
    def __init__(self, rules: list[Rule], loc: Location, away: dict | None = None):
        self.rules = rules
        self.loc = loc
        self.away = away if away and away.get("enabled") else None   # {"until": date, "minutes": n, "seed": str}
        self._wcache: dict = {}
        self._views: dict = {}

    @property
    def per_controller(self) -> bool:
        """4.8: does any rule run only some of the controllers?"""
        return any(r.controllers is not None for r in self.rules)

    def for_controller(self, dev: str | None) -> "Schedule":
        """The schedule as one controller follows it: its own rules and the
        rules for all controllers, by the same priorities (4.8). Without
        rules for some controllers only, that's this schedule itself."""
        if dev is None or not self.per_controller:
            return self
        v = self._views.get(dev)
        if v is None:
            v = Schedule([r for r in self.rules if r.controllers is None or dev in r.controllers], self.loc)
            v.away = self.away
            self._views[dev] = v
        return v

    def away_on(self, d: date) -> bool:
        return bool(self.away) and d <= self.away["until"]

    def _shifted(self, w: Window | None, d: date) -> Window | None:
        if w is None or not self.away_on(d):
            return w
        m, seed = self.away["minutes"], self.away["seed"]
        start = add_real(w.start, timedelta(minutes=away_shift(seed, d, "on", m)))
        end = add_real(w.end, timedelta(minutes=away_shift(seed, d, "off", m)))
        if ts(end) - ts(start) < 15 * 60:          # never squeeze a window to nothing
            return Window(w.rule, start, w.end) if ts(w.end) - ts(start) >= 15 * 60 else w
        return Window(w.rule, start, end)

    def _window(self, rule: Rule, d: date) -> Window | None:
        """rule.window(d), remembered: windows depend only on the rule, the
        date and the location, and the same ones are asked for many times."""
        # Read once into a local: the scheduler and web requests share this
        # cache, and another thread may clear it between a check and a read.
        # 4.34.6: keyed by the rule itself. A team's game-time rules (one per
        # start time) share one order, so (order, date) let the first one
        # asked answer for all: a 6:45 PM game's "nothing tonight" hid the
        # 7:15 PM one (Chris, Dec 3: no Flyers lights, nothing in Coming up).
        k = (id(rule), d)
        if rule.game_key or rule.ask_key:
            # 4.45.10: a game rule's window changes during the night: it ends
            # with the game, and one that asks first starts with a yes. The
            # remembered window answered for the whole night, so the team's
            # colors stayed on until the longest a game could run instead of
            # ending after the final score (tests/repro_min_game_end_cached.py).
            k += rule.live_state(d)
        w = self._wcache.get(k, _MISSING)
        if w is _MISSING:
            w = self._shifted(rule.window(d, self.loc), d)
            if len(self._wcache) > 20000:
                self._wcache.clear()
            self._wcache[k] = w
        return w

    def active_window(self, now: datetime) -> Window | None:
        """Highest-priority window covering now (ties: earliest in the file)."""
        today = now.astimezone(self.loc.tz).date()   # the local date, whatever zone `now` is in
        live = []
        for rule in self.rules:
            for d in (today, today - timedelta(days=1)):
                w = self._window(rule, d)
                if w and w.covers(now):
                    live.append(w)
        return min(live, key=_rank) if live else None

    def day_plan(self, d: date) -> Window | None:
        """The highest-priority window starting on date d. A day can have
        several separate windows (for example 06:00-sunrise and
        sunset-23:00); day_plans() lists them all."""
        ws = [w for r in self.rules if (w := self._window(r, d))]
        return min(ws, key=_rank) if ws else None

    def day_plans(self, d: date) -> list["Plan"]:
        """Every stretch of time the lights are on for windows that start on
        date d, in order, exactly as the scheduler will run them: where windows
        overlap, the higher priority wins and the other only fills the gaps."""
        ws = [w for dd in (d - timedelta(days=1), d, d + timedelta(days=1))
              for r in self.rules if (w := self._window(r, dd))]
        # Edges as real moments (UTC), so the two 01:30s of a fall-back night
        # stay distinct; shown in local time again below.
        utc = timezone.utc
        edges = sorted({t.astimezone(utc) for w in ws for t in (w.start, w.end)})
        plans: list[Plan] = []
        for a, b in zip(edges, edges[1:]):
            # active_window() picks candidate windows by the moment's own
            # date, so ask in local time: a UTC moment carries the UTC date,
            # which east of UTC is the day before (morning windows vanished).
            w = self.active_window((a + (b - a) / 2).astimezone(self.loc.tz))
            if not w:
                continue
            la, lb = a.astimezone(self.loc.tz), b.astimezone(self.loc.tz)
            if plans and plans[-1].window.key == w.key and ts(plans[-1].end) == ts(a):
                plans[-1].end = lb
            else:
                plans.append(Plan(w, la, lb))
        return [p for p in plans if p.window.start.date() == d]

    def next_change(self, now: datetime) -> datetime | None:
        """Next moment the scheduled window changes (ignores rotation steps)."""
        cur = self.active_window(now)
        cur_key = cur.key if cur else "off"
        edges = set()
        for i in range(-1, 9):
            d = now.date() + timedelta(days=i)
            for r in self.rules:
                w = self._window(r, d)
                if w:
                    edges.update(t for t in (w.start, w.end) if ts(t) > ts(now))
        for t in sorted(edges, key=ts):
            w = self.active_window(t)
            if (w.key if w else "off") != cur_key:
                return t
        return None


# ---------------------------------------------------------------- weather rules
WEATHER_TAGS = {"snow", "rain", "storm", "fog", "clear", "cloudy", "wind", "freezing"}


@dataclass
class WeatherRule:
    name: str
    tags: frozenset
    below_f: float | None
    above_f: float | None
    effects: list
    rotate_minutes: int
    priority: int
    order: int
    levels: dict
    nightly: bool = False
    rotate_each: tuple | None = None
    temperature: bool = False         # 4.19: show the temperature as a color (weatherlook.py)

    @property
    def effect_label(self) -> str:
        if len(self.effects) == 1:
            return self.effects[0].label
        return _rotation_label(self.effects, self.rotate_minutes, self.rotate_each, self.nightly)

    def pick(self, window_start: datetime, now: datetime):
        """(effect, step), like Rule.pick. Nightly: weather comes and goes, so
        each night simply takes the next pattern by date."""
        if len(self.effects) == 1:
            return self.effects[0], 0
        if self.nightly:
            day = window_start.date()
            return self.effects[day.toordinal() % len(self.effects)], f"n{day.isoformat()}"
        return _pick_timed(self.effects, self.rotate_minutes, self.rotate_each, window_start, now)

    @classmethod
    def from_config(cls, i: int, c: dict, effects: dict) -> "WeatherRule":
        if not isinstance(c, dict):
            raise ConfigError(f"Weather rule {i + 1} must be an object")
        name = _text(c.get("name", "") if c.get("name") is not None else "", f"Weather rule {i + 1}") or f"Weather {i + 1}"
        where = f"weather rule '{name}'"
        when = c.get("when", [])
        when = [when] if isinstance(when, str) else list(when)
        tags = {str(t).lower().strip() for t in when}
        bad = tags - WEATHER_TAGS
        if bad:
            raise ConfigError(f"{where}: unknown condition {sorted(bad)}; use {sorted(WEATHER_TAGS)}")
        below = float(c["below_f"]) if "below_f" in c else None
        above = float(c["above_f"]) if "above_f" in c else None
        if c.get("temperature_colors"):
            # 4.19: the temperature as a color, worked out at each reading
            from .weatherlook import temperature_effect
            return cls(name, frozenset(tags), below, above, [temperature_effect(None)], 0,
                       int(c.get("priority", DEFAULT_PRIORITY_WEATHER)), i, _levels(c, where), temperature=True)
        if not tags and below is None and above is None:
            raise ConfigError(f"{where}: give 'when' and/or below_f / above_f")
        effs = _effect_list(c, effects, where)
        return cls(name, frozenset(tags), below, above, effs, _rotate(c, len(effs), where),
                   int(c.get("priority", DEFAULT_PRIORITY_WEATHER)), i, _levels(c, where),
                   nightly=len(effs) > 1 and str(c.get("rotate", "")).lower() == "nightly",
                   rotate_each=_rotate_each(c, len(effs), where))

    def matches(self, tags: set, temp_f: float | None) -> bool:
        if self.temperature and temp_f is None:
            return False                  # no reading, no color to show
        if self.tags and not (self.tags & tags):
            return False
        if self.below_f is not None and (temp_f is None or temp_f > self.below_f):
            return False
        if self.above_f is not None and (temp_f is None or temp_f < self.above_f):
            return False
        return True


# ---------------------------------------------------------------- config
@dataclass
class Config:
    loc: Location
    effects: dict
    schedule: Schedule
    weather_rules: list
    weather: dict
    security: dict
    safety: dict
    devices: list[str]
    web_host: str
    web_port: int
    interval: int
    client_id: str
    client_secret: str
    ui_password: str | None
    webhook_token: str | None
    music: dict = field(default_factory=lambda: {"minutes": 60, "schedule": None, "shows": []})
    weather_alerts: dict = field(default_factory=lambda: {"enabled": False, "groups": [], "effect": "severe", "turn_on": False})
    zones: list = field(default_factory=list)          # House map zones: [{"name", "start", "end"}]
    total_bulbs: int | None = None                     # House map address space, when set there
    celebrate: dict = field(default_factory=dict)      # team key -> score celebration settings (3.16)
    automations: list = field(default_factory=list)   # 4.11: When/If/Then (automations.py)
    countdowns: list = field(default_factory=list)    # 4.41: countdowns (countdown.py)
    watch: dict = field(default_factory=dict)          # 4.11: teams automations follow, celebrations off or not
    gamma: float | None = None
    people: list = field(default_factory=list)          # 4.18: who's home (presence.py)
    fade_seconds: int = 0                               # 4.19: fades between the schedule's patterns (transitions.py)
    paused: dict | None = None                         # 4.16.6: {"since": iso}: this app leaves the lights alone


class _MusicShow:
    """Stands in for a pattern in a show night: during a show the lights are
    run by the Trimlight app's music mode, not by a pattern from here."""
    label = "Music show"
    kind = "music"
    payload: dict = {}


MUSIC_MAX_MINUTES = 6 * 60


def build_music(raw: dict, loc) -> dict:
    """The [music] settings: show length for the button, and show nights
    (when this app steps aside so the controller's music mode can run)."""
    mc = raw.get("music") or {}
    if not isinstance(mc, dict):
        raise ConfigError("Music settings are damaged.")
    try:
        minutes = int(mc.get("minutes", 60))
    except (TypeError, ValueError):
        raise ConfigError("Music show length must be a whole number of minutes.") from None
    if not 5 <= minutes <= MUSIC_MAX_MINUTES:
        raise ConfigError(f"Music show length must be 5 to {MUSIC_MAX_MINUTES} minutes.")
    shows_c = mc.get("shows") or []
    if not isinstance(shows_c, list) or len(shows_c) > 50:
        raise ConfigError("Up to 50 show nights can be set.")
    token = {"__music__": _MusicShow()}
    shows = []
    for i, c in enumerate(shows_c):
        if not isinstance(c, dict):
            raise ConfigError("A show night is damaged.")
        name = str(c.get("name") or f"Show night {i + 1}").strip()[:60]
        rule = Rule.from_config(i, {**c, "name": name, "effect": "__music__"}, token)
        rule.name = name
        shows.append(rule)
    names = [r.name for r in shows]
    if len(names) != len(set(names)):
        raise ConfigError("Two show nights have the same name. Give each one its own name.")
    return {"minutes": minutes, "schedule": Schedule(shows, loc) if shows else None,
            "shows": [{"name": r.name} for r in shows]}


def _load_dotenv(path: Path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class SetupNeeded(ConfigError):
    """Settings are valid so far but something essential isn't filled in."""


CELEBRATE_POINTS = {"nfl": 3, "mlb": 1, "nhl": 1, "nba": 3,
                    # 4.24: football as the NFL, basketball as the NBA (3-pointers), hockey every goal
                    "wnba": 3, "cfb": 3, "mcbb": 3, "wcbb": 3, "mchk": 1, "wchk": 1}


def celebrate_points(league: str) -> int:
    """The score that counts as a celebration (4.44: every goal in soccer;
    a shootout isn't in the score, so its kicks are never celebrated)."""
    return CELEBRATE_POINTS.get(league, 1)


def _celebrations(gd, effects: dict) -> dict:
    """Score celebrations (3.16): team key -> {"name", "league", "team",
    "effect", "seconds", "min_points"} for teams with celebrations on."""
    from .gameday import GameDayError, celebrations_on, check_team, team_key
    # 4.3.5: their own switch, apart from game-night colors.
    if not isinstance(gd, dict) or not isinstance(gd.get("teams"), list):
        return {}
    party = celebrations_on(gd)       # 4.21: lights for a win don't need score celebrations on
    try:
        seconds = int(gd.get("celebrate_seconds", 15))
    except (TypeError, ValueError):
        raise ConfigError("Celebration length must be a whole number of seconds.") from None
    if not 5 <= seconds <= 120:
        raise ConfigError("Celebrations last 5 to 120 seconds.")
    out = {}
    for t in gd["teams"]:
        # 4.21: a team with lights for a win is followed too, even without score celebrations
        if not isinstance(t, dict) or not ((t.get("celebrate") and party) or t.get("win_effect")):
            continue
        try:
            c = check_team(t)
        except GameDayError as e:
            raise ConfigError(str(e)) from None
        win = None
        if t.get("win_effect"):
            if t["win_effect"] not in effects:
                raise ConfigError(f"{c['name']}: the pattern for a win is gone; choose another.")
            wm = t.get("win_minutes", 30)
            if isinstance(wm, bool) or not isinstance(wm, int) or not 5 <= wm <= 240:
                raise ConfigError(f"{c['name']}: a win shows 5 to 240 minutes.")
            win = {"win_effect": t["win_effect"], "win_minutes": wm}
        if not (t.get("celebrate") and party):
            out[team_key(c["league"], c["team"])] = {**c, "effect": None, "seconds": 0, "min_points": 1,
                                                     "only_when_on": bool(gd.get("celebrate_only_when_on", True)),
                                                     "sound": None, "automation_only": True, **win}
            continue
        own = t.get("seconds")
        if own is not None and (isinstance(own, bool) or not isinstance(own, int) or not 5 <= own <= 120):
            raise ConfigError(f"{c['name']}: its own celebration lasts 5 to 120 seconds.")
        eff = t.get("effect")
        if eff not in effects:
            # Review #5 (4.3.6): with game-day lights off, _game_rules doesn't
            # look, so a team whose pattern is gone would silently never celebrate.
            raise ConfigError(f"Game day '{c['name']}': choose a pattern for its celebrations.")
        mp = t.get("min_points", celebrate_points(c["league"]))
        if not isinstance(mp, int) or isinstance(mp, bool) or not 1 <= mp <= 10:
            raise ConfigError(f"{c['name']}: celebrate scores of 1 to 10 points or more.")
        snd = t.get("sound")
        if snd is not None:
            # 4.9: a clip of a sound file played when they score (sound.py)
            from .sound import CLIP_MAX, START_MAX
            ok = isinstance(snd, dict) and all(isinstance(snd.get(k), (int, float)) and not isinstance(snd.get(k), bool)
                                                for k in ("start", "seconds"))
            if not ok or not 0 <= snd["start"] <= START_MAX or not 1 <= snd["seconds"] <= CLIP_MAX \
                    or snd.get("kind") not in ("mp3", "wav") or not isinstance(snd.get("name", ""), str) \
                    or len(snd.get("name", "")) > 120:
                raise ConfigError(f"{c['name']}: a celebration sound plays from a start in the file for 1 to {CLIP_MAX} seconds.")
            snd = {"start": float(snd["start"]), "seconds": float(snd["seconds"]), "kind": snd["kind"],
                   "on": snd.get("on", True) is not False, "name": snd.get("name", "")}
        out[team_key(c["league"], c["team"])] = {**c, "effect": eff, "seconds": own or seconds, "min_points": mp,
                                                 "only_when_on": bool(gd.get("celebrate_only_when_on", True)),
                                                 "sound": snd, **(win or {})}
    return out


GAME_MINUTES = (0, 120)        # 4.25: "before" and "after" a game, in minutes


def _game_watch(gd) -> dict:
    """4.25: game-time teams the scoreboard follows, to hear when the game ends."""
    from .gameday import GameDayError, check_team, team_key
    if not isinstance(gd, dict) or not gd.get("enabled") or not isinstance(gd.get("teams"), list):
        return {}
    out = {}
    for t in gd["teams"]:
        if not isinstance(t, dict) or t.get("during", "game") != "game":
            continue
        try:
            c = check_team(t)
        except GameDayError:
            continue
        out[team_key(c["league"], c["team"])] = {**c, "effect": None, "seconds": 0, "min_points": 1,
                                                 "only_when_on": False, "sound": None, "automation_only": True}
    return out


def game_time_settings(t: dict, name: str) -> dict | None:
    """4.25: a team's game-time settings, or None for game-night lights (the
    evening, as before 4.25). 4.28: a team without a choice gets game time,
    15 minutes before the start to 15 after the end; "All evening" is kept
    only when chosen."""
    during = t.get("during", "game")
    if during not in ("evening", "game"):
        raise ConfigError(f"Game day '{name}': lights are on during the game or all evening.")
    if during == "evening":
        return None
    out = {}
    for k, dflt in (("before", 15), ("after", 15)):
        v = t.get(k, dflt)
        if isinstance(v, bool) or not isinstance(v, int) or not GAME_MINUTES[0] <= v <= GAME_MINUTES[1]:
            raise ConfigError(f"Game day '{name}': minutes {k} the game are 0 to {GAME_MINUTES[1]}.")
        out[k] = v
    out["daytime"] = bool(t.get("daytime", False))
    return out


def _game_rules(gd, effects: dict, order0: int, gamedates: dict, taken_names=(), loc=None, gamestarts=None) -> list:
    """Game-day lights (gameday.py): one rule per team, running only on its
    game dates, above seasonal rules. 4.25: game-time lights instead run from
    a little before the game starts until a little after it ends (one rule per
    start time), ending early when the scoreboard says the game is over."""
    from .gameday import PRIORITY, GameDayError, check_team, game_max_minutes, league_info, team_key
    if gd is None:
        return []
    if not isinstance(gd, dict) or not isinstance(gd.get("teams", []), list):
        raise ConfigError("Game-day settings must be an object with a list of teams.")
    if not gd.get("enabled") or not gd.get("teams"):
        return []
    if len(gd["teams"]) > 6:
        raise ConfigError("Game-day lights can follow up to 6 teams.")
    out, used = [], set(taken_names)

    def unique(name):
        base, k = name, 2
        while name in used:
            name, k = f"{base} {k}", k + 1
        used.add(name)
        return name

    for i, t in enumerate(gd["teams"]):
        try:
            c = check_team(t)
        except GameDayError as e:
            raise ConfigError(str(e)) from None
        eff = t.get("effect")
        if eff not in effects:
            raise ConfigError(f"Game day '{c['name']}': choose a pattern.")
        ask = t.get("ask", False)                          # 4.45.10
        if not isinstance(ask, bool):
            raise ConfigError(f"Game day '{c['name']}': \"Ask me first\" is on or off (true or false).")
        # Unique names whatever the teams are called (two "PHI" teams, or a
        # rule of your own named the same), 3.15.1.
        name = f"{c['name']} game day"
        if name in used:
            name = f"{c['name']} ({league_info(c['league'])[1]}) game day"
        key = team_key(c["league"], c["team"])
        dates = set(gamedates.get(key, ()))
        gt = game_time_settings(t, c["name"])
        if gt is None:
            r = Rule(name=unique(name), on=TimeExpr.parse(t.get("on") or "sunset"),
                     off=TimeExpr.parse(t.get("off") or "23:00"), effects=[effects[eff]], priority=PRIORITY,
                     order=order0 + i, only_dates=frozenset(dates))
            if ask:
                r.ask_key, r.ask_name = key, c["name"]
            out.append(r)
            continue
        # 4.25: game time. Dates grouped by the window they get, one rule each.
        starts = (gamestarts or {}).get(key, {})
        groups: dict = {}
        for d in sorted(dates):
            hm = starts.get(d)
            if not hm:
                continue                                   # time not known yet: no lights rather than a guess
            h, m = (int(x) for x in hm.split(":"))
            on_min = h * 60 + m - gt["before"]
            off_min = h * 60 + m + game_max_minutes(c["league"]) + gt["after"]
            on = f"{(on_min // 60) % 24:02d}:{on_min % 60:02d}"
            if not gt["daytime"] and loc is not None:
                # a day game lights up only once it's dark: from sunset, if it's still on
                sun = TimeExpr.parse("sunset").resolve(d, loc)
                if sun is not None and sun.hour * 60 + sun.minute >= off_min - gt["after"]:
                    continue                               # over before dark
                if sun is not None and sun.hour * 60 + sun.minute > on_min:
                    on = "sunset"
            off = f"{(off_min // 60) % 24:02d}:{off_min % 60:02d}"
            groups.setdefault((on, off), set()).add(d)
        for (on, off), ds in sorted(groups.items()):
            label = on if on == "sunset" else f"{int(on[:2]) % 12 or 12}:{on[3:]} {'AM' if int(on[:2]) < 12 else 'PM'}"
            r = Rule(name=unique(f"{c['name']} game time ({label})"), on=TimeExpr.parse(on), off=TimeExpr.parse(off),
                     effects=[effects[eff]], priority=PRIORITY, order=order0 + i, only_dates=frozenset(ds))
            r.game_key, r.game_after = key, gt["after"]
            if ask:
                r.ask_key, r.ask_name = key, c["name"]
            out.append(r)
    return out


def _holiday_rules(hc, effects: dict, order0: int, country_dates, taken_names=()) -> list:
    """Holiday lights (holidays.py, 3.19): a rule per picked holiday that
    runs only on its nights, whatever the year, above seasonal rules; and
    one for another country's public holidays, just below them."""
    from .holidays import (COUNTRY_PRIORITY, HOLIDAY_PRIORITY, SEASON_PRIORITY, DateSet, HolidayError, HolidayNights,
                           check_entry, is_season)
    if hc is None:
        return []
    if not isinstance(hc, dict) or not isinstance(hc.get("list", []), list):
        raise ConfigError("Holiday settings must be an object with a list of holidays.")
    if not hc.get("enabled"):
        return []
    if len(hc.get("list", [])) > 40:
        raise ConfigError("Up to 40 holidays.")
    out, used, keys = [], set(taken_names), set()

    def make(name, e, nights, priority, label):
        n, k = name, 2
        if n in used:
            n = f"{name} (holiday)"
        while n in used:                       # a rule of yours named that too (3.19.1)
            n, k = f"{name} (holiday {k})", k + 1
        used.add(n)
        c = {"name": n, "on": e["on"], "off": e["off"], "effect": e["effects"], "priority": priority}
        if len(e["effects"]) > 1:
            c["rotate_minutes"] = e["rotate"]
        try:
            r = Rule.from_config(order0 + len(out), c, effects)
        except ConfigError as err:
            raise ConfigError(f"{name}: {err}") from None
        r.only_dates, r.holiday = nights, label
        out.append(r)

    for i, raw_e in enumerate(hc.get("list", [])):
        try:
            e = check_entry(raw_e, effects, f"Holiday {i + 1}")
        except HolidayError as err:
            raise ConfigError(str(err)) from None
        if e["key"] in keys:
            raise ConfigError(f"{e['name']} is on the holiday list twice.")
        keys.add(e["key"])
        make(e["name"], e, HolidayNights(e["key"], e["before"], e["after"], e["moved"]),
             SEASON_PRIORITY if is_season(e["key"]) else HOLIDAY_PRIORITY, e["name"])
        out[-1].season = is_season(e["key"])
    cc = hc.get("country")
    if cc:
        if not isinstance(cc, dict) or not re.fullmatch(r"[A-Z]{2}", str(cc.get("code", ""))):
            raise ConfigError("Public holidays: choose a country (a 2-letter code like CA).")
        effs = cc.get("effects")
        if not isinstance(effs, list) or not 1 <= len(effs) <= 6 or not all(k in effects for k in effs):
            raise ConfigError("Public holidays: choose 1 to 6 of your patterns.")
        e = {"effects": effs, "on": str(cc.get("on") or "sunset"), "off": str(cc.get("off") or "23:00"),
             "rotate": int(cc.get("rotate") or 15)}
        make(f"Public holidays ({cc['code']})", e, DateSet((country_dates or {}).get(cc["code"], ())),
             COUNTRY_PRIORITY, f"Public holiday ({cc['code']})")
    return out


def _personal_rules(pc, effects: dict, order0: int, taken_names=()) -> list:
    """Birthdays, anniversaries and other dates of yours (4.18): a rule each
    that runs only on its night (and the days around it you choose), every
    year, above holidays."""
    from .holidays import MAX_PERSONAL, PERSONAL_PRIORITY, HolidayError, YearlyNights, check_personal, personal_label
    if pc is None:
        return []
    if not isinstance(pc, dict) or not isinstance(pc.get("list", []), list):
        raise ConfigError("Your dates must be an object with a list.")
    if len(pc.get("list", [])) > MAX_PERSONAL:
        raise ConfigError(f"Up to {MAX_PERSONAL} dates of your own.")
    out, used = [], set(taken_names)
    for i, raw_e in enumerate(pc.get("list", [])):
        try:
            e = check_personal(raw_e, effects, f"Date {i + 1}")
        except HolidayError as err:
            raise ConfigError(str(err)) from None
        if not e["enabled"] or pc.get("enabled") is False:
            continue
        label = personal_label(e)
        n, k = label, 2
        while n in used:
            n, k = f"{label} ({k})", k + 1
        used.add(n)
        c = {"name": n, "on": e["on"], "off": e["off"], "effect": e["effects"], "priority": PERSONAL_PRIORITY}
        if len(e["effects"]) > 1:
            c["rotate_minutes"] = e["rotate"]
        try:
            r = Rule.from_config(order0 + len(out), c, effects)
        except ConfigError as err:
            raise ConfigError(f"{label}: {err}") from None
        r.only_dates, r.holiday = YearlyNights(e["m"], e["d"], e["before"], e["after"], e.get("year")), label
        r.personal = True
        out.append(r)
    return out


CALENDAR_PRIORITY = 230    # 4.31: an event you put in the calendar beats birthdays and holidays; game days still win


def find_look(look: str, effects: dict):
    """4.31: the pattern a calendar event names, by its name (any case) or key; None if none."""
    want = " ".join(str(look or "").split()).lower()
    if not want:
        return None
    for k, e in effects.items():
        if want in (k.lower(), str(e.label or "").strip().lower()):
            return k
    return None


def calendar_settings(cc) -> dict:
    """4.31: the calendar's settings, checked (the address itself is a secret)."""
    from .calfeed import KEYWORD_RE
    if cc is None:
        cc = {}
    if not isinstance(cc, dict):
        raise ConfigError("Calendar settings must be an object.")
    kw = " ".join(str(cc.get("keyword") or "Lights").split())
    if not KEYWORD_RE.fullmatch(kw):
        raise ConfigError("The calendar word is 1 to 20 letters, like Lights.")
    out = {"enabled": bool(cc.get("enabled", False)), "keyword": kw,
           "allday_on": str(cc.get("allday_on") or "sunset"), "allday_off": str(cc.get("allday_off") or "23:00"),
           "birthdays": cc.get("birthdays") is True}           # 4.41: birthdays and anniversaries light up too
    for k in ("allday_on", "allday_off"):
        try:
            TimeExpr.parse(out[k])
        except (ConfigError, ValueError):
            raise ConfigError(f"All-day events: '{out[k]}' isn't a time like 17:30, sunset or sunset-30.") from None
    return out


def _calendar_rules(cc, events, effects: dict, order0: int, taken_names=()) -> list:
    """4.31: a rule for each event in the calendar that names one of your
    patterns, on its date only."""
    c = calendar_settings(cc)
    if not c["enabled"]:
        return []
    out, used = [], set(taken_names)
    for e in events or []:
        key = find_look(e.get("look"), effects)
        if key is None:
            continue
        try:
            d = date.fromisoformat(e["date"])
        except (KeyError, TypeError, ValueError):
            continue
        label = f"Calendar: {effects[key].label}"
        n, k = f"{label} ({d.strftime('%b')} {d.day})", 2
        while n in used:
            n, k = f"{label} ({d.strftime('%b')} {d.day}, {k})", k + 1
        used.add(n)
        on, off = (c["allday_on"], c["allday_off"]) if e.get("allday") else (e.get("start"), e.get("end"))
        try:
            r = Rule.from_config(order0 + len(out), {"name": n, "on": on, "off": off, "effect": key, "priority": CALENDAR_PRIORITY}, effects)
        except ConfigError:
            continue                    # (an odd event never stops the schedule)
        r.only_dates, r.holiday = frozenset({d}), label
        r.calendar = True
        out.append(r)
    return out


def _fade_check(raw) -> int:
    from .transitions import check
    return check(raw)


def build_config(raw: dict, secrets: dict, need_secrets: bool = True, gamedates: dict | None = None,
                 country_dates: dict | None = None, gamestarts: dict | None = None, calevents: list | None = None) -> Config:
    """raw: the settings document (same shape as config.toml).
    secrets: client_id, client_secret, ui_password, webhook_token."""
    loc_c = raw.get("location", {})
    for part in ("location", "effects", "weather", "security", "service", "safety"):
        if raw.get(part) is not None and not isinstance(raw[part], dict):     # 4.45.23: was an error page, not a message
            raise ConfigError(f"The {part} settings must be an object.")
    for part in ("rules", "weather_rules"):
        if raw.get(part) is not None and not isinstance(raw[part], list):
            raise ConfigError(f"The {part.replace('_', ' ')} must be a list.")
    loc_c = loc_c or {}
    try:
        lat, lon = float(loc_c.get("latitude", 0)), float(loc_c.get("longitude", 0))
    except (TypeError, ValueError):
        raise ConfigError("Latitude and longitude must be numbers.") from None
    if lat == 0 and lon == 0:
        raise SetupNeeded("Set your location in Setup › Location & time.")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ConfigError("Latitude must be -90..90 and longitude -180..180.")
    tzname = loc_c.get("timezone", "America/New_York")
    dst_mode = str(loc_c.get("dst_mode", "auto")).lower()
    if dst_mode not in ("auto", "on", "off"):
        raise ConfigError("Daylight saving mode must be auto, on or off.")
    try:
        tz = make_tz(tzname, dst_mode)
    except (ZoneInfoNotFoundError, ValueError):
        raise ConfigError(f"Unknown time zone '{tzname}'. On Windows run: pip install tzdata") from None
    loc = Location(lat, lon, tz, tzname, dst_mode)

    eff_c = raw.get("effects", {})
    if not eff_c:
        raise SetupNeeded("Create at least one pattern.")
    gamma = color_gamma(raw)
    for k in eff_c:
        _pattern_key(k)
    effects = {k: Effect.from_config(k, v, gamma) for k, v in eff_c.items()}
    link_splits(effects)

    favs = raw.get("favorites", [])
    if not isinstance(favs, list) or len(favs) > 6 or not all(isinstance(k, str) for k in favs):
        raise ConfigError("Favorites must be a list of up to 6 pattern names.")
    rules = [Rule.from_config(i, r, effects) for i, r in enumerate(raw.get("rules", []))]
    rules += _game_rules(raw.get("gameday"), effects, len(rules), gamedates or {}, [r.name for r in rules],
                         loc=loc, gamestarts=gamestarts)
    rules += _holiday_rules(raw.get("holidays"), effects, len(rules), country_dates, [r.name for r in rules])
    rules += _personal_rules(raw.get("dates"), effects, len(rules), [r.name for r in rules])
    rules += _calendar_rules(raw.get("calendar"), calevents, effects, len(rules), [r.name for r in rules])   # 4.31
    names = [r.name for r in rules]
    if len(names) != len(set(names)):
        raise ConfigError("Two schedule rules have the same name. Give each one its own name.")
    wrules = [WeatherRule.from_config(i, r, effects) for i, r in enumerate(raw.get("weather_rules", []))]

    wc = raw.get("weather", {})
    use = str(wc.get("use", "either")).lower()
    if use not in ("observed", "forecast", "either"):
        raise ConfigError("Weather 'use' must be observed, forecast or either")
    weather = {"enabled": bool(wc.get("enabled", bool(wrules))) and bool(wrules), "use": use,
               "check_minutes": max(5, min(1440, int(wc.get("check_minutes", 15)))),
               "contact": str(wc.get("contact", "")).strip()}

    sc = raw.get("security", {})
    sec_eff = sc.get("effect") or None
    if sec_eff is not None and sec_eff not in effects:
        raise ConfigError(f"Security flash pattern '{sec_eff}' doesn't exist")
    security = {"effect": sec_eff, "minutes": max(1, min(240, int(sc.get("minutes", 5))))}
    us = raw.get("usage") or {}
    if not isinstance(us, dict):
        raise ConfigError("Usage settings must be an object.")
    for k, hi, what in (("watts", 5000, "Watts"), ("rate", 5, "Price per kWh"),
                        ("bulbs", 10000, "Bulbs"), ("watts_per_bulb", 5, "Watts for one bulb")):   # 4.21: energy estimates
        v = us.get(k)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= hi):
            raise ConfigError(f"{what} must be a number from 0 to {hi}.")
    pz = raw.get("paused")
    if pz is not None and not (isinstance(pz, dict) and isinstance(pz.get("since"), str) and len(pz["since"]) <= 40):
        raise ConfigError("The schedule pause must be {\"since\": \"date and time\"}.")
    aw = raw.get("away") or {}
    away = None
    if not isinstance(aw, dict):
        raise ConfigError("Away mode settings must be an object.")
    if aw.get("enabled"):
        try:
            until = date.fromisoformat(str(aw.get("until", "")))
        except ValueError:
            raise ConfigError("Away mode needs the date you're back, like 2026-12-28.") from None
        minutes = aw.get("minutes", 20)
        if not isinstance(minutes, int) or isinstance(minutes, bool) or not 5 <= minutes <= 60:
            raise ConfigError("Away mode shifts times by 5 to 60 minutes.")
        away = {"enabled": True, "until": until, "minutes": minutes, "seed": str(aw.get("seed") or "eaveluxos")[:64]}
    sf = raw.get("safety", {}) or {}
    from .safety import PAUSED
    safety = {"enabled": bool(sf.get("enabled", False)) and not PAUSED, "wanted": bool(sf.get("enabled", False)),
              "days": max(1, min(14, int(sf.get("days", 7))))}

    svc = raw.get("service") or {}
    # 4.45.23: what a backup or a hand-edited file could carry in, and the
    # app then couldn't start with (a port of -1, an address that isn't
    # text). The app's own pages never send these: it keeps its own.
    port = svc.get("web_port", 8787)
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ConfigError("The web port must be a whole number from 1 to 65535.")
    host = svc.get("web_host", "0.0.0.0")
    if not isinstance(host, str) or not re.fullmatch(r"[A-Za-z0-9.:\-]{0,253}", host):
        raise ConfigError("The address the app listens on must be an address like 0.0.0.0 or 127.0.0.1.")
    cid = (os.environ.get("TRIMLIGHT_CLIENT_ID") or secrets.get("client_id") or "").strip()
    secret = (os.environ.get("TRIMLIGHT_CLIENT_SECRET") or secrets.get("client_secret") or "").strip()
    if need_secrets and not (cid and secret):
        raise SetupNeeded("Enter your Trimlight Client ID and Client Secret on the Settings screen.")
    hook = (os.environ.get("TRIMLIGHT_WEBHOOK_TOKEN") or secrets.get("webhook_token") or "").strip() or None
    if hook and len(hook) < 16:
        raise ConfigError("The webhook token should be at least 16 characters.")

    from .triggers import build_alert_settings
    wx_alerts = build_alert_settings(raw, effects)
    mp = raw.get("map") or {}
    zones = [{"name": str(z.get("name", "")).strip(), "start": int(z["start"]), "end": int(z["end"]),
              **({"device": z["device"]} if isinstance(z.get("device"), str) else {})}
             for z in (mp.get("zones") or []) if isinstance(z, dict) and isinstance(z.get("start"), int) and isinstance(z.get("end"), int)]
    tb = mp.get("total_bulbs")
    total_bulbs = tb if isinstance(tb, int) and not isinstance(tb, bool) and 1 <= tb <= 10000 else None

    # 4.11: automations (When / If / Then), with the Game-day teams they may name
    from .automations import parse as _ap, watch_teams as _aw
    from .gameday import GameDayError as _GE, check_team as _ct, team_key as _tk
    gd_teams = set()
    for t in ((raw.get("gameday") or {}).get("teams") or []) if isinstance(raw.get("gameday"), dict) else []:
        try:
            ct = _ct(t)
            gd_teams.add(_tk(ct["league"], ct["team"]))
        except (_GE, TypeError, KeyError, AttributeError):
            pass
    from .presence import check_people as _cp
    people = _cp(raw.get("presence"))
    autos = _ap(raw.get("automations"), effects, gd_teams, people=people)
    from .countdown import check as _cd
    cds = _cd(raw.get("countdowns"))                   # 4.41
    return Config(
        loc=loc, effects=effects, schedule=Schedule(rules, loc, away), weather_rules=wrules,
        weather=weather, security=security, safety=safety,
        devices=[str(d) for d in svc.get("devices", [])],
        web_host=str(svc.get("web_host", "0.0.0.0")),
        web_port=int(svc.get("web_port", 8787)),
        # 4.45.23: no upper end; a huge number meant the schedule was looked at about never
        interval=max(5, min(300, int(svc.get("check_interval_seconds", 20)))),
        client_id=cid, client_secret=secret,
        ui_password=os.environ.get("TRIMLIGHT_UI_PASSWORD") or None,
        webhook_token=hook,
        music=build_music(raw, loc),
        weather_alerts=wx_alerts, zones=zones, total_bulbs=total_bulbs,
        celebrate=_celebrations(raw.get("gameday"), effects), gamma=gamma,
        automations=autos, countdowns=cds, watch={**_game_watch(raw.get("gameday")), **_aw(raw.get("gameday"), autos)}, paused=pz,
        people=people,
        fade_seconds=_fade_check(raw.get("transitions")),
    )


def read_toml(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path.name} has a syntax error: {e}") from None


def load_config(path: Path, need_secrets: bool = True) -> Config:
    """Legacy entry point: config.toml + .env."""
    _load_dotenv(path.parent / ".env")
    if not path.exists():
        raise ConfigError(f"No config at {path}.")
    return build_config(read_toml(path), {}, need_secrets)
