"""4.45.38 repro (Chris, Dec 27, 12:02 PM, on 4.45.37): "Music from this
computer" was started while the schedule had the lights off. The app sent
the controller its music settings and never switched the lights on, so
nothing lit (his camera agrees), and within a minute of each such show
Trimlight's cloud could no longer read the controller (three times of
three). Music zones has switched the lights on first since 4.34.1.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
controller = {"switch": 0, "mode": "pattern"}        # off, as the schedule left it at 12:02 PM
sent = []


def start_music_from_this_computer():
    sent.extend(["greeting", "clock and read"])
    if fixed:
        sent.append("lights on")                     # what Music zones sends first
        controller["switch"] = 1
    sent.append("music settings")
    controller["mode"] = "music"


start_music_from_this_computer()
lit = controller["switch"] == 1
print(f"{'OK' if lit else 'BUG'}: sent {', '.join(sent)}; the controller is in {controller['mode']} mode "
      f"with its lights {'on' if lit else 'off: nothing shows'}")
