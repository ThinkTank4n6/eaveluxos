# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.13: the Linux download installs a new version from the app when the
service that Start automatically makes runs it (a Raspberry Pi with no
screen). That service starts the app again whenever it closes, so the copy
being tried is closed once it has proved itself, this copy closes, and the
service starts whichever version is in place."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from eaveluxos import autostart, selfupdate
from tests.test_reliability415 import FakeProc

HERE = Path(__file__).resolve().parent
UNIT = "[Service]\nEnvironment=EAVELUXOS_SUPERVISED=1\nExecStart=/home/pi/eaveluxos/eaveluxos run\n"


class Plan(unittest.TestCase):
    def plan(self, **kw):
        folder = Path(tempfile.mkdtemp())
        (folder / "eaveluxos").write_bytes(b"x")
        return selfupdate.plan(**{"frozen": True, "system": "Linux", "exe": folder / "eaveluxos", "supervised": True,
                                  "restarts": True, **kw})

    def test_the_download_under_its_own_service_can_update(self):
        p = self.plan()
        self.assertEqual((p["ok"], p["kind"], p["files"], p["supervised"]), (True, "linux", ["eaveluxos"], True))
        self.assertFalse(self.plan(supervised=False)["supervised"])

    def test_a_service_that_wouldnt_start_it_again_is_refused(self):
        p = self.plan(restarts=False)
        self.assertFalse(p["ok"])
        self.assertIn("Start automatically off and on again", p["why"])

    def test_what_still_updates_the_old_way(self):
        for kw, part in (({"exe": "/opt/eaveluxos/eaveluxos"}, "package (.deb)"), ({"exe": "/usr/bin/eaveluxos"}, "package (.deb)"),
                         ({"system": "Darwin"}, "system service"), ({"system": "Windows"}, "system service"),
                         ({"frozen": False}, "source code"), ({"system": "Darwin", "supervised": False}, "On a Mac")):
            p = self.plan(**kw)
            self.assertFalse(p["ok"], kw)
            self.assertIn(part, p["why"], kw)
            self.assertFalse(p["supervised"], kw)

    def test_the_service_file_is_read(self):
        d = Path(tempfile.mkdtemp())
        ours, old = d / "eaveluxos.service", d / "lumaos.service"
        self.assertFalse(selfupdate.service_restarts([ours, old]), "no unit of ours: someone else's service")
        ours.write_text(UNIT, encoding="utf-8")
        self.assertFalse(selfupdate.service_restarts([ours, old]))
        ours.write_text(UNIT + "Restart=always\nRestartSec=10\n", encoding="utf-8")
        self.assertTrue(selfupdate.service_restarts([ours, old]))
        old.write_text(UNIT + "Restart=on-failure\n", encoding="utf-8")
        self.assertFalse(selfupdate.service_restarts([ours, old]), "an old unit that wouldn't: not offered")
        old.write_text(UNIT + "  Restart=always  \n", encoding="utf-8")
        self.assertTrue(selfupdate.service_restarts([ours, old]))
        ours.write_text(UNIT + "#Restart=always\n", encoding="utf-8")
        self.assertFalse(selfupdate.service_restarts([ours, old]), "a commented line doesn't count")

    def test_the_unit_start_automatically_writes_is_one_it_accepts(self):
        home = Path(tempfile.mkdtemp())
        app = home / "eaveluxos"
        app.mkdir()
        ok = mock.Mock(returncode=0, stderr="")
        with mock.patch.object(autostart.platform, "system", return_value="Linux"), \
                mock.patch.object(autostart.Path, "home", return_value=home), \
                mock.patch.object(autostart.subprocess, "run", return_value=ok):
            autostart.set_enabled(app, True)
            unit = home / ".config/systemd/user/eaveluxos.service"
            self.assertIn("Environment=EAVELUXOS_SUPERVISED=1", unit.read_text(encoding="utf-8"))
            self.assertTrue(selfupdate.service_restarts(), "found where Start automatically put it")
            unit.unlink()
            self.assertFalse(selfupdate.service_restarts())


