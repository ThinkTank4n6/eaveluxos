"""4.45.1 (a 4.45.0 owner, Dec 8): the byte just before the controller's clock
was 00 on every controller seen until then, and the reader required it. This
one sends 01 there (its 53 patterns and effects otherwise laid out as Len's),
so it was "not laid out like any seen so far". Prints BUG or OK; --fixed
accepts 00 or 01. No network: the end of the answer is typed in here."""
import sys

offered, lightning, pairs = 0x0B, [7, 6, 30], [(1, 9), (0, 7), (0, 6), (0, 30), (1, 57), (1, 13)]
clock = bytes([26, 12, 8, 8, 9, 29, 2])                        # 2026-12-08 08:09:29
tail = bytes([offered, len(lightning), *lightning, len(pairs), *[b for p in pairs for b in p], 0x01]) + clock

def readable(d, fixed):
    ok = (0, 1) if fixed else (0,)
    if len(d) < 13 or d[-8] not in ok:
        return False
    y, mo, dy, hh, mi, ss, wd = d[-7:]
    return 1 <= mo <= 12 and 1 <= dy <= 31 and hh <= 23 and mi <= 59 and ss <= 59 and wd <= 7

print("OK: read" if readable(tail, "--fixed" in sys.argv) else "BUG: refused for the 01 before the clock")
