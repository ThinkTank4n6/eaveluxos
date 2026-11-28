# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.33: colors from a photo. The main colors of a picture, in the browser
(the photo is never uploaded), as a pattern to adjust in Create."""
import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "eaveluxos" / "static"


def node(expr):
    r = subprocess.run(["node", "-e", f"const P = require({json.dumps(str(STATIC / 'palette.js'))});"
                        "function img(parts){const a=[];for(const [c,n] of parts)for(let i=0;i<n;i++)a.push(c[0],c[1],c[2],c[3] ?? 255);return a;}"
                        f"console.log(JSON.stringify({expr}))"], capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


SUNSET = "img([[[250,120,20],500],[[180,20,20],300],[[90,30,120],150],[[5,5,5],50]])"
JERSEY = ("(() => {const j=[];for(let i=0;i<1000;i++){const c=i<600?[0,76,84]:i<900?[250,250,250]:[165,172,175];"
          "j.push(c[0]+(i%7),c[1]+(i%5),c[2]+(i%3),255);}return j;})()")


@unittest.skipUnless(shutil.which("node"), "Node.js isn't installed")
class Logic(unittest.TestCase):
    def test_a_sunset(self):
        cs = node(f"P.colors({SUNSET}, 4)")
        self.assertEqual([c["hex"] for c in cs], ["#FA7814", "#B41414", "#5A1E78"], "black left out; most used first")
        self.assertEqual([c["share"] for c in cs], [0.53, 0.32, 0.16])

    def test_a_jersey_in_light_and_shadow(self):
        cs = node(f"P.colors({JERSEY}, 4)")
        self.assertEqual(len(cs), 3, "each color once, however it was lit")
        self.assertEqual([c["share"] for c in cs], [0.6, 0.3, 0.1])
        self.assertTrue(cs[0]["hex"].startswith("#03") or cs[0]["hex"].startswith("#04"), cs[0])

    def test_how_many(self):
        self.assertEqual(len(node(f"P.colors({SUNSET}, 2)")), 2)
        self.assertEqual(len(node(f"P.colors({SUNSET}, 99)")), 3, "never more than the photo has; 8 at most")
        self.assertEqual(node(f"P.colors({SUNSET}, 4)"), node(f"P.colors({SUNSET}, 4)"), "the same photo, the same colors")

    def test_nothing_to_find(self):
        self.assertEqual(node("P.colors(img([[[0,0,0],100]]), 4)"), [], "all dark")
        self.assertEqual(node("P.colors(img([[[255,0,0,0],100]]), 4)"), [], "see-through")
        self.assertEqual(node("P.colors([], 4)"), [])

    def test_the_pattern(self):
        p = node(f"P.pattern(P.colors({JERSEY}, 4), 'Jersey')")
        self.assertEqual((p["label"], p["custom_mode"], p["counts"]), ("Jersey", 0, [10, 5, 2]))
        from eaveluxos.schedule import Effect
        Effect.from_config("x", p)

    def test_big_pictures_are_sampled(self):
        n = node("(() => { const a = new Uint8ClampedArray(1000 * 1000 * 4).fill(200); return P.sample(a).length; })()")
        self.assertLessEqual(n, 6000)


try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None
from tests.test_local43 import ServerBase   # noqa: E402
SHOT = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Page(ServerBase):
    def test_choose_a_photo_in_create(self):
        from PIL import Image
        from eaveluxos.server import make_server
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        im = Image.new("RGB", (400, 300), (0, 76, 84))            # a jersey: green, a white stripe, silver trim
        for x in range(400):
            for y in range(180, 270):
                im.putpixel((x, y), (250, 250, 250))
            for y in range(270, 300):
                im.putpixel((x, y), (165, 172, 175))
        photo = d / "jersey.jpg"
        im.save(photo, quality=92)
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        try:
            pw = sync_playwright().start()
            br = pw.chromium.launch()
        except Exception as e:
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        errs, uploads = [], []
        pg = br.new_page(viewport={"width": 1100, "height": 900})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: uploads.append(r.url) if r.method == "POST" else None)
        pg.goto(f"http://localhost:{srv.server_address[1]}/#create")
        pg.wait_for_selector("#tphoto", state="attached")
        pg.select_option("#tphotok", "3")
        pg.set_input_files("#tphoto", str(photo))
        pg.wait_for_selector(".toast >> text=from your photo")
        sw = pg.eval_on_selector_all("[data-seg]", "bs => bs.length")
        self.assertEqual(sw, 3)
        self.assertEqual(pg.input_value("#dname"), "Jersey", "named after the photo")
        self.assertEqual(uploads, [], "the photo is never sent anywhere")
        if SHOT:
            pg.screenshot(path=SHOT)
        self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
