# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Calendar-driven lights (4.31). A shared Google or iCloud calendar's
private address (iCal, .ics) is read every 15 minutes by the app computer.
An event whose title starts with the word you chose ("Lights: Eagles colors")
shows that pattern for the event's hours; an all-day one, from the times you
chose. Only those events are kept (their titles, dates and times); nothing
else in the calendar is stored or shown.

Standard library only. The iCal reading covers what Google Calendar, iCloud
and Outlook write: folded lines, escaped text, dates and date-times (UTC,
floating or with a TZID), and repeating events (daily, weekly with days,
monthly on a day of the month, yearly; INTERVAL, COUNT, UNTIL, EXDATE, and
single changed or canceled occurrences). Anything it can't read is skipped,
never guessed."""
import ipaddress
import json
import logging
import os
import re
import socket
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, time as dtime, timedelta, timezone
from pathlib import Path

log = logging.getLogger("eaveluxos")

EVERY = 15 * 60                 # seconds between reads
RETRY = 5 * 60
MAX_BYTES = 4_000_000           # a big family calendar is well under 1 MB
DAYS_AHEAD = 14
MAX_EVENTS = 200                # kept (matching ones only)
MAX_HOURS = 20                  # an event's lights last at most this long (the schedule's longest window)
KEYWORD_RE = re.compile(r"[A-Za-z][A-Za-z ]{0,19}")

# Outlook writes Windows time-zone names; the common ones in North America and Europe.
WINDOWS_TZ = {
    "Eastern Standard Time": "America/New_York", "Central Standard Time": "America/Chicago",
    "Mountain Standard Time": "America/Denver", "US Mountain Standard Time": "America/Phoenix",
    "Pacific Standard Time": "America/Los_Angeles", "Alaskan Standard Time": "America/Anchorage",
    "Hawaiian Standard Time": "Pacific/Honolulu", "Atlantic Standard Time": "America/Halifax",
    "GMT Standard Time": "Europe/London", "W. Europe Standard Time": "Europe/Berlin",
    "Romance Standard Time": "Europe/Paris", "Central European Standard Time": "Europe/Warsaw",
    "AUS Eastern Standard Time": "Australia/Sydney", "UTC": "UTC",
}


class CalendarError(Exception):
    pass


# ---------------------------------------------------------------- the address
def clean_url(url) -> str:
    """The calendar's address as it will be read: https only (webcal:// is
    https), no user name or password in it, at most 2000 characters."""
    if not isinstance(url, str):
        raise CalendarError("Paste the calendar's private address (it ends in .ics).")
    u = url.strip()
    if u.lower().startswith("webcal://"):
        u = "https://" + u[9:]
    if len(u) > 2000:
        raise CalendarError("That address is too long.")
    p = urllib.parse.urlsplit(u)
    if p.scheme != "https" or not p.hostname:
        raise CalendarError("The address must start with https:// (or webcal://).")
    if p.username or p.password:
        raise CalendarError("The address can't hold a user name or password.")
    return u


def _public_host(host: str, port: int | None):
    """Refuse an address on this computer or the home network: the app
    computer reads it, and it must not be made to reach inside the house."""
    try:
        infos = socket.getaddrinfo(host, port or 443, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError) as e:
        raise CalendarError(f"Couldn't find {host}.") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global:
            raise CalendarError("That address is on this computer or the home network; use the calendar's internet address.")


class _CheckedRedirect(urllib.request.HTTPRedirectHandler):
    """iCloud moves a calendar between its servers with a redirect: follow it,
    checking each new address the same way (https, on the internet)."""
    max_redirections = 3

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            u = clean_url(newurl)
            p = urllib.parse.urlsplit(u)
            _public_host(p.hostname, p.port)
        except CalendarError:
            return None
        return super().redirect_request(req, fp, code, msg, headers, u)


def fetch(url: str) -> bytes:
    from .trust import client_context
    u = clean_url(url)
    p = urllib.parse.urlsplit(u)
    _public_host(p.hostname, p.port)
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=client_context()), _CheckedRedirect)
    req = urllib.request.Request(u, headers={"User-Agent": "EaveLuxOS", "Accept": "text/calendar"})
    try:
        with opener.open(req, timeout=20) as r:
            raw = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        e.close()
        if e.code in (401, 403, 404):
            raise CalendarError(f"The calendar answered {e.code}: the address may have changed or been reset. "
                                "Copy the private address again.") from None
        raise CalendarError(f"The calendar answered {e.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise CalendarError(f"Couldn't reach the calendar: {getattr(e, 'reason', e)}") from None
    if len(raw) > MAX_BYTES:
        raise CalendarError("The calendar is too large to read (over 4 MB).")
    return raw


def hint(url: str) -> str:
    """Enough of the address to tell which one it is, never the private part."""
    try:
        p = urllib.parse.urlsplit(url)
        return f"{p.hostname} …{url[-6:]}" if p.hostname else ""
    except ValueError:
        return ""


# ---------------------------------------------------------------- reading iCal
def _unfold(text: str) -> list[str]:
    out = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line[:1] in (" ", "\t") and out:
            out[-1] += line[1:]
        elif line:
            out.append(line)
    return out


def _prop(line: str):
    """'DTSTART;TZID=America/New_York:20261205T190000' -> ('DTSTART', {'TZID': ...}, '2026...')"""
    m = re.match(r"([A-Za-z0-9-]+)((?:;[^:]*)?):(.*)$", line)
    if not m:
        return None, {}, ""
    params = {}
    for part in re.findall(r';([^;=]+)=("[^"]*"|[^;]*)', m.group(2)):
        params[part[0].upper()] = part[1].strip('"')
    return m.group(1).upper(), params, m.group(3)


def _text(v: str) -> str:
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), v)


def _zone(name, local):
    if not name:
        return local
    name = WINDOWS_TZ.get(name, name)
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        return local                # an unknown zone name: the house's own


def _when(value: str, params: dict, local):
    """A DATE (all day) or an aware datetime; None if unreadable."""
    v = value.strip()
    try:
        if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", v):
            return date(int(v[:4]), int(v[4:6]), int(v[6:8]))
        m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})(Z?)", v)
        if not m:
            return None
        y, mo, d, h, mi, s, z = m.groups()
        dt = datetime(int(y), int(mo), int(d), int(h), int(mi), int(s))
        if z:
            return dt.replace(tzinfo=timezone.utc).astimezone(local)
        return dt.replace(tzinfo=_zone(params.get("TZID"), local)).astimezone(local)
    except (ValueError, OverflowError):
        return None


def _events(text: str, local) -> list[dict]:
    """Every VEVENT, with its own properties (not expanded yet)."""
    out, cur, depth = [], None, 0
    for line in _unfold(text):
        up = line.upper()
        if up == "BEGIN:VEVENT":
            cur, depth = {"exdates": set()}, 0
            continue
        if cur is None:
            continue
        if up.startswith("BEGIN:"):          # an alarm inside the event
            depth += 1
            continue
        if up.startswith("END:") and depth:
            depth -= 1
            continue
        if up == "END:VEVENT":
            out.append(cur)
            cur = None
            continue
        if depth:
            continue
        name, params, value = _prop(line)
        if name == "SUMMARY":
            cur["title"] = _text(value).strip()
        elif name == "UID":
            cur["uid"] = value.strip()
        elif name in ("DTSTART", "DTEND", "RECURRENCE-ID"):
            cur[name.lower()] = _when(value, params, local)
        elif name == "DURATION":
            cur["duration"] = _duration(value)
        elif name == "RRULE":
            cur["rrule"] = value.strip()
        elif name == "EXDATE":
            for v in value.split(","):
                w = _when(v, params, local)
                if w is not None:
                    cur["exdates"].add(w if isinstance(w, date) and not isinstance(w, datetime) else w.replace(microsecond=0))
        elif name == "STATUS":
            cur["status"] = value.strip().upper()
    return out


def _duration(v: str):
    m = re.fullmatch(r"([+-]?)P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", v.strip())
    if not m or m.group(1) == "-":
        return None
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    return timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)


DAYS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def _rrule(rule: str) -> dict | None:
    out = {}
    for part in rule.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.upper()] = v.upper()
    if out.get("FREQ") not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
        return None
    # Only what's read here: a rule with anything else (the 2nd Sunday, the
    # last day, set positions...) is skipped, not guessed.
    if set(out) - {"FREQ", "INTERVAL", "COUNT", "UNTIL", "BYDAY", "WKST"}:
        return None
    if "BYDAY" in out and (out["FREQ"] != "WEEKLY" or not all(d in DAYS for d in out["BYDAY"].split(","))):
        return None
    return out


def _starts(ev: dict, frm: date, to: date, local) -> list:
    """The starts of an event (and its repeats) that fall from `frm` to `to`."""
    first = ev.get("dtstart")
    if first is None:
        return []
    rr = ev.get("rrule")
    day = lambda x: x if not isinstance(x, datetime) else x.date()
    if not rr:
        return [first] if frm <= day(first) <= to else []
    r = _rrule(rr)
    if r is None:
        return [first] if frm <= day(first) <= to else []
    try:
        step = max(1, int(r.get("INTERVAL", "1")))
        count = int(r["COUNT"]) if "COUNT" in r else None
    except ValueError:
        return []
    until = _when(r["UNTIL"], {}, local) if "UNTIL" in r else None
    until_day = day(until) if until is not None else None
    byday = sorted(DAYS[d] for d in r["BYDAY"].split(",")) if "BYDAY" in r else None
    out, n = [], 0

    def at(d):                                       # the start on date d, same clock time
        if isinstance(first, datetime):
            return datetime.combine(d, first.timetz().replace(tzinfo=None)).replace(tzinfo=first.tzinfo)
        return d

    d0 = day(first)
    # Review #1 (4.31): a repeat that began years ago (a daily one from 2015)
    # starts near `frm`, not from its first time. Without COUNT nothing
    # before is needed; with COUNT every one is counted from the first.
    i0 = 0
    if count is None and frm > d0:
        gap = (frm - d0).days
        i0 = max(0, {"DAILY": gap // step, "WEEKLY": gap // (7 * step),
                     "MONTHLY": ((frm.year - d0.year) * 12 + frm.month - d0.month) // step,
                     "YEARLY": (frm.year - d0.year) // step}[r["FREQ"]] - 1)
    for i in range(i0, i0 + 2000):                   # enough for years of weekly repeats
        if r["FREQ"] == "DAILY":
            cands = [d0 + timedelta(days=i * step)]
        elif r["FREQ"] == "WEEKLY":
            wk = d0 - timedelta(days=d0.weekday()) + timedelta(weeks=i * step)
            cands = [wk + timedelta(days=x) for x in (byday or [d0.weekday()])]
            cands = [c for c in cands if c >= d0]
        elif r["FREQ"] == "MONTHLY":
            y, m = divmod(d0.month - 1 + i * step, 12)
            try:
                cands = [date(d0.year + y, m + 1, d0.day)]
            except ValueError:
                cands = []                           # no 31st this month: skipped, as calendars do
        else:
            try:
                cands = [date(d0.year + i * step, d0.month, d0.day)]
            except ValueError:
                cands = []                           # Feb 29 in a common year
        for c in cands:
            if until_day is not None and c > until_day:
                return out
            if count is not None and n >= count:
                return out
            n += 1
            if c > to:
                return out
            if c >= frm:
                s = at(c)
                key = s if isinstance(s, datetime) else c
                if key not in ev["exdates"] and c not in ev["exdates"]:
                    out.append(s)
    return out


# 4.41: with "birthdays and anniversaries" on, these titles light up too,
# with the pattern named Birthday or Anniversary (no "Lights:" needed).
# Review: the occasion's own event only, titled for it ("Jim Smith's
# birthday", "Birthday: Mom", "Happy anniversary"): "birthday" anywhere lit
# the house for "Buy birthday present for Jim"
# (tests/repro_min_calendar_birthday_words.py).
OCCASION = re.compile(r"^\s*(?:happy\s+)?(birthday|b-day|bday|anniversary)\b(?!\s+(?:party|present|gift|card|cake|dinner|planning|shopping))"
                      r"|\b(birthday|b-day|bday|anniversary)\W*$", re.I)


class _Looks:
    """The look an event's title asks for: "Lights: Eagles colors" (the
    keyword), or (birthdays on) "Mom's birthday" -> Birthday."""

    def __init__(self, kw: str, birthdays: bool):
        self.pat = re.compile(r"^\s*" + re.escape(kw) + r"\s*[:\-–—]\s*(.+)$", re.I | re.S)
        self.birthdays = birthdays

    def match(self, title: str):
        m = self.pat.match(title)
        if m:
            return m
        if self.birthdays:
            o = OCCASION.search(title)
            if o:
                return _Found("Anniversary" if (o.group(1) or o.group(2)).lower() == "anniversary" else "Birthday")
        return None


class _Found:
    def __init__(self, look):
        self.look = look

    def group(self, i):
        return self.look


def occurrences(text: str, local, frm: date, to: date, keyword: str = "Lights", birthdays: bool = False) -> list[dict]:
    """The events from `frm` to `to` whose title starts with the keyword
    ("Lights: Eagles colors", "lights - Christmas"): what follows is the look
    asked for. Returns [{"date", "start", "end", "allday", "look", "title"}],
    sorted, at most MAX_EVENTS."""
    kw = keyword.strip().lower()
    pat = _Looks(kw, birthdays)
    evs = _events(text, local)
    # single changed or canceled occurrences replace the repeat on that day
    moved = {}
    for e in evs:
        if e.get("recurrence-id") is not None and e.get("uid"):
            rid = e["recurrence-id"]
            moved[(e["uid"], rid if not isinstance(rid, datetime) else rid.replace(microsecond=0))] = e
    out = []
    for e in evs:
        if e.get("recurrence-id") is not None or e.get("status") == "CANCELLED":
            continue
        try:
            _expand(e, moved, pat, frm, to, local, out)
        except (TypeError, ValueError, OverflowError):
            continue        # Review #2 (4.31): an event that can't be read is skipped (a date-time start with a date end)
    out.sort(key=lambda x: (x["date"], x["start"] or ""))
    return out[:MAX_EVENTS]


def _expand(e, moved, pat, frm, to, local, out):
    """One event's occurrences in range, added to `out`."""
    for s in _starts(e, frm - timedelta(days=1), to, local):
        key = (e.get("uid"), s if not isinstance(s, datetime) else s.replace(microsecond=0))
        inst = moved.get(key, e)
        if inst.get("status") == "CANCELLED":
            continue
        start = s if inst is e else inst.get("dtstart")
        if start is None:
            continue
        title = inst.get("title") or e.get("title") or ""
        m = pat.match(title)
        if not m:
            continue
        look = " ".join(m.group(1).split())[:80]
        allday = not isinstance(start, datetime)
        # the end: DTEND, or DTSTART + DURATION, or one day / no length
        src = inst if inst is not e else e
        end = src.get("dtend")
        if inst is e and end is not None and isinstance(e.get("dtstart"), (date, datetime)):
            end = start + (e["dtend"] - e["dtstart"])            # the repeat keeps the event's length
        elif end is None and src.get("duration") is not None:
            end = start + src["duration"]
        if allday:
            end = end if isinstance(end, date) and not isinstance(end, datetime) and end > start else start + timedelta(days=1)
            d = start
            while d < end and d <= to:                          # each day of an all-day event
                if d >= frm:
                    out.append({"date": d.isoformat(), "start": None, "end": None, "allday": True, "look": look, "title": title[:120]})
                d += timedelta(days=1)
        else:
            if not isinstance(end, datetime) or end <= start:
                continue                                        # no length: nothing to light
            end = min(end, start + timedelta(hours=MAX_HOURS))
            if frm <= start.date() <= to:
                out.append({"date": start.date().isoformat(), "start": start.strftime("%H:%M"), "end": end.strftime("%H:%M"),
                            "allday": False, "look": look, "title": title[:120]})


