"""4.45.11 repro: a season hid the holidays inside it. Every picked holiday
ranked 210, and on a tie the first on the list wins, so Lent listed above
St. Patrick's Day ran its purple on March 17 (Advent did the same to
Christmas Eve and Hanukkah). A season now ranks 208. Prints BUG, or OK with
--fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
picked = [("Lent", "season"), ("St. Patrick's Day", "day")]          # in the order they were added
rank = lambda kind: 208 if fixed and kind == "season" else 210
tonight = [(name, rank(kind)) for name, kind in picked]              # March 17: both apply
winner = max(tonight, key=lambda r: r[1])[0]                         # ties: the first listed wins
print(f"OK: March 17 shows {winner}" if winner == "St. Patrick's Day"
      else f"BUG: March 17 shows {winner}; St. Patrick's Day never runs")
