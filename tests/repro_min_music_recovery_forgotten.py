"""4.45.39 repro (a second program's review, EL39-01): a music show ends
with the lights going off, and the pattern that takes the controller out of
music mode can't be shown at that moment. "Off" is sent all the same, as it
must be. As first written the app then forgot the controller was still in
music mode, so nothing ever tried again. Prints BUG, or OK with --fixed.
Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
in_music = {"TL-1"}                       # controllers a show may have left in music mode
sent = []


def show_pattern(dev, reachable):
    if reachable:
        sent.append("pattern")
        in_music.discard(dev)             # (fixed: only a pattern that got there clears it)
    return reachable


def lights_off(dev, reachable):
    if dev in in_music:
        show_pattern(dev, reachable)
    sent.append("off")
    if not fixed:
        in_music.clear()                  # as first written: cleared whatever happened


lights_off("TL-1", reachable=False)       # the show ends during a moment's network fault
lights_off("TL-1", reachable=True)        # Off pressed again a minute later
ok = sent == ["off", "pattern", "off"]
print(f"{'OK' if ok else 'BUG'}: sent {', '.join(sent)}; "
      f"{'the second off showed the pattern first' if ok else 'the controller is still in music mode and nothing will try again'}")
