# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.25: pass 3 of reading every line: the pages (app.js and the other
scripts) and every dialog. The page code is 10,400 lines, so this pass
was done with tools and a browser, not by eye: every place text is put
into a page was listed with a JavaScript parser and the ones not provably
escaped were read; and every button on every screen was pressed in a
browser, with HTML in every name the app stores. Found, most serious
first:

 0. Create's preview of a Solid fade pattern could stop on its first frame
    and stay blank (the pressing found it).
 1. "Is that the right controller?" showed the controller's name as HTML.
 2. A share code or a community pattern with Infinity in it got an error
    page, not a message.
 3. A pattern's key could be anything: empty, 5,000 characters,
    "__proto__". The pages never make one; a program using the API could.
 4. The settings merge in the page could be led into Object.prototype by
    a part named "__proto__".
 5. On a phone the manual was wider than the screen (its tables).
"""
import base64
import copy
import json
import shutil
import subprocess
import sys
import threading
import unittest
import zlib
from pathlib import Path

from eaveluxos import community, sharecode
from eaveluxos.server import ApiError
from eaveluxos.server import make_server
from tests.test_local43 import ServerBase

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

HERE = Path(__file__).resolve().parent
STATIC = HERE.parent / "eaveluxos" / "static"
GOOD = {"label": "A", "colors": ["#FF0000", "#00FF00"], "counts": [1, 2], "speed": 50, "brightness": 80}


def code_of(text: str) -> str:
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    raw = c.compress(text.encode()) + c.flush()
    return sharecode.PREFIX + base64.urlsafe_b64encode(raw).decode().rstrip("=")


@unittest.skipUnless(shutil.which("node"), "needs Node")
class Preview(unittest.TestCase):
    def test_0_no_motion_fails_on_a_frame_stamped_before_the_start(self):
        js = """
const H = require(process.argv[1]);
const def = { segs: [{ c: '#FF0000', n: 6 }, { c: 'off', n: 2 }, { c: '#00FF00', n: 6 }], speed: 100, brightness: 200 };
const bad = [];
for (let mode = 0; mode <= 22; mode++) for (const t of [-0.004, -3, NaN, undefined, 0, 2.5]) {
  try { const c = H.colorsAt({ ...def, mode }, 40, t);
    if (c.length !== 40 || c.some(x => !x.off && (x.c.some(v => !Number.isFinite(v)) || !Number.isFinite(x.a)))) bad.push([mode, String(t), 'not a color']); }
  catch (e) { bad.push([mode, String(t), e.message]); }
}
console.log(JSON.stringify(bad));
"""
        r = subprocess.run(["node", "-e", js, str(STATIC / "housefx.js")], capture_output=True, text=True,
                           encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), [])

    def test_0_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_solid_fade_preview_stops.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"))
        self.assertTrue(run("--fixed").startswith("OK"))


class Repro(unittest.TestCase):
    def test_1_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_name_as_html_in_a_box.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"))
        self.assertTrue(run("--fixed").startswith("OK"))

    def test_1_the_page_escapes_what_the_server_asks(self):
        src = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("confirmBox('Is that the right controller?', esc(r.confirm)", src)
        self.assertNotIn("confirmBox('Is that the right controller?', r.confirm", src)


class NumbersJsonCantHold(unittest.TestCase):
    def wire(self):
        return json.dumps(sharecode._unpack(sharecode.encode([GOOD])[len(sharecode.PREFIX):]))

    def test_2_a_good_code_still_opens(self):
        self.assertEqual(sharecode.decode(sharecode.encode([GOOD]))["patterns"][0]["speed"], 50)

    def test_2_infinity_or_nan_in_a_share_code_is_a_message(self):
        for field, was, bad in (("brightness", "80", "Infinity"), ("speed", "50", "1e999"), ("speed", "50", "NaN"),
                                ("counts", "[1, 2]", "[1, Infinity]")):
            with self.subTest(field=field, bad=bad):
                text = self.wire().replace(f'"{field}": {was}', f'"{field}": {bad}')
                self.assertIn(bad, text)
                with self.assertRaises(sharecode.ShareError):
                    sharecode.decode(code_of(text))

    def test_2_a_community_pattern_with_infinity_is_a_message(self):
        for bad in (float("inf"), float("nan"), 10 ** 400):
            with self.subTest(bad=str(bad)[:8]):
                with self.assertRaises(community.CommunityError):
                    community.clean_pattern("x", {"pattern": {**GOOD, "brightness": bad}})

    def test_2_the_library_s_answer_is_read_strictly(self):
        with self.assertRaises(community.CommunityError):
            community._fetch_json("https://example.invalid/x", 1000, opener=lambda req: _Answer(b'{"patterns": NaN}'))


class Keys(ServerBase):
    def save_with_key(self, key):
        s = copy.deepcopy(self.app.store.settings)
        s["effects"][key] = dict(next(iter(s["effects"].values())), label="K")
        self.app.save_settings(s)

    def test_3_a_key_no_page_makes_is_refused(self):
        for bad in ("", "x" * 201, "__proto__", "a\nb", "a\x00b"):
            with self.subTest(bad=bad[:12]):
                with self.assertRaises(ApiError):
                    self.save_with_key(bad)
        self.assertNotIn("__proto__", self.app.store.settings["effects"])

    def test_3_the_keys_pages_make_and_older_ones_are_kept(self):
        for good in ("warm_white", "p_4th_of_july", "Flyers Goal", "constructor", "x" * 200, "caf\u00e9"):
            with self.subTest(good=good[:12]):
                self.save_with_key(good)
                self.assertIn(good, self.app.store.settings["effects"])


@unittest.skipUnless(shutil.which("node"), "needs Node")
class Merge(unittest.TestCase):
    def test_4_a_part_named_proto_never_reaches_object_prototype(self):
        js = """
