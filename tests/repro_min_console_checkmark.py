"""Standalone: GitHub's Windows tests, Nov 29. issue_pattern.py printed its
answer (with a check mark) to a console whose code page (cp1252) has no check
mark, and crashed with UnicodeEncodeError.
Run: python3 tests/repro_min_console_checkmark.py [--fixed]"""
import io
import sys

FIXED = "--fixed" in sys.argv
out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")     # a Windows console
if FIXED:
    out.reconfigure(encoding="utf-8")                        # 4.34.3
try:
    print("✅ Fall passes the library's check", file=out)
    out.flush()
except UnicodeEncodeError as e:
    print(f"BUG: UnicodeEncodeError: {e}")
    sys.exit(1)
print("OK: the answer was written")
