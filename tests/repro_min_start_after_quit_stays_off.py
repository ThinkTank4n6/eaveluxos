"""4.45.32 repro (Chris's log, Dec 23, 8:08 PM): Quit hands the lights to
the controller's own timers. Started again later, the app set the lights
over the home network before it had read anything from Trimlight's cloud,
so it didn't know the cloud still had Timer mode and didn't tell it; the
cloud put the controller back on its timers and the lights stayed off.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
cloud = {"switch": 2}                    # 2: Timer mode, as Quit left it
controller = {"switch": 2}
known = {}                               # what the app has heard from the cloud this run


def list_controllers():
    if fixed:
        known["switch"] = cloud["switch"]          # the list says it; it used to be thrown away


def lights_on_over_the_home_network():
    controller["switch"] = 1
    if known.get("switch") == 2:                   # the rule since 4.29.1
        cloud["switch"] = 1


def the_clouds_next_read():
    if cloud["switch"] == 2:
        controller["switch"] = 2                   # back on its own timers: at 8 PM, off


list_controllers()
lights_on_over_the_home_network()
the_clouds_next_read()
on = controller["switch"] == 1
print(f"{'OK' if on else 'BUG'}: after the start the controller is {'on, as scheduled' if on else 'back on its own timers'}")
