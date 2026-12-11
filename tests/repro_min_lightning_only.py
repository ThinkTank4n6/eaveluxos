"""4.45.4 repro (Jeff, Dec 10): a controller whose byte before its effects
lists is 01 (four Lightning patterns, no Snowflake) had its effects called
"not laid out as seen". His answer's last 23 bytes. Prints BUG, or OK with
--fixed. No controller is contacted."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from eaveluxos import lanlink as L

tail = bytes.fromhex("3c 01 04 010b0712 04 0001000b00070012 00 1a0c0a001a0704".replace(" ", ""))
if "--fixed" not in sys.argv:
    old = lambda d: None if d[-22] & 0x03 != 0x03 else L.read_effects(d)   # 4.45.3 needed 03
    got = old(tail)
else:
    got = L.read_effects(tail)
print(f"OK: Lightning on {[n for k, n in got]}" if got else "BUG: effects not read")
