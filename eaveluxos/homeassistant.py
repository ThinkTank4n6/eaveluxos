# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Home Assistant, through MQTT discovery (4.37).

EaveLuxOS connects to the MQTT broker Home Assistant uses (usually its
Mosquitto add-on) and announces itself there, so Home Assistant lists it by
itself, as one device with:

    light   House lights         on, off, and every saved pattern as an effect
    light   <each controller>    the same, for one controller (with two or more)
    switch  Schedule             off pauses the schedule, on resumes it
    button  Run the schedule     what the Schedule tab's button does
    sensor  Now showing          the pattern and why

Through Home Assistant, Alexa, Google Home and Apple Home can switch them.

A small MQTT 3.1.1 client is here (standard library only: QoS 0, retained
messages, a last will that marks EaveLuxOS unavailable when it stops). Anyone
who can publish to the broker can change the lights, as with everything in
Home Assistant: the broker's own user name and password keep it to your home.
Messages from the broker are data: each is size-limited, parsed as JSON or
ON/OFF, and a pattern is chosen only by an exact name from the list sent.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import socket
import ssl
import threading
import time

log = logging.getLogger("eaveluxos.homeassistant")

KEEPALIVE = 30            # seconds; a PINGREQ goes out after this much quiet
STATE_EVERY = 5           # seconds between looks at what the lights do (sent only when it changes)
RETRY = (5, 15, 60, 300)  # seconds before connecting again, after each failure in a row
MAX_IN = 4096             # the largest message taken from the broker
MAX_EFFECTS = 250         # patterns listed as effects (Home Assistant's list gets unwieldy past this)


class MqttError(Exception):
    pass


# ---------------------------------------------------------------- the MQTT wire format (3.1.1)
def _len(n: int) -> bytes:
    out = bytearray()
    while True:
        b, n = n % 128, n // 128
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def _str(s) -> bytes:
    b = s.encode() if isinstance(s, str) else bytes(s)
    if len(b) > 65535:
        raise MqttError("too long for MQTT")
    return len(b).to_bytes(2, "big") + b


def packet(kind: int, body: bytes) -> bytes:
    return bytes([kind]) + _len(len(body)) + body


def connect_packet(client_id: str, user: str | None, password: str | None, will_topic: str, will_msg: str,
                   keepalive: int = KEEPALIVE) -> bytes:
    flags = 0x02 | 0x04 | 0x20                     # clean session, a will, retained
    if user:
        flags |= 0x80
        if password:
            flags |= 0x40
    body = _str("MQTT") + bytes([4, flags]) + keepalive.to_bytes(2, "big") + _str(client_id)
    body += _str(will_topic) + _str(will_msg)
    if user:
        body += _str(user)
        if password:
            body += _str(password)
    return packet(0x10, body)


def publish_packet(topic: str, payload, retain: bool = False) -> bytes:
    data = payload.encode() if isinstance(payload, str) else bytes(payload)
    return packet(0x30 | (1 if retain else 0), _str(topic) + data)


def subscribe_packet(pid: int, topics) -> bytes:
    return packet(0x82, pid.to_bytes(2, "big") + b"".join(_str(t) + b"\x00" for t in topics))


CONNACK_WHY = {1: "the broker doesn't speak MQTT 3.1.1", 2: "the broker refused the client name",
               3: "the broker isn't available", 4: "the broker refused the user name or password",
               5: "the broker refused this client (not allowed)"}


