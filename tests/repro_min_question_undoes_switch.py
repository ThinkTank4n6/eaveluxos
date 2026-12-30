"""4.45.41 repro (Chris, Dec 30, five Wireshark captures): Off or On, refused.
His controller drops an on or off sent right after a question ("are the lights
on?"), and every retry went out 0.6 seconds after one. Prints BUG, or OK with
--fixed. Nothing is contacted; the clock is pretend."""
import sys

GAP = 5.0 if "--fixed" in sys.argv else 0.0
clock, asked, lights = 0.0, 0.0, "off"          # the last question was just now


def ask():
    global asked
    asked = clock
    return lights


def switch(want):
    global clock, lights
    clock += max(0.6, asked + GAP - clock)       # a new connection takes 0.6 seconds
    if clock - asked >= 3:
        lights = want


tries = 0
while tries < 3 and lights != "on":
    switch("on")
    tries += 1
    clock += 5
    ask()
print(f"{'OK' if lights == 'on' else 'BUG'}: \"on\" sent {tries} time(s), the lights are {lights}")
