# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""How far this computer's clock is from internet time (4.39).

Street shows change on the minute at every house playing them, so they count
on each computer's clock. Windows sets its clock from internet time about
once a week and drifts seconds in between, so two houses changed looks
seconds apart (tests/repro_min_street_clock.py). This asks an internet time
server (SNTP, as Windows and macOS do) how far off this clock is, now and
then, and street shows correct for it. Nothing about the computer is sent:
an SNTP request is 48 bytes holding only the time it was sent.
"""
from __future__ import annotations

import logging
import socket
import struct
import threading
import time

log = logging.getLogger("eaveluxos.clocksync")

SERVERS = ("time.cloudflare.com", "pool.ntp.org", "time.google.com", "time.windows.com")
NTP_EPOCH = 2208988800          # seconds from 1900 (NTP) to 1970 (Unix)
EVERY = 6 * 3600                # check again this often
RETRY = 15 * 60                 # after a failure
TRUST = 600                     # an offset larger than this isn't applied: the clock itself needs setting


def _ts(b: bytes) -> float:
    sec, frac = struct.unpack("!II", b)
    return sec - NTP_EPOCH + frac / 2 ** 32


def sntp(host: str, timeout: float = 3.0, sock_factory=None) -> tuple[float, float]:
    """(offset, round trip) in seconds: internet time minus this clock."""
    s = sock_factory() if sock_factory else socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.settimeout(timeout)
        t0 = time.time()
        sec = int(t0) + NTP_EPOCH
        frac = int((t0 % 1) * 2 ** 32)
        req = b"\x23" + bytes(39) + struct.pack("!II", sec, frac)       # LI 0, version 4, client
        s.sendto(req, (host, 123))
        data, _ = s.recvfrom(512)
        t3 = time.time()
    finally:
        s.close()
    if len(data) < 48 or data[0] & 0x07 != 4 or data[1] == 0:            # a server answer, not "kiss of death"
        raise OSError("not a usable time answer")
    t1, t2 = _ts(data[32:40]), _ts(data[40:48])
    if data[24:32] != req[40:48]:
        raise OSError("an answer to another request")
    return ((t1 - t0) + (t2 - t3)) / 2, (t3 - t0) - (t2 - t1)


class Clock:
    def __init__(self, servers=SERVERS, query=sntp):
        self.servers, self.query = servers, query
        self.offset = 0.0               # applied (0 when unknown or too large)
        self.st = {"offset": None, "checked": None, "server": None, "error": None}
        self.stop = threading.Event()
        self.thread = None

    def check(self) -> dict:
        errs = []
        for host in self.servers:
            try:
                off, rtt = self.query(host)
            except OSError as e:
                errs.append(f"{host}: {e}")
                continue
            self.st = {"offset": round(off, 3), "checked": time.time(), "server": host, "error": None,
                       "round_trip_ms": round(rtt * 1000)}
            self.offset = off if abs(off) <= TRUST else 0.0
            if abs(off) > TRUST:
                self.st["error"] = (f"This computer's clock is {abs(off) / 60:.0f} minutes "
                                    f"{'slow' if off > 0 else 'fast'}: set its time (its date and time settings).")
            elif abs(off) >= 1:
                log.info("This computer's clock is %.1f s %s (internet time from %s); street shows correct for it.",
                         abs(off), "slow" if off > 0 else "fast", host)
            return self.st
        self.st = {**self.st, "error": "Internet time couldn't be reached (" + "; ".join(errs)[:200] + ").",
                   "checked": time.time()}
        return self.st

    def start(self):
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._loop, name="clock-check", daemon=True)
            self.thread.start()

    def _loop(self):
        while not self.stop.is_set():
            try:
                st = self.check()
            except Exception:
                log.exception("The clock check failed")
                st = {"error": "failed"}
            self.stop.wait(RETRY if st.get("error") and st.get("offset") is None else EVERY)

    def now(self) -> float:
        """Internet time, as well as it's known."""
        return time.time() + self.offset
