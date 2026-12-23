# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""One thing at a time for the controllers, in order of who's waiting (4.45.19).

Everything that talks to a controller took one plain lock. A plain lock
has no order: when the scheduler finished sending and went straight on to
its read-back and backup-timer copy (a dozen requests to Trimlight's
cloud, each able to wait out a timeout), a button pressed meanwhile waited
behind all of it, and could lose the lock again to the scheduler's next
pass. This is the same lock with a queue: a button press goes before the
schedule, and the schedule before the housekeeping. Nothing running is
ever interrupted, since a message to a controller can't be taken back
half-sent, and a turn that has waited AGE seconds goes first whatever it
is, so housekeeping can't be starved by someone dragging a slider.

A turn is a turn, not a message: whoever gets it works out what the lights
should be then, so nothing out of date is ever sent late.

The design is from a second program's review of 4.45.17; this is this
project's own version of it."""
from __future__ import annotations

import itertools
import threading
import time
from contextlib import contextmanager

BUTTON, SCHEDULE, HOUSEKEEPING = 0, 1, 2
AGE = 30.0


class CommandGate:
    """Use it as the lock it replaces (`with gate:`, acquire, release,
    locked), or `with gate.turn(SCHEDULE, "what for"):`."""

    def __init__(self, clock=time.monotonic, age: float = AGE):
        self._cv = threading.Condition()
        self._n = itertools.count()
        self._waiting: list = []                 # (rank, number, since, what)
        self._owner = None
        self._what = None
        self._clock, self._age = clock, age

    def _next(self):
        now = self._clock()
        return min(self._waiting, key=lambda t: (0 if now - t[2] >= self._age else t[0], t[1]))

    def acquire(self, blocking: bool = True, timeout: float = -1, rank: int = BUTTON, what: str = "") -> bool:
        me = threading.get_ident()
        with self._cv:
            if not blocking:
                if self._owner is not None or self._waiting:
                    return False
                self._owner, self._what = me, what
                return True
            if self._owner == me:
                # the plain lock would have hung here for good; say so instead
                raise RuntimeError("the controller gate is already held by this thread")
            ticket = (rank, next(self._n), self._clock(), what)
            self._waiting.append(ticket)
            end = None if timeout is None or timeout < 0 else self._clock() + timeout
            try:
                while self._owner is not None or self._next() != ticket:
                    left = None if end is None else end - self._clock()
                    if left is not None and left <= 0:
                        return False
                    self._cv.wait(left)
                self._owner, self._what = me, what
                return True
            finally:
                self._waiting.remove(ticket)
                self._cv.notify_all()

    def release(self):
        with self._cv:
            if self._owner != threading.get_ident():
                raise RuntimeError("the controller gate was released by a thread that doesn't hold it")
            self._owner = self._what = None
            self._cv.notify_all()

    def locked(self) -> bool:
        with self._cv:
            return self._owner is not None

    def button_waiting(self) -> bool:
        """Someone is waiting with a button press (4.45.20): housekeeping
        that is only reading gives way between controllers."""
        with self._cv:
            return any(t[0] == BUTTON for t in self._waiting)

    def waiting(self) -> int:
        with self._cv:
            return len(self._waiting)

    @contextmanager
    def turn(self, rank: int = BUTTON, what: str = ""):
        self.acquire(rank=rank, what=what)
        try:
            yield
        finally:
            self.release()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release()
