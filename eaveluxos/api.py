# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Minimal client for the Trimlight Edge V2 OAuth cloud API.

Auth (from Trimlight's API documentation): every request carries
  authorization = base64(HMAC-SHA256(clientSecret, "Trimlight|<clientId>|<timestampMs>"))
  S-ClientId    = clientId
  S-Timestamp   = timestampMs
"""
import base64
import os
import hashlib
import hmac
import http.client
import json
import time
import urllib.error
import urllib.request

from . import newer
from .catalog import cloud_safe
from .trust import CERT_HELP, client_context, is_cert_failure
from .version import VERSION

BASE_URL = os.environ.get("TRIMLIGHT_API_BASE", "https://trimlight.ledhue.com/trimlight")


class TrimlightError(Exception):
    """kind: "network" (couldn't reach Trimlight, including a failed
    certificate check, or the reply was lost or garbled, so whether the
    command took effect is unknown), "http" (an HTTP error status, in
    `status`) or "api" (Trimlight answered and refused, such as wrong keys)."""
    def __init__(self, msg: str = "", kind: str = "api", status: int | None = None, code: int | None = None):
        super().__init__(msg)
        self.kind = kind
        self.status = status
        self.code = code            # Trimlight's own error code, when it answered with one

    @property
    def unreadable(self) -> bool:
        """Trimlight's cloud can't make sense of its copy of the controller
        (code 12006, "Device data could not be parsed")."""
        return self.code == UNREADABLE

    @property
    def offline(self) -> bool:
        """4.43.2: Trimlight's cloud can't reach the controller (code 12003,
        "The device is offline"), though its lights may well be on."""
        return self.code == OFFLINE

    @property
    def refused(self) -> bool:
        """Trimlight definitely didn't carry the command out (so sending a
        different version of it can't make a duplicate)."""
        return self.kind == "api" or (self.kind == "http" and self.status is not None and 400 <= self.status < 500)


UNREADABLE = 12006
OFFLINE = 12003
# 4.43.2 (Dec 6: a new user saw "/v1/oauth/resources/device/get failed: code
# 12003 (The device is offline)" with the lights on, and asked what to do)
OFFLINE_HELP = ("Trimlight's cloud can't reach this controller right now. Its lights may still be on: a controller "
                "keeps playing without the internet. Try the Trimlight Edge app with the phone's Wi-Fi off; if it "
                "can't reach it either, unplug the controller for 30 seconds, and check that its Network Connected "
                "light is green (press STA/AP briefly if not) and that it's on 2.4 GHz Wi-Fi. If the Trimlight app "
                "works that way, check that only the controllers you use are ticked on Setup \u203a Lights & controller.")
UNREADABLE_HELP = ("Trimlight's cloud can't read its copy of this controller right now, so nothing on it can be "
                   "shown or changed from here. The lights keep running. Tap Resync with Trimlight's cloud (Setup \u203a "
                   "Lights & controller) to ask the controller to send it a fresh copy; don't unplug the controller "
                   "meanwhile. See the manual, Troubleshooting.")


def port_base(ports) -> int:
    """Controllers number their four ports either 0-3 or 1-4 (Trimlight Edge
    firmware 1.17.77 reports 1-4). Returns the first number in use, so the
    screens can always show ports 1-4 and writes go back in the same numbers."""
    ids = {p.get("id") for p in ports or [] if isinstance(p, dict)}
    return 1 if ids and 0 not in ids and ids <= {1, 2, 3, 4} else 0


def split_runs(payload: dict, limit: int):
    """Same pattern with every color run cut into pieces of at most `limit`
    bulbs (looks identical on the house). None if it would need over 30 slots."""
    px = payload.get("pixels")
    if not px or all(p.get("count", 0) <= limit for p in px):
        return None
    # 4.45.9: neighbors that differ only in their count are one run first. A
    # pattern arrives already cut at 90 (100 red = 90 + 10), and cutting each
    # piece again made 60 + 30 + 10, three slots where 60 + 40 does: patterns
    # near 30 slots were refused that fit.
    same = lambda a, b: {k: v for k, v in a.items() if k not in ("index", "count")} == \
        {k: v for k, v in b.items() if k not in ("index", "count")}
    runs = []
    for p in sorted(px, key=lambda p: p.get("index", 0)):
        if runs and same(runs[-1], p):
            runs[-1] = {**runs[-1], "count": runs[-1].get("count", 0) + p.get("count", 0)}
        else:
            runs.append(dict(p))
    out = []
    for p in runs:
        left = p.get("count", 0)
        while left > 0:
            out.append({**p, "count": min(limit, left)})
            left -= limit
    if len(out) > 30:
        return None
    for i, p in enumerate(out):
        p["index"] = i
    return {**payload, "pixels": out}


def make_token(client_id: str, client_secret: str, ts_ms: int) -> str:
    msg = f"Trimlight|{client_id}|{ts_ms}".encode()
    digest = hmac.new(client_secret.encode(), msg, hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


def trimlight_date(now_local) -> dict:
    """The controller's date format. Weekday: Sunday=1 ... Saturday=7."""
    return {
        "year": now_local.year - 2000,
        "month": now_local.month,
        "day": now_local.day,
        "weekday": (now_local.isoweekday() % 7) + 1,
        "hours": now_local.hour,
        "minutes": now_local.minute,
        "seconds": now_local.second,
    }


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """4.45.23: Trimlight's cloud has never answered with "go to another
    address". Following one would have sent this account's signed headers
    to wherever it pointed; a redirect is now an error like any other."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


RECORDER = None      # 4.15: (device, path, ms, ok, error=None, code=None) for controller health


class TrimlightAPI:
    def __init__(self, client_id: str, client_secret: str, base_url: str | None = None, timeout: int = 15):
        self.client_id = client_id
        self.client_secret = client_secret
        self.base_url = (base_url or BASE_URL).rstrip("/")
        self.timeout = timeout
        self.clock_offset_min = 0  # user-chosen difference for the controller's clock

    def _request(self, method: str, path: str, body=None):
        """One request; how it went is reported to the app (RECORDER), which
        counts the ones that name a controller for the Health page (4.15)
        and watches them all for a network that has gone (4.45.18: a failed
        request for the list of controllers names none, so it wasn't seen)."""
        dev = body.get("deviceId") if isinstance(body, dict) else None
        t0 = time.monotonic()
        try:
            out = self._request_once(method, path, body)
        except TrimlightError as e:
            if RECORDER:
                try:
                    RECORDER(dev, path, (time.monotonic() - t0) * 1000, False, str(e), e.code)
                except Exception:
                    pass
            raise
        if RECORDER:
            try:
                RECORDER(dev, path, (time.monotonic() - t0) * 1000, True)
            except Exception:
                pass
        return out

    def _request_once(self, method: str, path: str, body=None):
        ts = int(time.time() * 1000)
        headers = {
            "authorization": make_token(self.client_id, self.client_secret, ts),
            "S-ClientId": self.client_id,
            "S-Timestamp": str(ts),
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"EaveLuxOS/{VERSION}",
        }
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=client_context()), _NoRedirect)
            with opener.open(req, timeout=self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            # 4.45.30: the answer's own text is a detail. Reading it can fail
            # (the other end closed the connection after the first line), and
            # that failure went out in place of the HTTP error itself: not a
            # TrimlightError, so nothing that waits and tries again saw it as
            # one (found by the redirect test on GitHub's Mac).
            try:
                detail = e.read()[:200].decode(errors="replace")
            except (OSError, ValueError, http.client.HTTPException):
                detail = ""
            finally:
                e.close()
            raise TrimlightError(f"HTTP {e.code} from {path}: {detail}", "http", e.code) from None
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as e:
            # 4.45.35 (a second program's audit of 4.45.32, EL32-09): an answer
            # cut off part-way (http.client.IncompleteRead) or a garbled
            # status line is an HTTPException, which is none of the others:
            # it went out as itself, not as a TrimlightError, so nothing that
            # waits and tries again, or falls back to the home network, saw it.
            reason = getattr(e, "reason", None) or (repr(e) if isinstance(e, http.client.HTTPException) else e)
            if is_cert_failure(e):
                raise TrimlightError(f"{CERT_HELP.format(who='Trimlight')} (Details: {reason})", "network") from None
            raise TrimlightError(f"Network error calling {path}: {reason}", "network") from None
        try:
            obj = json.loads(raw)
        except ValueError:
            raise TrimlightError(f"{path} returned something that isn't JSON", "network") from None
        if not isinstance(obj, dict):
            raise TrimlightError(f"{path} returned an unexpected reply")
        if obj.get("code") != 0:
            code = obj.get("code")
            msg = f"{path} failed: code {code} ({obj.get('desc')})"
            if code == UNREADABLE:
                msg = f"{UNREADABLE_HELP} (Details: {msg})"
            elif code == OFFLINE:
                msg = f"{OFFLINE_HELP} (Details: code {code}, {obj.get('desc')})"
            raise TrimlightError(msg, code=code if isinstance(code, int) else None)
        return obj.get("payload")

    def _read(self, method: str, path: str, body=None):
        """A read, tried once more after a network hiccup (4.3.8: "Network
        error calling /v1/oauth/resources/devices: timed out" showed on the
        Lights tab and was gone a moment later). Changes are never repeated."""
        try:
            return self._request(method, path, body)
        except TrimlightError as e:
            if e.kind != "network" or "certificate" in str(e).lower():
                raise
        newer.wait(self.read_retry_wait)      # 4.45.21: gives way to something newer
        return self._request(method, path, body)

    read_retry_wait = 1.0   # seconds; tests set 0

    # --- reads -------------------------------------------------------------
    def list_devices(self) -> list:
        payload = self._read("GET", "/v1/oauth/resources/devices", {"page": 0}) or {}
        return payload.get("data", []) or []

    def _controller_time(self, now_local):
        from datetime import timedelta
        return trimlight_date(now_local + timedelta(minutes=self.clock_offset_min))

    resync_wait = 3.0   # seconds; tests set 0
    RESYNC_EVERY = 300  # an automatic resync at most this often per controller

    def get_device(self, device_id: str, now_local, resync: bool = True) -> dict:
        """Device detail. Every call sends the local date/time (plus any offset
        the user chose), which keeps the controller's clock right across DST.
        If Trimlight's cloud can't read its copy of the controller (12006, it
        says "synchronize the device and retry"), ask the controller to send
        its data again and try once more."""
        body = {"deviceId": device_id, "currentDate": self._controller_time(now_local)}
        try:
            return self._read("POST", "/v1/oauth/resources/device/get", body) or {}
        except TrimlightError as e:
            # Reads happen every few minutes while holding the command lock, so
            # don't wait on a resync each time a broken copy is read again.
            last = getattr(self, "_resynced", {}).get(device_id)     # None: never
            if not (resync and e.unreadable) or (last is not None and time.monotonic() - last < self.RESYNC_EVERY):
                raise
        self.resync(device_id, now_local)
        body["currentDate"] = self._controller_time(now_local)
        return self._request("POST", "/v1/oauth/resources/device/get", body) or {}

    def resync(self, device_id: str, now_local):
        """Ask the controller to send its data to Trimlight's cloud again, and
        give it a moment."""
        if not hasattr(self, "_resynced"):
            self._resynced = {}
        self._resynced[device_id] = time.monotonic()
        try:
            self.notify_shadow(device_id, now_local)
        except TrimlightError:
            pass
        if self.resync_wait:
            newer.wait(self.resync_wait)     # 4.45.21: gives way to something newer

    def notify_shadow(self, device_id: str, now_local):
        body = {"deviceId": device_id, "currentDate": self._controller_time(now_local)}
        return self._request("GET", "/v1/oauth/resources/device/notify-update-shadow", body)

    # --- writes ------------------------------------------------------------
    def set_switch(self, device_id: str, state: int):
        """0 = off, 1 = manual (on), 2 = the controller's own timer mode."""
        body = {"deviceId": device_id, "payload": {"switchState": state}}
        return self._request("POST", "/v1/oauth/resources/device/update", body)

    # Trimlight's user guide allows 90 bulbs per color slot; its 2022 API
    # document says 60. Try what the pattern asks for; if the cloud refuses a
    # run over 60, split long runs and remember the limit for next time.
    slot_limit = 90

    def _with_slot_fallback(self, path: str, device_id: str, payload: dict):
        first = split_runs(payload, TrimlightAPI.slot_limit) if TrimlightAPI.slot_limit < 90 else None
        try:
            return self._request("POST", path, {"deviceId": device_id, "payload": first or payload})
        except TrimlightError as e:
            smaller = split_runs(payload, 60)
            # Only when Trimlight actually refused: after a timeout or a lost
            # reply the first request may have worked, and sending it again
            # would add a second copy of a saved pattern (and lower the limit
            # for good over a passing network problem).
            if smaller is None and e.refused and TrimlightAPI.slot_limit > 60 and \
                    any(p.get("count", 0) > 60 for p in payload.get("pixels") or []):
                # It would fit at 90 bulbs per color slot but not at 60 (3.17.1):
                # say so, instead of passing on the cloud's bare refusal.
                TrimlightAPI.slot_limit = 60
                raise TrimlightError("This controller takes at most 60 bulbs per color slot, and this pattern would "
                                     "need more than 30 slots that way. Use fewer separate lit spots or fewer colors.",
                                     kind=e.kind, status=e.status, code=e.code) from None
            if smaller is None or TrimlightAPI.slot_limit == 60 or not e.refused:
                raise
            r = self._request("POST", path, {"deviceId": device_id, "payload": smaller})
            TrimlightAPI.slot_limit = 60
            import logging
            logging.getLogger("eaveluxos").warning(
                "The Trimlight cloud refused more than 60 bulbs per color (%s); long runs are now split automatically.", e)
            return r

    def preview_effect(self, device_id: str, payload: dict):
        # 4.23: never an animation number the cloud doesn't list (17-22 go over the home network)
        return self._with_slot_fallback("/v1/oauth/resources/device/effect/preview", device_id, cloud_safe(payload))

    def run_saved_effect(self, device_id: str, effect_id: int):
        body = {"deviceId": device_id, "payload": {"id": effect_id}}
        return self._request("POST", "/v1/oauth/resources/device/effect/view", body)

    # --- device setup -------------------------------------------------------
    def update_device(self, device_id: str, payload: dict):
        """Any of: name, colorOrder (0-5), ic (0-1), ports ([{id, start, end}]), switchState."""
        body = {"deviceId": device_id, "payload": payload}
        return self._request("POST", "/v1/oauth/resources/device/update", body)

    def save_effect(self, device_id: str, payload: dict):
        """Adds (id -1) or updates a pattern in the controller's own library.
        Returns {"id": n}."""
        return self._with_slot_fallback("/v1/oauth/resources/device/effect/save", device_id, cloud_safe(payload))

    def set_clock(self, device_id: str, now_local):
        """Sends the current time (plus offset) to the controller."""
        return self.get_device(device_id, now_local)

    # --- the controller's own timers (used only by the safety net) ----------
    def calendar_save(self, device_id: str, payload: dict):
        """Add/update a calendar schedule (id 0-59). Returns {"id": n}."""
        body = {"deviceId": device_id, "payload": payload}
        return self._request("POST", "/v1/oauth/resources/device/calendar/save", body)

    def calendar_delete(self, device_id: str, cal_id: int):
        body = {"deviceId": device_id, "payload": {"id": cal_id}}
        return self._request("POST", "/v1/oauth/resources/device/calendar/delete", body)

    def effect_delete(self, device_id: str, effect_id: int):
        body = {"deviceId": device_id, "payload": {"id": effect_id}}
        return self._request("POST", "/v1/oauth/resources/device/effect/delete", body)

    def daily_save(self, device_id: str, payload: dict):
        body = {"deviceId": device_id, "payload": payload}
        return self._request("POST", "/v1/oauth/resources/device/daily/save", body)
