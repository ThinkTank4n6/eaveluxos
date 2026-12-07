"""4.43 review #1: a list cut short once, then sent in full. read() must
still ask again on a fresh connection. Prints BUG or OK; --fixed runs it
against the fixed rule. No network: the controller is a stand-in."""
import sys

class LinkError(Exception): pass
class ShortList(LinkError): pass

answers = [ShortList("54 said, room for 49"), {"patterns": 54}]   # short once, then whole

def state():
    a = answers.pop(0)
    if isinstance(a, Exception): raise a
    return a

def read(fixed):
    for attempt in (1, 2):
        try:
            return state()
        except LinkError as e:
            if attempt == 2 or (not fixed and isinstance(e, ShortList)):   # 4.43 as built: gives up at once
                return None

got = read("--fixed" in sys.argv)
print("OK: the second answer was read" if got else "BUG: gave up on a list that came whole the second time")
