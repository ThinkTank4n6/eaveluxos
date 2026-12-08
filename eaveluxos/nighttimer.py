# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""The controller's own two daily timers, over the home network (4.45).

The backup timer (safety.py) wrote calendar timers through Trimlight's cloud
and has been paused since 4.3.9: every "can't read the controller" (12006)
came within minutes of such a write. A safer net uses the controller's two
DAILY timers, set over the home network, repeating every day: if this
computer stops, the controller keeps turning the lights on and off each
night with the last plan it was given.

4.45 writes nothing. The message that sets a daily timer (0x13, seen once in
November: "number, the same seven bytes, then the date") hasn't been
captured byte for byte, and nothing is ever sent from a guess. So this
module only:
- plans what the two timers would hold tonight (plan_daily), from the
  nights safety.plan works out, using patterns already saved on the
  controller (a timer can only show a saved pattern);
- compares that with what the controller holds (changes);
- and watches for the controller's own timers being on while this app runs
  the schedule (TimerWatch). Then both run the lights, and in Timer mode
  the controller's would turn them on, or off, on its own: one way lights
  came back on late at night (4.29.1).

4.45.1: a daily timer can run past midnight (a 4.45.0 owner's controller,
Dec 8, read: 22:01 to 05:00 every day), so when writing comes, a plan
needn't stop at 11:59 PM as safety.plan's calendar entries do.
"""
import logging
import threading
import time

log = logging.getLogger("eaveluxos.nighttimer")

SLOTS = 2                   # the controller has two daily timers
EVERY_DAY = 1               # repetition: lanlink.REPEAT[1] == "every day"
EVERY = 12 * 3600           # the watch reads each controller this often
FIRST = 120                 # ... and first this long after starting
RETRY = 30 * 60


def _hm(x) -> str:
    return f"{x[0]:02d}:{x[1]:02d}"


def _minutes(e) -> int:
    return (e["end"][0] * 60 + e["end"][1]) - (e["start"][0] * 60 + e["start"][1])


def find_saved(eff, patterns: list):
    """The controller's saved pattern a night's pattern is, or None: a
    pattern of the controller's own by its number or name, else one with the
    same name (as the backup timer matches, safety.py). patterns: [{"id",
    "name"}] as read over the home network."""
    byname, byid = {}, {}
    for p in patterns or []:
        if isinstance(p, dict) and isinstance(p.get("id"), int):
            byid[p["id"]] = p
            nm = str(p.get("name") or "").strip().lower()
            if nm:
                byname.setdefault(nm, p)
    if eff is None:
        return None
    if getattr(eff, "kind", None) == "saved":
        if getattr(eff, "saved_name", None):
            return byname.get(str(eff.saved_name).strip().lower())
        return byid.get(getattr(eff, "saved_id", None))
    return byname.get(str(getattr(eff, "label", "") or "").strip().lower())


def plan_daily(entries: list, slots: dict, patterns: list, day) -> dict:
    """What the two daily timers would hold for `day`: {"timers": [two
    dicts], "skipped": [...], "left_out": [...]}. entries and slots as
    safety.plan returns them (for one controller). Only that day's entries
    count; with more than two stretches the two longest are kept. A stretch
    whose pattern isn't saved on the controller can't be a timer: it's
    skipped and named. A slot with nothing to hold is off."""
    today = [e for e in entries or [] if (e.get("month"), e.get("day")) == (day.month, day.day)]
    usable, skipped = [], []
    for e in today:
        eff = (slots.get(e.get("slot")) or (None,))[0]
        p = find_saved(eff, patterns)
        if p is None:
            name = e.get("label") or "a pattern"
            if name not in skipped:
                skipped.append(name)
            continue
        usable.append((e, p))
    keep = sorted(usable, key=lambda ep: -_minutes(ep[0]))[:SLOTS]
    left_out = [f"{e['label']} {_hm(e['start'])}–{_hm(e['end'])}"
                for e, _ in usable if (e, _) not in keep]
    keep.sort(key=lambda ep: ep[0]["start"])
    timers = [{"id": i, "enable": True, "effectId": p["id"], "pattern": p.get("name"), "repetition": EVERY_DAY,
               "start": _hm(e["start"]), "end": _hm(e["end"]), "rule": e.get("rule")}
              for i, (e, p) in enumerate(keep)]
    while len(timers) < SLOTS:
        timers.append({"id": len(timers), "enable": False})
    return {"timers": timers, "skipped": skipped, "left_out": left_out}


def own_timers_on(daily) -> list:
    """The controller's daily timers that are on (read over the home network)."""
    return [t for t in daily or [] if isinstance(t, dict) and t.get("enable")]


def changes(current, planned) -> list:
    """What writing the plan would change, in words, slot by slot. An empty
    list: the controller already holds the plan. current None: unknown."""
    if current is None:
        return ["The controller's timers couldn't be read."]
    out = []
    for i, want in enumerate(planned):
        have = current[i] if i < len(current) and isinstance(current[i], dict) else {}
        n = i + 1
        if not want.get("enable"):
            if have.get("enable"):
                out.append(f"Timer {n}: turn off")
            continue
        same = (have.get("enable") and have.get("effectId") == want["effectId"] and have.get("start") == want["start"]
                and have.get("end") == want["end"] and have.get("repetition") == want["repetition"])
        if not same:
            out.append(f"Timer {n}: {want['pattern']} {want['start']}–{want['end']}, every day")
    return out


class TimerWatch:
    """Reads each controller's daily timers twice a day (read only) and says
    when they're on while this app runs the schedule. check(): a callable
    that does the reads and returns {device: result}; kept as .last."""
    def __init__(self, check, now=time.time):
        self.check, self.now = check, now
        self.last: dict = {}
        self.at = None
        self.error = None
        self.stop = threading.Event()
        self.thread = None
        self.kick = threading.Event()
        self.busy = threading.Lock()        # review #2: "Read them now" and the watch, one at a time

    def run_once(self):
        with self.busy:
            return self._run()

    def _run(self):
        try:
            got = self.check()
            self.last, self.at, self.error = (got or {}), self.now(), None
        except Exception as e:                  # never stops the watch
            self.error = str(e) or type(e).__name__
            log.debug("Controller timer check failed: %s", e)
        return self.last

    def start(self):
        if self.thread is None:
            self.thread = threading.Thread(target=self._loop, daemon=True, name="timer-watch")
            self.thread.start()

    def _loop(self):
        if self.stop.wait(FIRST):
            return
        while not self.stop.is_set():
            self.run_once()
            self.kick.clear()
            self.kick.wait(RETRY if self.error else EVERY)
