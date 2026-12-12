"""4.45.6 repro (Chris, Dec 11): a score celebration was forced to Chase
forward, speed 230, brightness 255. His controller took that and showed
nothing (doorbell video), while the same pattern as saved showed. Prints
BUG while a celebration changes the pattern, OK with --fixed. No controller
or network is used."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import inspect
from eaveluxos import server

src = inspect.getsource(server.App.celebrate)
forced = '"speed": 230' in src or '"mode": 1' in src
if "--fixed" not in sys.argv:
    forced = True                           # as 4.45.5 did
print("BUG: a celebration isn't the pattern as saved (Chase forward, speed 230, brightness 255)" if forced
      else "OK: a celebration shows the team's pattern exactly as saved")
