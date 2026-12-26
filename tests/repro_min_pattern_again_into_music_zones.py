"""4.45.35 repro (Chris's log, Dec 25, 5:29:35 PM): 8 seconds after "on" the
pattern is sent again. A Music zones show had started in between and held
the controller's one connection; the command opened a second one, got no
answer, and the home network was set aside for five minutes.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
show = {"music from this computer": False, "music zones on this controller": True}
set_aside = []


def usable():
    if show["music from this computer"]:
        return False
    return not (fixed and show["music zones on this controller"])


def send_pattern_again():
    if not usable():
        return                                   # left alone: the show has the connection
    answered = not show["music zones on this controller"]      # it takes one connection
    if not answered:
        set_aside.append("home network set aside for 5 minutes")


send_pattern_again()
print(f"{'BUG' if set_aside else 'OK'}: the pattern sent again during a Music zones show: {set_aside[0] if set_aside else 'not sent'}")
