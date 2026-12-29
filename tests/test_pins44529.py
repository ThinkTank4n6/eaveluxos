# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.29: the packages the downloads and the Docker image are built with,
checked against the published security advisories (PyPI, 2026-12-23).

 1. An uploaded photo was handed to whichever of the image library's
    readers claimed it; most of that library's published faults are in
    readers no house photo needs.
 2. Pillow and cryptography were pinned at late-2024 versions with
    published faults; tzdata was two years old."""
import io
import re
import subprocess
import sys
import unittest
from pathlib import Path

from eaveluxos import camcheck, server

try:
    from PIL import Image
except ImportError:
    Image = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REQ = ROOT / "packaging" / "requirements-release.txt"


def picture(kind, mode="RGB", **k):
    b = io.BytesIO()
    Image.new(mode, (64, 48), (200, 30, 30) if mode == "RGB" else (200, 30, 30, 128)).save(b, kind, **k)
    return b.getvalue()


@unittest.skipUnless(Image, "needs Pillow")
class PhotoReaders(unittest.TestCase):
    def test_1_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_any_picture_reader.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"))
        self.assertTrue(run("--fixed").startswith("OK"))

    def test_1_what_phones_and_cameras_save_is_read_as_before(self):
        for kind, raw in (("JPEG", picture("JPEG")), ("PNG", picture("PNG", "RGBA")), ("WEBP", picture("WEBP", "RGBA")),
                          ("MPO", picture("MPO", save_all=True, append_images=[Image.new("RGB", (64, 48))]))):
            with self.subTest(kind):
                out = server.shrink_photo(raw)
                self.assertTrue(out.startswith(b"\xff\xd8"), "saved as a JPEG")

    def test_1_every_other_kind_is_left_to_the_browser(self):
        for kind in ("BMP", "GIF", "TIFF", "PPM", "ICO", "TGA", "PDF", "PCX", "DDS"):
            with self.subTest(kind):
                with self.assertLogs("eaveluxos", "WARNING"):
                    with self.assertRaises(server.PhotoUnreadable) as e:
                        server.shrink_photo(picture(kind))
                self.assertEqual(e.exception.code, 415, "the answer that has the browser shrink it")
        with self.assertLogs("eaveluxos", "WARNING"):
            with self.assertRaises(server.PhotoUnreadable):
                server.shrink_photo(b"8BPS\x00\x01" + b"\x00" * 64)        # a Photoshop file's first bytes

    def test_1_only_those_readers_are_named(self):
        self.assertEqual(server.PHOTO_FORMATS, ("JPEG", "PNG", "WEBP"))
        src = (ROOT / "eaveluxos" / "server.py").read_text(encoding="utf-8")
        self.assertIn("Image.open(io.BytesIO(raw), formats=PHOTO_FORMATS)", src)
        for f in ("server.py", "camcheck.py"):
            text = (ROOT / "eaveluxos" / f).read_text(encoding="utf-8")
            self.assertEqual(len(re.findall(r"Image\.open\(", text)), len(re.findall(r"Image\.open\([^\n]*formats=", text)), f)

    def test_1_the_camera_check_reads_jpeg_and_png_only(self):
        path = [[0.1, 0.5], [0.9, 0.5]]
        self.assertIn("lit", camcheck.look(picture("JPEG"), path))
        self.assertIn("lit", camcheck.look(picture("PNG"), path))
        with self.assertRaises(Exception):
            camcheck.look(picture("BMP"), path)


class Pins(unittest.TestCase):
    def pins(self, text):
        return dict(re.findall(r"\b(pyinstaller|pillow|tzdata|certifi|cryptography)==([0-9.]+)", text))

    def test_2_the_downloads_and_the_image_are_built_with_the_same(self):
        rel = REQ.read_text(encoding="utf-8")
        lines = [ln for ln in rel.splitlines() if ln and not ln.startswith("#")]
        self.assertEqual(len(lines), 5)         # (6 to 4.45.38: a second cryptography, for Intel Macs)
        self.assertTrue(all("==" in ln for ln in lines), "exact versions")
        docker = self.pins((ROOT / "Dockerfile").read_text(encoding="utf-8"))
        first = self.pins("\n".join(lines))
        self.assertEqual(docker, {k: first[k] for k in ("cryptography", "tzdata", "pillow")})

    def test_2_none_is_a_version_with_the_faults_looked_up(self):
        num = lambda v: tuple(int(x) for x in v.split("."))
        for text in (REQ.read_text(encoding="utf-8"), (ROOT / "Dockerfile").read_text(encoding="utf-8")):
            p = self.pins("\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#")))
            self.assertGreaterEqual(num(p["pillow"]), (13, 0, 0))
            self.assertGreaterEqual(num(p["tzdata"]), (2026, 6))
        self.assertEqual(sorted(re.findall(r"^cryptography==([0-9.]+)", REQ.read_text(encoding="utf-8"), re.M)), ["50.0.1"])

    def test_2_no_download_is_built_with_an_older_one(self):
        """4.45.39: the Intel Mac download (built with 48.0.1, three published
        faults) ended, and with it the second pin."""
        self.assertNotIn("48.0.1\n", REQ.read_text(encoding="utf-8"))
        wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("os: [windows-latest, macos-15, ubuntu-22.04, ubuntu-22.04-arm]", wf)

    def test_2_the_release_installs_from_that_file(self):
        wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("python -m pip install -r packaging/requirements-release.txt", wf)
        self.assertNotIn("pillow==11.0.0", wf)
        self.assertNotIn("cryptography==44.0.0", wf)
        self.assertIn("--no-binary pyinstaller pyinstaller==6.11.1", wf, "the launcher is still built from the same version")
        self.assertIn("pyinstaller==6.11.1", REQ.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
