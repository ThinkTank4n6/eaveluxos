# SPDX-License-Identifier: MIT
"""4.45.21: a wait that gives way when something newer was asked for.

The controller often ignores the first request on a new connection, and the
answer to that is to wait RECONNECT_WAIT (12 seconds) and ask again. Until
now nothing could cut that wait short: a button pressed during it waited the
12 seconds out, and then the older order was sent once more before the new
one.

`scope(asked)` marks a stretch of work as one that may be dropped:
`asked()` says whether something newer has been asked for since. Inside it,
`wait(seconds)` raises `Newer` as soon as that's so, and `check()` raises it
at once. Outside any scope both do what they always did, so pages, the
backup timers and anything else that must run whole are untouched.

It only ever stops *between* tries: a message being sent, or a set of
messages that belong together, is never cut. The scope is this thread's
alone (a ContextVar), so a read for a page isn't dropped because the
schedule's thread was asked for something newer.
"""
import contextlib
import contextvars
import time

STEP = 0.05          # seconds between looks during a wait


class Newer(Exception):
    """Something newer was asked for: this work is dropped, not failed."""


_asked = contextvars.ContextVar("eaveluxos_newer_asked", default=None)


@contextlib.contextmanager
def scope(asked):
    """Work in here gives way once `asked()` is true (or an outer scope's is)."""
    outer = _asked.get()
    token = _asked.set(asked if outer is None else (lambda: outer() or asked()))
    try:
        yield
    finally:
        _asked.reset(token)


def asked() -> bool:
    fn = _asked.get()
    return bool(fn is not None and fn())


def check():
    if asked():
        raise Newer()


def wait(seconds: float, sleep=None):
    """Sleep, or raise Newer part-way when this work may give way."""
    sleep = sleep or time.sleep
    if _asked.get() is None:
        if seconds > 0:
            sleep(seconds)
        return
    end = time.monotonic() + seconds
    while True:
        check()
        left = end - time.monotonic()
        if left <= 0:
            return
        sleep(min(STEP, left))
