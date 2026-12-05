# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""What the lights showed each night (4.42), for the season recap.

A night runs noon to noon, so 11:00 PM and 1:00 AM are the same night. For
each night: each pattern shown and for how many minutes, whatever showed it
(the schedule, a choice by hand, a game, a celebration). Kept in nights.json
in the data folder, the last 400 nights; nothing else about the house. The
nights before this was kept are filled in from the schedule (server.recap).
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

KEEP_NIGHTS = 400
SAVE_EVERY = 600          # seconds between writes (and at quit)
MAX_STEP = 120            # seconds counted for one look at most (a sleeping computer isn't hours of light)


def night_of(now: datetime) -> date:
    """The night a moment belongs to: before noon is the night before."""
    return (now - timedelta(hours=12)).date()


class NightLog:
    def __init__(self, folder: Path):
        self.path = Path(folder) / "nights.json"
        self.lock = threading.Lock()
        self.nights = {}          # "2026-12-05": {"keys": {key: {"label", "minutes"}}}
        self.last = None          # (monotonic time, key, label) of the last look
        self.dirty_since = None
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("nights"), dict):
                self.nights = {k: v for k, v in raw["nights"].items()
                               if isinstance(k, str) and isinstance(v, dict) and isinstance(v.get("keys"), dict)}
        except (OSError, ValueError):
            pass

    def add(self, now: datetime, key: str | None, label: str | None, mono: float | None = None, cap: float = MAX_STEP):
        """Called every loop: key/label of what shows now (None: lights off).
        The time since the last call counts for what showed then."""
        mono = time.monotonic() if mono is None else mono
        with self.lock:
            prev, self.last = self.last, (mono, key, label)
            if prev is None or prev[1] is None:
                return
            secs = min(cap, max(0.0, mono - prev[0]))     # cap: a few loops (review: a long check interval undercounted)
            if not secs:
                return
            n = self.nights.setdefault(night_of(now).isoformat(), {"keys": {}})
            k = n["keys"].setdefault(prev[1], {"label": prev[2] or prev[1], "minutes": 0.0})
            k["minutes"] = round(k["minutes"] + secs / 60, 3)
            k["label"] = prev[2] or k["label"]
            if self.dirty_since is None:
                self.dirty_since = mono
        if mono - self.dirty_since >= SAVE_EVERY:
            self.save()

    def save(self):
        with self.lock:
            keep = sorted(self.nights)[-KEEP_NIGHTS:]
            self.nights = {k: self.nights[k] for k in keep}
            data = json.dumps({"version": 1, "nights": self.nights}, separators=(",", ":"))
            self.dirty_since = None
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(data, encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass

    def between(self, a: date, b: date) -> dict:
        """{night: {key: {"label", "minutes"}}} for nights a..b."""
        with self.lock:
            return {k: {kk: dict(vv) for kk, vv in v["keys"].items()} for k, v in self.nights.items()
                    if a.isoformat() <= k <= b.isoformat()}

    def first(self) -> str | None:
        with self.lock:
            return min(self.nights) if self.nights else None
