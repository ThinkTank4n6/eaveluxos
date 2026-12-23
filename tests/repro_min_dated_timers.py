"""4.45.16 repro: after its patterns a controller sends a rotation, a byte,
its two daily timers, then the pattern showing. The byte was 0 on every
controller until Dec 21: it's how many dated (calendar) timers follow, ten
bytes each. With any, the daily timers weren't found, and a controller that
also says one pattern more than it holds couldn't be read at all.
Made-up timers. Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
DATED = [bytes([1, 3, 11, 15, 11, 27, 16, 57, 22, 15]), bytes([2, 5, 10, 12, 10, 31, 18, 44, 22, 5])]
TAIL = bytes([1, 7, 2, len(DATED)]) + b"".join(DATED) + bytes([1, 4, 1, 17, 0, 23, 0, 0, 1, 0, 0, 0, 0, 0, 2])


def daily(tail):
    at = 2 + tail[0] + 1
    if fixed:                                                     # 4.45.16
        at += 10 * tail[at - 1]
    on, pattern, _, sh, sm, eh, em = tail[at:at + 7]
    if on not in (0, 1) or sh > 24 or eh > 24 or sm > 59 or em > 59 or tail[at + 14] not in (1, 2):
        return None
    return f"pattern {pattern}, {sh}:{sm:02d} to {eh}:{em:02d}"


got = daily(TAIL)
print(f"OK: daily timer 1 is {got}" if got else "BUG: the daily timers weren't found, so the answer isn't read")
