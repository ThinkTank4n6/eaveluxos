# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.23: updates signed with a key kept off GitHub (the largest risk the
4.45.22 audit left: whoever could publish a release could run a program on
every computer with automatic updates on)."""
import base64
import importlib.util
import io
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import releasesig as R
from eaveluxos import selfupdate as U

HERE = Path(__file__).resolve().parent
SUMS = b"aaaa  EaveLuxOS-Windows.zip\nbbbb  EaveLuxOS-Linux-x86_64.tar.gz\n"
PASS = "a long enough passphrase"

spec = importlib.util.spec_from_file_location("eaveluxos_main_44523", HERE.parent / "main.py")
MAIN = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MAIN)


class Signing(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.keyfile = self.dir / "key.pem"
        self.pub = R.new_key(self.keyfile, PASS)
        self.key = R.load_key(self.keyfile, PASS)
        self.sig = R.sign("4.45.23", SUMS, self.key)

    def test_a_signed_list_verifies(self):
        self.assertEqual(R.verify("4.45.23", SUMS, self.sig, keys=(self.pub,)), self.pub)
        self.assertEqual(R.verify("v4.45.23", SUMS, self.sig, keys=("A" * 43 + "=", self.pub)), self.pub, "any pinned key; a v is fine")
        self.assertTrue(self.sig.startswith("eaveluxos-sig-v1 ") and self.sig.isascii())

    def test_it_is_real_ed25519(self):
        """RFC 8032, test 1: the empty message."""
        from cryptography.hazmat.primitives.asymmetric import ed25519
        pub = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
        sig = bytes.fromhex("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
        ed25519.Ed25519PublicKey.from_public_bytes(pub).verify(sig, b"")
        raw = base64.b64decode(self.sig.split()[2])
        ed25519.Ed25519PublicKey.from_public_bytes(base64.b64decode(self.pub)).verify(raw, R.CONTEXT + b"4.45.23\n" + SUMS)

    def test_a_changed_list_doesnt(self):
        with self.assertRaisesRegex(R.BadSignature, "doesn't match"):
            R.verify("4.45.23", SUMS.replace(b"aaaa", b"aaab"), self.sig, keys=(self.pub,))

    def test_an_old_versions_signed_list_cant_be_offered_as_a_new_version(self):
        with self.assertRaisesRegex(R.BadSignature, "doesn't match"):
            R.verify("4.45.24", SUMS, self.sig, keys=(self.pub,))

    def test_someone_elses_key_doesnt(self):
        other = R.new_key(self.dir / "other.pem", PASS)
        theirs = R.sign("4.45.23", SUMS, R.load_key(self.dir / "other.pem", PASS))
        with self.assertRaisesRegex(R.BadSignature, "not with the project's key"):
            R.verify("4.45.23", SUMS, theirs, keys=(self.pub,))
        # their key named, our signature's bytes: still no
        mixed = f"{R.KIND} {self.pub} {theirs.split()[2]}"
        with self.assertRaisesRegex(R.BadSignature, "doesn't match"):
            R.verify("4.45.23", SUMS, mixed, keys=(self.pub, other))

    def test_anything_malformed_is_refused_not_an_error(self):
        kind, pub, sig = self.sig.split()
        for bad in ("", "x", f"{kind} {pub}", f"other-kind {pub} {sig}", f"{kind} {pub} {sig} extra", f"{kind} !!! {sig}",
                    f"{kind} {pub} {sig[:-4]}", f"{kind} {pub[:-4]} {sig}", f"{kind} {pub} " + "A" * 5000, "\x00" * 50):
            with self.subTest(bad[:30]), self.assertRaises(R.BadSignature):
                R.verify("4.45.23", SUMS, bad, keys=(self.pub,))
        for version in ("", "4.45.23\nx", "../x", "4" * 50):
            with self.subTest(version), self.assertRaises(R.BadSignature):
                R.verify(version, SUMS, self.sig, keys=(self.pub,))
        with self.assertRaisesRegex(R.BadSignature, "no release key"):
            R.verify("4.45.23", SUMS, self.sig, keys=())

    def test_the_key_file_is_encrypted_and_never_written_over(self):
        pem = self.keyfile.read_bytes()
        self.assertIn(b"ENCRYPTED PRIVATE KEY", pem)
        with self.assertRaisesRegex(R.BadSignature, "passphrase"):
            R.load_key(self.keyfile, "the wrong passphrase")
        with self.assertRaisesRegex(R.BadSignature, "already exists"):
            R.new_key(self.keyfile, PASS)
        self.assertEqual(self.keyfile.read_bytes(), pem)
        with self.assertRaisesRegex(R.BadSignature, "12 characters"):
            R.new_key(self.dir / "short.pem", "short")
        self.assertFalse((self.dir / "short.pem").exists())

    def test_with_no_key_listed_nothing_is_asked_for(self):
        """Until 4.45.31 none was. (The tests run with none: tests/__init__.py;
        the key the app ships with has its own, tests/test_signed44531.py.)"""
        self.assertEqual(R.KEYS, ())
        self.assertFalse(R.required())
        self.assertTrue(R.required(keys=(self.pub,)))


class Commands(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.said = []
        self.sums = self.dir / "SHA256SUMS.txt"
        self.sums.write_bytes(b"aaaa  EaveLuxOS-Windows.zip\n")

    def run_cmd(self, cmd, args, answers):
        answers = list(answers)
        return MAIN.cmd_release(cmd, args, ask=lambda prompt: answers.pop(0), out=self.said.append)

    def test_make_a_key_then_sign_a_release(self):
        key = self.dir / "k.pem"
        self.assertEqual(self.run_cmd("release-key", ["new", str(key)], [PASS, PASS]), 0)
        pub = self.said[-1]
        self.assertEqual(len(base64.b64decode(pub)), 32)
        self.assertNotIn(PASS, " ".join(self.said))
        self.assertEqual(self.run_cmd("release-sign", ["v4.45.23", str(self.sums), str(key)], [PASS]), 0)
        sig = (self.dir / "SHA256SUMS.txt.sig").read_text(encoding="ascii")
        self.assertEqual(R.verify("4.45.23", self.sums.read_bytes(), sig, keys=(pub,)), pub)

    def test_what_goes_wrong_is_said_and_nothing_is_written(self):
        key = self.dir / "k.pem"
        self.assertEqual(self.run_cmd("release-key", ["new", str(key)], [PASS, "not the same one"]), 2)
        self.assertFalse(key.exists())
        self.assertEqual(self.run_cmd("release-key", ["new", str(key)], [PASS, PASS]), 0)
        self.assertEqual(self.run_cmd("release-key", ["new", str(key)], [PASS, PASS]), 2, "never over a key")
        for args, answers in ((["4.45.23", str(self.sums), str(key)], ["wrong passphrase!"]),
                              (["not-a-version", str(self.sums), str(key)], []),
                              (["4.45.23", str(self.dir / "missing.txt"), str(key)], []),
                              (["4.45.23", str(self.sums), str(self.dir / "nokey.pem")], []),
                              (["4.45.23"], []), ([], [])):
            with self.subTest(args):
                self.assertEqual(self.run_cmd("release-sign", args, answers), 2)
        (self.dir / "notes.txt").write_bytes(b"just some file")
        self.assertEqual(self.run_cmd("release-sign", ["4.45.23", str(self.dir / "notes.txt"), str(key)], []), 2)
        self.assertFalse((self.dir / "SHA256SUMS.txt.sig").exists())

    def test_from_the_command_line(self):
        out = subprocess.run([sys.executable, str(HERE.parent / "main.py"), "release-sign"], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 2)
        self.assertIn("Use: release-sign VERSION", out.stdout)
        self.assertIn("release-sign", MAIN.__doc__)


class Updating(unittest.TestCase):
    """The updater, with a key pinned."""
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.pub = R.new_key(self.dir / "k.pem", PASS)
        self.key = R.load_key(self.dir / "k.pem", PASS)
        self.install = self.dir / "app"
        self.install.mkdir()
        (self.install / "eaveluxos").write_bytes(b"old")
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            data = b"new program"
            info = tarfile.TarInfo("EaveLuxOS/eaveluxos")
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
        self.archive = buf.getvalue()
        import hashlib
        self.name = "EaveLuxOS-Linux-x86_64.tar.gz"
        self.sums = f"{hashlib.sha256(self.archive).hexdigest()}  {self.name}\n".encode()
        self.files = {"sums": self.sums, "archive": self.archive}
        self.asked = []
        self.up = U.Updater.__new__(U.Updater)
        self.up.plan = {"ok": True, "kind": "linux", "dir": str(self.install), "files": ["eaveluxos"]}
        self.up.opener = self.opener
        self.up.check = lambda: None
        self.up._write = lambda **kw: None

    def opener(self, url):
        self.asked.append(url)
        return io.BytesIO(self.files[url])

    def release(self, with_sig=True, version="4.45.24"):
        assets = {self.name: "archive", "SHA256SUMS.txt": "sums"}
        if with_sig:
            assets[R.SIG_NAME] = "sig"
        return {"version": version, "assets": assets}

    def test_signed_by_the_pinned_key_it_is_prepared(self):
        self.files["sig"] = R.sign("4.45.24", self.sums, self.key).encode()
        with mock.patch.object(R, "KEYS", (self.pub,)):
            new = self.up.prepare(self.release(), self.name)
        self.assertEqual(Path(new["eaveluxos"]).read_bytes(), b"new program")

    def test_not_signed_or_wrongly_signed_nothing_it_lists_is_even_downloaded(self):
        cases = {"no signature": (None, "isn't signed yet"),
                 "for another version": (R.sign("4.45.20", self.sums, self.key).encode(), "doesn't match"),
                 "of another list": (R.sign("4.45.24", self.sums + b"x", self.key).encode(), "doesn't match"),
                 "rubbish": (b"<html>not a signature</html>", "form this version knows"),
                 "huge": (b"A" * 100000, "form this version knows")}
        for what, (sig, says) in cases.items():
            with self.subTest(what), mock.patch.object(R, "KEYS", (self.pub,)):
                self.asked.clear()
                if sig is not None:
                    self.files["sig"] = sig
                with self.assertRaisesRegex(U.UpdateError, says):
                    self.up.prepare(self.release(with_sig=sig is not None), self.name)
                self.assertNotIn("archive", self.asked)
        other = R.new_key(self.dir / "other.pem", PASS)
        self.files["sig"] = R.sign("4.45.24", self.sums, self.key).encode()
        with mock.patch.object(R, "KEYS", (other,)), self.assertRaisesRegex(U.UpdateError, "not with the project's key"):
            self.up.prepare(self.release(), self.name)

    def test_with_no_key_pinned_it_works_as_it_did(self):
        new = self.up.prepare(self.release(with_sig=False), self.name)
        self.assertEqual(Path(new["eaveluxos"]).read_bytes(), b"new program")
        self.assertNotIn("sig", self.asked)


if __name__ == "__main__":
    unittest.main()
