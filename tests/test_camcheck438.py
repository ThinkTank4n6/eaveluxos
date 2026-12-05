# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.38: the camera check."""
import base64
import http.server
import io
import json
import threading
import time
import unittest

from PIL import Image, ImageDraw

from eaveluxos import camcheck as CC

PATH = [[0.1, 0.3], [0.9, 0.3]]


def picture(colors=("#FF0000", "#00FF00"), gap=None, bg=(12, 14, 20), lit=True, size=(800, 450)):
    im = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(im)
    if lit:
        n = 60
        for i in range(n):
            x = int((0.1 + 0.8 * i / (n - 1)) * size[0])
            if gap and gap[0] <= i / (n - 1) <= gap[1]:
                continue
            c = colors[i % len(colors)]
            d.ellipse((x - 4, int(0.3 * size[1]) - 4, x + 4, int(0.3 * size[1]) + 4), fill=c)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    return buf.getvalue()


class Look(unittest.TestCase):
    def test_right(self):
        r = CC.look(picture(), PATH, ["#FF0000", "#00FF00"], (1, 100))
        self.assertEqual(r["verdict"], "ok", r)
        self.assertGreater(r["lit"], 80)
        self.assertGreater(r["match"], 80)
        self.assertEqual(len(r["points"]), CC.SAMPLES)

    def test_off(self):
        self.assertEqual(CC.look(picture(lit=False), PATH, ["#FF0000"])["verdict"], "off")

    def test_a_dark_stretch_says_its_bulbs(self):
        r = CC.look(picture(gap=(0.4, 0.55)), PATH, ["#FF0000", "#00FF00"], (1, 100))
        self.assertEqual(r["verdict"], "dark", r)
        a, b = r["dark"][0]
        self.assertTrue(35 <= a <= 45 and 52 <= b <= 60, r["dark"])
        self.assertIn("Around bulbs", CC.say(r))

    def test_other_colors(self):
        r = CC.look(picture(colors=("#0000FF",)), PATH, ["#FF0000", "#00FF00"])
        self.assertEqual(r["verdict"], "colors")
        rgb = bytes.fromhex(r["seen"][0][1:])
        self.assertGreater(rgb[2], max(rgb[0], rgb[1]) + 100, r["seen"])         # mostly blue

    def test_whites_match_whites(self):
        r = CC.look(picture(colors=("#FFF4E0",)), PATH, ["#FFFFFF"])
        self.assertEqual(r["verdict"], "ok", r)

    def test_no_colors_known_is_only_lit_or_not(self):
        r = CC.look(picture(colors=("#0000FF",)), PATH, [])
        self.assertEqual((r["verdict"], r["match"]), ("ok", None))

    def test_daylight(self):
        self.assertEqual(CC.look(picture(bg=(200, 200, 200)), PATH)["verdict"], "daylight")

    def test_a_line_is_needed(self):
        with self.assertRaises(CC.CameraError):
            CC.look(picture(), [[0.1, 0.1]])

    def test_along_a_corner(self):
        pts = CC.along([[0, 0], [1, 0], [1, 1]], 4)
        self.assertEqual(len(pts), 4)
        self.assertTrue(all(0 <= x <= 1 and 0 <= y <= 1 for x, y in pts))
        self.assertEqual(pts[-1][0], 1.0)


class Camera(http.server.BaseHTTPRequestHandler):
    body = picture()
    auth = "Basic " + base64.b64encode(b"admin:pw").decode()

    def do_GET(self):
        if self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", "http://example.com/x.jpg")
            self.end_headers()
            return
        if self.headers.get("Authorization") != self.auth:
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="cam"')
            self.end_headers()
            return
        body = b"<html>not a picture</html>" if self.path == "/page" else self.body
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class Fetch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.HTTPServer(("127.0.0.1", 0), Camera)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_signs_in_and_gets_the_picture(self):
        self.assertEqual(CC.fetch(self.url + "/snap.jpg", "admin", "pw")[:3], b"\xff\xd8\xff")

    def test_wrong_password(self):
        with self.assertRaises(CC.CameraError) as cm:
            CC.fetch(self.url + "/snap.jpg", "admin", "nope")
        self.assertIn("refused the user name or password", str(cm.exception))

    def test_not_a_picture(self):
        with self.assertRaises(CC.CameraError) as cm:
            CC.fetch(self.url + "/page", "admin", "pw")
        self.assertIn("didn't give a picture", str(cm.exception))

    def test_no_redirects_elsewhere(self):
        with self.assertRaises(CC.CameraError):
            CC.fetch(self.url + "/moved", "admin", "pw")

    def test_home_network_only_and_no_passwords_in_the_address(self):
        for u in ("http://8.8.8.8/snap.jpg", "ftp://192.168.1.2/x", "http://user:pw@192.168.1.2/x", "nonsense"):
            with self.assertRaises(CC.CameraError):
                CC.fetch(u)