class Mqtt:
    """One connection to the broker. read() returns (topic, payload) for each
    message that comes in, or None after a quiet second."""

    def __init__(self, host: str, port: int, tls: bool = False, timeout: float = 10.0, sock_factory=None):
        self.host, self.port, self.tls, self.timeout = host, port, tls, timeout
        self.sock = None
        self.buf = b""
        self.last_out = self.last_in = time.monotonic()
        self.sock_factory = sock_factory
        self.wlock = threading.Lock()

    def open(self, client_id, user, password, will_topic, will_msg):
        if self.sock_factory:
            s = self.sock_factory(self.host, self.port)
        else:
            s = socket.create_connection((self.host, self.port), timeout=self.timeout)
            if self.tls:
                ctx = ssl.create_default_context()
                ctx.minimum_version = ssl.TLSVersion.TLSv1_2     # 4.45.36 (CodeQL, alert 9): said outright
                s = ctx.wrap_socket(s, server_hostname=self.host)
        self.sock = s
        self._out(connect_packet(client_id, user, password, will_topic, will_msg))
        kind, body = self._packet(deadline=time.monotonic() + self.timeout)
        if kind >> 4 != 2 or len(body) < 2:
            raise MqttError("the broker didn't answer as MQTT")
        if body[1]:
            raise MqttError(CONNACK_WHY.get(body[1], f"the broker refused the connection (code {body[1]})"))
        self.sock.settimeout(1.0)

    def _out(self, data: bytes):
        with self.wlock:
            if self.sock is None:
                raise MqttError("not connected")
            self.sock.sendall(data)
            self.last_out = time.monotonic()

    def publish(self, topic, payload, retain=False):
        self._out(publish_packet(topic, payload, retain))

    def subscribe(self, topics):
        self._out(subscribe_packet(1, topics))

    def ping_if_due(self):
        now = time.monotonic()
        # Review (4.37): a connection that died without a word (a Wi-Fi
        # drop) takes the pings without complaint, so the broker's answers
        # are what count: nothing at all for this long, not even a PINGRESP,
        # and it's made again (tests/repro_min_mqtt_halfopen.py).
        if now - self.last_in > KEEPALIVE * 1.5:
            raise MqttError("the broker stopped answering")
        if now - self.last_out >= KEEPALIVE * 0.8 or now - self.last_in >= KEEPALIVE * 0.8:
            self._out(b"\xc0\x00")

    def _fill(self, deadline=None) -> bool:
        # 4.45.30: closed from another thread (new settings were saved)
        # between two reads. That was an AttributeError, not a closed
        # connection, so the settings' own quiet reconnect didn't recognize
        # it: the log got a traceback and the panel "an error in EaveLuxOS"
        # until it reconnected (seen in the tests on GitHub's Mac).
        sock = self.sock
        if sock is None:
            raise OSError("the connection was closed")
        try:
            chunk = sock.recv(4096)
        except (socket.timeout, TimeoutError):
            if deadline is not None and time.monotonic() > deadline:
                raise MqttError("the broker didn't answer") from None
            return False
        except ssl.SSLWantReadError:
            return False
        if not chunk:
            raise MqttError("the broker closed the connection")
        self.last_in = time.monotonic()
        self.buf += chunk
        if len(self.buf) > MAX_IN * 4:
            raise MqttError("too much from the broker at once")
        return True

    def _parse(self):
        """One whole packet from the buffer, or None."""
        if len(self.buf) < 2:
            return None
        n, mult, i = 0, 1, 1
        while True:
            if i >= len(self.buf):
                return None
            b = self.buf[i]
            n += (b & 0x7F) * mult
            mult *= 128
            i += 1
            if not b & 0x80:
                break
            if i > 4:
                raise MqttError("a malformed packet from the broker")
        if n > MAX_IN * 4:
            raise MqttError("a packet from the broker too large")
        if len(self.buf) < i + n:
            return None
        kind, body = self.buf[0], self.buf[i:i + n]
        self.buf = self.buf[i + n:]
        return kind, body

    def _packet(self, deadline):
        while True:
            p = self._parse()
            if p is not None:
                return p
            self._fill(deadline)

    def read(self):
        """The next message (topic, payload bytes), or None if nothing came."""
        while True:
            p = self._parse()
            if p is None:
                if not self._fill():
                    return None
                continue
            kind, body = p
            if kind >> 4 == 3:                            # PUBLISH
                qos = (kind >> 1) & 3
                tl = int.from_bytes(body[:2], "big")
                topic = body[2:2 + tl].decode("utf-8", "replace")
                rest = body[2 + tl:]
                if qos:                                    # (subscribed at QoS 0; acknowledge anyway)
                    pid, rest = rest[:2], rest[2:]
                    self._out(packet(0x40, pid))
                if len(rest) > MAX_IN:
                    log.info("A message on %s was too long and was ignored.", topic[:80])
                    continue
                return topic, rest
            # CONNACK, SUBACK, PINGRESP and others: nothing to do

    def close(self, goodbye: bytes | None = b"\xe0\x00"):
        s, self.sock = self.sock, None
        if s is None:
            return
        try:
            if goodbye:
                s.sendall(goodbye)
        except OSError:
            pass
        try:
            s.close()
        except OSError:
            pass


