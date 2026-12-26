# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.36: the first run of GitHub's CodeQL on this project (December 26)
raised 11 alerts. None could be used against the app, each for a reason that
was checked in the code; four of them were about ways of writing something
that rest on a check further on, or on a default. Those are written so they
stand on their own: page files are looked up by name in a list, never by a
path built from the request (alerts 6, 7, 8); TLS 1.2 is said outright
(9, 10); tags are taken out of a heading until none is left (1)."""
import http.client
import json
import os
import re
import ssl
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import homeassistant, server, trust
from tests import test_roles

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "eaveluxos" / "static"


class PageFiles(test_roles.Roles):
    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            c.request("GET", path, headers=test_roles.PROXY)
            r = c.getresponse()
            return r.status, r.getheader("Content-Type"), r.read()
        finally:
            c.close()

    def test_every_file_of_the_pages_is_still_served(self):
        names = sorted(p.name for p in STATIC.iterdir() if p.is_file())
        self.assertGreater(len(names), 30)
        self.assertEqual(sorted(server.static_files()), names)
        for n in names:
            with self.subTest(n):
                st, ctype, body = self.get("/" + n)
                self.assertEqual(st, 200)
                if n != "sw.js":
                    self.assertEqual(body, (STATIC / n).read_bytes())
        st, ctype, body = self.get("/")
        self.assertEqual((st, body), (200, (STATIC / "index.html").read_bytes()))
        self.assertTrue(ctype.startswith("text/html"))
        self.assertEqual(self.get("/app.js")[1], "text/javascript; charset=utf-8")
        self.assertEqual(self.get("/manifest.webmanifest")[1], "application/manifest+json; charset=utf-8")

    def test_nothing_else_is(self):
        for p in ("/../store.db", "/static/../../etc/passwd", "/%2e%2e/%2e%2e/etc/passwd", "/..%2f..%2fetc/passwd",
                  "/static/%2e%2e%2f%2e%2e%2fmain.py", "/photo/..%2f..%2fsettings.json", "/docs/../eaveluxos/server.py",
                  "//etc/passwd", "/app.js/../../main.py", "/static/..\\..\\main.py", "/%00", "/app.js%00.html",
                  "/./app.js", "/x/../app.js", "/app.js/", "/APP.JS", "/.", "/..", "/eaveluxos/static/app.js", "/nope.js"):
            with self.subTest(p):
                st, _, body = self.get(p)
                self.assertEqual(st, 404, body[:80])
                self.assertEqual(json.loads(body), {"error": "not found"})

    def test_the_request_is_never_used_as_a_path(self):
        seen = []
        real = Path.resolve

        def resolve(self, *a, **k):
            seen.append(str(self))
            return real(self, *a, **k)
        server.static_files()                       # (listed)
        with mock.patch.object(Path, "resolve", resolve), mock.patch.object(Path, "is_file", side_effect=AssertionError):
            self.assertEqual(self.get("/../../etc/passwd")[0], 404)
            self.assertEqual(self.get("/app.js")[0], 200)
        self.assertEqual([s for s in seen if "passwd" in s or "etc" in s], [])


class FileTypes(test_roles.Roles):
    def ctype(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            c.request("GET", path, headers=test_roles.PROXY)
            r = c.getresponse()
            r.read()
            return r.getheader("Content-Type")
        finally:
            c.close()

    def test_the_same_on_every_computer(self):
        want = {"/": "text/html; charset=utf-8", "/app.js": "text/javascript; charset=utf-8",
                "/app.css": "text/css; charset=utf-8", "/icon.svg": "image/svg+xml", "/icon-192.png": "image/png",
                "/manifest.webmanifest": "application/manifest+json; charset=utf-8",
                "/offline.html": "text/html; charset=utf-8", "/sw.js": "text/javascript; charset=utf-8"}
        for path, ctype in want.items():
            with self.subTest(path):
                self.assertEqual(self.ctype(path), ctype)

    def test_whatever_the_computers_own_table_says(self):
        # (a Windows registry where another program set .js to text/plain)
        with mock.patch.object(server.mimetypes, "guess_type", return_value=("text/plain", None)):
            self.assertEqual(self.ctype("/app.js"), "text/javascript; charset=utf-8")
            self.assertEqual(self.ctype("/app.css"), "text/css; charset=utf-8")
            self.assertEqual(self.ctype("/icon.svg"), "image/svg+xml")

    def test_every_kind_of_page_file_is_in_the_table(self):
        for p in STATIC.iterdir():
            self.assertIn(p.suffix.lower(), server.STATIC_TYPES, p.name)


class TheList(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.static = self.dir / "static"
        self.static.mkdir()
        (self.static / "index.html").write_text("<p>hi</p>", encoding="utf-8")
        (self.dir / "secret.txt").write_text("the owner's", encoding="utf-8")
        p = mock.patch.object(server, "STATIC", self.static)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(setattr, server, "_static_seen", (None, {}))
        server._static_seen = (None, {})

    def test_files_only_and_only_this_folders(self):
        (self.static / "sub").mkdir()
        (self.static / "sub" / "inner.js").write_text("x", encoding="utf-8")
        try:
            os.symlink(self.dir / "secret.txt", self.static / "link.txt")
            linked = True
        except (OSError, NotImplementedError):      # (Windows without the right to make links)
            linked = False
        self.assertEqual(sorted(server.static_files()), ["index.html"])
        if linked:
            self.assertNotIn("link.txt", server.static_files(), "a link that points out of the folder")

    def test_a_link_to_a_file_in_the_folder_is_fine(self):
        (self.static / "real.js").write_text("x", encoding="utf-8")
        try:
            os.symlink(self.static / "real.js", self.static / "alias.js")
        except (OSError, NotImplementedError):
            self.skipTest("this computer doesn't make links")
        self.assertEqual(sorted(server.static_files()), ["alias.js", "index.html", "real.js"])

    def test_ordinary_files_dont_depend_on_how_the_folder_resolves(self):
        # (a bundled Windows copy runs from a folder whose resolved name can differ in form)
        with mock.patch.object(Path, "resolve", side_effect=AssertionError("resolved")):
            self.assertEqual(sorted(server.static_files()), ["index.html"])

    def test_listed_again_when_the_folder_changes(self):
        self.assertEqual(sorted(server.static_files()), ["index.html"])
        # The folder's own time is set by hand, seconds apart: a file system
        # that keeps time coarsely must not hide the change here. (4.45.36's
        # first try used 1 and 2 nanoseconds; Windows keeps 100, so both were
        # the same time there and the test failed on GitHub's Windows.)
        day = 1_700_000_000 * 10**9
        (self.static / "new.js").write_text("x", encoding="utf-8")
        os.utime(self.static, ns=(day, day))
        self.assertEqual(sorted(server.static_files()), ["index.html", "new.js"])
        (self.static / "new.js").unlink()
        os.utime(self.static, ns=(day + 5 * 10**9, day + 5 * 10**9))
        self.assertEqual(sorted(server.static_files()), ["index.html"])

    def test_and_not_on_every_request(self):
        server.static_files()
        with mock.patch.object(Path, "iterdir", side_effect=AssertionError("listed again")):
            for _ in range(5):
                self.assertIn("index.html", server.static_files())

    def test_a_folder_that_is_gone(self):
        with mock.patch.object(server, "STATIC", self.dir / "nope"):
            server._static_seen = (None, {})
            self.assertEqual(server.static_files(), {})


class Tls(unittest.TestCase):
    def test_every_context_says_tls_1_2_outright(self):
        made = 0
        for f in sorted((ROOT / "eaveluxos").glob("*.py")) + [ROOT / "main.py"]:
            lines = f.read_text(encoding="utf-8").splitlines()
            for i, line in enumerate(lines):
                if re.search(r"ssl\.create_default_context\(|ssl\.SSLContext\(", line) and not line.lstrip().startswith("#"):
                    made += 1
                    after = "\n".join(lines[i:i + 6])
                    self.assertIn("minimum_version = ssl.TLSVersion.TLSv1_2", after, f"{f.name}:{i + 1}")
        self.assertGreaterEqual(made, 7)

    def test_the_shared_one(self):
        trust.client_context.cache_clear()
        self.addCleanup(trust.client_context.cache_clear)
        ctx = trust.client_context()
        self.assertEqual(ctx.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertTrue(ctx.check_hostname)
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)

    def test_home_assistants(self):
        got = []

        class Ctx:
            minimum_version = None

            def wrap_socket(s, sock, server_hostname=None):
                got.append((s.minimum_version, server_hostname))
                raise OSError("stop here")
        with mock.patch.object(homeassistant.socket, "create_connection", return_value=mock.Mock()), \
                mock.patch.object(homeassistant.ssl, "create_default_context", return_value=Ctx()):
            m = homeassistant.Mqtt("ha.example", 8883, tls=True)
            with self.assertRaises(OSError):
                m.open("id", None, None, "t", b"x")
        self.assertEqual(got, [(ssl.TLSVersion.TLSv1_2, "ha.example")])


class Headings(unittest.TestCase):
    def slugs(self, texts):
        js = ("const M = require(process.argv[1]);\n"
              "const out = JSON.parse(process.argv[2]).map(t => M.render('## ' + t).match(/id=\"([^\"]*)\"/)[1]);\n"
              "console.log(JSON.stringify(out));")
        r = subprocess.run(["node", "-e", js, str(STATIC / "markdown.js"), json.dumps(texts)],
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_ordinary_headings_are_as_before(self):
        self.assertEqual(self.slugs(["What's new", "21. Setup", "Local mode (home network)", "`code` and **bold**",
                                     "Über uns", "A - B"]),
                         ["whats-new", "21-setup", "local-mode-home-network", "code-and-bold", "über-uns", "a---b"])

    def test_no_tag_is_left_whatever_is_nested(self):
        for s in self.slugs(["<<b>i>x", "<scr<script>ipt>alert(1)</scr</script>ipt>", "a <b>bold</b> c", "<<<a>>>z"]):
            self.assertNotRegex(s, r"[<>\"'&]")


for _n in dir(test_roles.Roles):            # (its own tests aren't run a second time from here)
    if _n.startswith("test_") and _n not in PageFiles.__dict__:
        setattr(PageFiles, _n, None)
    if _n.startswith("test_") and _n not in FileTypes.__dict__:
        setattr(FileTypes, _n, None)


if __name__ == "__main__":
    unittest.main()
