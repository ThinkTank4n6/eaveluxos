#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""EaveLuxOS: true sunrise/sunset and DST-correct control of
Trimlight Edge lights, with a full point-and-click control app.

Most people never need these; double-click the launcher instead.

  python3 main.py run [--open]     start the app (--open also opens the browser)
  python3 main.py check            validate saved settings
  python3 main.py schedule [days]  print upcoming on/off times
  python3 main.py flash [minutes]  security flash via the running app
  python3 main.py port NUMBER      use a different web port (restart the app after)
  python3 main.py users            list accounts and their roles
  python3 main.py reset-password NAME   forgot it? set a new password for account NAME (signs it out everywhere)
  python3 main.py allow-host NAME  accept requests addressed to NAME (add --remove to undo)
  python3 main.py backup FILE      copy the whole database (settings, patterns, history) to FILE
  python3 main.py make-cert        make a self-signed HTTPS certificate (add --force to replace one)
  python3 main.py hwtest           guided test of your real controller (quit the app first)

For whoever publishes the releases (4.45.23; see eaveluxos/releasesig.py):

  python3 main.py release-key new [FILE]                 make a signing key, once (asks for a passphrase)
  python3 main.py release-sign VERSION SHA256SUMS.txt [FILE]   write SHA256SUMS.txt.sig beside the list
"""
import json
import logging
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("Python 3.11 or newer is required. Get it from https://www.python.org/downloads/")

# Bundled executable (PyInstaller): keep data next to the executable, not in
# the temporary folder the bundle unpacks to (that's wiped on every exit).
FROZEN = getattr(sys, "frozen", False)
HERE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent


def data_dir() -> Path:
    from eaveluxos.store import resolve_data_dir
    return resolve_data_dir(HERE)


def fatal(msg: str) -> int:
    """Report a startup failure where the user will see it. On Windows the
    launcher runs without a console, so a message box is the only visible way."""
    logging.getLogger("eaveluxos").error(msg)
    if sys.stdout:
        print(msg, file=sys.stderr)
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, msg, "EaveLuxOS", 0x10)
        except Exception:
            pass
    return 1


def setup_logging():
    try:
        log_dir = data_dir()
    except OSError:
        log_dir = None
    handlers = [RotatingFileHandler(log_dir / "eaveluxos.log", maxBytes=1_000_000, backupCount=3)] if log_dir else []
    # Only log to a console that exists: a windowed (pythonw or bundled)
    # app has no stderr, and a handler on None just swallows errors.
    if sys.stderr is not None and (sys.stderr.isatty() or "pythonw" not in sys.executable.lower()):
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)


def already_running(port: int) -> bool:
    from eaveluxos.server import probe_app
    return probe_app(port)


def holder_is_app(port: int, wait: float = 15.0) -> bool:
    """The port is taken: is it a copy of this app that's still starting up?
    Ask again for a little while before deciding it's another program."""
    deadline = time.time() + wait
    while True:
        if already_running(port):
            return True
        if time.time() >= deadline:
            return False
        time.sleep(1)


def local_url(port: int) -> str:
    """4.16.5: this computer's address for the app, https:// when HTTPS is
    on (a certificate in the data folder's tls folder). Opening http:// to
    an HTTPS app showed "didn't send any data"."""
    try:
        tls = data_dir() / "tls"
        https = (tls / "cert.pem").is_file() and (tls / "key.pem").is_file()
    except OSError:
        https = False
    return f"{'https' if https else 'http'}://localhost:{port}/"


def configured_port() -> tuple[str, int]:
    from eaveluxos.store import has_install, previous_data_dir, read_service_settings
    try:
        d = data_dir()
        if not has_install(d):          # first start on Windows: the earlier copy's port
            d = previous_data_dir(HERE, exclude=d) or d
        svc = read_service_settings(d)
        return str(svc.get("web_host", "0.0.0.0")), int(svc.get("web_port", 8787))
    except (OSError, ValueError, TypeError):
        return "0.0.0.0", 8787


