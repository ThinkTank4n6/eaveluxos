"""4.45.41 repro (Chris, Dec 30, three Wireshark captures): Off, then Flyers,
and the lights stayed dark. His controller drops an "on" when a live pattern
follows it at once; it keeps a live pattern sent while it is off. Prints BUG,
or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
ctl = {"on": False, "settled": False, "shows": None}


def send(what):
    if what == "on":
        ctl["on"], ctl["settled"] = True, False
    else:                                        # a live pattern
        if ctl["on"] and not ctl["settled"]:
            ctl["on"] = False
        ctl["shows"] = what


def ask():
    ctl["settled"] = ctl["settled"] or ctl["on"]
    return ctl["on"]


for step in (("Flyers", "on") if fixed else ("on", "Flyers")):
    send(step)
for _ in range(2):                               # asked; "on" again when it says off; the colors again when due
    if not ask():
        send("on")
    if not fixed or ask():
        send("Flyers")
print(f"{'OK' if ctl['on'] else 'BUG'}: Off, then {ctl['shows']}: the lights are {'on' if ctl['on'] else 'dark'}")
