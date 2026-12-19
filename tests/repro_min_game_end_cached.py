"""4.45.10 repro: game-time lights never ended with the game. The schedule
remembers each rule's window for a date; the scheduler asks during the game,
so the window remembered was the one that runs until the longest a game
could last, and the final score never shortened it. Minutes after midnight;
prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

ENDED = {}                                   # date -> when the final score came
LONGEST, AFTER = 20 * 60 + 15 + 240, 15      # an 8:15 PM NFL game: until 12:15 AM at the latest


def window(day):
    return 20 * 60, min(LONGEST, ENDED.get(day, LONGEST) + AFTER)


def remembered(cache, day, fixed):
    key = (day, ENDED.get(day)) if fixed else day      # 4.45.10: the final score is part of the key
    if key not in cache:
        cache[key] = window(day)
    return cache[key]


fixed, cache = "--fixed" in sys.argv, {}
remembered(cache, "Monday", fixed)           # the scheduler, during the game
ENDED["Monday"] = 23 * 60 + 20               # final score at 11:20 PM
end = remembered(cache, "Monday", fixed)[1]
print("OK: the team's colors end at 11:35 PM, 15 minutes after the final" if end == 23 * 60 + 35
      else f"BUG: the team's colors stay on until {end // 60 % 12 or 12}:{end % 60:02d} AM, {end - ENDED['Monday']} minutes after the final")
