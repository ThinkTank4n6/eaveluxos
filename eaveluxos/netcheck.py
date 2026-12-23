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
_LOOKUPS = threading.BoundedSemaphore(4)   # 4.45.18: a name lookup that never returns can't pile up threads
# the addresses home networks use; nothing else is ever pinged or compared
HOME_NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
# 4.45.18: each says what was seen and what that usually means, not who is
# to blame: a router or a controller can be set not to answer a ping, and a
# connection that opens doesn't prove the service behind it works (a second
# program's review of 4.45.17 was right about that). What to do next stays.
VERDICTS = {
    "no_address": "This computer has no network connection right now (it has no address). Check its Wi-Fi or cable.",
    "no_router": "This computer got no answer from its own router and none of its connections opened, so its Wi-Fi or "
                 "cable connection is probably down. Check the connection or its adapter. (A few routers are set not "
                 "to answer a ping; if websites open on this computer, that's the case here.)",
    "app_only": "The computer's own ping reached Trimlight, but none of this app's connections opened. Restart "
                "EaveLuxOS, not the computer. If that cures it, the fault is in this app: send the log. If it doesn't, "
                "look at firewall or security software, or the network's DNS.",
    "nothing": "Nothing this computer tried to reach answered, on the home network or outside it: its network "
               "connection is probably down or blocked. Check its Wi-Fi or cable.",
    "no_internet": "This computer reaches its router, but neither Trimlight nor GitHub connected: the internet "
                   "connection behind the router looks down. If websites open on this computer, restart EaveLuxOS "
                   "(not the computer) and send the log.",
    "trimlight": "GitHub connected from here but Trimlight's cloud didn't, so the trouble is most likely at Trimlight's "
                 "end. (A firewall or filter that blocks only Trimlight would look the same.)",
    "controller": "The internet works from here, but a controller didn't answer a ping on your home network. Check "
                  "that it has power and Wi-Fi, and that its saved address is still right (Setup \u203a Local mode).",
    "ok_now": "This computer's network and the internet work right now, so the failures were at the other end or have "
              "passed. (This checks that connections open, not that Trimlight's service is answering properly.)",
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
    if not _LOOKUPS.acquire(blocking=False):
        return None
    got = []

    def work():
        try:
            got.append(socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)[0][4][0])
        except Exception:                    # whatever the system's lookup does, this thread ends quietly
            got.append(None)
        finally:
            _LOOKUPS.release()
    t = threading.Thread(target=work, daemon=True, name="netcheck-dns")
    try:
        t.start()
    except RuntimeError:
        _LOOKUPS.release()
        return None
    t.join(timeout)
    return got[0] if got else None


def tcp(host: str, port: int, timeout: float = TIMEOUT, lookup=None) -> bool:
    """A connection opens and is closed; nothing is sent over it. 4.45.18:
    a name is looked up first, by resolve: the system's own lookup inside
    create_connection isn't held to the timeout and can take much longer."""
    try:
        ipaddress.ip_address(host)
        addr = host
    except ValueError:
        addr = (lookup or resolve)(host, timeout)
    if not addr:
        return False
    try:
        with socket.create_connection((addr, port), timeout=timeout):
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
    """Two private addresses that look like different networks: different
    private ranges, or not the same first two numbers (10.140.1.129 and
    192.168.1.134, as on a reader's computer on Dec 22). A hint only: a
    home with more than one network joined by its router (VLANs, a VPN) can
    reach across them, so it's only said for a controller that didn't answer."""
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
        return "controller" if any(c.get("ping") is False for c in r.get("controllers", [])) else "ok_now"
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
    addr = next((x for x in (local(a) for a in list(ctl.values()) + ["8.8.8.8", "192.168.255.255", "10.255.255.255"]) if x), None)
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
            via, ans = local(a) or addr, pinger(a)
            r["controllers"].append({"name": name, "address": a, "ping": ans, "via": via,
                                     "other_network": ans is False and other_network(via, a)})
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
                parts.append(f"{c['name']} is saved at {c['address']} and this computer is at {c.get('via') or r['address']}: "
                             "those look like different networks, which would explain why it didn't answer. Put both on "
                             "the same network, or save the controller's current address (Setup \u203a Local mode).")
    return " ".join(parts)


class Watch:
    """Counts cloud requests that end in a network error and runs check()
    in the background after `after` of them in a row, at most once every
    `every` seconds. One success starts the count again."""

    def __init__(self, controllers, cloud_host: str, after: int = 2, every: float = 1800.0, now=time.monotonic,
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
            if not net:
                # it worked, or Trimlight answered with an error: either way
                # the network carried it, so the run of failures is over (4.45.18)
                self.fails = 0
                return
            self.fails += 1
            due = self.enabled and self.fails >= self.after and not self.busy and \
                (self.ran is None or self.now() - self.ran >= self.every)
            if due:
                self.busy, self.ran = True, self.now()
        if due:
            try:
                self.start(self._reserved)
            except Exception:
                with self.lock:
                    self.busy, self.ran = False, None
                log.exception("Couldn't start the network check")

    def run_now(self):
        """A check asked for by hand. 4.45.18: it shares the automatic one's
        place, so the two never run together (each had its own lock, and
        the later one's answer replaced the earlier one's). Busy when one
        is running; None when the check itself broke."""
        with self.lock:
            if self.busy:
                raise Busy()
            self.busy, self.ran = True, self.now()
        return self._reserved()

    def _reserved(self):
        try:
            r = self.checker(self.controllers(), self.cloud_host)
            with self.lock:
                self.last = r
            (log.info if r["kind"] == "ok_now" else log.warning)("Network check: %s", r["text"])
            return r
        except Exception:
            log.exception("The network check failed")
            return None
        finally:
            with self.lock:
                self.busy = False


class Busy(Exception):
    """A network check is already running."""


def cloud_host(base_url: str) -> str:
    return (re.sub(r"^[a-z]+://", "", str(base_url or "")).split("/")[0].split(":")[0]) or "trimlight.ledhue.com"