# ---------------------------------------------------------------- settings
def clean_settings(b: dict, cur: dict) -> dict:
    """The broker settings as saved (raises ValueError with words for a person)."""
    out = {"enabled": bool(cur.get("enabled")), "host": cur.get("host") or "", "port": cur.get("port") or 1883,
           "username": cur.get("username") or "", "tls": bool(cur.get("tls")),
           "prefix": cur.get("prefix") or "homeassistant"}
    if "enabled" in b:
        out["enabled"] = b["enabled"] is True
    if "host" in b:
        h = str(b["host"] or "").strip()
        h = re.sub(r"^(mqtts?|tcp)://", "", h, flags=re.I).rstrip("/")
        if h and not re.fullmatch(r"[A-Za-z0-9.\-]{1,253}|\[?[0-9A-Fa-f:]{2,39}\]?", h):
            raise ValueError("The broker's address looks like homeassistant.local or 192.168.1.20 (no http://).")
        out["host"] = h.strip("[]")
    if "port" in b:
        p = b["port"]
        if isinstance(p, str) and p.strip().isdigit():
            p = int(p)
        if not isinstance(p, int) or isinstance(p, bool) or not 1 <= p <= 65535:
            raise ValueError("The port is a number from 1 to 65535 (usually 1883, or 8883 with TLS).")
        out["port"] = p
    if "username" in b:
        u = str(b["username"] or "").strip()
        if len(u) > 120:
            raise ValueError("That user name is too long.")
        out["username"] = u
    if "tls" in b:
        out["tls"] = b["tls"] is True
    if "prefix" in b:
        pf = str(b["prefix"] or "").strip().strip("/") or "homeassistant"
        if not re.fullmatch(r"[A-Za-z0-9_\-/]{1,60}", pf) or "//" in pf:
            raise ValueError("The discovery prefix is a word like homeassistant.")
        out["prefix"] = pf
    if out["enabled"] and not out["host"]:
        raise ValueError("Enter the broker's address first (your Home Assistant's, for its Mosquitto add-on).")
    return out


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_")[:40] or "x"


