"""4.45.14 repro (GitHub issue #7): "Invalid parameter [mode]". The newer
animations (17-22: Full strobe, Twinkle, Firework, Inside out, Dissolve,
Juggle) go over the home network; Trimlight's cloud lists 0-16 only, so
through the cloud the closest of those is sent. The check that did the
swap looked for category 2. A pattern of your own colors is category 1, so
the swap never happened and the cloud refused the pattern at every check.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

STAND_IN = {17: 15, 18: 5, 19: 5, 20: 3, 21: 16, 22: 1}
fixed = "--fixed" in sys.argv


def cloud_safe(p):
    custom = p["category"] != 0 if fixed else p["category"] == 2          # 4.45.14
    return {**p, "mode": STAND_IN[p["mode"]]} if custom and p["mode"] > 16 else p


def cloud(p):                                    # Trimlight's cloud: 0-16 for a pattern of your own colors
    return "ok" if p["mode"] <= (179 if p["category"] == 0 else 16) else "code 12000 (Invalid parameter [mode].)"


answer = cloud(cloud_safe({"category": 1, "mode": 19, "pixels": ["red", "white"]}))     # Firework
print("OK: Firework goes to the cloud as Twinkle fade, its stand-in" if answer == "ok"
      else f"BUG: Can't reach the lights right now: effect/preview failed: {answer}")
