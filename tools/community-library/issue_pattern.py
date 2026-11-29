#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""A pattern shared with an issue (4.34.2), for the Pattern from an issue
workflow. The issue's text comes in the BODY environment variable; it is
untrusted, so it's only ever parsed as JSON and checked exactly as a file in
patterns/ is (build_index.check_file).

    python3 issue_pattern.py check   # the answer to post on the issue (exit 1: it can't be added)
    python3 issue_pattern.py add     # write it into patterns/ (exit 1: it can't), and say so

Standard library only.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))              # (found beside it, however Python was started)
import build_index  # noqa: E402
MAX_BODY = 60_000
FENCE = re.compile(r"```(?:json)?\s*\n(.*?)\n\s*```", re.S)


class Refused(Exception):
    pass


def pattern_text(body: str) -> str:
    """The pattern's JSON from the issue: the form's fenced block, or the
    first {...} in a plain issue."""
    if not body or not body.strip():
        raise Refused("The issue is empty: use **Share to the community library** in EaveLuxOS, which fills it in.")
    if len(body) > MAX_BODY:
        raise Refused("The issue is too long to be one pattern.")
    m = FENCE.search(body)
    text = m.group(1) if m else body[body.find("{"):body.rfind("}") + 1] if "{" in body else ""
    if not text.strip():
        raise Refused("There's no pattern in the issue: use **Share to the community library** in EaveLuxOS, which fills it in.")
    return text.strip()


def pattern_id(name: str) -> str:
    pid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60].strip("-")
    return pid if build_index.ID_RE.fullmatch(pid or "") else "pattern"


def checked(body: str) -> tuple[str, dict, str]:
    """(id, the file's data, the file's text), checked as the library checks
    a file; Refused with the reasons otherwise."""
    text = pattern_text(body)
    try:
        data = json.loads(text)
    except ValueError as e:
        raise Refused(f"The pattern isn't valid JSON ({e.msg}, line {e.lineno}).") from None
    if not isinstance(data, dict):
        raise Refused("The pattern must be a JSON object.")
    pid = pattern_id(str(data.get("name") or ""))
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / f"{pid}.json"
        p.write_text(text + "\n", encoding="utf-8")
        entry, errs = build_index.check_file(p)
    if errs:
        raise Refused("It can't be added yet:\n" + "\n".join(f"- {_plain(e)}" for e in errs))
    return pid, data, text + "\n"


def free_name(pid: str, text: str, folder: Path) -> str | None:
    """The file name to use: the pattern's own id, or id-2 to id-9 when
    another pattern has that name. None when this very file is there."""
    for n in range(1, 10):
        cand = pid if n == 1 else f"{pid[:57]}-{n}"
        f = folder / f"{cand}.json"
        if not f.exists():
            return cand
        if f.read_text(encoding="utf-8") == text:
            return None
    raise Refused(f"There are already 9 patterns named like “{pid}”: rename it and share it again.")


def _plain(s: str) -> str:
    """Text from the issue, safe inside the answer (no code fences or mentions)."""
    return str(s).replace("`", "'").replace("@", "@​")[:300]


def check(body: str) -> tuple[int, str]:
    try:
        pid, data, _ = checked(body)
    except Refused as e:
        return 1, f"❌ {e}\n\nEdit the issue to fix it, or share it again from EaveLuxOS; it's checked again on every edit."
    return 0, (f"✅ **{_plain(data['name'])}** passes the library's check (it will be `patterns/{pid}.json`).\n\n"
               "It appears in **Patterns › Community** once the library's owner has tried it and approved it "
               "(by commenting `/approve`).")


def add(body: str, folder: Path) -> tuple[int, str]:
    try:
        pid, data, text = checked(body)
        name = free_name(pid, text, folder)
    except Refused as e:
        return 1, f"❌ Couldn't add it. {e}"
    if name is None:
        return 0, f"✅ **{_plain(data['name'])}** is already in the library."
    folder.mkdir(exist_ok=True)
    (folder / f"{name}.json").write_text(text, encoding="utf-8")
    return 0, (f"✅ Added as `patterns/{name}.json`. **{_plain(data['name'])}** appears in **Patterns › Community** "
               "within 15 minutes (or straight away with Refresh). Thank you for sharing it!")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    # 4.34.3: the answers use ✅ and ❌; a Windows console's own code page
    # can't write them (GitHub's Windows tests failed on this)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    body = os.environ.get("BODY", "")
    if argv[:1] == ["check"]:
        code, out = check(body)
    elif argv[:1] == ["add"]:
        code, out = add(body, HERE / "patterns")
    else:
        print(__doc__)
        return 2
    print(out)
    return code


if __name__ == "__main__":
    sys.exit(main())