class Handover(unittest.TestCase):
    def setUp(self):
        self.dir, self.data = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (self.dir / "eaveluxos").write_bytes(b"old")
        self.calls, self.clock, self.unit = [], [0.0], True

    def updater(self, answers="4.45.13", proc=None, service=True):
        p = selfupdate.plan(frozen=True, system="Linux", exe=self.dir / "eaveluxos", supervised=service, restarts=True)
        self.proc = proc or FakeProc()

        def spawn():
            self.calls.append(("spawn", (self.dir / "eaveluxos").read_bytes()))
            return self.proc if len([c for c in self.calls if c[0] == "spawn"]) == 1 else FakeProc()
        return selfupdate.Updater(self.data, plan_=p, stop=lambda: self.calls.append("stop"), spawn=spawn,
                                  answers=lambda: answers, quit=lambda: self.calls.append("quit"),
                                  sleep=lambda s: self.clock.__setitem__(0, self.clock[0] + s), clock=lambda: self.clock[0],
                                  restarts=lambda: self.unit)

    def new(self):
        f = self.dir / "new-eaveluxos"
        f.write_bytes(b"new")
        return {"eaveluxos": f}

    def test_tried_then_closed_and_left_to_the_service(self):
        up = self.updater()
        up.install(self.new(), "4.45.12", "4.45.13")
        self.assertEqual(self.calls, ["stop", ("spawn", b"new"), "quit"], "tried once; never left running beside the service's copy")
        self.assertEqual(self.proc.returncode, -15, "the copy that was tried is closed before this one is")
        self.assertEqual((self.dir / "eaveluxos").read_bytes(), b"new")
        self.assertEqual((self.dir / "eaveluxos.previous").read_bytes(), b"old")
        self.assertEqual(up.state()["stage"], "done")
        self.assertGreaterEqual(self.clock[0], selfupdate.STEADY, "only after it kept answering")

    def test_back_and_left_to_the_service_when_it_doesnt_start(self):
        for how in ("closes", "wrong version", "never answers"):
            with self.subTest(how=how):
                self.setUp()
                up = self.updater(answers={"wrong version": "4.45.12", "never answers": None}.get(how, None),
                                  proc=FakeProc(1) if how == "closes" else None)
                up.install(self.new(), "4.45.12", "4.45.13")
                self.assertEqual((self.dir / "eaveluxos").read_bytes(), b"old", "the old one is back in place")
                self.assertEqual([c for c in self.calls if c[0] == "spawn"], [("spawn", b"new")],
                                 "the service starts the old one; this copy doesn't start a second")
                self.assertEqual(self.calls[-1], "quit")
                self.assertIsNotNone(self.proc.returncode, "nothing of the new version is left running")
                st = up.state()
                self.assertEqual((st["stage"], st["frm"], st["to"]), ("rolled_back", "4.45.12", "4.45.13"))

    def test_going_back_by_hand(self):
        self.updater().install(self.new(), "4.45.12", "4.45.13")
        self.calls.clear()
        up = self.updater(answers="4.45.12")
        up.roll_back("4.45.13")
        self.assertEqual(self.calls, ["stop", ("spawn", b"old"), "quit"])
        self.assertEqual(self.proc.returncode, -15)
        self.assertEqual((self.dir / "eaveluxos").read_bytes(), b"old")

    def test_start_automatically_turned_off_since_nothing_is_changed(self):
        up = self.updater()
        self.unit = False                       # the unit is gone: nothing would start the app again
        for job in (lambda: up.install(self.new(), "4.45.12", "4.45.13"), lambda: up.prepare({}, "x"), up.check):
            with self.assertRaises(selfupdate.UpdateError) as e:
                job()
            self.assertIn("Start automatically off and on again", str(e.exception))
        self.assertEqual(self.calls, [])
        self.assertEqual((self.dir / "eaveluxos").read_bytes(), b"old")
        self.assertFalse((self.dir / "eaveluxos.previous").exists())
        self.unit = True
        up.install(self.new(), "4.45.12", "4.45.13")
        self.unit = False
        with self.assertRaises(selfupdate.UpdateError):
            up.roll_back("4.45.13")
        self.assertEqual((self.dir / "eaveluxos").read_bytes(), b"new", "going back is refused the same way")

    def test_without_the_service_nothing_changes(self):
        up = self.updater(service=False)
        up.install(self.new(), "4.45.12", "4.45.13")
        self.assertEqual(self.calls, ["stop", ("spawn", b"new"), "quit"])
        self.assertIsNone(self.proc.returncode, "the new copy is left running: nothing else would start it")
        self.setUp()
        up = self.updater(service=False, answers=None, proc=FakeProc(1))
        up.install(self.new(), "4.45.12", "4.45.13")
        self.assertEqual(self.calls[-2:], [("spawn", b"old"), "quit"], "and the old one is started by this copy")

    def test_a_copy_that_wont_close_is_killed(self):
        class Stubborn(FakeProc):
            def terminate(self):
                pass

            def wait(self, timeout=None):
                if self.returncode is None:
                    raise subprocess.TimeoutExpired("x", timeout)
                return self.returncode
        up = self.updater(proc=Stubborn())
        up.install(self.new(), "4.45.12", "4.45.13")
        self.assertEqual(self.proc.returncode, -9)
        self.assertEqual(self.calls[-1], "quit")