def cmd_run(open_browser: bool):
    # 4.16.3: an update started by 4.15.0-4.16.2 runs this copy on the older
    # copy's unpacked files, which vanish when that copy closes: start again
    # on its own (autostart.borrowed_files)
    if FROZEN:
        from eaveluxos import autostart
        from eaveluxos.version import VERSION
        if autostart.borrowed_files(getattr(sys, "_MEIPASS", None), VERSION):
            autostart.restart_on_own_files(HERE)
            return 0
    # Check for a running copy BEFORE starting anything: a second scheduler
    # would send its own commands to the lights.
    host, port = configured_port()
    url = local_url(port)
    if already_running(port):
        print(f"EaveLuxOS is already running. Opening {url}")
        if open_browser:
            webbrowser.open(url)
        return 0
    from eaveluxos.server import App, make_server
    app = App(HERE, start=False)
    log = logging.getLogger("eaveluxos")
    server, tried = None, []
    # If another program (not this app) already uses the port, move to the next
    # free one and remember it, instead of failing silently in the background.
    for candidate in range(port, min(port + 20, 65536)):
        if candidate != port and already_running(candidate):
            print(f"EaveLuxOS is already running on port {candidate}.")
            if open_browser:
                webbrowser.open(local_url(candidate))
            return 0
        try:
            server = make_server(app, host, candidate)
            break
        except OSError:
            tried.append(candidate)
            if candidate == port and holder_is_app(port):
                # Another copy holds our port but was still starting when we
                # first asked; don't open a second scheduler on the next port.
                print(f"EaveLuxOS is already running. Opening {url}")
                if open_browser:
                    webbrowser.open(url)
                return 0
    if server is None:
        return fatal(f"EaveLuxOS couldn't start: ports {port}-{port + 19} are all in use by other programs. "
                     "Choose another with: python3 main.py port NUMBER")
    if server.server_address[1] != port:
        port = server.server_address[1]
        url = local_url(port)
        log.warning("Port %s is used by another program, so EaveLuxOS moved to port %s "
                    "(saved for next time; change it under Settings).", tried[0], port)
        settings = dict(app.store.settings)
        settings["service"] = {**settings.get("service", {}), "web_port": port}
        app.store.save_settings(settings)
    url = f"{getattr(app, 'scheme', 'http')}://localhost:{port}/"
    app.httpd = server        # 4.15: an update hands the port to the new version
    # Answer on the port right away, so a copy started a moment later sees
    # this one instead of moving to another port.
    threading.Thread(target=server.serve_forever, daemon=True, name="web").start()
    app.start()  # the port is ours now, so this is the only scheduler
    try:
        from eaveluxos import autostart
        from eaveluxos import launchlink                # 4.22.2: the Start EaveLuxOS link
        try:
            app.start_link = launchlink.register(HERE)
        except Exception as e:
            logging.getLogger("eaveluxos").info("The Start EaveLuxOS link couldn't be set up: %s", e)
        app.program = launchlink.command(HERE)[0]
        bad = autostart.mac_location_problem()        # 4.22.1: shown on Home too
        if bad:
            logging.getLogger("eaveluxos").warning(bad)
            if bad not in app.store.warnings:
                app.store.warnings.append(bad)
        if autostart.migrate_legacy(HERE):
            logging.getLogger("eaveluxos").info("Start-at-login entry updated to the EaveLuxOS name.")
        elif autostart.repoint(HERE):
            logging.getLogger("eaveluxos").info("Start automatically now starts this copy (%s).", HERE)
    except Exception:
        pass
    from eaveluxos.version import TEST, VERSION as _V
    log.info("EaveLuxOS %s is running. Open %s on this computer.", f"{_V}, {TEST}" if TEST else _V, url)
    from eaveluxos.server import lan_addresses
    for ip in lan_addresses():
        log.info("On your phone (same Wi-Fi): %s://%s:%s/", app.scheme, ip, port)
    if not app.store.has_users():
        log.info("Setup code for finishing setup from a phone: %s", app.store.setup_code)
    if app.problem:
        log.info("Waiting for setup: %s", app.problem)
    if open_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        if app.ctrl:
            app.ctrl.stop_event.set()
        try:
            app.hand_over()                  # 4.17: the controller's own timers take over, when asked
        except Exception:
            pass
        server.shutdown()
    return 0


