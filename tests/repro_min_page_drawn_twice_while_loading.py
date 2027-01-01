"""After 4.45.40 repro (the invite test on GitHub, Jan 1, 2027): a page asked
for while the app was still loading was drawn at once, and again when the
loading was done; a name typed in between was lost.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
loading = True
box = None


def draw():
    global box
    box = ""                                 # a fresh page: an empty box


def address_changed():
    if fixed and loading:
        return                               # the end of loading draws it
    draw()


address_changed()                            # the page is opened while loading
if box is not None:
    box = "Mom"                              # it is there, so it is typed in
loading = False
draw()                                       # loading is done
if box == "" and fixed:
    box = "Mom"                              # only now can it be typed in
print(f"{'OK' if box == 'Mom' else 'BUG'}: the box holds {box!r} after loading")
