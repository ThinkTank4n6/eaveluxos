# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""A network self-check (4.45.17), run when requests keep timing out.

On Dec 18 and Dec 22, 2026 everything this app talks to timed out together
for hours on the author's mini PC: the controller on the home network,
Trimlight's cloud and the sports schedule. Both times the computer was
restarted, which cures a stuck app and a dropped network alike, so the log
couldn't say which it was. This says which, in the log and on Controller
health, at the moment it happens.

What it does, and nothing more:
- asks the system which address this computer would use to reach a
  controller (no packet is sent);
- looks up Trimlight's name and opens a connection to it and to GitHub, the
  two services this app already uses, sending nothing over them;
- has the system's own `ping` send one packet to the router and to each
  controller (and to Trimlight's cloud). `ping` is another program, so it
  shows what the computer can reach apart from this app.

Addresses pinged on the home network are private ones only. Nothing about
the home is sent anywhere."""
from __future__ import annotations

import ipaddress
import logging
import platform
import re
import socket
import subprocess
import threading
import time

log = logging.getLogger("eaveluxos")
OTHER = ("api.github.com", 443)          # already used by the update check
TIMEOUT = 4.0
# the addresses home networks use; nothing else is ever pinged or compared
HOME_NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
VERDICTS = {
    "no_address": "This computer has no network connection right now (it has no address).",
    "no_router": "This computer can't reach its own router, so its Wi-Fi or cable connection is down. "
                 "Nothing in this app can fix that: check the connection or its adapter.",
    "app_only": "The computer is online (its own ping gets answers) but none of this app's connections get through. "
                "Restart EaveLuxOS, not the computer. If that cures it, the fault is in this app: send the log. "
                "If it doesn't, firewall or security software is blocking EaveLuxOS.",
    "nothing": "Nothing this computer tried to reach answered, on the home network or outside it: its network "
               "connection is down or blocked. Check its Wi-Fi or cable.",
    "no_internet": "This computer reaches its router, but neither Trimlight nor GitHub answered: the internet connection "
                   "behind the router looks down. If a browser on this computer opens websites, restart EaveLuxOS (not "
                   "the computer) and send the log.",
    "trimlight": "The internet works from here (GitHub answered) but Trimlight's cloud didn't: the problem is at Trimlight's end.",
    "ok_now": "This computer's network and the internet work right now, so the failures were at the other end or have passed.",
    "unclear": "The checks don't point one way.",
}


def _private(addr) -> bool:
    try:
        ip = ipaddress.ip_address(str(addr))
    except ValueError:
        return False
    return ip.version == 4 and any(ip in n for n in HOME_NETWORKS)


def local_address(target: str):
    """The address this computer would use to reach target, or None. No packet is sent."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((target, 1))
            ip = s.getsockname()[0]
    except OSError:
        return None
    return None if ip.startswith(("127.", "0.", "169.254.")) else ip


def resolve(host: str, timeout: float = TIMEOUT):
    """An address for host, or None; never waits longer than timeout."""
    got = []

    def work():
        try:
            got.append(socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)[0][4][0])
        except (OSError, IndexError):
            got.append(None)
    t = threading.Thread(target=work, daemon=True, name="netcheck-dns")
    t.start()
    t.join(timeout)
    return got[0] if got else None


def tcp(host: str, port: int, timeout: float = TIMEOUT) -> bool:
    """A connection opens and is closed; nothing is sent over it."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


def _run(cmd, timeout: float = 8.0) -> str | None:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=flags,
                           stdin=subprocess.DEVNULL, errors="replace")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return (r.stdout or "") + (r.stderr or "")


def gateway(system=None, run=_run) -> str | None:
    """The router's address as the system has it, or None. Private addresses only."""
    system = system or platform.system()
    if system == "Windows":
        out = run(["route", "print", "-4", "0.0.0.0"])
        m = re.search(r"^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+(\d{1,3}(?:\.\d{1,3}){3})\s", out or "", re.M)
    elif system == "Darwin":
        out = run(["route", "-n", "get", "default"])
        m = re.search(r"gateway:\s*(\d{1,3}(?:\.\d{1,3}){3})", out or "")
    else:
        out = run(["ip", "-4", "route", "show", "default"])
        m = re.search(r"default via (\d{1,3}(?:\.\d{1,3}){3})", out or "")
    return m.group(1) if m and _private(m.group(1)) else None


def ping(addr: str, system=None, run=_run):
    """True: it answered. False: it didn't. None: ping couldn't be run.
    "TTL=" is in an answer in every language; Windows' ping also exits 0
    for "Destination host unreachable", which has none."""
    system = system or platform.system()
    cmd = {"Windows": ["ping", "-n", "1", "-w", "2000", addr],
           "Darwin": ["ping", "-c", "1", "-W", "2000", addr]}.get(system, ["ping", "-c", "1", "-W", "2", addr])
    out = run(cmd)
    if out is None:
        return None
    return "ttl=" in out.lower()


def other_network(mine, theirs) -> bool:
    """Two private addresses that can't be on one home network: different
    private ranges, or not the same first two numbers (10.140.1.129 and
    192.168.1.134, as on a reader's computer on Dec 22). Addresses that
    share those may still be on different networks; that isn't claimed."""
    if not (_private(mine) and _private(theirs)):
        return False
    return str(mine).split(".")[:2] != str(theirs).split(".")[:2]


