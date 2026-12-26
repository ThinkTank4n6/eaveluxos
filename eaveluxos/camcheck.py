# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""The camera check (4.38): does the house show what EaveLuxOS sent?

A camera's snapshot (a still picture from its own web address) is looked at
along the line of lights traced on it once (Setup › Controller health ›
Camera check). Each point along that line is a stretch of bulbs; where the
lights are, LEDs are the brightest thing nearby, so each point takes the
brightest pixel in a small patch around it. Then:

    off       hardly any of the line is lit, while the lights should be on
    dark      a stretch of the line is dark while the rest is lit: bulbs out?
    colors    the lit points' colors aren't the pattern's
    daylight  the picture is too bright to tell (daytime, or a floodlight)
    ok        lit, and the colors are the pattern's

Only "off", seen twice in a row, may set the lights again (when chosen):
cameras get colors wrong, so the rest is only said. Snapshots are kept in
memory, for the page, and never saved or sent anywhere.
"""
from __future__ import annotations

import base64
import colorsys
import io
import ipaddress
import logging
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

log = logging.getLogger("eaveluxos.camcheck")

MAX_SNAPSHOT = 8 * 1024 * 1024
SAMPLES = 48               # points along the line of lights
PATCH = 0.012              # a point's patch: this share of the picture's width, each way
LIT_V = 140                # a point is lit when its brightest pixel is at least this bright (0-255)
DAYLIGHT = 120             # the picture's median brightness above this: too bright to tell
OFF_LIT = 0.15             # less than this share of points lit: the lights look off
DARK_RUN = 3               # this many dark points in a row, with the rest lit, is a dark stretch
COLOR_OK = 0.6             # this share of lit points must be a pattern color
GRAY = 8                   # the picture's average color (0-255) below this: black and white (night vision)
EVERY = (15, 30, 60, 120)  # minutes between checks to choose from


class CameraError(Exception):
    pass


# ---------------------------------------------------------------- fetching
def clean_url(url: str) -> str:
    u = str(url or "").strip()
    p = urllib.parse.urlsplit(u)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise CameraError("The snapshot address starts with http:// or https://, such as http://192.168.1.30/cgi-bin/snapshot.cgi.")
    if p.username or p.password:
        raise CameraError("Put the camera's user name and password in their own boxes, not in the address.")
    if len(u) > 500:
        raise CameraError("That address is too long.")
    return u


def _home_host(host: str, port: int):
    """A camera on the home network only: the snapshot's password goes to
    it, and the app computer must not be sent to fetch from the internet."""
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        raise CameraError(f"Couldn't find {host} on the network.") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if ip.is_global or ip.is_multicast or ip.is_unspecified:
            raise CameraError("The camera must be on your home network (an address like 192.168.x.x).")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        raise CameraError("The camera sent the request somewhere else; use the snapshot's own address.")


def fetch(url: str, user: str | None = None, password: str | None = None, timeout: float = 10.0, opener=None) -> bytes:
    """The camera's snapshot (JPEG or PNG bytes). Basic and Digest sign-in."""
    url = clean_url(url)
    p = urllib.parse.urlsplit(url)
    if opener is None:
        _home_host(p.hostname, p.port or (443 if p.scheme == "https" else 80))
        # 4.45.28: straight to the camera, never through a proxy set for this
        # computer (HTTP_PROXY): the camera is on the home network, and a
        # proxy would be sent its user name and password
        handlers = [_NoRedirect(), urllib.request.ProxyHandler({})]
        if user:
            mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
            mgr.add_password(None, url, user, password or "")
            handlers += [urllib.request.HTTPDigestAuthHandler(mgr), urllib.request.HTTPBasicAuthHandler(mgr)]
        if p.scheme == "https":
            import ssl
            ctx = ssl.create_default_context()
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2                 # (4.45.36: said outright; it was already the default)
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE   # cameras' own certificates are self-signed
            handlers.append(urllib.request.HTTPSHandler(context=ctx))
        opener = urllib.request.build_opener(*handlers)
    try:
        with opener.open(urllib.request.Request(url, headers={"User-Agent": "EaveLuxOS camera check"}), timeout=timeout) as r:
            data = r.read(MAX_SNAPSHOT + 1)
    except urllib.error.HTTPError as e:
        e.close()
        if e.code in (401, 403):
            raise CameraError("The camera refused the user name or password.") from None
        raise CameraError(f"The camera answered with an error ({e.code}).") from None
    except CameraError:
        raise
    except (urllib.error.URLError, OSError) as e:
        why = getattr(e, "reason", e)
        raise CameraError(f"The camera didn't answer ({why}).") from None
    if len(data) > MAX_SNAPSHOT:
        raise CameraError("The camera's picture is too large (over 8 MB).")
    if not (data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n"):
        raise CameraError("That address didn't give a picture (JPEG or PNG). Check the camera's manual for its snapshot address.")
    return data


# ---------------------------------------------------------------- looking
def _hex(rgb) -> str:
    return "#%02X%02X%02X" % tuple(int(c) for c in rgb)


def _rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def along(path, n=SAMPLES):
    """n points spread evenly along a polyline of (x, y) in 0..1."""
    pts = [(float(x), float(y)) for x, y in path]
    segs = [((x0, y0), (x1, y1), ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5) for (x0, y0), (x1, y1) in zip(pts, pts[1:])]
    total = sum(s[2] for s in segs)
    if total <= 0:
        return [pts[0]] * n
    out = []
    for i in range(n):
        d = total * (i + 0.5) / n
        for (x0, y0), (x1, y1), ln in segs:
            if d <= ln or (x1, y1) == pts[-1]:
                f = min(1.0, d / ln) if ln else 0.0
                out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
                break
            d -= ln
    return out


def _kind(rgb):
    """('white', None) for whites, ('color', hue 0..1) for colors."""
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    return ("white", None) if s < 0.28 else ("color", h)


def _close(seen, want) -> bool:
    a, b = _kind(seen), _kind(want)
    if a[0] != b[0]:
        return False
    if a[0] == "white":
        return True
    d = abs(a[1] - b[1])
    return min(d, 1 - d) < 0.09           # about 32 degrees of hue


def look(image: bytes, path, expected=(), bulbs=(1, 100)) -> dict:
    """What the camera sees along the line of lights."""
    from PIL import Image, ImageStat
    if not path or len(path) < 2:
        raise CameraError("Trace the line of lights on the picture first.")
    with Image.open(io.BytesIO(image), formats=("JPEG", "PNG")) as im:   # 4.45.29: the two kinds fetch() lets through
        im = im.convert("RGB")
        if max(im.size) > 1600:
            im.thumbnail((1600, 1600))
        w, h = im.size
        median = ImageStat.Stat(im.convert("L")).median[0]
        # review (4.38): most cameras turn black-and-white (infrared) at
        # night, when this runs; then every lit bulb looks white and the
        # colors can't be told (tests/repro_min_camera_nightvision.py)
        sat = ImageStat.Stat(im.convert("HSV").getchannel("S")).mean[0]
        r = max(2, int(PATCH * w))
        points = []
        for x, y in along(path):
            px, py = int(min(max(x, 0), 1) * (w - 1)), int(min(max(y, 0), 1) * (h - 1))
            box = im.crop((max(0, px - r), max(0, py - r), min(w, px + r + 1), min(h, py + r + 1)))
            raw = box.tobytes()                   # (getdata is deprecated in newer Pillow)
            best = max((tuple(raw[i:i + 3]) for i in range(0, len(raw), 3)), key=lambda c: max(c) + sum(c) / 3)
            points.append({"x": round(x, 4), "y": round(y, 4), "rgb": best, "lit": max(best) >= LIT_V})
    n = len(points)
    lit = [p for p in points if p["lit"]]
    b0, b1 = int(bulbs[0]), int(bulbs[1])

    def bulb(i):
        return b0 + round((b1 - b0) * i / max(1, n - 1))
    out = {"at": time.time(), "lit": round(len(lit) / n * 100), "median": round(median), "match": None, "dark": [],
           "gray": sat < GRAY,
           "seen": [], "points": [{"x": p["x"], "y": p["y"], "c": _hex(p["rgb"]), "lit": p["lit"]} for p in points]}
    # the colors seen, most common first
    groups = []
    for p in lit:
        for g in groups:
            if _close(p["rgb"], g[0]):
                g[1] += 1
                break
        else:
            groups.append([p["rgb"], 1])
    out["seen"] = [_hex(g[0]) for g in sorted(groups, key=lambda g: -g[1])[:6]]
    if median > DAYLIGHT:
        out["verdict"] = "daylight"
        return out
    if len(lit) < OFF_LIT * n:
        out["verdict"] = "off"
        return out
    run = []
    for i, p in enumerate(points + [{"lit": True}]):
        if not p["lit"]:
            run.append(i)
            continue
        if len(run) >= DARK_RUN:
            out["dark"].append([bulb(run[0]), bulb(run[-1])])
        run = []
    want = [_rgb(c) for c in expected if isinstance(c, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", c) and c.lower() != "#000000"]
    if want and not out["gray"]:
        ok = sum(1 for p in lit if any(_close(p["rgb"], c) for c in want))
        out["match"] = round(ok / len(lit) * 100)
    if out["dark"] and len(lit) >= 0.6 * n:
        out["verdict"] = "dark"
    elif out["match"] is not None and out["match"] < COLOR_OK * 100:
        out["verdict"] = "colors"
    else:
        out["verdict"] = "ok"
    return out


WORDS = {"ok": "The lights look right.", "off": "The camera sees the lights off.",
         "dark": "Part of the lights looks dark (bulbs out, or something in the way?).",
         "colors": "The colors the camera sees aren't the pattern's.",
         "daylight": "Too bright to tell (daytime, or a light on the camera)."}


def say(r: dict) -> str:
    s = WORDS.get(r.get("verdict"), "")
    if r.get("verdict") == "dark":
        s += " Around bulbs " + ", ".join(f"{a}–{b}" for a, b in r["dark"][:4]) + "."
    if r.get("gray") and r.get("verdict") in ("ok", "dark"):
        s += " The picture is black and white (the camera's night vision), so the colors weren't checked."
    return s


# ---------------------------------------------------------------- the check, on a schedule
class CameraCheck:
    """hooks: settings() -> the "camera" settings; secrets() -> (url, user,
    password); want() -> None when the lights needn't be checked now, else
    {"key", "colors", "label"}; restore(why) sets the lights again;
    note(msg) adds to the app's events."""

    def __init__(self, hooks: dict, fetcher=fetch):
        self.h = hooks
        self.fetcher = fetcher
        self.lock = threading.Lock()
        self.last = None            # the last result (with when and for which lights)
        self.snapshot = None        # (bytes, content type, when): the last picture, for the page only
        self.next_at = 0.0
        self.off_count = 0
        self.off_key = None
        self.said = {}              # verdict: the lights' key it was said for (once each, not every check)
        self.restored_key = None    # the lights it set again for (once each)
        self.stop = threading.Event()
        self.thread = None
        self.busy = threading.Lock()

    def start(self):
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._loop, name="camera-check", daemon=True)
            self.thread.start()

    def _loop(self):
        while not self.stop.wait(30):
            try:
                self.step()
            except Exception:
                if self.stop.is_set():      # 4.45.7: stopped mid-check (settings closed): not an error
                    return
                log.exception("The camera check failed")

    def grab(self) -> bytes:
        url, user, pw = self.h["secrets"]()
        if not url:
            raise CameraError("Enter the camera's snapshot address first.")
        data = self.fetcher(url, user, pw)
        self.snapshot = (data, "image/png" if data[:4] == b"\x89PNG" else "image/jpeg", time.time())
        return data

    def check(self, want: dict | None, now: float | None = None) -> dict:
        """Grab and look, now (Check now, and the schedule)."""
        if not self.busy.acquire(timeout=1):
            raise CameraError("A check is already running.")
        try:
            c = self.h["settings"]() or {}
            data = self.grab()
            r = look(data, c.get("path") or [], (want or {}).get("colors") or (),
                     c.get("bulbs") or (1, 100))
            r["for"] = (want or {}).get("label")
            r["key"] = (want or {}).get("key")
            r["words"] = say(r)
            with self.lock:
                self.last = r
            return r
        finally:
            self.busy.release()

    def step(self, now: float | None = None):
        now = time.time() if now is None else now
        c = self.h["settings"]() or {}
        if not c.get("enabled") or not c.get("path") or now < self.next_at:
            return
        want = self.h["want"]()
        if want is None:                        # lights off, a show, a flash...: nothing to check
            self.off_count = 0
            return
        every = c.get("every") if c.get("every") in EVERY else 30
        self.next_at = now + every * 60
        try:
            r = self.check(want, now)
        except CameraError as e:
            with self.lock:
                self.last = {"at": now, "error": str(e)}
            log.info("Camera check: %s", e)
            return
        v = r["verdict"]
        if self.off_key != want["key"]:
            self.off_key, self.off_count = want["key"], 0
        if v == "off":
            self.off_count += 1
            if self.off_count >= 2 and c.get("act"):
                self.off_count = 0
                if self.restored_key != want["key"]:
                    self.restored_key = want["key"]
                    self.h["restore"]("The camera saw the lights off twice in a row (Camera check). Setting them again.")
                    self.next_at = now + 5 * 60      # and look again soon
                    return
                # review (4.38): once for these lights. A camera aimed
                # elsewhere, or a line traced off the lights, "saw them off"
                # every time, and they were set again all night.
                if self.said.get("still") != want["key"]:
                    self.said["still"] = want["key"]
                    self.h["note"]("Camera check: the camera still sees the lights off after they were set again. "
                                   "Check what the camera sees, or the line traced on its picture (not set again for these lights).")
                return
            self.next_at = min(self.next_at, now + 5 * 60)    # look again soon
        else:
            self.off_count = 0
        if v in ("off", "dark", "colors") and self.said.get(v) != want["key"]:
            self.said[v] = want["key"]          # once for these lights, not every half hour
            self.h["note"](f"Camera check: {r['words']}")
