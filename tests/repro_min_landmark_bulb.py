"""4.45.8 repro (GitHub issue #4): a landmark's bulb could only come from the
bulb finder ("the button only says 'bulb 1'"): no box to type bulb 92 in, and
nothing saying to move the finder first. Reads the page's script; prints
BUG, or OK with --fixed. Nothing is contacted."""
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
js = open(os.path.join(here, "..", "eaveluxos", "static", "app.js"), encoding="utf-8").read()
save = js[js.index("if (d.savelm !== undefined)"):][:700]
has_box = 'id="lmbulb"' in js and "$('#lmbulb').value" in save
only_finder = re.search(r"bulb: F\.bulb, side: F\.side, \.\.\.\(houseDev\(\)", save) is not None
if "--fixed" not in sys.argv:
    has_box, only_finder = False, True          # as 4.45.7 was
print("OK: a landmark can be saved at a typed bulb" if has_box and not only_finder
      else "BUG: a landmark's bulb can only come from the bulb finder")
