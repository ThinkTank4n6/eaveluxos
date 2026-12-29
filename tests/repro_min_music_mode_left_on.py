"""4.45.39 repro (Chris's log, Dec 28, 3:29 to 3:31 PM, on 4.45.38; also
Dec 25 and twice on Dec 27): a music show ended while the schedule had the
lights off. The app sent "off" and nothing else, so the controller stayed in
music mode, and 30 seconds later Trimlight's cloud could no longer read it
("unable to identify effect boundary") until the sunset "on" and pattern.
Seven more "off" commands that afternoon did not clear it; a pattern did,
every time. Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
controller = {"switch": 1, "mode": "music"}          # as the show left it at 3:31:21 PM
sent = []


def send(what):
    sent.append(what)
    if what == "pattern":
        controller["mode"] = "pattern"               # what cleared it on Dec 27 and at each sunset
    if what == "off":
        controller["switch"] = 0                     # the mode is left as it was


def show_ends_with_the_lights_going_off():
    if fixed:
        send("pattern")                              # the one the On button would show, for a moment
    send("off")


show_ends_with_the_lights_going_off()
readable = controller["mode"] != "music"
print(f"{'OK' if readable else 'BUG'}: sent {', '.join(sent)}; the controller is off in {controller['mode']} mode: "
      f"Trimlight's cloud {'can' if readable else 'can no longer'} read it")
