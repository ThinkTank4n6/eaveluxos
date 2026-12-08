"""4.44 review #1: a goal taken back by VAR (1-0 back to 0-0) kept the highest
score at 1, so the team's next real goal (1-0 again, 20 minutes later) wasn't
celebrated. Prints BUG or OK; --fixed lets a take-back that lasts 5 minutes
lower the highest score. No network: the scores are typed in here."""
import sys

FIXED, RESET = "--fixed" in sys.argv, 300
high, last, low_since, parties = None, None, None, []
for t, score in [(0, 0), (60, 1), (120, 0), (180, 1), (240, 0), (1300, 1)]:  # goal, VAR, restored, VAR again, new goal
    if FIXED and low_since is not None and t - low_since >= RESET:
        high = last                           # the take-back stood: that was the score
    if high is not None and score > high:
        parties.append(t)
    high = score if high is None else max(high, score)
    low_since = (low_since if low_since is not None else t) if score < high else None
    last = score
print("OK: the goal and the new goal celebrated, the restored one not" if parties == [60, 1300]
      else f"BUG: celebrated at {parties}, not at 60 and 1300 seconds")
