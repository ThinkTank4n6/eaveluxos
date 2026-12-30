"""4.45.40 repro (Chris's log, Dec 29, 3:22:06 PM, and Dec 25 twice): his
controller refused "on". Since 4.45.35 the app writes what the controller
reports about itself at that moment, to find the cause. It asked the
controller a second time for that report, and a refusing controller left
that read unanswered (0 bytes), so the line was never written. The answer
that had just said "off" was itself the full report, and was thrown away.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
ANSWER = bytes([0]) + bytes(22) + b"timers, effects and clock"     # switch 0, then the rest
asked = 0
kept = {}


def ask_controller():
    """It answers the first question on a connection and ignores the next."""
    global asked
    asked += 1
    return ANSWER if asked == 1 else b""


def its_switch():
    body = ask_controller()
    if fixed:
        kept["last"] = body                 # the whole answer, not only its first byte
    return body[0]


def report_while_refusing():
    body = kept.get("last") if fixed else ask_controller()
    return f"switch {body[0]}, {len(body)} bytes" if body else None


says = its_switch()                          # "on" was sent; it says 0
line = report_while_refusing()
print(f"{'OK' if line else 'BUG'}: it says its lights are {'on' if says else 'off'}; "
      f"the log's report: {line or 'nothing (the second read came back empty)'}")
