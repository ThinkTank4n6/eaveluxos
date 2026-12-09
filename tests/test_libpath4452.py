import subprocess
import sys
import unittest
from pathlib import Path

from eaveluxos import autostart

MEI = "/tmp/_MEIabc"


class SystemLibraries(unittest.TestCase):
    def test_puts_back_the_path_from_before(self):
        env = {"LD_LIBRARY_PATH": MEI, "LD_LIBRARY_PATH_ORIG": "/opt/lib"}
        self.assertTrue(autostart.system_libraries(env, meipass=MEI))
        self.assertEqual(env, {"LD_LIBRARY_PATH": "/opt/lib"})

    def test_none_before_means_none(self):
        env = {"LD_LIBRARY_PATH": MEI, "HOME": "/home/pi"}
        self.assertTrue(autostart.system_libraries(env, meipass=MEI))
        self.assertEqual(env, {"HOME": "/home/pi"})

    def test_an_older_copys_folder_is_dropped_too(self):
        env = {"LD_LIBRARY_PATH": MEI + ":/tmp/_MEIold:/opt/lib", "LD_LIBRARY_PATH_ORIG": "/tmp/_MEIold:/opt/lib"}
        self.assertTrue(autostart.system_libraries(env, meipass=MEI))
        self.assertEqual(env, {"LD_LIBRARY_PATH": "/opt/lib"})
        env = {"LD_LIBRARY_PATH": MEI, "LD_LIBRARY_PATH_ORIG": "/tmp/_MEIold"}
        autostart.system_libraries(env, meipass=MEI)
        self.assertEqual(env, {})

    def test_left_alone_when_not_the_downloads(self):
        for env in ({"LD_LIBRARY_PATH": "/opt/lib"}, {}, {"LD_LIBRARY_PATH": MEI + "x"}):
            before = dict(env)
            self.assertFalse(autostart.system_libraries(env, meipass=MEI))
            self.assertEqual(env, before)
        env = {"LD_LIBRARY_PATH": MEI}
        self.assertFalse(autostart.system_libraries(env, meipass=""), "run from source")
        self.assertEqual(env, {"LD_LIBRARY_PATH": MEI})

    def test_called_first_thing_in_a_download(self):
        src = (Path(__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8")
        main = src[src.index("def main(argv)"):]
        self.assertLess(main.index("autostart.system_libraries()"), main.index("setup_logging()"))

    def test_repro(self):
        repro = Path(__file__).with_name("repro_min_frozen_library_path.py")
        out = subprocess.run([sys.executable, str(repro)], capture_output=True, text=True).stdout
        self.assertTrue(out.startswith("BUG"))
        out = subprocess.run([sys.executable, str(repro), "--fixed"], capture_output=True, text=True).stdout
        self.assertTrue(out.startswith("OK"), out)


if __name__ == "__main__":
    unittest.main()