# ---------------------------------------------------------------- reading it every 15 minutes
class CalendarFeed:
    def __init__(self, data_dir: Path, fetch_fn=None, now=time.time, on_change=None):
        self.path = Path(data_dir) / "calendar.json"
        self.fetch = fetch_fn or fetch
        self.now = now
        self.on_change = on_change
        self.lock = threading.Lock()
        self.busy = threading.Lock()
        self.cache = self._load()
        self.next_at = 0.0
        self.thread = None
        self.stop = threading.Event()

    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = None
        if not isinstance(raw, dict):
            return {"events": [], "fetched": 0, "error": None}
        evs = []
        for e in raw.get("events") if isinstance(raw.get("events"), list) else []:
            if (isinstance(e, dict) and isinstance(e.get("date"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", e["date"])
                    and isinstance(e.get("look"), str) and isinstance(e.get("allday"), bool)
                    and (e["allday"] or all(isinstance(e.get(k), str) and re.fullmatch(r"\d{2}:\d{2}", e[k]) for k in ("start", "end")))):
                evs.append({k: e.get(k) for k in ("date", "start", "end", "allday", "look", "title")})
        f = raw.get("fetched")
        return {"events": evs[:MAX_EVENTS], "fetched": f if isinstance(f, (int, float)) and not isinstance(f, bool) else 0,
                "error": raw.get("error") if isinstance(raw.get("error"), str) else None}

    def _save(self):
        try:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.cache, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as e:
            log.warning("Couldn't save the calendar's events: %s", e)

    def events(self) -> list[dict]:
        with self.lock:
            return [dict(e) for e in self.cache["events"]]

    def status(self) -> dict:
        with self.lock:
            return {"fetched": self.cache.get("fetched") or None, "error": self.cache.get("error"), "count": len(self.cache["events"])}

    def clear(self):
        with self.lock:
            changed = bool(self.cache["events"])
            self.cache = {"events": [], "fetched": 0, "error": None}
            self._save()
        return changed

    def refresh(self, url: str, keyword: str, local, today: date, birthdays: bool = False) -> bool:
        """Read the calendar now. True if the events changed. A failure keeps
        the events already known (a calendar that's down for an hour mustn't
        cancel tonight's lights)."""
        with self.busy:
            try:
                text = self.fetch(url).decode("utf-8", "replace")
                if "BEGIN:VCALENDAR" not in text[:2000].upper():
                    raise CalendarError("That address isn't a calendar (.ics). Use its private iCal address.")
                evs = occurrences(text, local, today - timedelta(days=1), today + timedelta(days=DAYS_AHEAD), keyword, birthdays)
            except CalendarError as e:
                with self.lock:
                    self.cache["error"] = str(e)
                    self._save()
                log.info("Calendar: %s", e)
                return False
            with self.lock:
                changed = evs != self.cache["events"]
                self.cache = {"events": evs, "fetched": self.now(), "error": None}
                self._save()
            return changed

    def _loop(self, args_fn):
        while not self.stop.wait(30):
            if self.now() < self.next_at:
                continue
            try:
                # 4.34.3: inside the try. A failure here (the settings can't be
                # read for a moment) ended this thread for good, so the
                # calendar was never read again until a restart (seen on
                # GitHub's Windows tests, after a test closed its database).
                a = args_fn()
                if not a:
                    self.next_at = self.now() + 600
                    continue
                changed = self.refresh(*a)
                with self.lock:
                    err = self.cache.get("error")
                self.next_at = self.now() + (RETRY if err else EVERY)
                if changed and self.on_change:
                    self.on_change()
            except sqlite3.ProgrammingError:
                return                  # the settings database was closed: the app is stopping
            except Exception:
                log.exception("Calendar refresh failed")
                self.next_at = self.now() + RETRY

    def start(self, args_fn):
        """args_fn() -> (url, keyword, local tz, today) or None when off."""
        if self.thread is None:
            self.thread = threading.Thread(target=self._loop, args=(args_fn,), daemon=True, name="calendar")
            self.thread.start()
