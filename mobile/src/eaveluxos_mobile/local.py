# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Runs EaveLuxOS inside the phone app, for the app's own window only."""
import hmac
import http.client
import logging
import os
import secrets
import threading
import urllib.parse
from datetime import datetime
from http.cookies import CookieError, SimpleCookie
from pathlib import Path

from eaveluxos_mobile.keystore import phone_key

log = logging.getLogger("eaveluxos.mobile")
HOST, PORT, TRIES = "127.0.0.1", 8787, 20
COOKIE = "eaveluxos_app"
CHECK_EVERY = 2.0      # seconds


def guarded(handler, key: str):
    """handler, answering only the app's own window. EaveLuxOS trusts whoever
    asks from the same device, and on a phone every other app can ask too."""
    class Guarded(handler):
        def parse_request(self):
            if not super().parse_request():
                return False
            url = urllib.parse.urlsplit(self.path)
            given = urllib.parse.parse_qs(url.query).get("key", [""])[0]
            if url.path == "/" and hmac.compare_digest(given.encode(), key.encode()):
                self.send_response(303)
                self.send_header("Set-Cookie", f"{COOKIE}={key}; Path=/; HttpOnly; SameSite=Strict")
                self.send_header("Location", "/")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return False
            try:
                had = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
            except CookieError:
                had = None
            if had is None or not hmac.compare_digest(had.value.encode(), key.encode()):
                self.close_connection = True
                self.send_error(403)
                return False
            return True
    return Guarded


class Phone:
    def __init__(self, data: Path):
        os.environ["EAVELUXOS_DATA_DIR"] = str(data)
        os.environ["EAVELUXOS_UPDATE_CHECK"] = "0"       # the app stores bring updates
        os.environ["EAVELUXOS_PHONE_APP"] = "1"
        from eaveluxos import secretbox
        from eaveluxos.server import App
        from eaveluxos.store import has_install
        secretbox.PHONE_KEY = phone_key()
        first = not has_install(data)
        self.key = secrets.token_urlsafe(32)
        self.app = App(Path(data), start=False)
        rows = self.app.store.con.execute("SELECT value FROM secrets").fetchall()
        log.info("Saved secrets: %d, encrypted: %d, readable here: %d.", len(rows),
                 sum(secretbox.is_sealed(v) for (v,) in rows), len(self.app.store.secrets))
        if first:
            # The phone is open only now and then, and a home computer may be
            # running the schedule: until someone resumes it here, this copy
            # changes the lights only when asked.
            self.app.store.save_settings({**self.app.store.settings,
                                          "paused": {"since": datetime.now().isoformat(timespec="seconds")}})
        self.server, self.closing = None, threading.Event()
        self.serve()
        self.app.start()
        threading.Thread(target=self._keep_serving, daemon=True, name="keep-serving").start()

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.port}/?key={self.key}"

    def serve(self):
        from eaveluxos.server import make_server
        # The same port again after a pause: the open page's address has it.
        for port in [self.port] if self.server else range(PORT, PORT + TRIES):
            try:
                self.server = make_server(self.app, HOST, port)
                break
            except OSError as e:
                error = e
        else:
            raise error
        self.port = self.server.server_address[1]
        self.server.RequestHandlerClass = guarded(self.server.RequestHandlerClass, self.key)
        self.app.httpd = self.server
        threading.Thread(target=self.server.serve_forever, daemon=True, name="web").start()

    def answers(self) -> bool:
        c = http.client.HTTPConnection(HOST, self.port, timeout=5)
        try:
            c.request("GET", "/api/session", headers={"Cookie": f"{COOKIE}={self.key}"})
            return c.getresponse().status == 200
        except (OSError, http.client.HTTPException):
            return False
        finally:
            c.close()

    def _keep_serving(self):
        """iOS can take the listening socket away while the app is in the
        background; open it again when the app is back."""
        while not self.closing.wait(CHECK_EVERY):
            if self.answers():
                continue
            log.warning("The app's page stopped answering; opening it again.")
            try:
                self.server.shutdown()
                self.server.server_close()
                self.serve()
            except OSError as e:
                log.warning("Couldn't open it yet: %s", e)


_phone = None


def start(data) -> str:
    """Start EaveLuxOS once, with its data in `data`; the address to show."""
    global _phone
    if _phone is None:
        Path(data).mkdir(parents=True, exist_ok=True)
        _phone = Phone(Path(data))
    return _phone.url
