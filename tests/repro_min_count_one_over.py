"""4.45.3 repro (issue #3): a controller that says 28 patterns but holds 27,
everything after them as usual, wasn't read at all ("28 said, room for 27").
Made-up patterns. Prints BUG, or OK with --fixed (read, changes refused)."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from eaveluxos import lanlink as L, localmode

rec = lambda i: L.pattern_record(i, f"P{i}", 0, 128, 255, [(5, (255, 0, 0), True)])
daily = bytes([1, 0, 5, 0, 1, 5, 1, 17, 0, 6, 0, 0, 1, 0, 1, 0, 0, 2, 2]).ljust(24, b"\0")
end = daily + bytes([0x0F, 1, 5, 1, 0, 5, 1]) + bytes([26, 12, 7, 13, 15, 31, 1])
d = bytes(22) + bytes([4]) + b"".join(rec(i) for i in (1, 2, 3)) + end      # says 4, holds 3
body = bytes([L.SUB_TIME]) + len(d).to_bytes(2, "big") + d
if "--fixed" not in sys.argv:
    L.record_spans = lambda d, old=L.record_spans: None if d[22] != 3 else old(d)   # as 4.45.2 did
try:
    st = L.read_state(body)
    print("OK: read", len(st["patterns"]), "of", st["declared"], "-", localmode.count_off_message(st)[:40])
except L.LinkError as e:
    print("BUG:", e)
