"""4.45.14 repro (GitHub issue #8): a backup restored on a new computer ran
every controller. Restore keeps "where this computer runs the app" (its
address and port), and kept that whole section of the settings, which also
holds which controllers this app runs. On a new install that list is empty,
and empty means all of them. Prints BUG, or OK with --fixed. Nothing is
contacted."""
import sys

fixed = "--fixed" in sys.argv
backup = {"service": {"devices": ["front"], "web_port": 8787}}        # the old computer ran the Front only
here = {"service": {"devices": [], "web_port": 9000}}                 # a new install: nothing chosen yet

restored = dict(backup)
if fixed:
    restored["service"] = {**backup["service"], "web_port": here["service"]["web_port"]}   # only the port stays
else:
    restored["service"] = here["service"]                                                   # the whole section stayed
runs = restored["service"]["devices"] or ["front", "deck"]            # empty: every controller in the account
print("OK: only the Front is run, on this computer's port" if runs == ["front"] and restored["service"]["web_port"] == 9000
      else f"BUG: after the restore this app runs {' and '.join(runs)}; the Deck was left out on purpose")
