"""4.45.27 repro: putting a backup back swaps the house photos in, and
puts them back if anything fails. When putting one back failed too (the
disk was full), the record of what to undo was removed all the same and
the answer was "Nothing was changed". Prints BUG, or OK with --fixed.
Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
disk = {"front.jpg": "the backup's photo", "front.jpg.before": "the photo from before", "journal": "front.jpg"}


def swap_back(rename_works):
    stuck = []
    if rename_works:
        disk["front.jpg"] = disk.pop("front.jpg.before")
    else:
        stuck.append("front.jpg")
    if fixed and stuck:
        return "A photo from before couldn't be put back. Restart to put it back."   # and the record stays
    disk.pop("journal", None)
    return "Nothing was changed."


def next_start():
    if "journal" in disk and "front.jpg.before" in disk:
        disk["front.jpg"] = disk.pop("front.jpg.before")
        del disk["journal"]


said = swap_back(rename_works=False)
next_start()
wrong = said == "Nothing was changed." and disk["front.jpg"] != "the photo from before"
print(f"{'BUG' if wrong else 'OK'}: said \"{said}\"; after the next start the house shows {disk['front.jpg']}")
