"""Standalone: 4.41's calendar birthdays took "birthday" anywhere in a title,
so "Buy birthday present for Jim" lit the house in the Birthday pattern.
A birthday's own event is titled for it ("Jim Smith's birthday", "Birthday:
Mom"). Run: python3 tests/repro_min_calendar_birthday_words.py [--fixed]"""
import re, sys
FIXED = "--fixed" in sys.argv
ANYWHERE = re.compile(r"\b(birthday|b-day|bday|anniversary)\b", re.I)
OWN = re.compile(r"^\s*(?:(?:happy\s+)?(?:birthday|b-day|bday|anniversary)\b(?!\s+(?:party|present|gift|card|cake|dinner|planning))"
                 r"|.*\b(?:birthday|b-day|bday|anniversary)\W*$)", re.I)
titles = {"Mom's Birthday": True, "Jim Smith's birthday": True, "Birthday: Mom": True, "Our anniversary": True,
          "Happy birthday Ann!": True, "Buy birthday present for Jim": False, "Birthday party planning": False}
wrong = [t for t, want in titles.items() if bool((OWN if FIXED else ANYWHERE).search(t)) != want]
if wrong:
    print("BUG: these lit the house (or didn't) wrongly:", wrong)
    sys.exit(1)
print("OK: only a birthday's or anniversary's own event lights the house")
