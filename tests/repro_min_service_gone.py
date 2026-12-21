"""4.45.13 review #1: an update under the start-up service ends by closing
this copy and counting on the service to start the app again. What this
copy may do was worked out once, when it started. Start automatically
turned off since then removes the service, so the update would close the
only copy with nothing to start another. Prints BUG, or OK with --fixed.
Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
service = {"starts it again": True}
plan = {"closes and leaves it to the service": service["starts it again"]}     # worked out at start
service["starts it again"] = False                                             # Start automatically: off

running = 1
if plan["closes and leaves it to the service"] and (not fixed or service["starts it again"]):   # 4.45.13: looked at again
    running -= 1                                   # this copy closes
    running += service["starts it again"]          # the service's turn
print("OK: the update is refused and this copy keeps running" if running == 1
      else "BUG: the update closed the only copy and nothing started another; the lights have no schedule")
