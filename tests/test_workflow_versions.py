# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""GitHub workflows use actions that run on Node.js 24. GitHub removed Node 20
from its runners in September 2026, so older majors would stop working."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml")) + \
    sorted((ROOT / "tools" / "community-library" / ".github" / "workflows").glob("*.yml"))
# The first major version of each action that runs on Node 24.
NODE24 = {"actions/checkout": 5, "actions/setup-python": 6, "actions/upload-artifact": 6,
          "actions/download-artifact": 7, "softprops/action-gh-release": 3,
          "github/codeql-action": 4}        # 4.45.35 (its init and analyze parts)


class WorkflowVersionTests(unittest.TestCase):
    def test_found_the_workflows(self):
        self.assertEqual({p.name for p in WORKFLOWS}, {"release.yml", "tests.yml", "security.yml", "check.yml", "index.yml",
                                                     "from-issue.yml", "mobile.yml", "testflight.yml"})

    def test_every_action_runs_on_node_24(self):
        seen = set()
        for wf in WORKFLOWS:
            # "@v6", or (4.45.29) "@<the commit>  # v3.1.0"
            for action, ver in re.findall(r"uses:\s*([\w.-]+/[\w.-]+)(?:/[\w./-]+)?@(?:[0-9a-f]{40}\s+#\s*)?v(\d+)",
                                              wf.read_text(encoding="utf-8")):
                seen.add(action)
                with self.subTest(workflow=wf.name, action=action):
                    self.assertIn(action, NODE24, "a new action: add its first Node 24 major to NODE24")
                    self.assertGreaterEqual(int(ver), NODE24[action])
        self.assertEqual(seen, set(NODE24))

    def test_the_step_that_publishes_is_held_to_one_commit(self):
        """4.45.29: the only action not written by GitHub, and the one that may publish."""
        for wf in WORKFLOWS:
            text = wf.read_text(encoding="utf-8")
            self.assertEqual(len(re.findall(r"uses:", text)), len(re.findall(r"^\s*- uses:\s*\S+@\S+", text, re.M)), wf.name)
            for action, ref in re.findall(r"uses:\s*([\w.-]+/[\w.-]+)(?:/[\w./-]+)?@(\S+)", text):
                if not action.startswith("actions/"):
                    with self.subTest(workflow=wf.name, action=action):
                        self.assertRegex(ref, r"^[0-9a-f]{40}$", "by its commit, not by a label that can be moved")
        rel = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("softprops/action-gh-release@b8fc24e13ab96efed5a0dd7ec0e96411a26065e3  # v3.1.0", rel)

    def test_the_security_scans(self):
        """4.45.35: nothing in them may publish or write to the repository,
        and the attack runs only against the copy started on the runner."""
        wf = (ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
        self.assertIn("permissions:\n  contents: read\njobs:", wf)
        self.assertNotIn("contents: write", wf)
        self.assertNotIn("issues: write", wf)
        self.assertNotIn("secrets.", wf, "no secret is given to a scanner")
        self.assertEqual(wf.count("github/codeql-action/"), 2)
        zap = wf.split("\n  zap:\n", 1)[1]
        self.assertIn("if: github.event_name != 'push'", zap)
        self.assertIn("-t http://127.0.0.1:8787", zap)
        self.assertEqual(re.findall(r"-t (\S+)", zap), ["http://127.0.0.1:8787"], "only the copy on this runner")
        self.assertIn("EAVELUXOS_DATA_DIR", zap)
        self.assertNotIn("zaproxy/action-", zap.replace("zaproxy/action-full-scan action wraps", ""))
        rules = (ROOT / ".github" / "zap-rules.tsv").read_text(encoding="utf-8")
        for line in rules.splitlines():
            if line and not line.startswith("#"):
                rid, action, why = line.split("\t")
                self.assertTrue(rid.isdigit() and action == "IGNORE" and why.startswith("("), line)
        self.assertNotIn("10055", rules, "the Content-Security-Policy rule stays on")
        req = (ROOT / "packaging" / "requirements-release.txt").read_text(encoding="utf-8")
        self.assertIn("pillow==13.0.0", req, "when Pillow moves, take --ignore-vuln GHSA-rr9w-vmjp-9cg9 out of security.yml")

    def test_the_apple_key_stays_in_its_own_job(self):
        """The key can change the whole Apple account: no downloaded package runs beside it."""
        wf = (ROOT / ".github" / "workflows" / "testflight.yml").read_text(encoding="utf-8")
        build, upload = wf.split("\n  upload:\n", 1)
        self.assertNotIn("secrets.", build)
        self.assertEqual(upload.count("secrets.APPLE_"), 4)
        self.assertNotIn("pip", upload)
        self.assertNotIn("checkout", upload)
        self.assertIn("types: [labeled]", build)
        self.assertNotIn("pull_request_target", wf)

    def test_the_browser_job_counts(self):
        """4.45.30: the page tests fail the run (the second audit's EL-10)."""
        wf = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        job = wf.split("\n  browser:\n", 1)[1].split("\n  mac-two-controllers:\n", 1)[0]
        self.assertIn("playwright install --with-deps chromium", job)
        self.assertIn("python -m unittest -v", job)
        self.assertNotIn("continue-on-error", job)
        self.assertNotIn("continue-on-error", wf.split("\n  browser:\n", 1)[0], "nor the three systems")

    def test_the_mac_runs_the_two_controller_tests(self):
        """4.45.38: the Mac job skipped every test whose second pretend
        controller listens on 127.0.0.2 (a Mac has only 127.0.0.1). A job of
        its own adds the addresses first. Until it has passed on GitHub once
        it doesn't fail the run."""
        wf = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        job = wf.split("\n  mac-two-controllers:\n", 1)[1]
        self.assertRegex(job, r"runs-on: .*macos-15")
        for addr in ("127.0.0.2", "127.0.0.3"):
            self.assertIn(f"sudo ifconfig lo0 alias {addr} up", job)
        self.assertLess(job.index("ifconfig lo0 alias"), job.index("python -m unittest -v"), "the addresses first")
        self.assertEqual(wf.count("continue-on-error: true"), 1, "this job only")

    def test_tests_run_on_each_system(self):
        """4.7.2: the Mac too, not only built."""
        wf = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        line = next(l for l in wf.splitlines() if l.strip().startswith("os: ["))
        for system in ("ubuntu-", "windows-", "macos-"):
            with self.subTest(system=system):
                self.assertIn(system, line)

    def test_a_release_waits_for_an_apple_silicon_mac(self):
        """Pull requests are tested on an Intel Mac; the Mac download is for Apple silicon."""
        wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        job = wf.split("\n  test:\n", 1)[1].split("\n  tested:\n", 1)[0]
        self.assertIn("os: [ubuntu-24.04, macos-15]", job)
        self.assertIn("runs-on: ${{ matrix.os }}", job)

    def test_no_moving_ubuntu_label(self):
        # ubuntu-latest moves to a new Ubuntu without warning; Python builds can lag behind it.
        for wf in WORKFLOWS:
            with self.subTest(workflow=wf.name):
                self.assertNotIn("ubuntu-latest", wf.read_text(encoding="utf-8"))

    def test_workflows_still_parse(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        for wf in WORKFLOWS:
            with self.subTest(workflow=wf.name):
                doc = yaml.safe_load(wf.read_text(encoding="utf-8"))
                self.assertIn("jobs", doc)


if __name__ == "__main__":
    unittest.main()
