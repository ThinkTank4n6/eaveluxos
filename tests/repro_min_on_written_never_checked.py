"""4.45.33 repro (Chris, Dec 24, 8:43 AM): "lights on" was written to the
controller's connection, the log and Home said on, and the lights stayed
dark. The controller doesn't answer an on/off, and the app never asked it
afterwards. Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
controller = {"switch": 0, "ignores": 1}     # it takes in one command and does nothing with it
log = []


def send_on():
    if controller["ignores"]:
        controller["ignores"] -= 1
    else:
        controller["switch"] = 1
    log.append("lights on")                  # written to the connection: all the app ever knew


send_on()
if fixed:
    for _ in range(2):                       # asked 5 and 11 seconds later; the command again if it says otherwise
        if controller["switch"] != 1:
            send_on()
on = controller["switch"] == 1
print(f"{'OK' if on else 'BUG'}: the log says {log[-1]!r}, sent {len(log)} time(s); the controller says "
      f"{'on' if on else 'off'}")
