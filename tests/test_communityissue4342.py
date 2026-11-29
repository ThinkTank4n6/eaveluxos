# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.34.2: sharing to the community library with an issue. Two owners (Jeff,
Nov 29, and one before) got as far as GitHub's "You need to fork this
repository to propose changes" and no further. An issue needs only a GitHub
account: the library checks it, and the owner's /approve adds it."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

from eaveluxos import community

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "tools" / "community-library"
sys.path.insert(0, str(LIB))
import issue_pattern  # noqa: E402

FALL = {"label": "Fall", "colors": ["#341202", "#561003", "#ff6300"], "counts": [4, 4, 4], "custom_mode": 0,
        "speed": 128, "brightness": 139}


def form_body(text):
    """As GitHub writes an issue from the Share a pattern form."""
    return f"### Pattern\n\n```json\n{text.strip()}\n```\n"


class Link(unittest.TestCase):
    def test_the_issue_form_filled_in(self):
        name, text = community.share_file(FALL, "Fall", "Jeff", "Autumn.", "fall")
        url = community.new_issue_url({}, "Fall", text)
        u = urllib.parse.urlparse(url)
        self.assertEqual((u.netloc, u.path), ("github.com", "/ThinkTank4n6/eaveluxos-patterns/issues/new"))
        q = urllib.parse.parse_qs(u.query)
        self.assertEqual(q["template"], ["share-a-pattern.yml"])
        self.assertEqual(q["title"], ["Pattern: Fall"])
        self.assertEqual(json.loads(q["pattern"][0]), json.loads(text))

    def test_not_on_github_or_too_long(self):
        self.assertIsNone(community.new_issue_url({"community": {"url": "https://example.org/lib/"}}, "a", "{}"))
        self.assertIsNone(community.new_issue_url({}, "a", "x" * 8000), "too long for an address: the file page instead")

    def test_the_form_matches(self):
        form = (LIB / ".github" / "ISSUE_TEMPLATE" / "share-a-pattern.yml").read_text(encoding="utf-8")
        self.assertIn("id: pattern", form, "the field the link fills in")
        self.assertIn('title: "Pattern: "', form)
        self.assertIn("render: json", form)


class Check(unittest.TestCase):
    def setUp(self):
        _, self.text = community.share_file(FALL, "Fall Colors", "Jeff", "Autumn.", "fall")

    def test_a_good_one(self):
        code, out = issue_pattern.check(form_body(self.text))
        self.assertEqual(code, 0, out)
        self.assertIn("passes the library's check", out)
        self.assertIn("patterns/fall-colors.json", out)

    def test_a_plain_issue_with_the_json_pasted(self):
        self.assertEqual(issue_pattern.check("Here it is:\n" + self.text + "\nThanks!")[0], 0)

    def test_refused(self):
        for body, says in (("", "empty"), ("Hello", "no pattern"), (form_body("{not json"), "isn't valid JSON"),
                           (form_body("[1, 2]"), "JSON object"),
                           (form_body(self.text.replace('"custom_mode": 0', '"custom_mode": 40')), "custom_mode"),
                           (form_body(self.text.replace('"pattern": {', '"pattern": {"saved": "x", ')), "saved"),
                           ("x" * 70000, "too long")):
            code, out = issue_pattern.check(body)
            self.assertEqual(code, 1, body[:40])
            self.assertIn(says, out)

    def test_what_comes_back_is_plain(self):
        """The issue's own words go into the reply: no code fences, no @mentions."""
        bad = self.text.replace('"pattern": {', '"pattern": {"`@everyone`": 1, ')
        code, out = issue_pattern.check(form_body(bad))
        self.assertEqual(code, 1)
        self.assertNotIn("`@everyone`", out)
        self.assertNotIn("@everyone", out)


