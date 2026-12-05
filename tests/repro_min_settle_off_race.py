"""Standalone (no app, no network): 4.34.5's "send it again once the
controller has started" checked that nothing newer was sent, then waited for
the connection. An Off that took the connection first was followed by the old
pattern. Run: python3 tests/repro_min_settle_off_race.py [--fixed]"""
import sys

FIXED = "--fixed" in sys.argv
gen = {"dev": 1}
sent = []


def connection(fn):          # one command at a time on the controller's connection
    return fn()


g = gen["dev"]               # the "again" timer fires
ok = gen["dev"] == g         # nothing newer yet: it goes to send
gen["dev"] += 1              # meanwhile Off is pressed and gets the connection first
connection(lambda: sent.append("off"))
if ok:
    connection(lambda: (gen["dev"] == g if FIXED else True) and sent.append("pattern"))
if sent[-1] == "pattern":
    print("BUG: the old pattern was sent after Off:", sent)
    sys.exit(1)
print("OK: Off was the last thing sent:", sent)
