# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Local mode (4.3): change the controller's saved patterns and ports over
the home network, the way the Trimlight Edge app does when it shows "Local",
with no writes through Trimlight's cloud.

Why: on Nov 13 and 15, 2026, pattern saves and deletes through the cloud
left its copy of the controller unreadable (12006) while the cloud's numbers
were out of step with the controller's, and a reset then lost the owner's
patterns. Over the home network the controller itself is read and written,
so there is no second copy to fall out of step.

How it stays safe
- The controller is read first (patterns and ports), and that is saved as a
  backup in controller-backups, like the backup timer's.
- One change at a time. The controller doesn't answer changes, so after each
  one it is read again and checked: the change is there exactly as sent,
  nothing else changed, and no two patterns share a number. At the first
  difference it stops, before the next change.
- A pattern is deleted only if the number still holds the pattern of that
  name.
- Only custom-color patterns (the Trimlight app's own kind) are written; the
  layout of built-in effect records hasn't been seen yet.
"""
import logging
import threading
import time
from datetime import datetime

from . import lanlink as L
from . import newer

log = logging.getLogger("eaveluxos.localmode")
GAP = 1.0                     # seconds for the controller to store a change before it's read back


class LocalError(Exception):
    """cut (4.43): the lanlink.ShortList behind it, if that's what it was."""
    def __init__(self, *a, cut=None):
        super().__init__(*a)
        self.cut = cut


# 4.3.9: on Nov 16 a read right after Back up now got no answer while the
# Trimlight app was likely open for its sync; the controller seems to answer
# one connection at a time.
ONE_AT_A_TIME = (" If the Trimlight Edge app is open on a phone or tablet, close it fully (the controller seems to "
                 "answer one connection at a time), wait a few seconds and try again.")
# 4.43 (Len, Dec 5): a list cut short by the controller itself. Closing the
# Trimlight app doesn't help with that one, so it gets its own advice.
# 4.43.1: and deleting patterns doesn't either (Len, Dec 6: always 5 short).
# 4.43.3: Len's "5 short" was newer firmware's 32-byte built-in effects, now
# read; this is for an answer that still can't be laid out.
CUT_SHORT = (" The controller's answer isn't laid out like any seen so far, twice. Nothing was changed, and deleting "
             "patterns doesn't help. Lightning and Snowflake can be set in the Trimlight Edge app's Pattern Library. "
             "A copy of what the controller sent is kept in the data folder (lan-unread-\u2026.bin); sending it to "
             "the EaveLuxOS project helps make controllers like this one readable.")


# 4.45.3 (issue #3): a controller whose pattern count is one more than the
# patterns it holds. Read in full, but nothing is changed on it: how its own
# firmware adds or deletes a pattern with its count off isn't known.
COUNT_OFF = ("This controller says it holds {said} patterns but holds {held}, so no patterns, effects or ports are changed "
             "on it over the home network (on and off, reading it and backing it up still work). Trimlight's cloud refuses it for the same reason "
             "(code 12006, \"declared {said} and candidate {held}\"), so this is one for Trimlight support: send "
             "them that message.")


def count_off_message(st: dict) -> str | None:
    """COUNT_OFF filled in, or None when the count is right (4.45.3)."""
    if not st.get("count_off"):
        return None
    return COUNT_OFF.format(said=st["declared"], held=st["declared"] - st["count_off"])


def advice(e: Exception) -> str:
    """What to try next for a failed read (4.43)."""
    return CUT_SHORT if isinstance(e, L.ShortList) else ONE_AT_A_TIME


def as_backup(st: dict) -> dict:
    """The controller as read over the home network, in the shape of a cloud
    backup, so Pattern backups can list it and put patterns back from it."""
    effects = [{"id": p["id"], **cloud_effect(p, every_slot=True)} for p in st["patterns"]]
    return {"source": "home network (local mode)", "ports": [dict(x) for x in st["ports"]], "effects": effects,
            "controller_raw": st.get("raw", "")}


def cloud_effect(p: dict, every_slot: bool = False) -> dict:
    """A pattern read over the home network in the layout Trimlight's cloud
    reports patterns. 4.7.1: a built-in effect (kind 1) is category 0 with
    its effect number; before, backups called it a pattern of its own colors
    and would have put it back as one. Off slots stay ('disable'), so the
    spacing between colors stays; every_slot keeps the empty ones too."""
    e = {"name": p["name"], "speed": p["speed"], "brightness": p["brightness"]}
    if p.get("kind") == 1:
        return {**e, "category": 0, "mode": p.get("effect", 0), "reverse": bool(p.get("reverse")), "pixelLen": 30}
    return {**e, "category": 1, "mode": p["mode"],
            "pixels": [{"index": i, "count": c, "color": int(col[1:], 16), "disable": not on}
                       for i, (c, col, on) in enumerate(p["slots"]) if c or every_slot]}


def _essence(p: dict) -> tuple:
    """What a pattern shows: its name, motion, speed, brightness and the color
    slots that hold bulbs. Review #2 (4.3.1): the bytes of an unused slot (a
    color left from editing) aren't compared, in case the controller tidies
    them; a correct save must never be called a failure."""
    return (p["name"], p.get("kind"), p.get("effect"), p.get("reverse"), p["mode"], p["speed"], p["brightness"],
            tuple((i, c, col, on) for i, (c, col, on) in enumerate(p["slots"]) if c))


def _clock(t) -> str:
    return t.strftime("%I:%M %p").lstrip("0") if hasattr(t, "strftime") else str(t)


def _look(p: dict) -> tuple:
    """What a pattern shows, without its name or number (4.4.2): two
    patterns with the same look are the same on the house."""
    return (p.get("kind"), p.get("effect"), p["mode"], p["speed"], p["brightness"],
            tuple((c, col, on) for c, col, on in p["slots"] if c))


look_key = _look              # 4.22.5: for the server's badges


def leftover_effects(st: dict) -> set:
    """4.22.4: pattern numbers with no pattern that the controller's effects
    lists still name (left by deleting a pattern that had one)."""
    have = {p["id"] for p in st.get("patterns") or []}
    named = {n for _, n in st.get("effects") or []} | set(st.get("effects_lightning") or [])
    return {n for n in named if n not in have}


def pick_same_look(same: list, name, effects) -> int | None:
    """4.22.3: which of the controller's patterns that look exactly alike to
    show. Since Lightning and Snowflake (4.22), two can look alike and still
    differ on the house ("Test Lightning" and "Test w/o lightning"), and the
    first by number used to be shown whichever was meant. The one of the same
    name wins; else one with no effect (exactly what was designed); else the
    lowest number."""
    if not same:
        return None
    want = str(name or "").strip().lower()
    for p in same:
        if want and p["name"].strip().lower() == want:
            return p["id"]
    with_effect = {n for _, n in (effects or [])}
    plain = [p for p in same if p["id"] not in with_effect]
    return min(p["id"] for p in (plain or same))


def look_of(payload: dict):
    """The look of a pattern as sent to Trimlight's cloud (this app's own
    pattern, with any brightness or speed already in it); None when it can't
    be one saved on the controller (a built-in effect, too many colors)."""
    if payload.get("category", 1) != 1 or not payload.get("pixels"):
        return None
    try:
        return _look(L.read_record(L.record_from_effect(1, {**payload, "name": "x"})))
    except (ValueError, TypeError, KeyError):
        return None


def _check(before: dict, after: dict, *, added=None, removed=None, port=None, effects=None):
    """Raise LocalError unless `after` is `before` with exactly this change.
    port: (index, start, end, on)."""
    ids = [p["id"] for p in after["patterns"]]
    if len(ids) != len(set(ids)):
        raise LocalError("two patterns on the controller now share a number")
    old = {p["id"]: _essence(p) for p in before["patterns"]}
    new = {p["id"]: _essence(p) for p in after["patterns"]}
    if added is not None:
        old = {**old, added[0]: _essence(L.read_record(added[1]))}
    if removed is not None:
        old.pop(removed, None)
    if old != new:
        what = sorted(set(old) ^ set(new)) or [k for k in old if old[k] != new.get(k)]
        raise LocalError(f"the controller's patterns didn't read back as expected (number {', '.join(map(str, what))})")
    want = [dict(x) for x in before["ports"]]
    got = [dict(x) for x in after["ports"]]
    if port is not None:
        i, a, b, on = port
        want[i].update(start=a, end=b)
        if not on:
            # Review #1 (4.3.1): what the controller reports for a port that
            # is off hasn't been seen; only the other ports are checked.
            want[i] = got[i]
    if want != got:
        raise LocalError("the controller's ports didn't read back as expected")
    if effects is not None and after.get("effects") != effects:
        raise LocalError("the controller's effects didn't read back as expected")


# 4.6: after a read the controller ignored, wait this long before a new
# connection. On Nov 17 the Trimlight app's own read went unanswered ("Failed
# to sync"); its next connection, 12 seconds after the first closed, was
# answered at once. A retry 1 second later often went unanswered too.
RECONNECT_WAIT = 12


class Local:
    def __init__(self, host: str, now=datetime.now, backup=None, link_factory=L.Link, gap: float = GAP,
                 lock=None, busy=None, io=None, blocked=None):
        """backup(detail): saves the controller as read first. lock: the
        command lock, held for each change and its read-back, released
        between changes, so a scheduled on/off never waits for a long job."""
        self.host, self.now, self.backup = host, now, backup
        self.link_factory, self.gap = link_factory, gap
        import contextlib
        self.lock = lock or contextlib.nullcontext()
        # busy: a lock held for a whole job, so two jobs (two pages, or ports
        # and a restore) never interleave their changes (review #4, 4.3.1).
        self.busy = busy
        # io: held while a connection is open. 4.3.6: the controller seems to
        # answer one connection at a time; two panels reading at once (Local
        # mode and Pattern backups) left one with "didn't answer".
        self.io = io
        self.blocked = blocked            # a music show from this computer holds its own connection

    def _job(self):
        import contextlib
        if self.busy is None:
            return contextlib.nullcontext()
        if not self.busy.acquire(blocking=False):
            raise LocalError("Another change to the controller is running. Try again when it's done.")
        lk = self.busy

        @contextlib.contextmanager
        def held():
            try:
                yield
            finally:
                lk.release()
        return held()

    def _open(self):
        """Connect, greet, and have a keep-alive answered before anything
        else (4.3.6: as Test connection does, which read the controller when
        a plain read didn't)."""
        if self.io is not None and not L.take(self.io, self.host, "read", 20):   # review #4: a page never waits a minute
            raise LocalError("The connection to the controller is busy. Try again in a moment.")
        if self.blocked is not None and self.blocked():
            # Checked with the connection held: a show can't start in between (4.3.6).
            if self.io is not None:
                self.io.release()
            raise LocalError("A music show from this computer is using the connection to the controller. Stop it first.")
        link = None
        try:
            link = self.link_factory(self.host).open()
            link.ping()
            return link
        except L.LinkError as e:
            if link is not None:
                link.close()
            if self.io is not None:
                self.io.release()
            raise LocalError(f"Couldn't reach the controller on the home network: {e}") from None

    def _close(self, link):
        try:
            link.close()
        finally:
            if self.io is not None:
                self.io.release()

    def read(self) -> dict:
        """Read the controller; once more on a fresh connection if it didn't
        answer (4.3.6)."""
        for attempt in (1, 2):
            link = self._open()
            try:
                return link.state(self.now())
            except L.LinkError as e:
                # 4.43 review #1: a list cut short is asked for once more too;
                # it may not come back the same every time (not known yet)
                if attempt == 2:
                    raise LocalError(f"Couldn't read the controller: {str(e).rstrip('.')}.{advice(e)}",
                                     cut=e if isinstance(e, L.ShortList) else None) from None
            finally:
                self._close(link)
            time.sleep(RECONNECT_WAIT)

    def _start(self, link) -> dict:
        try:
            st = link.state(self.now())
        except L.LinkError:
            time.sleep(1)                    # 4.3.9: once more, as read() does
            try:
                st = link.state(self.now())
            except L.LinkError as e:
                raise LocalError(f"Couldn't read the controller first, so nothing was changed: {str(e).rstrip('.')}.{advice(e)}",
                                 cut=e if isinstance(e, L.ShortList) else None) from None
        off = count_off_message(st)
        if off:
            raise LocalError(off)
        ids = [p["id"] for p in st["patterns"]]
        if len(ids) != len(set(ids)):
            raise LocalError("Two patterns on the controller share a number, so nothing was changed. "
                             "Check your patterns in the Trimlight Edge app.")
        if self.backup:
            self.backup(as_backup(st))
        return st

    def _again(self, link, what):
        """Do what(), and if the controller doesn't answer, once more on a
        fresh connection after a pause (4.3.12: on Nov 16 the controller went
        quiet right after a pattern was put back, and the restore stopped
        with "The controller didn't answer")."""
        try:
            return what()
        except L.LinkError as e:
            log.info("The controller didn't answer (%s); trying once more on a fresh connection.", e)
            link.close()
            time.sleep(self.gap * 3)
            link.open()
            link.ping()
            return what()

    def _change(self, link, before, send, **expect) -> dict:
        """Send one change and check it by reading the controller back.

        4.3.8: on Nov 15 the fourth of four patterns put back in a row wasn't
        on the controller one second later, yet putting it back again minutes
        afterward worked: the controller can need longer to store a change.
        So a read that doesn't match yet is repeated after a pause, and a
        change that left the controller exactly as it was (it didn't take,
        nothing else moved) is sent once more. Anything else still stops.
        4.3.12: a controller that goes quiet is asked again on a fresh
        connection, before and after the change."""
        read = lambda: self._again(link, lambda: link.state(self.now()))
        with self.lock:
            try:
                self._again(link, send)
                after = None
                for pause in (self.gap, self.gap * 2, self.gap * 4):
                    time.sleep(pause)
                    after = read()
                    try:
                        _check(before, after, **expect)
                        break
                    except LocalError as e:
                        why = e
                else:
                    try:
                        _check(before, after)                      # untouched: it didn't take
                    except LocalError:
                        raise why from None                       # something changed, but not as sent: stop
                    log.info("A change didn't take on the controller; sending it once more.")
                    self._again(link, send)
                    time.sleep(self.gap * 2)
                    after = read()
                    _check(before, after, **expect)
            except L.LinkError as e:
                raise LocalError(f"the connection failed: {str(e).rstrip('.')}.{advice(e)}") from None
        time.sleep(0.05)              # give a waiting scheduled on/off a turn at the lock
        return after

    # ------------------------------------------------------------ patterns
    @staticmethod
    def free_id(st: dict, want=None) -> int:
        used = {p["id"] for p in st["patterns"]}
        if isinstance(want, int) and 1 <= want <= L.MAX_PATTERN_ID and want not in used:
            return want              # its old number: timers made in the Trimlight app still find it
        # 4.22.4: a number that still carries a deleted pattern's Lightning or
        # Snowflake would give it to a new pattern; those come last
        left = leftover_effects(st)
        for i in [i for i in range(1, L.MAX_PATTERN_ID + 1) if i not in left] + sorted(left):
            if i not in used:
                return i
        raise LocalError(f"The controller's pattern library is full ({L.MAX_PATTERN_ID}).")

    def restore(self, det: dict, ids) -> dict:
        """Put back patterns from a backup (cloud or local), one at a time.
        Returns {"restored", "skipped", "duplicates", "builtin"}."""
        wanted = {i for i in ids if isinstance(i, int) and not isinstance(i, bool)}
        chosen = [e for e in det.get("effects", []) or [] if isinstance(e, dict) and e.get("id") in wanted]
        if not chosen:
            raise LocalError("Choose at least one pattern to put back.")
        restored, skipped, duplicates, builtin = [], [], [], []
        with self._job():
            return self._restore(chosen, restored, skipped, duplicates, builtin)

    def _restore(self, chosen, restored, skipped, duplicates, builtin) -> dict:
        link = self._open()
        try:
            st = self._start(link)
            for e in chosen:
                name = str(e.get("name") or "").strip()
                key = name.encode("ascii", "replace")[:L.NAME_LEN].decode().lower()
                if e.get("category") not in (1, None):
                    builtin.append(name)
                    continue
                have = {p["name"].strip().lower() for p in st["patterns"]}
                if key in have:
                    mine = {n.encode("ascii", "replace")[:L.NAME_LEN].decode().lower() for n in restored}
                    (duplicates if key in mine else skipped).append(name)
                    continue
                pid = self.free_id(st, e.get("id"))
                try:
                    rec = L.record_from_effect(pid, e)
                except ValueError as x:
                    raise LocalError(f"Stopped at “{name}”: {x}. Put back so far: {', '.join(restored) or 'none'}.") from None
                try:
                    st = self._change(link, st, lambda: link.save_pattern(rec), added=(pid, rec))
                except LocalError as x:
                    log.warning("Local restore stopped at %r: %s", name, x)
                    raise LocalError(f"Stopped after “{name}”: {x}. Nothing more was saved. Put back before it: "
                                     f"{', '.join(restored) or 'none'}. Check your patterns in the Trimlight Edge app.") from None
                restored.append(name)
                log.info("Put back %r as pattern %s over the home network.", name, pid)
        finally:
            self._close(link)
        return {"restored": restored, "skipped": skipped, "duplicates": duplicates, "builtin": builtin}

    def save(self, effect: dict) -> int:
        """Save a new custom-colors pattern; returns its number."""
        name = str(effect.get("name") or "").strip()
        if len(name.encode("ascii", "replace")) > L.NAME_LEN:
            raise LocalError(f"Names on the controller can be at most {L.NAME_LEN} characters; "
                             f"\u201c{name}\u201d has {len(name)}. Choose a shorter one.")
        with self._job():
            return self._save(name, effect)

    def _save(self, name, effect) -> int:
        link = self._open()
        try:
            st = self._start(link)
            key = name.encode("ascii", "replace")[:L.NAME_LEN].decode().lower()
            if key in {p["name"].strip().lower() for p in st["patterns"]}:
                raise LocalError(f"The controller already has a pattern named “{name}”.")
            pid = self.free_id(st)
            try:
                rec = L.record_from_effect(pid, effect)
            except ValueError as x:
                raise LocalError(f"Can't save it over the home network: {x}.") from None
            try:
                self._change(link, st, lambda: link.save_pattern(rec), added=(pid, rec))
            except LocalError as x:
                raise LocalError(f"Saving “{name}”: {x}. Check your patterns in the Trimlight Edge app.") from None
            return pid
        finally:
            self._close(link)

    def delete(self, pid: int, name: str):
        """Delete pattern `pid`, only if it is still the one called `name`."""
        with self._job():
            self._delete(pid, name)

    def _delete(self, pid, name):
        if isinstance(pid, bool) or not isinstance(pid, int) or not 1 <= pid <= L.MAX_PATTERN_ID:
            # 4.9.1: never a slot that isn't a pattern (numbered 0 or past 60)
            raise LocalError("That isn't one of the controller's patterns, so nothing was deleted.")
        link = self._open()
        try:
            st = self._start(link)
            cur = next((p for p in st["patterns"] if p["id"] == pid), None)
            if not cur or cur["name"].strip().lower() != str(name).strip().lower():
                raise LocalError(f"Pattern {pid} on the controller isn't “{name}” any more, so nothing was "
                                 "deleted. Read the controller again.")
            # 4.22 review #1, reordered in 4.22.4: a pattern's Lightning or
            # Snowflake is taken off first, while the pattern is still there,
            # as the Trimlight app does. Taken off after the delete (4.22.0),
            # the controller kept the number in its first list (Nov 23, 23:35).
            cur = st.get("effects")
            if cur and any(n == pid for _, n in cur):
                new = [x for x in cur if x[1] != pid]
                try:
                    st = self._change(link, st, lambda: link.set_effects(new), effects=new)
                except LocalError as x:
                    raise LocalError(f"Deleting “{name}”: taking its effect off first didn't work ({x}), so it "
                                     "wasn't deleted. Set its effect to None, then delete it.") from None
            try:
                self._change(link, st, lambda: link.delete_pattern(pid), removed=pid)
            except LocalError as x:
                raise LocalError(f"Deleting “{name}”: {x}. Check your patterns in the Trimlight Edge app.") from None
        finally:
            self._close(link)

    # ------------------------------------------------------------ effects (4.22)
    def set_effect(self, pid: int, kind: str | None) -> list:
        """Lightning, Snowflake or no effect on saved pattern `pid`, as the
        Trimlight app's Pattern Library sets it. The other patterns' effects
        are kept as they are; read back to check. Returns the new list."""
        if isinstance(pid, bool) or not isinstance(pid, int) or not 1 <= pid <= L.MAX_PATTERN_ID:
            raise LocalError("That isn't one of the controller's patterns, so nothing was changed.")
        if kind is not None and kind not in L.EFFECT_CODES:
            raise LocalError("The effect is Lightning, Snowflake or none.")
        with self._job():
            link = self._open()
            try:
                st = self._start(link)
                if not any(p["id"] == pid for p in st["patterns"]):
                    raise LocalError(f"There's no pattern {pid} on the controller any more. Read it again.")
                cur = st.get("effects")
                if cur is None:
                    raise LocalError("This controller's effects list isn't laid out as this app knows it, so nothing "
                                     "was changed. Set the effect in the Trimlight Edge app.")
                # 4.45.5: no refusal by the byte before the lists (4.45.4 had
                # one): Jeff's 01 controller offers Snowflake in its app too
                have = {p["id"] for p in st["patterns"]}
                # entries for numbers with no pattern (left by a delete before 4.22) go too
                new = sorted([x for x in cur if x[1] != pid and x[1] in have]
                             + ([(L.EFFECT_CODES[kind], pid)] if kind else []), key=lambda x: (x[1], x[0]))
                if new == cur:
                    return new
                self._change(link, st, lambda: link.set_effects(new), effects=new)
                return new
            finally:
                self._close(link)

    # ------------------------------------------------------------ ports
    def ports(self, ports) -> list[str]:
        """ports: 4 of {"start", "end", "on"} (ports 1-4), written one at a
        time and each read back. Returns what was sent. The on/off switch
        isn't in what the controller sends back, so it can't be checked;
        start and end are."""
        if not (isinstance(ports, list) and len(ports) == 4):
            raise LocalError("Give all four ports.")
        clean = []
        for i, p in enumerate(ports):
            try:
                st_, en, on = int(p["start"]), int(p["end"]), bool(p["on"])
            except (KeyError, TypeError, ValueError):
                raise LocalError(f"Port {i + 1}: start, end and on are needed.") from None
            if not 1 <= st_ <= en <= 2048:
                raise LocalError(f"Port {i + 1}: bulbs must be within 1-2048 and the start can't be after the end.")
            clean.append((st_, en, on))
        if not any(on for _, _, on in clean):
            raise LocalError("At least one port needs to be on. Turning every port off would leave the lights dark.")
        with self._job():
            return self._ports(clean)

    def _ports(self, clean) -> list[str]:
        changed = []
        link = self._open()
        try:
            st = self._start(link)
            for i, (a, b, on) in enumerate(clean):
                # The on/off switch can't be read back, so it's always sent;
                # start and end are checked.
                try:
                    st = self._change(link, st, lambda i=i, a=a, b=b, on=on: link.set_port(i, a, b, on), port=(i, a, b, on))
                except LocalError as x:
                    raise LocalError(f"Stopped at port {i + 1}: {x}. Changed before it: {', '.join(changed) or 'none'}.") from None
                changed.append(f"port {i + 1}: {a}-{b}{'' if on else ' (off)'}")
        finally:
            self._close(link)
        return changed


class Commands:
    """Everyday commands over the home network (4.4, an opt-in setting):
    lights on and off, and showing a saved pattern, as the Trimlight app does
    in Local mode. Each returns False when it can't be done that way (the
    setting is off, another controller, a music show from this computer, the
    connection busy or no answer), and the caller then uses Trimlight's cloud
    as before. Patterns of your own colors and the built-in effects still go
    through the cloud: how the controller keeps a live preview hasn't been
    seen yet."""

    def __init__(self, enabled, host, io, blocked, now=datetime.now, link_factory=L.Link, held=None):
        # host(dev): that controller's address on the home network, or "" (4.5:
        # one per controller; each has its own failures, reads and reminders)
        self.enabled, self.host = enabled, host
        self.io, self.blocked, self.now, self.link_factory = io, blocked, now, link_factory
        # 4.45.35: held(dev): a Music zones show from this computer holds that
        # controller's one connection. Nothing else is sent to it or asked of
        # it this way meanwhile (the other controllers aren't affected).
        self.held = held
        self.failed_at = {}                 # dev -> after a failure, the cloud for a while
        self.looks = {}                     # dev -> (time, {look: [patterns]}) of the last read, 4.4.2
        self.trouble = {}                   # dev -> (since, last said): a stretch of failures, said once an hour (4.4.3)
        self.on_at = {}                     # dev -> when the lights were last switched on this way (4.34.5)
        self.gen = {}                       # dev -> bumped by every command, so a later send cancels a pending one
        self.effects = {}                   # dev -> its Lightning and Snowflake patterns, read with looks (4.45.41)
        self.said_at = {}                   # dev -> (time, switch) of that answer (4.45.41)
        self.said = {}                      # dev -> the controller's last answer to "on or off?" (4.45.40)
        self.pgen = {}                      # dev -> bumped by every on, off and Timer mode: an older check of one gives way (4.45.33)
        self.power_sent = {}                # dev -> pgen of the last on/off that was sent (the one a check is for)
        self.timer = self.TIMER

    RETRY_AFTER = 300
    # 4.34.5 (Chris, Nov 30 and Dec 2-3: the lights came on at sunset showing
    # 0-Security, the pattern shown by number that morning, though Christmas
    # was sent 1.5 to 4.5 seconds after "on", and the controller took it). As
    # it starts, the controller brings back the last pattern it showed by
    # number, and that can land after a pattern sent right after "on". So a
    # pattern sent within SETTLE seconds of "on" is sent again at these times
    # after "on", unless something else was sent to that controller meanwhile.
    SETTLE = 20
    AGAIN_AT = (8.0, 16.0)
    AGAIN_WAIT = 7.0                        # how long that pattern waits for the connection (4.45.35)
    dark = None                             # dark(dev): the controller says off when its colors were due again (4.45.41)
    TIMER = threading.Timer               # (tests: see tests/__init__.py)
    SAY_AGAIN = 3600                        # during a stretch of failures, a reminder this often
    LOOKS_FRESH = 60                        # a look the controller holds: its number is good this long (4.45.41)
    LOOKS_FOR = 600                         # a look not on the controller: don't read it again for 10 minutes

    def _held(self, dev) -> bool:
        held = self.held
        try:
            return bool(held is not None and held(dev))
        except Exception:               # (the app's own check must never break a command)
            return False

    def usable(self, dev) -> bool:
        at = self.failed_at.get(dev)
        return bool(self.enabled() and self.host(dev) and not self.blocked() and not self._held(dev)
                    and (at is None or time.monotonic() - at > self.RETRY_AFTER))

    def gap_left(self, dev, kind: str) -> float:
        """4.45.41: seconds until a question ("read") or an on/off ("power")
        may go to this controller (lanlink.GAP)."""
        return L.gap_left(self.host(dev), kind)

    def _take(self, dev, wait: float, kind: str | None) -> bool:
        """The connection, clear of a question or an on/off (4.45.41: lanlink.take)."""
        return L.take(self.io, self.host(dev), kind, wait)

    def just_on(self, dev) -> bool:
        """4.45.41: "on" went so lately that a live pattern could undo it."""
        at = self.on_at.get(dev)
        return at is not None and time.monotonic() - at[0] < L.GAP

    def noted(self, dev):
        """4.45.41: an on or off went to it through Trimlight's cloud."""
        if self.host(dev):
            L.note(self.host(dev), "power")

    def _known(self, dev):
        """(when, looks) of the last answer; nothing once this app has changed
        the patterns on the controller since (4.45.41)."""
        at, known = self.looks.get(dev, (None, None))
        changed = L._last.get((self.host(dev), "patterns"))
        return (None, None) if at is None or (changed is not None and changed >= at) else (at, known)

    def _do(self, dev, fn, wait: float = 3, kind: str | None = None):
        """kind: "read" when fn asks what the controller holds, "power" when
        it switches it on or off (see _take)."""
        if not self.usable(dev) or not self._take(dev, wait, kind):
            return None
        try:
            if self.blocked() or self._held(dev):
                # A show from this computer may have started while this
                # waited for the connection (it holds it while starting):
                # a command now would end the show (4.4.1).
                # 4.45.35 (Chris's log, Dec 25, 5:29:35 PM): a Music zones
                # show wasn't looked at here. The pattern sent again 8
                # seconds after "on" waited for the show to finish starting,
                # then opened a second connection to a controller that
                # takes one: no answer, and the home network was set aside
                # for five minutes (Dec 24, 3:57 and 4:12 PM were the same,
                # by 4.45.33's on/off check).
                return None
            # During a stretch of failures, one connection per try (4.4.3:
            # Nov 17, 2:56-6:00 AM, every read went unanswered).
            tries = (2,) if self.trouble.get(dev) else (1, 2)
            for attempt in tries:
                link = self.link_factory(self.host(dev)).open()
                try:
                    link.ping()
                    out = fn(link)
                    # The controller doesn't answer a change, and hanging up at
                    # once can lose it: one answered keep-alive after it says it
                    # was taken in (it handles requests in order).
                    link.ping()
                    self._worked(dev)
                    return out
                except L.LinkError:
                    # It sometimes ignores a request on a new connection ("0
                    # bytes came"); these commands can be sent again safely
                    # (4.4.2: once more, on a fresh connection; 4.6: after
                    # RECONNECT_WAIT, as the Trimlight app's retry was).
                    if attempt == 2:
                        raise
                    link.close()
                    # 4.45.21: when something newer was asked for meanwhile,
                    # this gives way (newer.Newer) in place of waiting the 12
                    # seconds out and sending the older order once more. Only
                    # here, between two whole tries: never part-way through one.
                    newer.wait(RECONNECT_WAIT)
                    continue
                finally:
                    link.close()
        except newer.Newer:
            raise                       # dropped for something newer: not a failure, and not the cloud's to send
        except Exception as e:          # never keep the cloud from doing it instead (4.4.1)
            self.failed_at[dev] = time.monotonic()
            if not isinstance(e, (L.LinkError, ValueError)):
                log.exception("Unexpected trouble over the home network")
            self._failed(dev, e)
            return None
        finally:
            self.io.release()

    def _failed(self, dev, e):
        """Once for a stretch of failures, then once an hour (4.4.3); each
        controller on its own (4.5)."""
        now, t, host = time.monotonic(), self.trouble.get(dev), self.host(dev)
        if t is None:
            self.trouble[dev] = (self.now(), now)
            log.warning("Over the home network (%s) didn't work (%s); using Trimlight's cloud, and trying again "
                        "every %d minutes.", host, e, self.RETRY_AFTER // 60)
        elif now - t[1] >= self.SAY_AGAIN:
            self.trouble[dev] = (t[0], now)
            log.warning("Over the home network (%s) still isn't working (since %s; %s); Trimlight's cloud is being "
                        "used.%s", host, _clock(t[0]), e, advice(e))

    def _worked(self, dev):
        t = self.trouble.pop(dev, None)
        if t is not None:
            log.info("Over the home network (%s) works again (it didn't from %s).", self.host(dev), _clock(t[0]))

    def power(self, dev, on: bool) -> bool:
        g = self._bump(dev)
        pg = self.pgen[dev] = self.pgen.get(dev, 0) + 1
        done = self._do(dev, lambda link: link.power(on) or True, kind="power") is True
        if done:                        # each one in the log, so it can be seen working (4.4.1)
            self.power_sent[dev] = pg   # (its own number: Quit's hand-over right after it makes a check of it stale)
            # 4.45.41 (Chris, Dec 30): this read "lights on." while they were dark. It is only ever what was sent.
            log.info("Over the home network (%s): sent \"lights %s\".", self.host(dev), "on" if on else "off")
            if on:
                self.on_at[dev] = (time.monotonic(), g)
            else:
                self.on_at.pop(dev, None)
        return done

    def power_again(self, dev, on: bool, pg: int) -> bool:
        """4.45.33: the same on or off once more, when the controller said it
        hadn't taken it (controller._confirm_step). Only while it's still the
        latest one sent (checked on the connection, as in _again_after_on),
        and a pattern waiting to be sent again after "on" still follows."""
        done = self._do(dev, lambda link: self.pgen.get(dev) == pg and (link.power(on) or True), kind="power") is True
        if done and on:
            self.on_at[dev] = (time.monotonic(), self.gen.get(dev, 0))
        return done

    def power_moved_on(self, dev):
        """The on/off went another way (Trimlight's cloud): a check waiting
        on one sent over the home network gives way (4.45.33)."""
        self.pgen[dev] = self.pgen.get(dev, 0) + 1

    def state_brief(self, dev):
        """4.45.35: what the controller reports about itself, as one line for
        the log (lanlink.brief), or None if it couldn't be asked."""
        body, _ = self._once(dev, lambda link: link.read_all(self.now()))     # (a line for the log: never a failure)
        return L.brief(body) if isinstance(body, (bytes, bytearray)) else None

    def forgive(self, dev, since: float) -> bool:
        """4.45.34: a read that went unanswered because a music show took the
        controller's one connection just then isn't a failure of the home
        network. Takes back the mark _do made (at or after `since`, a
        time.monotonic()), so the next command still goes this way."""
        at = self.failed_at.get(dev)
        if at is None or at < since:
            return False
        self.failed_at.pop(dev, None)
        self.trouble.pop(dev, None)
        return True

    def _once(self, dev, fn, wait: float = 3):
        """4.45.35: (what fn(link) returned, why), on one connection and
        without a second try. For questions only (nothing is changed), where
        no answer must not count as a failure of the home network: the
        on/off check's first two questions and the report for the log. why:
        "" (answered), "busy" (not asked), "ignored" (asked, no usable answer)."""
        if not self.usable(dev) or not self._take(dev, wait, "read"):
            return None, "busy"
        try:
            if self.blocked() or self._held(dev):
                return None, "busy"
            link = None
            try:
                link = self.link_factory(self.host(dev)).open()
                link.ping()
                out = fn(link)
                link.ping()
            except (L.LinkError, OSError, ValueError) as e:
                log.debug("asked %s once: %s", self.host(dev), e)
                return None, "ignored"
            finally:
                if link is not None:
                    link.close()
            self._worked(dev)
            return out, ""
        finally:
            self.io.release()

    def ask_once(self, dev):
        """4.45.35: (switch, why). A controller that ignores a question on a
        new connection ("0 bytes came", which it does now and then) is asked
        again at the on/off check's next step, in place of the connection
        being held for 12 seconds and a second try while the pattern is due
        to be sent again. 4.45.41: a page that has just read the controller
        (heard) got the same answer, so it isn't asked twice: each question
        holds up the next on or off."""
        when, sw = self.said_at.get(dev, (0.0, None))
        sent = L._last.get((self.host(dev), "power"))
        if sent is not None and when - sent >= L.GAP and time.monotonic() - when < L.GAP:
            return sw, ""
        return self._once(dev, lambda link: self._switch_kept(dev, link))

    def heard(self, dev, st: dict):
        """4.45.41: what a page has just read from this controller."""
        self.said[dev] = bytes.fromhex(st["raw"])
        self.said_at[dev] = (time.monotonic(), st["switch"])
        self._keep_looks(dev, st)

    # 4.45.40 (Chris's log, Dec 25 and Dec 29, 3:20 to 3:23 PM): while his
    # controller refused "on", the separate read for the log's "While
    # refusing" line came back empty each time, so there was never anything
    # to compare with a well controller. But every "it says off" was itself a
    # full answer, read and then thrown away for its one switch byte. The
    # last answer is now kept, and that is what the log describes.
    def _switch_kept(self, dev, link):
        body = link.read_all(self.now())
        self.said[dev] = bytes(body)
        sw = L.read_switch(body)
        self.said_at[dev] = (time.monotonic(), sw)
        try:
            self._keep_looks(dev, L.read_state(body))   # 4.45.41: so the next press needn't ask for it
        except (L.LinkError, ValueError):
            pass                                        # (only the switch was asked for)
        return sw

    def said_brief(self, dev):
        """What the controller last answered when asked its switch, as one
        line for the log (lanlink.brief), or None if it hasn't been asked."""
        body = self.said.get(dev)
        return L.brief(body) if body else None

    def switch_why(self, dev):
        """4.45.33: (switch, why). The switch as the controller itself says
        (1, 0, 2), or None with why: "busy" when it couldn't be asked now
        (a show from this computer, the connection in use, or the home
        network set aside after a failure), "silent" when it was asked and
        didn't answer."""
        if not self.usable(dev):
            return None, "busy"
        before = self.failed_at.get(dev)
        sw = self.switch(dev)
        if sw in (0, 1, 2):
            return sw, ""
        return None, ("silent" if self.failed_at.get(dev) != before else "busy")

    def superseded(self, dev):
        """Something was sent to this controller another way (Trimlight's
        cloud): no pattern is sent again after "on" over it (4.34.5)."""
        self._bump(dev)

    def _bump(self, dev) -> int:
        self.gen[dev] = self.gen.get(dev, 0) + 1
        return self.gen[dev]

    # 4.45.41 (Chris, Dec 30, three Wireshark captures): his controller
    # refused "on" on 8 of 11 presses. Every "on" that didn't stick had a LIVE
    # pattern (not a saved one, shown by number) sent between it and the
    # controller's answer; "on" alone stuck each time. Sending the live
    # pattern again blindly, 8 and 16 seconds on, was part of it. So a live
    # pattern is now sent again only when the controller itself says its
    # lights are on, asked on the same connection just before.
    def _again_after_on(self, dev, send, what: str, live: bool = False):
        """4.34.5: right after "on", send this pattern again once the
        controller has finished starting (see AGAIN_AT). `send(link)` sends
        it on a connection. Nothing is sent again if anything else was sent
        to this controller since. live: only while the controller says it's
        on; and it is asked once more after the last one."""
        on = self.on_at.get(dev)
        if on is None:
            return
        at, _ = on
        since = time.monotonic() - at
        if since > self.SETTLE:
            return
        g = self._bump(dev)
        times = self.AGAIN_AT + ((self.AGAIN_AT[-1] * 1.5,) if live else ())

        def ask(link, last):
            if self.gen.get(dev) != g:
                return None
            sw = self._switch_kept(dev, link)
            if self.gen.get(dev) != g:
                return None                     # something newer was sent while it was being asked
            if sw == 1 and not last:
                send(link)
            return sw

        def said_again():
            log.info("Over the home network (%s): sent %s again as the controller finished starting "
                     "(it can bring back its last pattern then).", self.host(dev), what)

        def again(n):
            if self.gen.get(dev) != g:
                return                              # something newer was sent: leave it
            # checked again on the connection (4.34.7, review): an Off sent
            # between the check above and this send went first, and the
            # pattern followed it
            # 4.45.35: it waits longer for the connection than other commands
            # do. Since 4.45.33 the controller is asked about the "on" 5
            # seconds after it; when it ignores that question the connection
            # is held for some seconds, and this pattern was then skipped.
            if live:
                last = n == len(self.AGAIN_AT)
                # 4.45.41: when the on/off check has just asked, its answer
                # does (each question holds up the next on or off)
                when, said = self.said_at.get(dev, (0.0, None))
                if not last and when > at and time.monotonic() - when < L.GAP:
                    if said == 1 and self._do(dev, lambda link: self.gen.get(dev) == g and (send(link) or True),
                                              wait=self.AGAIN_WAIT) is True and n == 0:
                        said_again()
                    return
                sw, _ = self._once(dev, lambda link: ask(link, last), wait=self.AGAIN_WAIT)
                if sw == 0 and self.dark is not None:
                    self.dark(dev)
                done = sw == 1
            else:
                done = self._do(dev, lambda link: self.gen.get(dev) == g and (send(link) or True), wait=self.AGAIN_WAIT) is True
            if done and n == 0:
                said_again()

        for n, t in enumerate(times):
            tm = self.timer(max(0.0, t - since), again, args=(n,))
            tm.daemon = True
            tm.start()

    def look_again(self, dev, payload: dict, late: bool = False):
        """4.45.41: a live pattern was sent before "on": send it again while
        the controller settles, as any pattern right after "on" (4.34.5).
        late: it has just said "on" after refusing, so count from the "on"
        that took; past 8 seconds, now (counted from the answer, Chris saw
        the last pattern for 23 seconds: Dec 31, 12:27 PM)."""
        if late:
            now = time.monotonic()
            took = L._last.get((self.host(dev), "power"), now)
            self.on_at[dev] = (max(took, now - self.AGAIN_AT[0]), self.gen.get(dev, 0))
        self._again_after_on(dev, lambda link: link.preview(payload), "the pattern", live=True)

    def timer_mode(self, dev) -> bool:
        """4.17: the controller's own timers take over (on Quit, when asked)."""
        self._bump(dev)
        self.pgen[dev] = self.pgen.get(dev, 0) + 1          # (a check of an earlier on/off must not undo this)
        self.on_at.pop(dev, None)
        done = self._do(dev, lambda link: link.timer_mode() or True, kind="power") is True
        if done:
            log.info("Over the home network (%s): handed the lights to the controller's own timers.", self.host(dev))
        return done

    def show(self, dev, pid: int) -> bool:
        self._bump(dev)
        done = self._do(dev, lambda link: link.show_saved(pid) or True) is True
        if done:
            log.info("Over the home network (%s): showed saved pattern %d.", self.host(dev), pid)
            self._again_after_on(dev, lambda link: link.show_saved(pid), f"saved pattern {pid}")
        return done

    def _read_looks(self, dev, link):
        st = link.state(self.now())
        return st, self._keep_looks(dev, st)

    def _keep_looks(self, dev, st) -> dict:
        known = {}
        for p in st["patterns"]:
            known.setdefault(_look(p), []).append(p)
        self.looks[dev] = (time.monotonic(), known)
        self.effects[dev] = st.get("effects")
        return known

    def holds(self, dev, payload: dict) -> bool:
        """4.45.41: does the controller hold a saved pattern that looks like
        this one (show_like then shows it by number)? Asked only when that
        isn't known, or it did and its number may have changed: "on" waits 5
        seconds after a question. Each on/off's own check keeps this up to
        date. When the controller doesn't say, by what it last said."""
        want = look_of(payload)
        if want is None:
            return False
        at, known = self._known(dev)
        if self.gap_left(dev, "read") > 0:          # ("on" has just gone: asking would hold this up, and the next "on")
            return want in (known or ())
        if known is None or (want in known and time.monotonic() - at >= self.LOOKS_FRESH):
            now = self._once(dev, lambda link: self._read_looks(dev, link)[1])[0]
            # (no answer is not "it isn't there": sent live, it would be lost in a power cut)
            if now is None and known is None:
                self.looks[dev] = (time.monotonic(), {})        # (not asked again with every press)
            known = now if now is not None else known
        return want in (known or ())

    def show_like(self, dev, payload: dict, name: str | None = None):
        """Show the pattern saved on the controller that looks exactly like
        this one, by its number (4.4.2), so this app's own copies of the
        controller's patterns don't need the cloud. The controller is read
        first, in the same connection, so the number is never a stale one
        (4.45.41: unless "on" has just gone and it was read in the last minute).
        Returns the number shown, or None (no such pattern: use the cloud)."""
        want = look_of(payload)
        if want is None or not self.usable(dev):
            return None
        at, known = self._known(dev)
        if known is not None and want not in known and time.monotonic() - at < self.LOOKS_FOR:
            return None                     # not on the controller a few minutes ago: don't read again

        # just switched on: a question now can undo that, and holds() has just asked
        fresh = known is not None and time.monotonic() - at < self.LOOKS_FRESH and self.gap_left(dev, "read") > 0

        def fn(link):
            now = known if fresh else self._read_looks(dev, link)[1]
            pid = pick_same_look(now.get(want) or [], name, self.effects.get(dev))
            if pid:
                link.show_saved(pid)
            return pid or 0

        self._bump(dev)
        pid = self._do(dev, fn, kind=None if fresh else "read")
        if pid:
            log.info("Over the home network (%s): showed saved pattern %d (the same as this app's).", self.host(dev), pid)
            self._again_after_on(dev, lambda link: link.show_saved(pid), f"saved pattern {pid}")
            return pid
        return None

    def preview(self, dev, payload: dict, again: bool = True) -> bool:
        """Show this app's own pattern (or a built-in effect) live over the
        home network, as the Trimlight app does while editing (4.6). Like
        the cloud's preview, it isn't saved on the controller. False when it
        can't go this way (then the cloud is used). again: once more when
        the controller has settled (not when "on" follows: 4.45.41)."""
        try:
            L.preview_message(payload)
        except (ValueError, TypeError, KeyError):
            return False
        self._bump(dev)
        done = self._do(dev, lambda link: link.preview(payload) or True) is True
        if done:
            what = (f"built-in effect {payload.get('mode')}" if payload.get("category") == 0
                    else "a pattern of this app's")
            log.info("Over the home network (%s): showed %s, brightness %s, speed %s.", self.host(dev), what,
                     payload.get("brightness"), payload.get("speed"))
            if again:
                self._again_after_on(dev, lambda link: link.preview(payload), "the pattern", live=True)
        return done

    def fade(self, dev, frames: list, every: float, sleep=None, cancel=None) -> bool:
        """4.19: still frames, one every `every` seconds, on one connection
        (transitions.py); the caller sends the real pattern after them.
        False when it can't go this way: the change is then sent at once."""
        self._bump(dev)
        import time as _t
        sleep = sleep or _t.sleep
        try:
            for f in frames:
                L.preview_message(f)
        except (ValueError, TypeError, KeyError):
            return False

        def run(link):
            for i, f in enumerate(frames):
                if cancel is not None and cancel():
                    return True           # Review #1 (4.19): a button was pressed: stop now
                link.preview(f)
                if i < len(frames) - 1:
                    sleep(every)
            return True
        done = self._do(dev, run) is True
        if done:
            log.info("Over the home network (%s): faded in %d steps.", self.host(dev), len(frames))
        return done

    def preview_many(self, items: list) -> list:
        """4.21: several controllers' patterns started together: every
        connection opened and answered first, then the patterns sent one
        right after another, so their motion starts within a moment of each
        other. items: [(dev, payload)]. Returns the devs it reached."""
        for dev, _ in items:
            self._bump(dev)
        if not items or not self.io.acquire(timeout=3):
            return []
        links, done = [], []
        try:
            if self.blocked():
                return []
            for dev, payload in items:
                if not self.usable(dev):
                    continue
                try:
                    L.preview_message(payload)
                    link = self.link_factory(self.host(dev)).open()
                    link.ping()
                    links.append((dev, payload, link))
                except (L.LinkError, OSError, ValueError, TypeError, KeyError) as e:
                    self._failed(dev, e)
            for dev, payload, link in links:            # back to back
                try:
                    link.preview(payload)
                    done.append(dev)
                except (L.LinkError, OSError) as e:
                    self._failed(dev, e)
            for dev, _, link in links:
                try:
                    if dev in done:
                        link.ping()
                        self._worked(dev)
                except (L.LinkError, OSError):
                    pass
        finally:
            for _, _, link in links:
                link.close()
            self.io.release()
        if done:
            log.info("Over the home network: started %d controllers together.", len(done))
            for dev, payload in items:
                if dev in done:
                    self._again_after_on(dev, lambda link, p=payload: link.preview(p), "the pattern", live=True)
        return done

    def switch(self, dev):
        """1 on, 0 off, as the controller itself says; None if unknown."""
        # 4.36: the switch alone; a full read refused a controller whose
        # answer was cut short (Jeff's), and so did this
        return self._do(dev, lambda link: self._switch_kept(dev, link), kind="read")
