"""4.45.20 repro: tick a box, then untick it while the first save is still
on its way. The page compared each click with the settings as last saved,
and those only changed when a save came back. So the second click looked
like "no change" and nothing more was sent: the box showed unticked and
was saved ticked.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
server = {"on": False}                 # what the app computer holds
page = dict(server)                    # what the page compares a click with
queue = []


def click(value):
    if page["on"] != value:            # only what changed is sent
        queue.append(value)
    if fixed:
        page["on"] = value             # 4.45.20: the page goes by the change at once


click(True)                            # ticked: its save sets off
click(False)                           # unticked before that save has come back
for value in queue:                    # the saves arrive, in order
    server["on"] = value
print("OK: unticked on the page and saved unticked" if server["on"] is False
      else "BUG: the box shows unticked, and it was saved ticked")
