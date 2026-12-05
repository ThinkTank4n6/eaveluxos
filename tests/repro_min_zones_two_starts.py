"""Standalone (no controller, no network): two pages press Start in Music from
this computer at the same moment. Both got past "already running" while their
connections opened, so two connections streamed every frame twice, all show
long, and the first page was never told another page had the show.
Run: python3 tests/repro_min_zones_two_starts.py   (the fixed app prints OK)"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from eaveluxos import musicsync  # noqa: E402


class Link:
    opened = []

    def __init__(self, host):
        self.closed = False

    def open(self):
        time.sleep(0.3)                    # a connection takes a moment
        Link.opened.append(self)
        return self

    def ping(self):
        return 5.0

    def power(self, on):
        pass

    def _send(self, data):
        pass

    def close(self):
        self.closed = True


z = musicsync.ZoneStreamer(link_factory=Link, idle=30)
musicsync._Pinger.ping = lambda self: None
musicsync._Pinger.collect = lambda self: None
errors = []


def start(tab):
    try:
        z.start("10.0.0.5", tab, 4, "s")
    except Exception as e:
        errors.append(str(e))


a = threading.Thread(target=start, args=("page-1",))
b = threading.Thread(target=start, args=("page-2",))
a.start(); b.start(); a.join(); b.join()
streams = [t for t in threading.enumerate() if t.name == "music-zones"]
z.stop()
time.sleep(0.3)
if len(streams) != 1:
    print(f"BUG: {len(streams)} streams to the controller at once (both pages were told the show started)")
    sys.exit(1)
print(f"OK: one stream ran; the other page was told: {errors[0] if errors else '-'}")