def verdict(r: dict) -> str:
    """Which of VERDICTS the facts in r point to."""
    if not r.get("address"):
        return "no_address"
    mine = [r.get("dns") is not None, bool(r.get("cloud")), bool(r.get("other"))]
    pings = [r.get("ping_router"), r.get("ping_cloud")] + [c.get("ping") for c in r.get("controllers", [])]
    if all(mine):
        return "ok_now"
    if not any(mine):
        if r.get("ping_cloud") is True:
            return "app_only"
        if r.get("ping_router") is False and not any(p is True for p in pings):
            return "no_router"
        if r.get("ping_router") is True:
            return "no_internet"
        if any(p is False for p in pings) and not any(p is True for p in pings):
            return "nothing"
        return "unclear"
    if r.get("other") and not r.get("cloud"):
        return "trimlight"
    return "unclear"


def check(controllers: dict, cloud_host: str, *, local=local_address, lookup=resolve, connect=tcp, router=gateway,
          pinger=ping, now=time.time) -> dict:
    """controllers: {name: address on the home network}. Takes up to about
    half a minute when nothing answers; run it off the scheduler's thread."""
    ctl = {n: a for n, a in (controllers or {}).items() if _private(a)}
    addr = next((x for x in (local(a) for a in list(ctl.values()) + ["192.168.255.255", "10.255.255.255"]) if x), None)
    r = {"at": now(), "address": addr, "dns": None, "cloud": False, "other": False, "router": None,
         "ping_router": None, "ping_cloud": None, "controllers": []}
    if addr:
        r["dns"] = lookup(cloud_host)
        r["cloud"] = bool(r["dns"]) and connect(r["dns"], 443)
        r["other"] = connect(*OTHER)
        r["router"] = router()
        if r["router"]:
            r["ping_router"] = pinger(r["router"])
        for name, a in ctl.items():
            r["controllers"].append({"name": name, "address": a, "ping": pinger(a), "other_network": other_network(local(a) or addr, a)})
        if not (r["dns"] and r["cloud"] and r["other"]):
            r["ping_cloud"] = pinger(cloud_host)     # another program's view of the internet
    r["kind"] = verdict(r)
    r["text"] = describe(r)
    return r


def describe(r: dict) -> str:
    yes = lambda v: "answered a ping" if v else "didn't answer a ping" if v is False else "couldn't be pinged"
    parts = [VERDICTS[r["kind"]]]
    if r.get("address"):
        facts = [f"this computer's address {r['address']}",
                 f"router {r['router'] + ' ' + yes(r['ping_router']) if r.get('router') else 'not found'}",
                 f"Trimlight's name {'found' if r.get('dns') else 'not found'}",
                 f"Trimlight {'connected' if r.get('cloud') else 'did not connect'}",
                 f"GitHub {'connected' if r.get('other') else 'did not connect'}"]
        if r.get("ping_cloud") is not None:
            facts.append(f"Trimlight {yes(r['ping_cloud'])}")
        for c in r.get("controllers", []):
            facts.append(f"{c['name']} ({c['address']}) {yes(c['ping'])}")
        parts.append("Checked: " + "; ".join(facts) + ".")
        for c in r.get("controllers", []):
            if c.get("other_network"):
                parts.append(f"{c['name']} is saved at {c['address']} and this computer is at {r['address']}: those are "
                             "different networks, so one can't reach the other. Put both on the same network, or save the "
                             "controller's current address (Setup \u203a Local mode).")
    return " ".join(parts)


class Watch:
    """Counts cloud requests that end in a network error and runs check()
    in the background after `after` of them in a row, at most once every
    `every` seconds. One success starts the count again."""

    def __init__(self, controllers, cloud_host: str, after: int = 2, every: float = 1800.0, now=time.time,
                 checker=check, start=None):
        self.controllers, self.cloud_host = controllers, cloud_host
        self.after, self.every, self.now, self.checker = after, every, now, checker
        self.start = start or (lambda fn: threading.Thread(target=fn, daemon=True, name="netcheck").start())
        self.lock = threading.Lock()
        self.fails, self.ran, self.busy = 0, None, False
        self.last = None
        self.enabled = False                 # turned on when the app starts running; never in a test's App

    def record(self, ok: bool, error=None, code=None):
        net = (not ok) and code is None and "Network error" in str(error or "")
        with self.lock:
            if ok:
                self.fails = 0
                return
            if not net:
                return                           # Trimlight answered with an error: the network works
            self.fails += 1
            due = self.enabled and self.fails >= self.after and not self.busy and \
                (self.ran is None or self.now() - self.ran >= self.every)
            if due:
                self.busy, self.ran = True, self.now()
        if due:
            self.start(self.run)

    def run(self):
        try:
            r = self.checker(self.controllers(), self.cloud_host)
            self.last = r
            (log.info if r["kind"] == "ok_now" else log.warning)("Network check: %s", r["text"])
        except Exception:
            log.exception("The network check failed")
        finally:
            with self.lock:
                self.busy = False


def cloud_host(base_url: str) -> str:
    return (re.sub(r"^[a-z]+://", "", str(base_url or "")).split("/")[0].split(":")[0]) or "trimlight.ledhue.com"