class Add(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        _, self.text = community.share_file(FALL, "Fall", "Jeff", "Autumn.", "fall")

    def test_added_and_listed(self):
        code, out = issue_pattern.add(form_body(self.text), self.dir / "patterns")
        self.assertEqual(code, 0, out)
        f = self.dir / "patterns" / "fall.json"
        self.assertEqual(json.loads(f.read_text(encoding="utf-8")), json.loads(self.text))
        import build_index
        index, problems = build_index.build(self.dir)
        self.assertEqual(problems, {})
        self.assertEqual([p["id"] for p in index["patterns"]], ["fall"])

    def test_same_name_another_pattern(self):
        pats = self.dir / "patterns"
        issue_pattern.add(form_body(self.text), pats)
        _, other = community.share_file({**FALL, "colors": ["#FF0000", "#00FF00", "#0000FF"]}, "Fall", "Ann")
        code, out = issue_pattern.add(form_body(other), pats)
        self.assertEqual(code, 0, out)
        self.assertIn("patterns/fall-2.json", out)
        self.assertEqual(sorted(p.name for p in pats.iterdir()), ["fall-2.json", "fall.json"])

    def test_approved_twice(self):
        pats = self.dir / "patterns"
        issue_pattern.add(form_body(self.text), pats)
        code, out = issue_pattern.add(form_body(self.text), pats)
        self.assertEqual((code, len(list(pats.iterdir()))), (0, 1))
        self.assertIn("already in the library", out)

    def test_a_bad_one_writes_nothing(self):
        code, out = issue_pattern.add("nothing here", self.dir / "patterns")
        self.assertEqual(code, 1)
        self.assertFalse((self.dir / "patterns").exists())

    def test_names_stay_in_patterns(self):
        _, t = community.share_file(FALL, "x", "Jeff")
        d = json.loads(t)
        d["name"] = "../../.github/workflows/evil"
        code, out = issue_pattern.add(form_body(json.dumps(d)), self.dir / "patterns")
        self.assertEqual(code, 0, out)
        self.assertEqual([p.name for p in (self.dir / "patterns").iterdir()], ["github-workflows-evil.json"])

    def test_the_command(self):
        lib = self.dir / "lib"
        shutil.copytree(LIB, lib, ignore=shutil.ignore_patterns("__pycache__"))
        env = {**os.environ, "BODY": form_body(self.text), "PYTHONIOENCODING": "cp1252"}   # as on Windows
        r = subprocess.run([sys.executable, "-I", "issue_pattern.py", "check"], cwd=lib, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run([sys.executable, "-I", "issue_pattern.py", "add"], cwd=lib, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((lib / "patterns" / "fall.json").exists())
        self.assertIn("\u2705", r.stdout, "written as UTF-8 whatever the console's code page")
        env["BODY"] = "junk"
        r = subprocess.run([sys.executable, "-I", "issue_pattern.py", "check"], cwd=lib, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 1)


class Workflow(unittest.TestCase):
    """The issue's text is untrusted: it must never be written into a command."""

    def setUp(self):
        self.wf = (LIB / ".github" / "workflows" / "from-issue.yml").read_text(encoding="utf-8")

    def test_issue_text_only_through_the_environment(self):
        for line in self.wf.splitlines():
            if "github.event.issue.body" in line or "github.event.comment.body" in line or "github.event.issue.title" in line:
                self.assertTrue(re.match(r"\s*(BODY:|if:|github\.event_name|startsWith|contains)", line.strip()) or
                                line.strip().startswith(("BODY:", "if:", "github.event_name", "startsWith")), line)
        run_blocks = re.findall(r"run: \|?\n?((?:.*\n)*?)(?=\s+- name:|\Z)", self.wf)
        for block in run_blocks:
            self.assertNotIn("${{", block, "no expressions inside a command")

    def test_only_the_owner_approves(self):
        self.assertIn("'/approve'", self.wf)
        self.assertIn('["OWNER", "MEMBER", "COLLABORATOR"]', self.wf)
        self.assertIn("github.event.comment.author_association", self.wf)

    def test_index_rebuilt_in_the_same_run(self):
        """A push by the workflow's own token doesn't start Build index."""
        self.assertIn("python3 build_index.py", self.wf)
        self.assertIn("concurrency:", self.wf)


if __name__ == "__main__":
    unittest.main()
