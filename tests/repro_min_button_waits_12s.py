"""4.45.21 repro: the controller ignores a request (it often does on a new
connection), so the app waits 12 seconds and asks again. A button pressed
during that wait had to sit it out, and then the OLDER order went out once
more before the new one.
Prints BUG, or OK with --fixed. Nothing is contacted; the clock is made up."""
import sys

fixed = "--fixed" in sys.argv
RECONNECT_WAIT, PRESSED_AT = 12.0, 2.0     # seconds; the button is pressed 2 s in
clock, sent = [0.0], []


def newer_asked():
    return clock[0] >= PRESSED_AT


def send(what):
    """One try that the controller ignores, a wait, then a second try."""
    waited = 0.0
    while waited < RECONNECT_WAIT:         # the wait before asking again
        if fixed and newer_asked():        # 4.45.21: it gives way here
            return False
        clock[0] += 0.05
        waited += 0.05
    sent.append(what)                      # the second try, answered
    return True


send("the schedule's pattern")
sent.append("the button's pattern")
delay = clock[0] - PRESSED_AT
print(f"{'OK' if delay < 1 else 'BUG'}: the button waited {delay:.1f} s; sent: {', '.join(sent)}")
