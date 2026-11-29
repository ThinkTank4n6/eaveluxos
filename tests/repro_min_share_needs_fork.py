"""Standalone (no app, no network): Jeff, Nov 29. Share to the community
library opened GitHub's new-file page in a repository he can't write to, and
GitHub answered "You need to fork this repository to propose changes". An
issue needs no fork: anyone signed in can open one.
Run: python3 tests/repro_min_share_needs_fork.py [--fixed]"""
import sys
import urllib.parse

FIXED = "--fixed" in sys.argv
REPO = "ThinkTank4n6/eaveluxos-patterns"


def github(url: str, can_write: bool) -> str:
    """What GitHub does with each page, for someone who isn't the owner."""
    path = urllib.parse.urlparse(url).path
    if path.startswith(f"/{REPO}/new/") and not can_write:
        return "You need to fork this repository to propose changes."
    if path == f"/{REPO}/issues/new":
        return "The Share a pattern form, filled in"
    return "?"


if FIXED:
    url = f"https://github.com/{REPO}/issues/new?" + urllib.parse.urlencode({"template": "share-a-pattern.yml", "pattern": "{}"})
else:
    url = f"https://github.com/{REPO}/new/main?" + urllib.parse.urlencode({"filename": "patterns/fall.json", "value": "{}"})
page = github(url, can_write=False)
if "fork" in page:
    print(f"BUG: Jeff pressed Open GitHub and got: {page}")
    sys.exit(1)
print(f"OK: Jeff pressed Open GitHub and got: {page}")