PROGRAM = textwrap.dedent('''
    import http.server, json, logging, os, sys, threading, time
    sys.path.insert(0, {root!r})
    logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                        format="%(asctime)s " + str(os.getpid()) + " {version} %(message)s")
    logging.info("starting")
    from pathlib import Path
    VERSION, PORT, DATA = {version!r}, {port}, Path({data!r})
    if {dies}:
        sys.exit(3)
    from eaveluxos import selfupdate
    selfupdate.START_WAIT, selfupdate.STEADY = 8.0, 1.0

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = json.dumps({{"version": VERSION, "pid": os.getpid(), "ppid": os.getppid()}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            if self.path == "/install":
                threading.Thread(target=install, daemon=True).start()

    http.server.ThreadingHTTPServer.allow_reuse_address = True
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H)
    logging.info("answering")

    def answers():
        import urllib.request
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{{PORT}}/", timeout=1) as r:
                return json.loads(r.read())["version"]
        except Exception:
            return None

    def install():
        import subprocess
        me = Path(sys.argv[0])
        plan = {{"ok": True, "why": "", "files": [me.name], "dir": str(me.parent), "kind": "linux", "supervised": True}}
        up = selfupdate.Updater(DATA, plan_=plan, stop=lambda: (srv.shutdown(), srv.server_close()),
                                spawn=lambda: subprocess.Popen([sys.executable, str(me)], start_new_session=True),
                                answers=answers, quit=lambda: os._exit(0), restarts=lambda: True)
        new = me.parent / "incoming"
        new.write_bytes((me.parent / "next.py").read_bytes())
        up.install({{me.name: new}}, VERSION, "2.0")

    srv.serve_forever()
    while True:
        time.sleep(1)
''')


