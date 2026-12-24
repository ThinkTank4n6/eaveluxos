# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.31: the project's release key is in the app. From this version, a
copy installs an update only if the release is signed with it (the second
audit's EL-02; the checking itself is 4.45.23's and is tested there).

The tests of everything else run with no key listed (tests/__init__.py),
because no test has the owner's private key. These are about the key the
app ships with."""
import base64
import re
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import releasesig as R
from eaveluxos import selfupdate as U
from tests import test_releasesig44523 as base

ROOT = Path(__file__).resolve().parent.parent
KEY = "SNxSUDin8Dr/bKceI5UkR/5PG6oC1FMq9IVmUrCRWDQ="


class TheKey(unittest.TestCase):
    def test_the_app_ships_with_the_owners_key_and_no_other(self):
        self.assertEqual(R.SHIPPED_KEYS, (KEY,))
        src = (ROOT / "eaveluxos" / "releasesig.py").read_text(encoding="utf-8")
        listed = re.search(r"^KEYS: tuple = \((.*?)^\)", src, re.S | re.M).group(1)
        self.assertEqual(re.findall(r'"([^"]+)"', listed), [KEY])
        self.assertTrue(R.required(keys=R.SHIPPED_KEYS))

    def test_it_is_a_key(self):
        raw = base64.b64decode(KEY, validate=True)
        self.assertEqual(len(raw), 32)
        self.assertEqual(base64.b64encode(raw).decode(), KEY, "written the one way it can be")
        ed25519, _ = R._ed25519()
        ed25519.Ed25519PublicKey.from_public_bytes(raw)

    def test_the_private_half_cant_be_added_to_the_project_by_accident(self):
        """"git add -A" takes everything in the folder. If the key file is
        ever saved there, git leaves it out."""
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("*release-key*", ignore)
        self.assertIn("*.pem", ignore)
        self.assertEqual([f.name for f in ROOT.glob("*release-key*")], [])


class WithTheShippedKey(base.Updating):
    def test_an_unsigned_release_isnt_installed(self):
        with mock.patch.object(R, "KEYS", R.SHIPPED_KEYS):
            with self.assertRaisesRegex(U.UpdateError, "isn't signed yet"):
                self.up.prepare(self.release(with_sig=False), self.name)
        self.assertNotIn("archive", self.asked, "nothing it lists was downloaded")

    def test_nor_one_signed_with_any_other_key(self):
        self.files["sig"] = R.sign("4.45.24", self.sums, self.key).encode()      # a key made for this test
        with mock.patch.object(R, "KEYS", R.SHIPPED_KEYS):
            with self.assertRaisesRegex(U.UpdateError, "not with the project's key"):
                self.up.prepare(self.release(), self.name)
        self.assertNotIn("archive", self.asked)

    def test_the_signing_command_says_when_a_key_isnt_the_apps(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("elx_main_31", ROOT / "main.py")
        main = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(main)
        sums = self.dir / "SHA256SUMS.txt"
        sums.write_bytes(b"0" * 64 + b"  EaveLuxOS-Windows.zip\n")
        said = []
        with mock.patch.object(R, "KEYS", R.SHIPPED_KEYS):
            code = main.cmd_release("release-sign", ["4.45.31", str(sums), str(self.dir / "k.pem")],
                                    ask=lambda prompt: base.PASS, out=said.append)
        self.assertEqual(code, 0)
        self.assertTrue(any("isn't one this version of the app carries" in s for s in said), said)


for _name in dir(base.Updating):          # only this class's own tests: the ones it inherits run in their own file
    if _name.startswith("test_") and _name not in WithTheShippedKey.__dict__:
        setattr(WithTheShippedKey, _name, None)


if __name__ == "__main__":
    unittest.main()
