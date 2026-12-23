"""4.45.17 repro: on Dec 18 and Dec 22 the controller, Trimlight's cloud
and the sports schedule all timed out together for hours. The log said
"timed out" three ways and nothing more, and a restart of the computer
cures a dropped network and a stuck app alike, so nobody could say which
it was. With --fixed the app checks for itself and says.
Made-up answers. Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
LOG = ["Couldn't reach the controller at 10.0.0.5 (port 8586): timed out",
       "Network error calling /v1/oauth/resources/device/update: timed out",
       "Couldn't reach the schedule service: timed out"]
FACTS = {"address": "10.0.0.20", "app_connects": False, "ping_router": False, "ping_internet": False}


def verdict(f):                                                   # 4.45.17 (netcheck.verdict, in short)
    if not f["address"]:
        return "this computer has no network connection"
    if not f["app_connects"]:
        return ("the computer is online but this app's connections fail" if f["ping_internet"] else
                "this computer can't reach its own router" if not f["ping_router"] else "the internet is down behind the router")
    return "the network works now"


if fixed:
    LOG.append("Network check: " + verdict(FACTS))
said = [line for line in LOG if "Network check" in line]
print(f"OK: {said[0]}" if said else f"BUG: {len(LOG)} lines say 'timed out'; none says whether it's the computer, the internet or the app")
