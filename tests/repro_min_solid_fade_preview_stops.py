"""4.45.25 repro: a preview's first frame can be stamped a few thousandths
of a second before the preview started. Solid fade then looked up the
color before the first one, which isn't there; the error ended the
preview, and it stayed blank. Prints BUG, or OK with --fixed.
Nothing is contacted."""
import math
import sys

fixed = "--fixed" in sys.argv
colors = [(255, 0, 0), (0, 255, 0)]


def solid_fade(t, rate=13.0):
    """housefx.js colorsAt, mode 16, as JavaScript computes it."""
    if fixed:
        t = t if t > 0 else 0
    k = math.fmod(t * rate / 20, len(colors))      # JavaScript's %: keeps the sign
    j = math.floor(k)
    if j < 0:
        raise IndexError("cols[-1] is undefined")   # in JavaScript: a TypeError
    a, b = colors[j], colors[(j + 1) % len(colors)]
    return [a[m] + (b[m] - a[m]) * (k - j) for m in range(3)]


try:
    solid_fade(-0.004)
    print("OK: the first frame drew, so the preview keeps running")
except IndexError as e:
    print(f"BUG: the first frame failed ({e}), and nothing asks for the next one")
