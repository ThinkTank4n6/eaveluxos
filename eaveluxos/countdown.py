# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Countdowns (4.41): the lights build up to a moment, then celebrate it.

A countdown (Schedule › Special days › Countdowns) has a moment: midnight on
New Year's Eve, every year, or a date and time of yours. Before it:

    build-up      the last minutes (5 to 60): every 30 seconds a step, the
                  colors chasing faster and brighter, warming through them
    final seconds the last 10, one color a second (over the home network;
                  through Trimlight's cloud the last step holds instead)
    the moment    a celebration in many colors for some minutes (Firework
                  over the home network), then back to the schedule

Each step is a flash of its own (the flash machinery hands everything back
afterwards). The moments are on internet time (clocksync, 4.39), so the
house reaches midnight with the TV. A countdown runs whatever the schedule
says (the lights come on for it) but not over a security flash or a music
show the controller runs itself.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from datetime import date, datetime, timedelta

from .catalog import mode_index
from .schedule import ConfigError, Effect, _hex_to_int, add_real, gamma_correct, ts

log = logging.getLogger("eaveluxos.countdown")

MAX_COUNTDOWNS = 12
STEP = 30                       # seconds a build-up step lasts
FINAL = 10                      # the last seconds, one color each
BUILD_CHOICES = (5, 10, 15, 30, 60)
CELEBRATE_CHOICES = (5, 10, 15, 30, 60)
NEW_YEAR_COLORS = ["#FFD700", "#FFFFFF", "#C0C0C0"]
CELEBRATE_COLORS = ["#FF0000", "#00FF00", "#0050FF", "#FFD700", "#B000FF", "#FFFFFF"]
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")


def check(raw) -> list[dict]:
    """The settings' "countdowns" list, checked (ConfigError otherwise)."""
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > MAX_COUNTDOWNS:
        raise ConfigError(f"Up to {MAX_COUNTDOWNS} countdowns.")
    out, ids = [], set()
    for n, c in enumerate(raw, 1):
        if not isinstance(c, dict):
            raise ConfigError(f"Countdown {n} isn't readable.")
        name = " ".join(str(c.get("name") or "").split())[:40]
        where = f"Countdown “{name or n}”"
        cid = str(c.get("id") or "")
        if not 1 <= len(cid) <= 40 or cid in ids:
            raise ConfigError(f"{where}: its id is missing or used twice.")
        ids.add(cid)
        at = c.get("at")
        if at != "new_year":
            try:
                datetime.strptime(str(at), "%Y-%m-%dT%H:%M")
            except ValueError:
                raise ConfigError(f"{where}: choose a date and time.") from None
        cols = c.get("colors") or NEW_YEAR_COLORS
        if not isinstance(cols, list) or not 1 <= len(cols) <= 6 or not all(isinstance(x, str) and _HEX.fullmatch(x) for x in cols):
            raise ConfigError(f"{where}: 1 to 6 colors like #FFD700.")
        b, cm = c.get("build", 10), c.get("celebrate", 15)
        if b not in BUILD_CHOICES or cm not in CELEBRATE_CHOICES:
            raise ConfigError(f"{where}: a build-up of 5 to 60 minutes and a celebration of 5 to 60.")
        out.append({"id": cid, "name": name or ("New Year's Eve" if at == "new_year" else "Countdown"), "at": at,
                    "colors": [x.upper() for x in cols], "build": b, "celebrate": cm,
                    "enabled": c.get("enabled", True) is not False})
    return out


def moment(c: dict, now: datetime) -> datetime | None:
    """The countdown's next moment (local time) that hasn't ended yet, or None."""
    tz = now.tzinfo
    if c["at"] == "new_year":
        for y in (now.year, now.year + 1):
            m = datetime(y, 1, 1, tzinfo=tz)
            if ts(m) + c["celebrate"] * 60 > ts(now):
                return m
        return None
    m = datetime.strptime(c["at"], "%Y-%m-%dT%H:%M").replace(tzinfo=tz)
    return m if ts(m) + c["celebrate"] * 60 > ts(now) else None


def _pixels(colors, each=1):
    return [{"index": i, "count": each, "color": c, "disable": False} for i, c in enumerate(colors)]


def step_effect(c: dict, phase: str, i: int, n: int, gamma=None) -> Effect:
    """The pattern for a step. phase: build (step i of n), final (second i,
    counting down to 1), celebrate."""
    def g(h):
        return gamma_correct(_hex_to_int(h), gamma)
    cols = [g(x) for x in c["colors"]]
    if phase == "build":
        f = (i + 1) / max(1, n)                       # 0..1 through the build-up
        rot = i % len(cols)
        seq = cols[rot:] + cols[:rot]
        payload = {"category": 1, "mode": mode_index("Chase forward"), "speed": int(40 + 210 * f),
                   "brightness": int(70 + 185 * f), "pixels": _pixels(seq, each=max(1, 6 - int(5 * f)))}
        label = f"{c['name']}: {max(1, round((n - i) * STEP / 60))} min to go"
    elif phase == "final":
        col = cols[i % len(cols)] if len(cols) > 1 else (cols[0] if i % 2 else g("#FFFFFF"))
        payload = {"category": 1, "mode": 0, "speed": 0, "brightness": 255, "pixels": _pixels([col])}
        label = f"{c['name']}: {i}"
    else:
        payload = {"category": 1, "mode": mode_index("Firework"), "speed": 200, "brightness": 255,
                   "pixels": _pixels([g(x) for x in CELEBRATE_COLORS], each=3)}
        label = f"{c['name']}!"
    return Effect("_countdown", label, "custom", payload=payload, quick=phase == "final")


def plan(c: dict, m: datetime, now: datetime):
    """(phase, step, steps, seconds left in the step) for now, or None when
    nothing should show. Steps are on the moment's grid, so a late start (the
    app started mid-countdown) joins at the right step."""
    left = ts(m) - ts(now)
    build_s = c["build"] * 60
    if left > build_s:
        return None
    if left > FINAL:
        n = build_s // STEP         # 4.45.41: one more, 20 seconds long (the lights were off for 17 of them)
        i = int((build_s - left) // STEP)
        return "build", i, n, min(STEP - (build_s - left) % STEP, left - FINAL)
    if left > 0:
        k = int(left) + (0 if left == int(left) else 1)       # 10..1
        return "final", k, FINAL, left - (k - 1)
    if -left < c["celebrate"] * 60:
        return "celebrate", 0, 1, c["celebrate"] * 60 + left
    return None


class Countdowns:
    """The runner. hooks: list() -> the checked countdowns; now() -> local
    time, on internet time; show(effect, seconds, label) -> bool, a flash;
    fast() -> whether one-second steps can go out (the home network); end(label)."""

    def __init__(self, hooks: dict):
        self.h = hooks
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.thread = None
        self.shown = {}           # countdown id: (moment, phase, step) last sent
        self.state = {}           # countdown id: what it does now, for the page

    def start(self):
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._loop, name="countdowns", daemon=True)
            self.thread.start()

    def _loop(self):
        while not self.stop.is_set():
            began = time.monotonic()
            try:
                wait = self.step() - (time.monotonic() - began)     # (sending takes time: an "on" about 3 seconds)
            except Exception:
                log.exception("Countdowns failed")
                wait = 5.0
            self.wake.wait(max(0.05, min(wait, 30.0)))
            self.wake.clear()

    def step(self, now: datetime | None = None) -> float:
        """Send what should show now; returns seconds until the next look."""
        now = now or self.h["now"]()
        soonest = 30.0
        for c in self.h["list"]():
            if not c["enabled"]:
                self.state.pop(c["id"], None)
                continue
            m = moment(c, now)
            if m is None:
                continue
            p = plan(c, m, now)
            self.state[c["id"]] = {"moment": m.isoformat(), "phase": p[0] if p else None}
            if p is None:
                soonest = min(soonest, max(0.05, ts(m) - ts(now) - c["build"] * 60))
                continue
            phase, i, n, rest = p
            if phase == "final" and not self.h["fast"]():
                key = (m.isoformat(), "hold")
                if self.shown.get(c["id"]) != key:      # the last build-up step holds to the moment
                    self.shown[c["id"]] = key
                    last = c["build"] * 60 // STEP
                    eff = step_effect(c, "build", last - 1, last, self.h.get("gamma", lambda: None)())
                    self.h["show"](eff, int(rest + 1) + FINAL, c["name"])
                soonest = min(soonest, rest)
                continue
            key = (m.isoformat(), phase, i)
            if self.shown.get(c["id"]) != key:
                self.shown[c["id"]] = key
                eff = step_effect(c, phase, i, n, self.h.get("gamma", lambda: None)())
                secs = int(rest + 0.999) + (2 if phase != "celebrate" else 0)   # a little overlap: no gap between steps
                self.h["show"](eff, max(5, secs) if phase != "final" else max(2, secs), c["name"])
            soonest = min(soonest, rest)
        return soonest

    def try_now(self, c: dict, sleep=time.sleep) -> dict:
        """The whole countdown in about 30 seconds (Try it): six build-up
        steps, the last 5 seconds, then 15 seconds of the celebration."""
        g = self.h.get("gamma", lambda: None)()
        label = f"{c['name']} (try)"

        def run():
            try:
                for i in range(6):
                    # (the last one longer: a color within 5 seconds of an "on" can undo it)
                    if not self.h["show"](step_effect(c, "build", i, 6, g), 6 if i < 5 else 12, label):
                        return
                    sleep(2 if i < 5 else 6)
                for k in range(5, 0, -1):
                    self.h["show"](step_effect(c, "final", k, FINAL, g), 5, label)
                    sleep(1)
                self.h["show"](step_effect(c, "celebrate", 0, 1, g), 15, label)
            except Exception:
                log.exception("Trying the countdown failed")
        threading.Thread(target=run, name="countdown-try", daemon=True).start()
        return {"ok": True, "seconds": 36}

    def preview(self, c: dict, now: datetime) -> dict:
        """What the page shows for a countdown."""
        m = moment(c, now)
        if m is None:
            return {"next": None}
        return {"next": m.isoformat(), "starts": (m - timedelta(minutes=c["build"])).isoformat(),
                "ends": add_real(m, timedelta(minutes=c["celebrate"])).isoformat(),
                "running": plan(c, m, now) is not None and c["enabled"]}
