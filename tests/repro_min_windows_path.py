"""4.45.15 repro: the Windows test run failed on 4.45.14. A copy installed
from the .deb lives under /opt and is told to install the new package the
same way. The check read the path as text, and Windows writes the same path
with backslashes, so on Windows the check missed and a different reason was
given. No real computer was affected: only a Linux copy is ever asked.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys
from pathlib import PurePosixPath, PureWindowsPath

fixed = "--fixed" in sys.argv


def why(exe):
    text = exe.as_posix() if fixed else str(exe)          # 4.45.15
    if text.startswith(("/opt/", "/usr/")):
        return "installed as a package (.deb)"
    return "can't write to its own folder"


got = {name: why(kind("/opt/eaveluxos/eaveluxos")) for name, kind in (("Linux", PurePosixPath), ("Windows", PureWindowsPath))}
print(("OK: " if len(set(got.values())) == 1 else "BUG: ") + ", ".join(f"asked on {k}: {v}" for k, v in got.items()))