const M = require(process.argv[1]);
const next = JSON.parse('{"effects":{"a":{"x":2},"__proto__":{"polluted":true}}}');
const d = M.diff({ effects: { a: { x: 1 } } }, next);
const doc = M.apply({ effects: { a: { x: 1 } } }, d);
M.apply({}, [[['__proto__', 'polluted'], true]]);
M.apply({}, [[['a', '__proto__', 'polluted'], true]]);
console.log(JSON.stringify({ d, doc, polluted: ({}).polluted === true }));
"""
        r = subprocess.run(["node", "-e", js, str(STATIC / "merge.js")], capture_output=True, text=True,
                           encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertFalse(out["polluted"])
        self.assertEqual(out["d"], [[["effects", "a", "x"], 2]])
        self.assertEqual(out["doc"], {"effects": {"a": {"x": 2}}})


class _Answer:
    def __init__(self, raw):
        self.raw = raw

    def read(self, n=-1):
        return self.raw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@unittest.skipUnless(sync_playwright, "needs Playwright")
class Box(ServerBase):
    def setUp(self):
        super().setUp()
        self.srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        try:
            self.pw = sync_playwright().start()
            self.br = self.pw.chromium.launch()
        except Exception as e:
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(self.pw.stop)
        self.addCleanup(self.br.close)
        self.pg = self.br.new_page(viewport={"width": 1200, "height": 1000})
        self.base = f"http://localhost:{self.srv.server_address[1]}"

    def test_5_on_a_phone_the_manual_is_as_wide_as_the_screen(self):
        pg = self.pg
        pg.set_viewport_size({"width": 390, "height": 800})
        pg.goto(f"{self.base}/#manual")
        pg.wait_for_selector("#mdoc table")
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"), 2)
        self.assertTrue(pg.evaluate("[...document.querySelectorAll('#mdoc .tablewrap')].some(w => w.scrollWidth > w.clientWidth)"),
                        "a wide table scrolls in its own box")

    def test_1_a_name_with_markup_is_text_in_the_box(self):
        pg = self.pg
        pg.goto(f"{self.base}/#local")
        pg.wait_for_selector("[data-lcsave]")
        pg.evaluate("""() => { const f = window.fetch;
            window.fetch = (u, ...a) => String(u).includes('api/local/address')
                ? Promise.resolve(new Response(JSON.stringify({ ok: false, confirm: 'Save it as <i data-xss="1">Front</i>\\u2019s address anyway?' }),
                                               { status: 200, headers: { 'Content-Type': 'application/json' } }))
                : f(u, ...a);
            const b = document.createElement('button'); b.dataset.lcassign = 'dev-1'; b.dataset.addr = '10.0.0.9'; b.id = 'probe';
            document.querySelector('[data-lcsave]').after(b); b.click(); }""")
        pg.wait_for_selector("dialog[open]")
        self.assertEqual(pg.evaluate("document.querySelectorAll('dialog[open] [data-xss]').length"), 0)
        self.assertIn('<i data-xss="1">Front</i>', pg.evaluate("document.querySelector('dialog[open] p').textContent"))


if __name__ == "__main__":
    unittest.main()
