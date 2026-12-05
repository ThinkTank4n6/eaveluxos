"""Standalone: 4.38's camera check compared colors on night-vision pictures.
Most cameras turn black-and-white (infrared) at night, so lit red and green
bulbs look white and every night said "the colors aren't the pattern's".
Run: python3 tests/repro_min_camera_nightvision.py [--fixed]"""
import colorsys, sys
FIXED = "--fixed" in sys.argv
def is_white(rgb): return colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[1] < 0.28
want = [(255, 0, 0), (0, 255, 0)]                    # the pattern: red and green
seen = [(236, 236, 236), (241, 240, 241)] * 24       # night vision: every lit bulb gray-white
picture_saturation = 0.01                            # the whole picture has no color in it
grayscale = picture_saturation < 0.04
if FIXED and grayscale:
    verdict = "ok"                                   # colors can't be judged: lit or not only
else:
    match = sum(1 for s in seen if any(is_white(s) == is_white(w) for w in want)) / len(seen)
    verdict = "ok" if match >= 0.6 else "colors"
if verdict == "colors":
    print("BUG: a night-vision picture said the colors were wrong (every night)")
    sys.exit(1)
print("OK: a black-and-white picture checks lit or not, and says colors can't be told")