class Schedule(unittest.TestCase):
    def setUp(self):
        self.cfg = {"enabled": True, "path": PATH, "bulbs": [1, 100], "every": 30, "act": True}
        self.want = {"key": "night1", "colors": ["#FF0000", "#00FF00"], "label": "Christmas"}
        self.pic = picture()
        self.restored, self.notes = [], []
        self.c = CC.CameraCheck({"settings": lambda: self.cfg, "secrets": lambda: ("http://cam/snap", "u", "p"),
                                 "want": lambda: self.want, "restore": self.restored.append,
                                 "note": self.notes.append}, fetcher=lambda u, a, b: self.pic)

    def test_every_30_minutes(self):
        self.c.step(1000.0)
        self.assertEqual(self.c.last["verdict"], "ok")
        at = self.c.last["at"]
        self.c.step(1000.0 + 60)
        self.assertEqual(self.c.last["at"], at, "not again so soon")
        self.c.step(1000.0 + 30 * 60)
        self.assertNotEqual(self.c.last["at"], at)

    def test_off_twice_sets_the_lights_again_when_chosen(self):
        self.pic = picture(lit=False)
        self.c.step(0.0)
        self.assertEqual(self.restored, [])
        self.assertEqual(self.c.next_at, 300.0, "looks again in 5 minutes")
        self.c.step(300.0)
        self.assertEqual(len(self.restored), 1)

    def test_off_is_only_said_when_not_chosen(self):
        self.cfg["act"] = False
        self.pic = picture(lit=False)
        self.c.step(0.0)
        self.c.step(300.0)
        self.c.step(600.0)
        self.assertEqual(self.restored, [])
        self.assertEqual(len(self.notes), 1, "said once for these lights")

    def test_new_lights_start_the_count_again(self):
        self.pic = picture(lit=False)
        self.c.step(0.0)
        self.want = dict(self.want, key="night2")
        self.c.step(300.0)
        self.assertEqual(self.restored, [])

    def test_nothing_while_the_lights_needn_t_be_checked(self):
        self.want = None
        self.c.step(0.0)
        self.assertIsNone(self.c.last)

    def test_a_camera_that_doesnt_answer_is_said_on_the_page(self):
        def down(*a):
            raise CC.CameraError("The camera didn't answer (timed out).")
        self.c.fetcher = down
        self.c.step(0.0)
        self.assertIn("didn't answer", self.c.last["error"])

    def test_off_in_settings(self):
        self.cfg["enabled"] = False
        self.c.step(0.0)
        self.assertIsNone(self.c.last)


if __name__ == "__main__":
    unittest.main()


from tests.test_local43 import ServerBase  # noqa: E402


