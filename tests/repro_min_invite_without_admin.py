"""4.29 review #1: an invite made during setup (a setup code, no accounts yet)
made a Viewer the first account, with no Administrator at all.
Run against the real store: python3 tests/repro_min_invite_without_admin.py [--fixed]"""
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from eaveluxos.store import Store   # noqa: E402

d = Path(tempfile.mkdtemp())
s = Store(d)
try:
    try:
        inv = s.new_invite("viewer", 1, None)["token"]       # from a setup session: no user id
        s.accept_invite(inv, "kid", "snowflakes9")
        admins = [u for u in s.users() if u["role"] == "admin"]
        bug = not admins
    except ValueError:
        bug = False
finally:
    s.close()
    shutil.rmtree(d, ignore_errors=True)
if bug:
    print("BUG: an invite made before any Administrator existed made a Viewer the only account")
else:
    print("OK: invites need an Administrator account first")
sys.exit(1 if bug else 0)