# 4.45.15: Linux only. The app refuses this kind of update anywhere else (see
# Plan.test_what_still_updates_the_old_way), so no Mac can ever take this path;
# the Mac test run failed here once ("last answer None, 2 starts") with nothing
# written down to say why. What the programs say is now kept and shown.
@unittest.skipUnless(sys.platform.startswith("linux"), "the start-up service is a Linux thing")
class WithRealPrograms(unittest.TestCase):
    """Small stand-ins: a program that answers with its version and can update
    itself with the real Updater, and a loop here that starts it again
    whenever it closes, as the service does."""

    def setUp(self):
        import socket
        self.dir, self.data = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.child = None
        self.starts = 0
        self.addCleanup(self.stop)

    def program(self, version, dies=False):
        return PROGRAM.format(root=str(HERE.parent), version=version, port=self.port, data=str(self.data), dies=dies)

    def start(self):
        with open(self.data / "said.txt", "ab") as said:      # the copy it tries inherits this too
            self.child = subprocess.Popen([sys.executable, str(self.dir / "prog.py")], stdin=subprocess.DEVNULL,
                                          stdout=subprocess.DEVNULL, stderr=said)
        self.starts += 1

    def said(self):
        out = []
        for name in ("said.txt", "update.json"):
            try:
                out.append(f"--- {name}\n" + (self.data / name).read_text(encoding="utf-8", errors="replace")[-4000:])
            except OSError:
                out.append(f"--- {name}: none")
        return "\n".join(out)

    def stop(self):
        if self.child and self.child.poll() is None:
            self.child.kill()
            self.child.wait(timeout=10)
        subprocess.run(["pkill", "-f", str(self.dir / "prog.py")], capture_output=True)

    def get(self, path="/"):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=2) as r:
                return json.loads(r.read())
        except Exception:
            return None

    def service(self, until, seconds=60):
        """Restart=always: whenever the program this loop started closes, start it again."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.child.poll() is not None:
                time.sleep(0.3)                  # RestartSec
                self.start()
            got = self.get()
            if got and until(got):
                return got
            time.sleep(0.2)
        self.fail(f"never got there in {seconds} s; last answer {self.get()}, {self.starts} starts, "
                  f"running {self.running()}\n{self.said()}")

    def running(self):
        r = subprocess.run(["pgrep", "-f", str(self.dir / "prog.py")], capture_output=True, text=True)
        return [int(p) for p in r.stdout.split()]

    def test_the_new_version_ends_up_run_by_the_service_alone(self):
        (self.dir / "prog.py").write_text(self.program("1.0"), encoding="utf-8")
        (self.dir / "next.py").write_text(self.program("2.0"), encoding="utf-8")
        self.start()
        self.service(lambda g: g["version"] == "1.0")
        self.assertEqual(self.get("/install")["version"], "1.0")
        got = self.service(lambda g: g["version"] == "2.0" and g["pid"] == self.child.pid)
        self.assertEqual(got["ppid"], os.getpid(), "started by the service, not by the copy that updated")
        time.sleep(1.5)
        self.assertEqual(self.running(), [self.child.pid], "one copy, no leftover from the trial")
        self.assertIn("'1.0', ", (self.dir / "prog.py.previous").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((self.data / "update.json").read_text(encoding="utf-8"))["stage"], "done")

    def test_a_version_that_doesnt_start_leaves_the_old_one_run_by_the_service(self):
        (self.dir / "prog.py").write_text(self.program("1.0"), encoding="utf-8")
        (self.dir / "next.py").write_text(self.program("2.0", dies=True), encoding="utf-8")
        self.start()
        first = self.service(lambda g: g["version"] == "1.0")["pid"]
        self.get("/install")
        got = self.service(lambda g: g["version"] == "1.0" and g["pid"] != first)
        self.assertEqual((got["pid"], got["ppid"]), (self.child.pid, os.getpid()))
        time.sleep(1.0)
        self.assertEqual(self.running(), [self.child.pid])
        st = json.loads((self.data / "update.json").read_text(encoding="utf-8"))
        self.assertEqual((st["stage"], st["frm"], st["to"]), ("rolled_back", "1.0", "2.0"))
        self.assertIn("closed (code 3)", st["why"])
        self.assertIn("'1.0', ", (self.dir / "prog.py").read_text(encoding="utf-8"))


class Repro(unittest.TestCase):
    def test_2_the_windows_path_repro(self):             # 4.45.15
        script = str(HERE / "repro_min_windows_path.py")
        run = lambda *a: subprocess.run([sys.executable, script, *a], capture_output=True, text=True, timeout=60).stdout
        self.assertIn("BUG:", run())
        self.assertIn("OK:", run("--fixed"))
        src = (HERE.parent / "eaveluxos" / "selfupdate.py").read_text(encoding="utf-8")
        self.assertIn('Path(exe).as_posix().startswith(("/opt/", "/usr/"))', src)
        self.assertNotIn("str(exe).startswith", src)

    def test_1_the_standalone_repro(self):
        script = str(HERE / "repro_min_service_gone.py")
        run = lambda *a: subprocess.run([sys.executable, script, *a], capture_output=True, text=True, timeout=60).stdout
        self.assertIn("BUG:", run())
        self.assertIn("OK:", run("--fixed"))


class Screens(unittest.TestCase):
    def test_the_panel_says_it_restarts_twice(self):
        js = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("(u.install || {}).service ? ' The start-up service runs this app, so it restarts twice", js)
        src = (HERE.parent / "eaveluxos" / "server.py").read_text(encoding="utf-8")
        self.assertIn('"service": bool(up.plan.get("supervised"))', src)


if __name__ == "__main__":
    unittest.main()