class InTheApp(ServerBase):
    def setUp(self):
        super().setUp()
        self.app.cam.fetcher = lambda u, a, b: picture(colors=("#C00000", "#00A000"))

    def test_saving_checks_everything(self):
        for b, msg in (({"enabled": True}, "snapshot address"), ({"url": "http://u:p@192.168.1.2/x"}, "own boxes"),
                       ({"path": [[0.1, 0.2]]}, "2 to 40"), ({"path": [[0.1, 2], [0, 0]]}, "2 to 40"),
                       ({"every": 7}, "15, 30"), ({"bulbs": [0, 5]}, "1 to 10000"), ({"device": "not-mine"}, "controllers")):
            with self.assertRaises(Exception) as cm:
                self.app.cam_save(b)
            self.assertIn(msg, str(cm.exception), b)
        self.app.cam_save({"url": "http://192.168.1.30/snap.jpg", "user": "admin", "password": "pw"})
        with self.assertRaises(Exception) as cm:
            self.app.cam_save({"enabled": True})
        self.assertIn("Trace the line", str(cm.exception))
        v = self.app.cam_save({"enabled": True, "path": PATH, "every": 15, "act": True})
        self.assertTrue(v["settings"]["enabled"] and v["has_url"] and v["has_password"])
        self.assertNotIn("pw", json.dumps(self.app.store.settings.get("camera")))
        self.assertNotIn("192.168.1.30", json.dumps(v), "the address (it can hold a token) isn't shown again")

    def test_what_to_look_for(self):
        self.assertIsNone(self.app._cam_want(), "off: nothing to look for")
        c = self.app.ctrl
        c.manual(True, "christmas")
        c.next_try = 0
        c.tick()
        w = self.app._cam_want()
        self.assertEqual(w["label"], c.cfg.effects["christmas"].label)
        self.assertTrue(w["colors"])

    def test_check_now_with_the_lights_on(self):
        c = self.app.ctrl
        c.manual(True, "christmas")
        c.next_try = 0
        c.tick()
        self.app.cam_save({"url": "http://192.168.1.30/snap.jpg", "path": PATH})
        v = self.app.cam_check_now()
        self.assertIn(v["last"]["verdict"], ("ok", "colors"))
        self.assertIsNotNone(self.app.cam.snapshot)

    def test_restore_sets_the_lights_again(self):
        c = self.app.ctrl
        c.manual(True, "christmas")
        c.next_try = 0
        c.tick()
        self.assertIsNotNone(c.applied_key)
        self.app._cam_restore("The camera saw the lights off twice in a row.")
        self.assertIsNone(c.applied_key)
        self.assertTrue(any("camera saw" in e["msg"] for e in c.events))

    def test_private_and_admin_only(self):
        from eaveluxos.server import ADMIN_GETS, HOUSEHOLD_KEYS, PRIVATE_KEYS, SENSITIVE
        self.assertIn("/api/camera/settings", SENSITIVE)
        self.assertIn("/api/camera", ADMIN_GETS)
        self.assertIn("camera", HOUSEHOLD_KEYS)
        self.assertIn("camera", PRIVATE_KEYS)


try:
    from playwright.sync_api import sync_playwright
except ImportError:          # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Panel(ServerBase):
    def test_get_a_picture_trace_save_and_check(self):
        from eaveluxos.server import make_server
        self.app.cam.fetcher = lambda u, a, b: picture()
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        try:
            pw = sync_playwright().start()
            br = pw.chromium.launch()
        except Exception as e:
            raise unittest.SkipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        pg = br.new_page(viewport={"width": 1300, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#health")
        pg.wait_for_selector("#camurl", timeout=15000)
        pg.fill("#camurl", "http://192.168.1.30/snap.jpg")
        pg.click("[data-camtest]")
        pg.wait_for_selector("#camimg", timeout=15000)
        pg.wait_for_function if False else None
        for _ in range(50):
            if pg.evaluate("document.querySelector('#camimg').naturalWidth > 0"):
                break
            pg.wait_for_timeout(100)
        box = pg.locator("#camwrap").bounding_box()
        pg.mouse.click(box["x"] + box["width"] * 0.1, box["y"] + box["height"] * 0.3)
        pg.mouse.click(box["x"] + box["width"] * 0.9, box["y"] + box["height"] * 0.3)
        self.assertEqual(pg.inner_text("#camn"), "2 points")
        pg.check("#camon")
        pg.click("[data-camsave]")
        pg.wait_for_selector("#cambox .pill.ok", timeout=15000)
        self.assertEqual(len(self.app.store.settings["camera"]["path"]), 2)
        pg.click("[data-camnow]")
        pg.wait_for_selector("#cambox .callout", timeout=15000)
        self.assertIn("% of the line lit", pg.inner_text("#cambox"))
        self.assertEqual(errs, [])


class NightVision(unittest.TestCase):
    def test_black_and_white_doesnt_judge_colors(self):
        im = Image.open(io.BytesIO(picture())).convert("L").convert("RGB")
        buf = io.BytesIO()
        im.save(buf, "JPEG")
        r = CC.look(buf.getvalue(), PATH, ["#FF0000", "#00FF00"])
        self.assertTrue(r["gray"])
        self.assertEqual((r["verdict"], r["match"]), ("ok", None))
        self.assertIn("night vision", CC.say(r))

    def test_a_color_picture_still_does(self):
        r = CC.look(picture(), PATH, ["#FF0000"])
        self.assertFalse(r["gray"])
        self.assertIsNotNone(r["match"])


class OnceANight(Schedule):
    def test_sets_them_again_once_then_says_so(self):
        self.pic = picture(lit=False)
        for i in range(8):
            self.c.step(i * 300.0)
        self.assertEqual(len(self.restored), 1)
        self.assertTrue(any("still sees the lights off" in n for n in self.notes), self.notes)
        self.assertEqual(sum("still sees" in n for n in self.notes), 1)


for _n in [n for n in vars(Schedule) if n.startswith("test_")]:
    setattr(OnceANight, _n, None)