# ---------------------------------------------------------------- the bridge
class Bridge:
    """Keeps EaveLuxOS announced in Home Assistant and carries commands back.

    hooks (all called on the bridge's thread):
        settings()       -> the "homeassistant" settings (dict)
        password()       -> the broker password, or None
        effects()        -> [(key, label)] or [(key, label, split)] of saved patterns
        devices()        -> [(device id, name)] of the controllers run
        state()          -> {"on", "effect_key", "label", "why", "paused", "parts": {dev: {"on", "effect_key"}}}
        command(what, **kw)  what: "on" (effect_key, device), "off" (device), "pause", "resume", "run",
                             "presence" (person, state: 4.40)
    """

    def __init__(self, node_seed: str, version: str, hooks: dict, mqtt_factory=Mqtt):
        self.node = "eaveluxos_" + hashlib.sha256(node_seed.encode()).hexdigest()[:8]
        self.version = version
        self.h = hooks
        self.mqtt_factory = mqtt_factory
        self.stop_evt = threading.Event()
        self.wake = threading.Event()
        self.restarting = threading.Event()   # a connection closed on purpose (new settings): not an error
        self.thread = None
        self.conn = None
        self.st = {"connected": False, "since": None, "error": None, "error_at": None, "commands": 0,
                   "last_command": None}
        self.sent = {}                 # topic: payload last published (state and discovery)
        self.names = {}                # effect label as listed: key
        self.split = set()             # keys of patterns split by controller
        self.devs = {}                 # device slug: device id
        self.failures = 0

    # -- topics
    @property
    def base(self):
        return f"eaveluxos/{self.node}"

    def status(self) -> dict:
        return {**self.st, "node": self.node}

    def start(self):
        if self.thread is None or not self.thread.is_alive():
            self.stop_evt.clear()
            self.thread = threading.Thread(target=self._run, name="homeassistant", daemon=True)
            self.thread.start()

    def restart(self):
        """New settings: drop the connection; the loop connects again with them."""
        self.failures = 0
        self.restarting.set()
        c = self.conn
        if c is not None:
            c.close(goodbye=None)          # (not a clean goodbye: the will marks it unavailable, then it's back)
        self.wake.set()
        self.start()

    def stop(self):
        self.stop_evt.set()
        self.wake.set()
        c = self.conn
        if c is not None:
            try:
                c.publish(f"{self.base}/status", "offline", retain=True)
            except (OSError, MqttError):
                pass
            c.close()

    def _run(self):
        while not self.stop_evt.is_set():
            try:
                cfg = self.h["settings"]() or {}
            except Exception:
                if self.stop_evt.is_set():  # 4.45.7: stopped as the settings closed: not an error
                    return
                raise
            if not cfg.get("enabled") or not cfg.get("host"):
                self.st.update(connected=False)
                self.wake.wait(30)
                self.wake.clear()
                continue
            try:
                self._session(cfg)
                self.failures = 0
            except (OSError, MqttError, ValueError) as e:
                if self.restarting.is_set():  # review (4.37): Save showed "Bad file descriptor"
                    self.restarting.clear()
                    self.failures = 0
                    continue
                self.failures += 1
                why = str(e) or type(e).__name__
                if isinstance(e, ssl.SSLError):
                    why = f"TLS: {e.reason or e}"
                self.st.update(connected=False, error=why, error_at=time.time())
                log.info("Home Assistant (MQTT at %s): %s", cfg.get("host"), why)
            except Exception as e:
                # review (4.37): anything else (a hook failing while settings
                # are rebuilt) used to end this thread for good; Home
                # Assistant then stayed disconnected until a restart
                self.failures += 1
                self.st.update(connected=False, error=f"an error in EaveLuxOS ({type(e).__name__})", error_at=time.time())
                log.exception("Home Assistant: the connection ended with an error")
            finally:
                if self.conn is not None:
                    self.conn.close(goodbye=None)
                    self.conn = None
                self.st["connected"] = False
            if self.restarting.is_set():
                self.restarting.clear()
                continue                      # connect again at once, with the new settings
            wait = RETRY[min(self.failures, len(RETRY)) - 1] if self.failures else 2
            self.wake.wait(wait)
            self.wake.clear()

    def _session(self, cfg):
        c = self.mqtt_factory(cfg["host"], int(cfg.get("port") or 1883), bool(cfg.get("tls")))
        self.conn = c
        c.open(self.node, cfg.get("username") or None, self.h["password"]() or None, f"{self.base}/status", "offline")
        self.sent = {}
        prefix = cfg.get("prefix") or "homeassistant"
        c.subscribe([f"{self.base}/+/set", f"{self.base}/dev/+/set", f"{prefix}/status"])
        self._announce(c, prefix)
        c.publish(f"{self.base}/status", "online", retain=True)
        self.st.update(connected=True, since=time.time(), error=None)
        log.info("Home Assistant: connected to the MQTT broker at %s.", cfg["host"])
        next_state = 0.0
        sig = self._signature()
        while not self.stop_evt.is_set() and self.conn is c:
            msg = c.read()
            if msg is not None:
                self._message(c, prefix, *msg)
            now = time.monotonic()
            if now >= next_state:
                next_state = now + STATE_EVERY
                s2 = self._signature()
                if s2 != sig:                      # patterns or controllers changed: announce again
                    sig = s2
                    self._announce(c, prefix)
                self._publish_state(c)
            c.ping_if_due()

    def _signature(self):
        return json.dumps([self.h["effects"](), self.h["devices"]()], default=str)

    def _announce(self, c, prefix):
        """Discovery messages (retained), so Home Assistant lists it all."""
        effs = self.h["effects"]()[:MAX_EFFECTS]
        names, seen, self.split = {}, {}, set()
        for k, label, *rest in effs:
            if rest and rest[0]:
                self.split.add(k)               # (a pattern split by controller: for the house light only)
            lb = str(label or k)[:60]
            n = seen.get(lb.lower(), 0) + 1
            seen[lb.lower()] = n
            names[lb if n == 1 else f"{lb} ({n})"] = k
        self.names = names
        devs = self.h["devices"]()
        device = {"identifiers": [self.node], "name": "EaveLuxOS", "manufacturer": "ThinkTank4n6",
                  "model": "EaveLuxOS (Trimlight Edge)", "sw_version": self.version}
        avail = {"availability_topic": f"{self.base}/status"}

        def light(oid, name, cmd, state, whole=True):
            return {"name": name, "unique_id": f"{self.node}_{oid}", "object_id": f"eaveluxos_{oid}", "schema": "json",
                    "command_topic": cmd, "state_topic": state, "effect": True,
                    "effect_list": [n for n, k in names.items() if whole or k not in self.split],
                    "supported_color_modes": ["onoff"], "device": device, **avail}
        old_devs = dict(self.devs)
        self.devs = {}
        out = {f"{prefix}/light/{self.node}/house/config": light("house", "House lights", f"{self.base}/house/set",
                                                                    f"{self.base}/house/state")}
        if len(devs) > 1:
            for dev, name in devs:
                s = slug(dev)
                self.devs[s] = dev
                out[f"{prefix}/light/{self.node}/{s}/config"] = light(s, str(name or dev), f"{self.base}/dev/{s}/set",
                                                                      f"{self.base}/dev/{s}/state", whole=False)
        out[f"{prefix}/switch/{self.node}/schedule/config"] = {
            "name": "Schedule", "unique_id": f"{self.node}_schedule", "object_id": "eaveluxos_schedule",
            "command_topic": f"{self.base}/schedule/set", "state_topic": f"{self.base}/schedule/state",
            "icon": "mdi:calendar-clock", "device": device, **avail}
        out[f"{prefix}/button/{self.node}/run/config"] = {
            "name": "Run the schedule", "unique_id": f"{self.node}_run", "object_id": "eaveluxos_run_schedule",
            "command_topic": f"{self.base}/run/set", "icon": "mdi:calendar-sync", "device": device, **avail}
        out[f"{prefix}/sensor/{self.node}/showing/config"] = {
            "name": "Now showing", "unique_id": f"{self.node}_showing", "object_id": "eaveluxos_now_showing",
            "state_topic": f"{self.base}/showing", "icon": "mdi:string-lights", "device": device, **avail}
        for s in set(old_devs) - set(self.devs):        # a controller no longer run: remove its light
            out[f"{prefix}/light/{self.node}/{s}/config"] = ""
        for topic, cfg in out.items():
            payload = json.dumps(cfg, separators=(",", ":")) if cfg != "" else ""
            if self.sent.get(topic) != payload:
                c.publish(topic, payload, retain=True)
                self.sent[topic] = payload

    def _publish_state(self, c, force=False):
        st = self.h["state"]()
        by_key = {k: n for n, k in self.names.items()}

        def light_state(on, key):
            d = {"state": "ON" if on else "OFF"}
            if on and key in by_key:
                d["effect"] = by_key[key]
            return json.dumps(d, separators=(",", ":"))
        msgs = {f"{self.base}/house/state": light_state(st["on"], st.get("effect_key")),
                f"{self.base}/schedule/state": "OFF" if st.get("paused") else "ON",
                f"{self.base}/showing": (st.get("label") or ("On" if st["on"] else "Off"))[:250]}
        parts = st.get("parts") or {}
        for s, dev in self.devs.items():
            p = parts.get(dev) or {"on": st["on"], "effect_key": st.get("effect_key")}
            msgs[f"{self.base}/dev/{s}/state"] = light_state(p.get("on"), p.get("effect_key"))
        for topic, payload in msgs.items():
            if force or self.sent.get(topic) != payload:
                c.publish(topic, payload, retain=True)
                self.sent[topic] = payload

    def _message(self, c, prefix, topic, payload):
        if topic == f"{prefix}/status":
            if payload.strip() == b"online":          # Home Assistant restarted: announce again
                self.sent = {}
                self._announce(c, prefix)
                self._publish_state(c, force=True)
            return
        if not topic.startswith(self.base + "/") or not topic.endswith("/set"):
            return
        what = topic[len(self.base) + 1:-4]
        text = payload.decode("utf-8", "replace").strip()
        try:
            self._command(what, text)
        except (ValueError, KeyError) as e:
            log.info("Home Assistant asked for something that couldn't be done (%s): %s", what[:40], e)
            return
        except Exception:
            log.exception("Home Assistant's command %s failed", what[:40])
            return
        self.st["commands"] += 1
        self.st["last_command"] = {"at": time.time(), "what": what[:40]}
        self._publish_state(c)

    def _command(self, what, text):
        if what == "schedule":
            v = text.upper()
            if v not in ("ON", "OFF"):
                raise ValueError("ON or OFF")
            self.h["command"]("resume" if v == "ON" else "pause")
            return
        if what == "run":
            self.h["command"]("run")
            return
        if what == "presence":                       # 4.40: {"person": "Chris", "state": "home"}
            try:
                d = json.loads(text)
            except ValueError:
                raise ValueError("not JSON") from None
            if (not isinstance(d, dict) or not isinstance(d.get("person"), str) or not 1 <= len(d["person"]) <= 30
                    or str(d.get("state")).lower() not in ("home", "away", "arrived", "left")):
                raise ValueError('{"person": a name, "state": "home" or "away"}')
            self.h["command"]("presence", person=d["person"], state=str(d["state"]).lower())
            return
        if what == "house":
            dev = None
        elif what.startswith("dev/") and what[4:] in self.devs:
            dev = self.devs[what[4:]]
        else:
            raise ValueError("not one of EaveLuxOS's")
        try:
            d = json.loads(text) if text.startswith("{") else {"state": text}
        except ValueError:
            raise ValueError("not JSON") from None
        if not isinstance(d, dict):
            raise ValueError("not a JSON object")
        state = str(d.get("state", "ON")).upper()
        if state == "OFF":
            self.h["command"]("off", device=dev)
            return
        if state != "ON":
            raise ValueError("state is ON or OFF")
        eff = d.get("effect")
        key = None
        if eff is not None:
            key = self.names.get(str(eff))
            if key is None:
                raise ValueError("not one of the saved patterns")
            if dev is not None and key in self.split:
                raise ValueError("a pattern split by controller is for all of them (the house light)")
        self.h["command"]("on", effect_key=key, device=dev)