def cmd_release(cmd, args, ask=None, out=print) -> int:
    """4.45.23: make the release key, or sign a release's list with it.
    Neither touches the app's data, and the key never leaves this computer."""
    import getpass
    from eaveluxos import releasesig as R
    ask = ask or getpass.getpass
    default = Path.home() / "eaveluxos-release-key.pem"
    try:
        if cmd == "release-key":
            if args[:1] != ["new"] or len(args) > 2:
                out("Use: release-key new [FILE]")
                return 2
            path = Path(args[1]) if len(args) > 1 else default
            if path.exists():
                raise R.BadSignature(f"{path} already exists. A key is never written over: choose another name.")
            first = ask("A passphrase for the key (12 characters or more; it isn't shown): ")
            if first != ask("The same passphrase again: "):
                raise R.BadSignature("Those two weren't the same. No key was made.")
            public = R.new_key(path, first)
            out(f"The key is in {path}")
            out("Keep a copy of that file somewhere safe that isn't GitHub (a USB stick in a drawer).")
            out("Without the file and its passphrase, no release can be signed.")
            out("")
            out("The public key, which is the part that goes into the app:")
            out(public)
            return 0
        if len(args) not in (2, 3):
            out("Use: release-sign VERSION SHA256SUMS.txt [FILE]")
            return 2
        sums_path = Path(args[1])
        key_path = Path(args[2]) if len(args) > 2 else default
        try:
            sums = sums_path.read_bytes()
        except OSError as e:
            raise R.BadSignature(f"{sums_path} can't be read: {e}") from None
        R.message(args[0], sums)                       # a wrong version is said before the passphrase is asked
        if not key_path.exists():
            raise R.BadSignature(f"There's no key at {key_path}.")
        if b"EaveLuxOS" not in sums or len(sums) > 20000:
            raise R.BadSignature(f"{sums_path} doesn't look like a release's SHA256SUMS.txt.")
        key = R.load_key(key_path, ask("The key's passphrase (it isn't shown): "))
        text = R.sign(args[0], sums, key)
        R.verify(args[0], sums, text, keys=(R.public_of(key),))     # never hand over one that doesn't check
        sig_path = sums_path.with_name(R.SIG_NAME)
        sig_path.write_text(text, encoding="ascii", newline="\n")
        out(f"Signed version {args[0].lstrip('v')} with the key {R.public_of(key)}")
        if R.KEYS and R.public_of(key) not in R.KEYS:
            out("NOTE: that key isn't one this version of the app carries, so the app won't accept it.")
        out(f"Add this file to the release on GitHub: {sig_path}")
        return 0
    except R.BadSignature as e:
        out(str(e))
        return 2


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "run"
    if FROZEN and len(argv) == 1:
        argv = [argv[0], "run", "--open"]   # double-clicked: start and open the browser
    if FROZEN:
        from eaveluxos import autostart
        autostart.system_libraries()        # 4.45.2: systemctl on a Raspberry Pi
    if cmd in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    setup_logging()
    if cmd == "run":
        try:
            return cmd_run("--open" in argv)
        except Exception as e:  # anything at startup: tell the user, don't vanish silently
            logging.getLogger("eaveluxos").exception("Startup failed")
            return fatal(f"EaveLuxOS couldn't start: {e}\n\nDetails are in eaveluxos.log in the data folder.")

    if cmd in ("release-key", "release-sign"):
        return cmd_release(cmd, argv[2:])
    from eaveluxos.schedule import ConfigError, build_config
    from eaveluxos.store import Store
    store = Store(HERE)
    if cmd == "check":
        try:
            cfg = build_config(store.settings, store.secrets)
        except ConfigError as e:
            print(f"Not ready: {e}")
            return 2
        print(f"Settings OK: {len(cfg.effects)} patterns, {len(cfg.schedule.rules)} rules, "
              f"time zone {cfg.loc.tz_name} (daylight saving: {cfg.loc.dst_mode}).")
        return 0
    if cmd == "schedule":
        try:
            cfg = build_config(store.settings, store.secrets, need_secrets=False)
        except ConfigError as e:
            print(f"Not ready: {e}")
            return 2
        days = int(argv[2]) if len(argv) > 2 else 14
        start, prev = cfg.loc.now().date(), None
        for i in range(days):
            d = start + timedelta(days=i)
            s = cfg.loc.sun(d)
            abbr = s["noon"].tzname() if s["noon"] else ""
            w = cfg.schedule.day_plan(d)
            lights = f"{w.start:%I:%M %p} to {w.end:%I:%M %p %a} [{w.rule.name}]" if w else "off"
            mark = f"  <-- {abbr} begins" if prev and abbr != prev else ""
            prev = abbr
            sunset = f"{s['sunset']:%I:%M %p}" if s["sunset"] else "-"
            print(f"{d:%a %b %d}  sunset {sunset}  lights {lights}{mark}")
        return 0
    if cmd == "hwtest":
        _, port = configured_port()
        if already_running(port):
            print("Quit the app first (Settings > Quit the app), so it doesn't change the lights during the test.", file=sys.stderr)
            return 2
        from eaveluxos import hwtest
        return hwtest.run(store, store.dir)
    if cmd == "allow-host":
        if len(argv) < 3:
            print("Usage: python3 main.py allow-host NAME [--remove]", file=sys.stderr)
            return 2
        import re
        name = argv[2].strip().lower()
        if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*", name):
            print("That isn't a valid host name.", file=sys.stderr)
            return 2
        n = dict(store.settings)
        svc = dict(n.get("service", {}))
        hosts = [h for h in svc.get("allowed_hosts", []) if h != name]
        if "--remove" not in argv:
            hosts.append(name)
        svc["allowed_hosts"] = hosts
        n["service"] = svc
        store.save_settings(n)
        print("Allowed host names: " + (", ".join(hosts) or "none") + ". A running app uses the new list right away"
              + (" (for an HTTPS certificate that covers it, run: python3 main.py make-cert --force)." if "--remove" not in argv else "."))
        return 0
    if cmd == "backup":
        if len(argv) < 3:
            print("Usage: python3 main.py backup FILE", file=sys.stderr)
            return 2
        import sqlite3
        dest = Path(argv[2]).expanduser()
        # The copy holds credentials: create it private before anything is
        # written (chmod afterwards left a moment where others could read it).
        try:
            if dest.exists():
                os.chmod(dest, 0o600)
            else:
                os.close(os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        except OSError as e:
            print(f"Can't write {dest}: {e}", file=sys.stderr)
            return 2
        if os.name == "nt":
            from eaveluxos.store import _restrict_windows
            _restrict_windows(dest)
        with store.lock:
            out = sqlite3.connect(dest)
            store.con.backup(out)
            out.close()
        print(f"Database copied to {dest}. It contains your Trimlight credentials; keep it private.")
        if store.box.active and not os.environ.get("EAVELUXOS_SECRET_KEY"):
            print(f"The credentials in it are encrypted with {store.dir / 'secret.key'}. Back that file up too,")
            print("but store it somewhere separate from the database copy.")
        return 0
    if cmd == "make-cert":
        from eaveluxos.server import lan_addresses
        from eaveluxos.tlscert import make_cert
        try:
            path = make_cert(store.dir / "tls", store.settings.get("service", {}).get("allowed_hosts", []) or [],
                             lan_addresses(), force="--force" in argv)
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return 2
        print(f"Certificate saved in {path.parent}. Restart the app; it then uses https:// addresses.")
        print("Each browser warns once that the certificate is self-signed; accept it on your own devices.")
        return 0
    if cmd == "users":
        rows = store.users()
        if not rows:
            print("No accounts yet. Open the app on this computer and create one under Settings > Accounts.")
        for u in rows:
            print(f"{u['username']:<24} {u['role']:<7} {'disabled' if u['disabled'] else ''}")
        return 0
    if cmd == "reset-password":
        # Recovery from the app computer: a new password for an account, which
        # is also re-enabled (and made an Administrator with --admin).
        args = [a for a in argv[2:] if not a.startswith("--")]
        if not args:
            print("Usage: python3 main.py reset-password NAME [--admin] [--stdin]", file=sys.stderr)
            print("Accounts: " + (", ".join(u["username"] for u in store.users()) or "none"), file=sys.stderr)
            return 2
        found = store.user_by_name(args[0])
        if "--stdin" in argv:
            pw = sys.stdin.readline().rstrip("\n")
        else:
            import getpass
            pw = getpass.getpass(f"New password for {args[0]}: ")
            if getpass.getpass("Type it again: ") != pw:
                print("The passwords don't match.", file=sys.stderr)
                return 2
        try:
            if found:
                u = found[0]
                store.save_user(u["id"], u["username"], "admin" if "--admin" in argv else u["role"], False, password=pw)
            else:
                store.save_user(None, args[0], "admin", password=pw)
        except ValueError as e:
            print(e, file=sys.stderr)
            return 2
        # save_user already signs a changed account out everywhere; a new
        # account has no sign-ins, and nobody else's should end.
        print(f"Password for {args[0].lower()} is set" + (" (new Administrator account)." if not found
                                                         else ", and that account is signed out everywhere."))
        return 0
    if cmd == "port":
        try:
            new = int(argv[2])
        except (IndexError, ValueError):
            print("Usage: python3 main.py port NUMBER   (1024-65535)", file=sys.stderr)
            return 2
        if not 1024 <= new <= 65535:
            print("Choose a port from 1024 to 65535.", file=sys.stderr)
            return 2
        old = int(store.settings.get("service", {}).get("web_port", 8787))
        n = dict(store.settings)
        n["service"] = {**n.get("service", {}), "web_port": new}
        store.save_settings(n)
        print(f"Saved: the app will use port {new} (was {old}).")
        if already_running(old):
            print("It's running now on the old port. Quit it (Settings > Quit the app) and start it again,")
            print("or use Settings > App address > Restart on new port.")
        return 0
    if cmd == "flash":
        token = store.secrets.get("webhook_token")
        port = int(store.settings.get("service", {}).get("web_port", 8787))
        if not token:
            print("Turn on webhooks in the app's Settings screen first.", file=sys.stderr)
            return 2
        mins = int(argv[2]) if len(argv) > 2 else None
        import ssl
        ctx = ssl.create_default_context()
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE         # (this computer's own copy of the app)
        scheme = "https" if (data_dir() / "tls" / "cert.pem").is_file() else "http"
        req = urllib.request.Request(f"{scheme}://127.0.0.1:{port}/api/hook/flash", method="POST",
                                     data=json.dumps({"minutes": mins} if mins else {}).encode(),
                                     headers={"Content-Type": "application/json", "X-Token": token})
        try:
            with urllib.request.urlopen(req, timeout=30, context=ctx if scheme == "https" else None) as r:
                print(json.loads(r.read()))
            return 0
        except (urllib.error.URLError, OSError):
            print("The app isn't running.", file=sys.stderr)
            return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
