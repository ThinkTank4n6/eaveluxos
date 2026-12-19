# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Game-day lights (3.15): team colors on the nights your team plays.

Game dates come from ESPN's public site API (the one its own web pages use;
free, no key, not officially documented, so it may change without notice):
  https://site.api.espn.com/apis/site/v2/sports/<sport>/<league>/teams/<team>/schedule
Every 6 hours (4.3.2; it was 12) the app computer fetches each chosen team's
schedule, regular season and playoffs, each asked for by name (4.3.2: asked
for with no season type, ESPN answered with the preseason in September, so
the opener wasn't known in time), and keeps just the dates, in
data/gamedays.json. Postponed and canceled games are left out. A game that
starts after midnight counts for the night before, and one whose time ESPN
hasn't set (timeValid false) for ESPN's own day. If the
source can't be reached or changes shape, the last dates are kept, and with
none the normal schedule simply runs: game days can only ever add a pattern.

Each team becomes a schedule rule that only runs on its game dates (local
time of the game), with a higher priority than seasonal rules (250 vs 200),
so an Eagles game in December shows Eagles colors.
"""
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

from .trust import client_context

log = logging.getLogger("eaveluxos.gameday")
LEAGUES = {"nfl": ("football/nfl", "NFL"), "mlb": ("baseball/mlb", "MLB"),
           "nba": ("basketball/nba", "NBA"), "nhl": ("hockey/nhl", "NHL"),
           # 4.24: the WNBA and college sports, on the same ESPN feed
           "wnba": ("basketball/wnba", "WNBA"),
           "cfb": ("football/college-football", "NCAA football"),
           "mcbb": ("basketball/mens-college-basketball", "NCAA men's basketball"),
           "wcbb": ("basketball/womens-college-basketball", "NCAA women's basketball"),
           "mchk": ("hockey/mens-college-hockey", "NCAA men's hockey"),
           "wchk": ("hockey/womens-college-hockey", "NCAA women's hockey")}
COLLEGE = ("cfb", "mcbb", "wcbb", "mchk", "wchk")
# 4.44: soccer (a request on Dec 7: "add MLS ... soccer/usa.1 in the ESPN
# feed", and the other leagues ESPN lists). Each code checked against ESPN on
# Dec 7, 2026. Soccer is different from the others in three ways, all seen
# in ESPN's answers that day: teams are found by ESPN's team number only (the
# Union's schedule by "phi" lists no games, by 10739 all 37); a schedule asked
# for season type 2 or 3 lists none (soccer numbers its seasons otherwise), so
# it's asked for without one, which lists the regular season and playoffs;
# and a game decided on penalties ends level (1-1, the shootout kept apart),
# with ESPN marking the winner.
SOCCER = {"mls": ("usa.1", "MLS"), "nwsl": ("usa.nwsl", "NWSL"), "usl": ("usa.usl.1", "USL Championship"),
          "usoc": ("usa.open", "U.S. Open Cup"), "lcup": ("concacaf.leagues.cup", "Leagues Cup"),
          "ccc": ("concacaf.champions", "Concacaf Champions Cup"), "gold": ("concacaf.gold", "Concacaf Gold Cup"),
          "ligamx": ("mex.1", "Liga MX"), "epl": ("eng.1", "Premier League"),
          "efl": ("eng.2", "EFL Championship"), "facup": ("eng.fa", "FA Cup"), "carabao": ("eng.league_cup", "Carabao Cup"),
          "laliga": ("esp.1", "LALIGA"), "bund": ("ger.1", "Bundesliga"), "seriea": ("ita.1", "Serie A"),
          "ligue1": ("fra.1", "Ligue 1"), "ered": ("ned.1", "Eredivisie"), "primeira": ("por.1", "Primeira Liga"),
          "spfl": ("sco.1", "Scottish Premiership"), "ucl": ("uefa.champions", "UEFA Champions League"),
          "uel": ("uefa.europa", "UEFA Europa League"), "uecl": ("uefa.europa.conf", "UEFA Conference League"),
          "euro": ("uefa.euro", "UEFA EURO"), "wc": ("fifa.world", "FIFA World Cup"),
          "wwc": ("fifa.wwc", "FIFA Women's World Cup"), "cwc": ("fifa.cwc", "FIFA Club World Cup"),
          "brasil": ("bra.1", "Brazil S\u00e9rie A"), "argpd": ("arg.1", "Argentina Liga Profesional"),
          "libert": ("conmebol.libertadores", "CONMEBOL Libertadores")}
LEAGUES.update({k: (f"soccer/{code}", name) for k, (code, name) in SOCCER.items()})
# Any other soccer league ESPN lists, by its code: "soc." + the code, such as
# soc.eng.3 for League One. Letters, digits and _ between dots, no "..", so
# it's safe in an address and a file name.
OTHER_SOCCER = re.compile(r"soc\.([a-z]{2,12}(?:\.[a-z0-9_]{1,20}){1,3})")


def league_info(league: str):
    """(ESPN's path, a name) for a league key, or None (4.44)."""
    if league in LEAGUES:
        return LEAGUES[league]
    m = OTHER_SOCCER.fullmatch(league or "")
    return (f"soccer/{m.group(1)}", f"ESPN soccer {m.group(1)}") if m else None


def is_soccer(league: str) -> bool:
    return (league_info(league) or ("",))[0].startswith("soccer/")


def by_number(league: str) -> bool:
    """Teams saved by ESPN's team number: colleges (4.24) and soccer (4.44)."""
    return league in COLLEGE or is_soccer(league)
# College scoreboards list only ranked or featured games unless asked for a
# division (ESPN's groups: 80 FBS, 81 FCS, 50 Division I basketball); each is
# tried in turn until the team is found. Hockey's boards are short anyway.
BOARD_QUERIES = {"cfb": ("groups=80&limit=500", "groups=81&limit=500"),
                 "mcbb": ("groups=50&limit=500",), "wcbb": ("groups=50&limit=500",),
                 "mchk": ("limit=500",), "wchk": ("limit=500",)}
HOST = "https://site.api.espn.com/apis/site/v2/sports/"
# ESPN's short team code (pro leagues), or its team number (4.24: colleges,
# whose codes can hold "-" or "&", like M-OH or TA&M)
TEAM_RE = re.compile(r"[a-z]{2,6}|\d{1,7}")
MAX_BYTES = 6_000_000
EVERY = 6 * 3600
SEASONS = (2, 3)            # regular season, playoffs (1 would be the preseason)
NOT_PLAYED = ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_FORFEIT")
EARLY_HOUR = 5              # a game starting before 5 AM belongs to the night before
ESPN_TZ = ZoneInfo("America/New_York")
RETRY = 2 * 3600
PRIORITY = 250
# 4.25: game-time lights. The longest a game is expected to run, after which
# the lights end even if the end of the game wasn't heard (minutes).
GAME_MAX_MINUTES = {"nfl": 240, "cfb": 255, "mlb": 240, "nba": 180, "wnba": 165, "mcbb": 165, "wcbb": 165,
                    "nhl": 195, "mchk": 195, "wchk": 195}
SOCCER_MAX_MINUTES = 180        # 4.44: extra time and a shootout (as asked on Dec 7)


def game_max_minutes(league: str) -> int:
    return SOCCER_MAX_MINUTES if is_soccer(league) else GAME_MAX_MINUTES[league]
# (team key, the evening's date "YYYY-MM-DD") -> when the game ended (epoch
# seconds), from the live scoreboard (scores.py, server.on_game); game-time
# rules end that many minutes after it.
ENDED: dict = {}
# 4.45.10 "Ask me first": (team key, the game's date "YYYY-MM-DD") -> True
# (show the team's colors that night) or False (not tonight). A team that asks
# first gets no game lights on a night without a True here (schedule.Rule.window),
# so a question nobody answers leaves the usual schedule running.
ANSWERS: dict = {}
ASK_LEAD = 3600             # the phone alert goes out this long before the lights would start
ANSWERS_KEPT_DAYS = 3


def load_answers(path, today: date) -> None:
    """The answers kept in the data folder (a restart in the middle of a game
    doesn't forget a yes). Replaces what's in memory; old nights are dropped."""
    ANSWERS.clear()
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    oldest = (today - timedelta(days=ANSWERS_KEPT_DAYS)).isoformat()
    for row in (raw.get("answers") if isinstance(raw, dict) and isinstance(raw.get("answers"), list) else [])[:500]:
        if (isinstance(row, list) and len(row) == 3 and isinstance(row[0], str) and len(row[0]) <= 80
                and isinstance(row[1], str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", row[1]) and row[1] >= oldest
                and isinstance(row[2], bool)):
            ANSWERS[(row[0], row[1])] = row[2]


def save_answers(path, today: date) -> None:
    oldest = (today - timedelta(days=ANSWERS_KEPT_DAYS)).isoformat()
    for k in [k for k in ANSWERS if k[1] < oldest]:
        ANSWERS.pop(k, None)
    try:
        tmp = Path(path).with_suffix(".tmp")
        tmp.write_text(json.dumps({"answers": [[k[0], k[1], v] for k, v in sorted(ANSWERS.items())]}, indent=1),
                       encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        log.warning("Couldn't save the game-night answers: %s", e)


def evening_of(dt) -> str:
    """The evening a moment belongs to (a game after midnight: the night before)."""
    return (dt - timedelta(days=1) if dt.hour < EARLY_HOUR else dt).date().isoformat()


def celebrations_on(gd) -> bool:
    """Score celebrations have their own switch since 4.3.5, apart from
    game-night colors. Settings from before have only one: it ran both."""
    if not isinstance(gd, dict):
        return False
    v = gd.get("celebrate_enabled")
    return bool(gd.get("enabled")) if v is None else bool(v)

# Ready-made teams (Philadelphia first), with team colors for a one-tap pattern.
PRESETS = [
    {"id": "nfl-phi", "name": "Eagles", "league": "nfl", "team": "phi", "colors": ["#004C54", "#FFFFFF", "#A5ACAF"]},
    {"id": "mlb-phi", "name": "Phillies", "league": "mlb", "team": "phi", "colors": ["#E81828", "#FFFFFF", "#002D72"]},
    {"id": "nba-phi", "name": "76ers", "league": "nba", "team": "phi", "colors": ["#006BB6", "#FFFFFF", "#ED174C"]},
    {"id": "nhl-phi", "name": "Flyers", "league": "nhl", "team": "phi", "colors": ["#F74902", "#FFFFFF", "#F74902"]},
    # 4.44: ESPN's number and colors for the Union (navy, gold) and their light blue
    {"id": "mls-10739", "name": "Union", "league": "mls", "team": "10739", "colors": ["#051F31", "#E0D0A6", "#2592C6"]},
]


class GameDayError(Exception):
    pass


def team_key(league: str, team: str) -> str:
    return f"{league}-{team}"


def check_team(t) -> dict:
    """A team entry from the settings, checked. Raises GameDayError."""
    if not isinstance(t, dict):
        raise GameDayError("Each game-day team must be an object.")
    league, team = str(t.get("league", "")).lower(), str(t.get("team", "")).lower()
    if league_info(league) is None:
        raise GameDayError("Game-day league must be one of: " + ", ".join(LEAGUES) +
                           ", or soc. and an ESPN soccer league code, like soc.eng.3.")
    if not TEAM_RE.fullmatch(team):
        raise GameDayError("Game-day team must be ESPN's short team code, like phi, or its team number.")
    if is_soccer(league) and not team.isdigit():
        # 4.44: ESPN lists no games for a soccer team by its letters
        raise GameDayError("A soccer team must be ESPN's team number, like 10739 for the Philadelphia Union: "
                           "pick it from the list.")
    name = str(t.get("name") or team.upper()).strip()[:30]
    return {"league": league, "team": team, "name": name}


def schedule_url(league: str, team: str, seasontype: int | None = None) -> str:
    url = f"{HOST}{league_info(league)[0]}/teams/{team}/schedule"
    return url + (f"?seasontype={seasontype}" if seasontype else "")


def parse_dates(raw: bytes, tz) -> list[str]:
    """Local game dates (YYYY-MM-DD) from an ESPN schedule answer. Forgiving
    about shape: anything that isn't a dated event is skipped."""
    return sorted(parse_starts(raw, tz))


def parse_starts(raw: bytes, tz) -> dict:
    """4.25: local game date -> local start time "HH:MM" (None when ESPN
    hasn't set the time yet), from an ESPN schedule answer."""
    try:
        data = json.loads(raw)
    except ValueError:
        raise GameDayError("The schedule answer wasn't readable.") from None
    events = data.get("events") if isinstance(data, dict) else None
    if not isinstance(events, list):
        raise GameDayError("The schedule answer had no games.")
    out = {}
    for ev in events[:400]:
        if not isinstance(ev, dict):
            continue
        s = ev.get("date")
        comp = ev.get("competitions")
        c0 = comp[0] if isinstance(comp, list) and comp and isinstance(comp[0], dict) else {}
        if not isinstance(s, str):
            s = c0.get("date")
        st = c0.get("status") if isinstance(c0.get("status"), dict) else ev.get("status")
        name = str(((st or {}).get("type") or {}).get("name") or "") if isinstance(st, dict) else ""
        if name.upper() in NOT_PLAYED:
            continue                                       # 4.3.2: no game that night
        if not isinstance(s, str):
            continue
        s = s.strip().replace("Z", "+00:00")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}\+00:00", s):    # ESPN often omits seconds
            s = s[:16] + ":00+00:00"
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if c0.get("timeValid") is False or ev.get("timeValid") is False:
            out.setdefault(dt.astimezone(ESPN_TZ).date().isoformat(), None)   # time not set yet: ESPN's own day
            continue
        loc = dt.astimezone(tz)
        day = evening_of(loc)                              # after midnight: that evening's game
        hm = f"{loc.hour:02d}:{loc.minute:02d}"
        if out.get(day) is None or hm < out[day]:          # a doubleheader: from the first game
            out[day] = hm
    return out


def teams_url(league: str) -> str:
    return f"{HOST}{league_info(league)[0]}/teams?limit=1000"


def _hex(c) -> str | None:
    c = str(c or "").strip().lstrip("#")
    return "#" + c.upper() if re.fullmatch(r"[0-9a-fA-F]{6}", c) else None


def parse_teams(raw: bytes, league: str) -> list[dict]:
    """4.24: a league's teams from ESPN, for the team picker:
    [{"team": code to save, "id", "abbr", "name", "colors": [...]}], by name.
    Colleges are saved by team number, pro teams by their short code."""
    try:
        data = json.loads(raw)
    except ValueError:
        raise GameDayError("The team list wasn't readable.") from None
    try:
        rows = data["sports"][0]["leagues"][0]["teams"]
    except (KeyError, IndexError, TypeError):
        raise GameDayError("The team list had no teams.") from None
    out = []
    for r in rows[:1500] if isinstance(rows, list) else []:
        t = r.get("team") if isinstance(r, dict) else None
        if not isinstance(t, dict):
            continue
        tid, abbr = str(t.get("id") or "").strip(), str(t.get("abbreviation") or "").strip()
        name = str(t.get("displayName") or t.get("name") or abbr).strip()[:40]
        code = tid if by_number(league) or not TEAM_RE.fullmatch(abbr.lower()) else abbr.lower()
        if not TEAM_RE.fullmatch(code) or not name:
            continue
        cols = [c for c in (_hex(t.get("color")), _hex(t.get("alternateColor"))) if c]
        out.append({"team": code, "id": tid, "abbr": abbr[:8], "name": name, "colors": cols or ["#FFFFFF"]})
    return sorted(out, key=lambda x: x["name"].lower())


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _fetch(url: str) -> bytes:
    if not url.startswith(HOST):
        raise GameDayError("Not a schedule address.")
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=client_context()), _NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "EaveLuxOS", "Accept": "application/json"})
    try:
        with opener.open(req, timeout=20) as r:
            raw = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        e.close()
        raise GameDayError(f"The schedule service answered {e.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise GameDayError(f"Couldn't reach the schedule service: {getattr(e, 'reason', e)}") from None
    if len(raw) > MAX_BYTES:
        raise GameDayError("The schedule answer was too large.")
    return raw


class GameDays:
    def __init__(self, data_dir: Path, fetch=None, now=time.time, on_change=None):
        self.path = Path(data_dir) / "gamedays.json"
        self.fetch = fetch or _fetch
        self.now = now
        self.on_change = on_change
        self.lock = threading.Lock()
        self.busy = threading.Lock()         # one refresh at a time (the loop and "Check now", 4.3.2)
        self.tz_used = None                  # the time zone the dates were worked out in
        self.cache = self._load()            # key -> {"dates": [...], "fetched": ts, "error": str|None}
        self.next_at = 0.0
        self.thread = None
        self.stop = threading.Event()

    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        out = {}
        for k, v in (raw.items() if isinstance(raw, dict) else []):
            if isinstance(v, dict) and isinstance(v.get("dates"), list):
                ds = [d for d in v["dates"] if isinstance(d, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)]
                st = v.get("starts") if isinstance(v.get("starts"), dict) else {}
                out[str(k)] = {"dates": ds[:500], "fetched": v.get("fetched") if isinstance(v.get("fetched"), (int, float)) else 0,
                               "error": v.get("error") if isinstance(v.get("error"), str) else None,
                               "starts": {d: t for d, t in st.items() if d in ds and isinstance(t, str)
                                          and re.fullmatch(r"\d{2}:\d{2}", t)}}
        return out

    def _save(self):
        try:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.cache, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as e:
            log.warning("Couldn't save game days: %s", e)

    def dates(self) -> dict:
        """key -> set of date objects, for build_config."""
        with self.lock:
            return {k: {date.fromisoformat(d) for d in v["dates"]} for k, v in self.cache.items()}

    def starts(self) -> dict:
        """4.25: key -> {date: "HH:MM"} (local start times), for game-time lights."""
        with self.lock:
            return {k: {date.fromisoformat(d): t for d, t in (v.get("starts") or {}).items()} for k, v in self.cache.items()}

    def summary(self, teams, today: date) -> list[dict]:
        out = []
        with self.lock:
            for t in teams:
                k = team_key(t["league"], t["team"])
                c = self.cache.get(k) or {}
                nxt = [d for d in c.get("dates", []) if d >= today.isoformat()][:5]
                out.append({"key": k, "name": t.get("name"), "next": nxt, "known": len(c.get("dates", [])),
                            "error": c.get("error"), "fetched": c.get("fetched") or None,
                            "starts": {d: (c.get("starts") or {}).get(d) for d in nxt}})       # 4.25
        return out

    def refresh(self, teams, tz) -> bool:
        """Fetch every team's schedule. Returns True if any dates changed.
        A failure keeps the dates already known."""
        with self.busy:
            return self._refresh(teams, tz)

    def _starts(self, t, tz) -> dict:
        """A team's game dates and start times. Raises GameDayError."""
        if is_soccer(t["league"]):
            # 4.44: no season type: it lists the regular season and playoffs
            return parse_starts(self.fetch(schedule_url(t["league"], t["team"])), tz)
        starts = parse_starts(self.fetch(schedule_url(t["league"], t["team"], SEASONS[0])), tz)
        try:                         # playoffs too, when there are any
            for d, hm in parse_starts(self.fetch(schedule_url(t["league"], t["team"], SEASONS[1])), tz).items():
                if starts.get(d) is None or (hm is not None and hm < starts[d]):
                    starts[d] = hm
        except GameDayError:
            pass
        return starts

    def _refresh(self, teams, tz) -> bool:
        changed = False
        self.tz_used = str(tz)
        for t in teams:
            k = team_key(t["league"], t["team"])
            dates, err, starts = None, None, {}
            try:
                starts = self._starts(t, tz)
                dates = set(starts)
                if not dates:
                    # 4.3.2: an answer listing no games at all (a rollover at
                    # ESPN) mustn't erase the nights already known.
                    dates = None
                    raise GameDayError("ESPN listed no games for this team just now; the dates already known are kept.")
            except GameDayError as e:
                err = str(e)
                log.info("Game days for %s: %s", t.get("name"), e)
            with self.lock:
                old = self.cache.get(k) or {"dates": [], "fetched": 0}
                if dates is not None:
                    new = sorted(dates)
                    st = {d: hm for d, hm in starts.items() if hm}
                    changed |= new != old["dates"] or st != (old.get("starts") or {})
                    self.cache[k] = {"dates": new, "fetched": self.now(), "error": None, "starts": st}
                else:
                    self.cache[k] = {**old, "error": err}
        with self.lock:
            self._save()
        return changed

    def _loop(self, teams_fn, tz_fn):
        while not self.stop.wait(60):
            tz = tz_fn()
            if self.now() < self.next_at and (self.tz_used is None or str(tz) == self.tz_used):
                continue                     # a new time zone: work the dates out again now (4.3.2)
            teams = teams_fn() or []
            if not teams:
                self.next_at = self.now() + 3600
                continue
            try:
                changed = self.refresh(teams, tz)
                with self.lock:
                    errs = any((self.cache.get(team_key(t["league"], t["team"])) or {}).get("error") for t in teams)
                self.next_at = self.now() + (RETRY if errs else EVERY)
                if changed and self.on_change:
                    self.on_change()
            except Exception:
                log.exception("Game-day refresh failed")
                self.next_at = self.now() + RETRY

    def start(self, teams_fn, tz_fn):
        if self.thread is None:
            self.thread = threading.Thread(target=self._loop, args=(teams_fn, tz_fn), daemon=True, name="gamedays")
            self.thread.start()
