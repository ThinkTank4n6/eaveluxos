# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Where the app keeps its data: a SQLite database, data/eaveluxos.db.

  patterns          one row per pattern
  rules             schedule rules and weather rules, in order
  sections          everything else in the settings (location, map, ...)
  history           a snapshot of every save, for "restore an earlier version"
  secrets           Trimlight credentials, password hash, webhook token
  sessions          signed-in phones/computers (token hashes only)
  meta              settings revision and schema version

The database file holds secrets, so it's private to this user (chmod 600, or
an ACL on Windows). Every save is one transaction: a crash or power cut can't
leave half a file, and the app and the command-line tools can't overwrite
each other's changes. settings.last-good.json is rewritten after every save
as a plain-text recovery copy.

Installs from before 3.0 (settings.json / secrets.json / sessions.json, or
config.toml / .env) are imported once; the old files are kept, renamed.
"""
import contextlib
import hashlib
import sqlite3
import hmac
import json
import os
import re
import secrets as pysecrets
import tempfile
import threading
import time
from pathlib import Path

from . import secretbox
from .schedule import _load_dotenv, read_toml

# Sign-ins end after this long without use (sliding). Administrators can pick
# another value from SESSION_IDLE_CHOICES; every sign-in also ends
# SESSION_MAX_DAYS after it began, however often it's used.
SESSION_IDLE_HOURS = 8
SESSION_IDLE_CHOICES = (1, 8, 24, 72, 168)
SESSION_MAX_DAYS = 7
SESSION_DAYS = SESSION_MAX_DAYS   # kept for older imports

# 4.45.38: the devices an account has signed in from, so a sign-in from one it
# hasn't used can be reported (server: _login_try). A device is the page's own
# random name, kept in that browser; only its SHA-256 is stored here.
DEVICE_ID = re.compile(r"[A-Za-z0-9_-]{16,64}\Z")
DEVICES_KEPT = 50                 # per account; the ones used longest ago go first

# 4.45.38: the hours in which Editors and Viewers may use the app, as
# "HH:MM-HH:MM" in the app's local time (past midnight is fine: 18:00-01:00).
# Administrators are never held to them, so the setting can't lock the
# household out.
ACCESS_HOURS = re.compile(r"([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)\Z")


def parse_access_hours(v) -> tuple[int, int] | None:
    """(first minute, last-plus-one minute) of the day, or None when v isn't
    a span of hours (also: the same time twice, which would be no time)."""
    m = ACCESS_HOURS.match(v) if isinstance(v, str) else None
    if not m:
        return None
    a, b = int(m[1]) * 60 + int(m[2]), int(m[3]) * 60 + int(m[4])
    return None if a == b else (a, b)


def in_access_hours(span: tuple[int, int], minute: int) -> bool:
    a, b = span
    return a <= minute < b if a < b else (minute >= a or minute < b)

ROLES = ("admin", "editor", "viewer")
USERNAME_RE = r"[a-z0-9_.-]{1,64}"
# scrypt cost: 2**15 x 8 x 128 bytes = 32 MiB of memory and roughly 50-150 ms per
# check, which is fine on a Raspberry Pi. The parameters are stored with each
# hash, so they can be raised later; older hashes are upgraded at sign-in.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 15, 8, 1

DEFAULT_SETTINGS = {
    "location": {"latitude": 0.0, "longitude": 0.0, "timezone": "America/New_York", "dst_mode": "auto"},
    "service": {"devices": [], "web_host": "0.0.0.0", "web_port": 8787, "check_interval_seconds": 20},
    "effects": {
        "warm_white": {"label": "Warm white", "colors": ["#FFB46B"], "counts": [1], "custom_mode": 0, "brightness": 180},
        "christmas": {"label": "Christmas", "colors": ["#FF0000", "#00C000", "#FFFFFF"], "counts": [4, 4, 4],
                      "custom_mode": 1, "speed": 60, "brightness": 220},
        "halloween": {"label": "Halloween", "colors": ["#FF6A00", "#7A00FF"], "counts": [5, 5],
                      "custom_mode": 0, "brightness": 220},
        "july_4th": {"label": "Fourth of July", "colors": ["#FF0000", "#FFFFFF", "#0033FF"], "counts": [4, 4, 4],
                     "custom_mode": 0, "brightness": 220},
        "snowfall": {"label": "Snowfall", "colors": ["#FFFFFF", "#3A7BFF"], "counts": [3, 6],
                     "custom_mode": 6, "speed": 40, "brightness": 200},
        "security_white": {"label": "Security white", "colors": ["#FFFFFF"], "counts": [1],
                           "custom_mode": 0, "brightness": 255},
    },
    "rules": [
        {"name": "Christmas season", "dates": "11-27..01-06", "on": "sunset + 10", "off": "00:30",
         "effect": "christmas"},
        {"name": "Halloween week", "dates": "10-25..10-31", "on": "sunset", "off": "23:00", "effect": "halloween"},
        {"name": "Fourth of July", "dates": "07-03..07-05", "on": "sunset", "off": "01:00", "effect": "july_4th"},
        {"name": "Every night", "on": "sunset + 15", "off": "23:00", "effect": "warm_white"},
    ],
    "weather": {"enabled": False, "use": "either", "check_minutes": 15, "contact": ""},
    "weather_rules": [{"name": "Snowing", "when": ["snow"], "effect": "snowfall", "priority": 150}],
    "security": {"effect": "security_white", "minutes": 5},
}


def _restrict_windows(path: Path, folder: bool = False) -> bool:
    """chmod can't make a file private on Windows; use the system ACL tool to
    drop inherited permissions and allow only this user (and SYSTEM). For a
    folder, the grant is inherited by files created in it later."""
    import subprocess
    user = os.environ.get("USERNAME") or ""
    if not user:
        return False
    domain = os.environ.get("USERDOMAIN")
    who = f"{domain}\\{user}" if domain else user
    try:
        perm = "(OI)(CI)(F)" if folder else "(F)"
        r = subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"{who}:{perm}", "/grant:r", f"*S-1-5-18:{perm}"],
                           capture_output=True, text=True, timeout=15, creationflags=0x08000000)  # CREATE_NO_WINDOW
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _atomic_write(path: Path, data: dict, private=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    if private:
        if os.name == "nt":
            if not _restrict_windows(Path(tmp)):
                import logging
                logging.getLogger("eaveluxos").warning("Couldn't restrict access to %s; other accounts on this PC may be able to read it.", path.name)
        else:
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
    os.replace(tmp, path)


class Busy(Exception):
    """Too many passwords are being checked at this moment (see KDF_AT_ONCE)."""


# 4.45.26: checking a password takes 32 MB of memory for about a tenth of a
# second, on purpose (it is what makes guessing slow). Nothing limited how
# many ran at once: 18 sign-ins sent together from one address were all
# checked together (576 MB), on a computer that may have 256. Two run at a
# time now; the rest wait their turn for up to KDF_WAIT seconds, then are
# told to try again (Busy).
KDF_AT_ONCE = 2
KDF_WAIT = 8.0
_kdf_gate = threading.BoundedSemaphore(KDF_AT_ONCE)


@contextlib.contextmanager
def _kdf_slot():
    if not _kdf_gate.acquire(timeout=KDF_WAIT):
        raise Busy("Too many passwords are being checked at once. Try again in a moment.")
    try:
        yield
    finally:
        _kdf_gate.release()


def _scrypt(pw: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    with _kdf_slot():
        return hashlib.scrypt(pw.encode(), salt=salt, n=n, r=r, p=p, maxmem=128 * r * (n + p + 2) + 1024 * 1024, dklen=32)


def hash_password(pw: str, salt: bytes | None = None) -> str:
    """scrypt (memory-hard), stored as scrypt$n$r$p$salt$hash."""
    salt = salt or os.urandom(16)
    dk = _scrypt(pw, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${dk.hex()}"


def _legacy_pbkdf2(pw: str, salt: bytes) -> str:
    with _kdf_slot():
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 240_000)
    return f"pbkdf2${salt.hex()}${dk.hex()}"


def check_password(pw: str, stored: str) -> bool:
    """Accepts scrypt hashes and the PBKDF2 hashes saved before 3.3."""
    try:
        parts = stored.split("$")
        if parts[0] == "scrypt" and len(parts) == 6:
            n, r, p = int(parts[1]), int(parts[2]), int(parts[3])
            if not (2 ** 10 <= n <= 2 ** 20 and 1 <= r <= 32 and 1 <= p <= 16):
                return False
            dk = _scrypt(pw, bytes.fromhex(parts[4]), n, r, p)
            return hmac.compare_digest(dk.hex(), parts[5])
        if parts[0] == "pbkdf2" and len(parts) == 3:
            return hmac.compare_digest(_legacy_pbkdf2(pw, bytes.fromhex(parts[1])), stored)
        return False
    except (ValueError, AttributeError, TypeError):
        return False


HASH_MEMORY_MAX = 64 * 1024 * 1024      # this app's own take 32 MB


def usable_hash(stored) -> bool:
    """A stored password that check_password can check, at a cost this app
    accepts (4.45.18): its own scrypt form, or the PBKDF2 one from before 3.3."""
    try:
        parts = stored.split("$")
        # 4.45.26: the digest is exactly what a check produces: 32 bytes, in
        # lowercase hex with nothing around it. A shorter one, or one in
        # capitals, was taken as usable, and no password ever matched it:
        # a backup could put back an Administrator nobody can sign in as.
        whole = lambda h, n=None: h == h.strip() and bytes.fromhex(h).hex() == h and (n is None or len(h) == 2 * n)
        if parts[0] == "scrypt" and len(parts) == 6:
            if not all(x.isascii() and x.isdigit() for x in parts[1:4]):
                return False
            n, r, p = int(parts[1]), int(parts[2]), int(parts[3])
            return (2 ** 10 <= n <= 2 ** 20 and n & (n - 1) == 0 and 1 <= r <= 32 and 1 <= p <= 16
                    and 128 * n * r <= HASH_MEMORY_MAX and whole(parts[4]) and 8 <= len(parts[4]) // 2 <= 64
                    and whole(parts[5], 32))
        if parts[0] == "pbkdf2" and len(parts) == 3:
            return whole(parts[1]) and 8 <= len(parts[1]) // 2 <= 64 and whole(parts[2], 32)
        return False
    except (ValueError, AttributeError, TypeError):
        return False


def needs_rehash(stored: str) -> bool:
    """True for hashes weaker than the current setting (upgrade at sign-in)."""
    parts = (stored or "").split("$")
    if parts[0] != "scrypt" or len(parts) != 6:
        return True
    try:
        return (int(parts[1]), int(parts[2]), int(parts[3])) < (SCRYPT_N, SCRYPT_R, SCRYPT_P)
    except ValueError:
        return True


def _writable(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / f".write-test-{os.getpid()}"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _system() -> str:
    import platform
    return platform.system()


DB_NAMES = ("eaveluxos.db", "lumaos.db", "trimlight.db")   # current name and earlier ones


def portable(base: Path) -> bool:
    """Portable mode keeps data in ./data next to the app on Windows too (for
    running from a USB stick): a file named portable.txt next to main.py or
    EaveLuxOS.exe, or EAVELUXOS_PORTABLE=1."""
    return os.environ.get("EAVELUXOS_PORTABLE") == "1" or (base / "portable.txt").exists()


def windows_home() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "EaveLuxOS"


def resolve_data_dir(base: Path) -> Path:
    """Where the app keeps its data.
    - EAVELUXOS_DATA_DIR, if set (the container image uses /data).
    - Windows (3.7): always %LOCALAPPDATA%\\EaveLuxOS, so every version and
      every copy of the app finds the same settings; updating is just unzip
      and start. Earlier versions used ./data; Store moves it over once.
      Portable mode (see portable()) keeps ./data instead.
    - Elsewhere: ./data next to main.py, or the per-user app-data folder when
      that can't be written (or inside a Mac app bundle)."""
    forced = os.environ.get("EAVELUXOS_DATA_DIR")
    if forced:
        root = Path(forced)
        if not _writable(root):
            raise OSError(f"EAVELUXOS_DATA_DIR ({root}) can't be written by this user.")
        return root
    if _system() == "Windows" and not portable(base):
        root = windows_home()
        for old in ("LumaOS", "TrimlightScheduler"):       # folders from before a rename
            if not root.exists() and (root.parent / old).is_dir():
                try:
                    os.replace(root.parent / old, root)
                except OSError:
                    pass
        if not _writable(root):
            raise OSError(f"{root} can't be written by this user.")
        return root
    local = base / "data"
    # Never write inside a Mac app bundle (EaveLuxOS.app/Contents/MacOS):
    # it breaks the app's signature and the data would vanish on update.
    in_app_bundle = any(p.suffix == ".app" for p in base.parents) or base.suffix == ".app"
    if not in_app_bundle and _writable(local):
        return local
    system = _system()
    if system == "Windows":
        parent, new, olds = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"), "EaveLuxOS", ("LumaOS", "TrimlightScheduler")
    elif system == "Darwin":
        parent, new, olds = Path.home() / "Library" / "Application Support", "EaveLuxOS", ("LumaOS", "TrimlightScheduler")
    else:
        parent, new, olds = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"), "eaveluxos", ("lumaos", "trimlight-scheduler")
    root = parent / new
    for old in olds:                                   # folders from before a rename
        if not root.exists() and (parent / old).is_dir():
            try:
                os.replace(parent / old, root)
            except OSError:
                root = parent / old
    if not _writable(root):
        raise OSError(f"Neither {local} nor {root} can be written. Move the app folder somewhere you can save files, such as Documents.")
    return root


def has_install(d: Path) -> bool:
    """Does folder d hold EaveLuxOS data (a database, or a pre-3.0 JSON install)?"""
    return any((d / n).is_file() for n in DB_NAMES) or ((d / "settings.json").is_file() and (d / "secrets.json").is_file())


def previous_data_dir(base: Path, exclude: Path | None = None) -> Path | None:
    """The data folder of an earlier copy of the app: ./data next to this one,
    or in a sibling version folder such as Downloads\\eaveluxos-3.6.0\\eaveluxos\\data
    (also EaveLuxOS-Windows\\EaveLuxOS\\data). Only folders that sit next to an
    EaveLuxOS program count. The most recently used one wins."""
    def is_app(folder: Path) -> bool:
        return any((folder / n).is_file() for n in ("main.py", "EaveLuxOS.exe", "EaveLuxOS-cli.exe"))
    found, seen = [], set()
    candidates = [base / "data"]
    # Unzipped as Downloads\\eaveluxos-3.6.0\\eaveluxos (version folder) or straight
    # into Downloads\\eaveluxos: look one and two levels around both.
    for parent, pattern in ((base.parent, "*/data"), (base.parent, "*/*/data"), (base.parent.parent, "*/*/data")):
        try:
            candidates += sorted(parent.glob(pattern))[:200]
        except OSError:
            pass
    for d in candidates:
        try:
            if (exclude and d.resolve() == exclude.resolve()) or d.resolve() in seen:
                continue
            seen.add(d.resolve())
            if d.is_dir() and is_app(d.parent) and has_install(d):
                used = max((f.stat().st_mtime for f in d.iterdir() if f.is_file()), default=0)
                found.append((d == base / "data", used, d))
        except OSError:
            continue
    if not found:
        return None
    return max(found)[2]   # this copy's own ./data first, then the most recent


def copy_install(src: Path, dest: Path) -> None:
    """Copy an install's data folder: the database through SQLite's backup (a
    consistent copy even with WAL files), everything else as files. Files
    already in dest are kept. The source is never changed."""
    dest.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        _restrict_windows(dest, folder=True)        # before copying, so the files inherit it
    db = next((src / n for n in DB_NAMES if (src / n).is_file()), None)
    if db and not (dest / "eaveluxos.db").exists():
        tmp = dest / "eaveluxos.db.copying"
        tmp.unlink(missing_ok=True)
        s_con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=10)
        d_con = sqlite3.connect(tmp)
        try:
            s_con.backup(d_con)
        finally:
            d_con.close()
            s_con.close()
        os.replace(tmp, dest / "eaveluxos.db")
    import shutil
    skip = {n + x for n in DB_NAMES for x in ("", "-wal", "-shm")}
    for f in src.rglob("*"):
        rel = f.relative_to(src)
        if rel.parts[0] in skip or f.name.endswith(".copying"):
            continue
        target = dest / rel
        try:
            if f.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            elif not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, target)
        except OSError:
            pass   # a log file in use, for example; nothing important


class _Damaged(sqlite3.DatabaseError):
    """PRAGMA quick_check found damage."""


def _is_damage(e: sqlite3.DatabaseError) -> bool:
    """Only real damage justifies setting the database aside. A locked file,
    a full disk, a read-only or network folder (OperationalError) are
    conditions to report, not reasons to throw away accounts and history."""
    if isinstance(e, _Damaged):
        return True
    code = getattr(e, "sqlite_errorcode", None)
    return code is not None and (code & 0xFF) in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB)


class Conflict(Exception):
    """Settings were changed (by another device or tool) since the caller loaded them."""


SCHEMA_VERSION = 1
HISTORY_KEEP = 100
_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta     (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sections (name TEXT PRIMARY KEY, json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS patterns (key TEXT PRIMARY KEY, position INTEGER NOT NULL, json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rules    (kind TEXT NOT NULL, position INTEGER NOT NULL, name TEXT NOT NULL,
                                     json TEXT NOT NULL, PRIMARY KEY (kind, position));
CREATE TABLE IF NOT EXISTS history  (rev INTEGER PRIMARY KEY, saved_at TEXT NOT NULL, summary TEXT NOT NULL, json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS secrets  (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, label TEXT, created REAL NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS users    (id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
                                     role TEXT NOT NULL, disabled INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS audit    (id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, who TEXT NOT NULL,
                                     role TEXT, via TEXT, what TEXT NOT NULL, detail TEXT, ok INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS tokens   (hash TEXT PRIMARY KEY, id TEXT NOT NULL UNIQUE, name TEXT NOT NULL, role TEXT NOT NULL,
                                     created REAL NOT NULL, expires REAL, last_used REAL, last_from TEXT, hint TEXT);
CREATE TABLE IF NOT EXISTS invites  (hash TEXT PRIMARY KEY, id TEXT NOT NULL UNIQUE, role TEXT NOT NULL,
                                     created REAL NOT NULL, expires REAL NOT NULL, created_by TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS devices  (user_id TEXT NOT NULL, hash TEXT NOT NULL, first REAL NOT NULL, last REAL NOT NULL,
                                     label TEXT, PRIMARY KEY (user_id, hash));
"""
AUDIT_KEEP_DAYS = 365
AUDIT_KEEP_ROWS = 20000
TOKEN_PREFIX = "elx_"
# 4.29: invite links. The link holds the invite itself, once, after "#" (so
# it's never in a server log or sent on as a referrer); only its hash is kept.
INVITE_PREFIX = "elxi_"
INVITE_ROLES = ("viewer", "editor")      # an Administrator is made by hand, never from a link
INVITE_DAYS = (1, 2, 7)
INVITE_MAX = 20                          # waiting at one time
_RULE_KINDS = ("rules", "weather_rules")


def _summary(data: dict) -> str:
    def n(count, word):
        return f"{count} {word}{'' if count == 1 else 's'}"
    out = f"{n(len(data.get('effects') or {}), 'pattern')}, {n(len(data.get('rules') or []), 'rule')}"
    if data.get("weather_rules"):
        out += f", {n(len(data['weather_rules']), 'weather rule')}"
    return out


def read_service_settings(data_dir: Path) -> dict:
    """The 'service' section (host/port), read without opening a Store; used
    at startup before the app decides whether it's already running."""
    db = data_dir / "eaveluxos.db"
    for old_name in ("lumaos.db", "trimlight.db"):   # not yet renamed (first start after a rename)
        if not db.exists() and (data_dir / old_name).exists():
            db = data_dir / old_name
    try:
        if db.exists():
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
            try:
                row = con.execute("SELECT json FROM sections WHERE name='service'").fetchone()
            finally:
                con.close()
            return json.loads(row[0]) if row else {}
        legacy = data_dir / "settings.json"
        return json.loads(legacy.read_text(encoding="utf-8")).get("service", {}) if legacy.exists() else {}
    except (sqlite3.Error, OSError, ValueError, AttributeError):
        return {}


class Store:
    def __init__(self, base: Path):
        self.base = base
        self.dir = resolve_data_dir(base)
        self.moved_from = None
        if (_system() == "Windows" and not portable(base) and not os.environ.get("EAVELUXOS_DATA_DIR")
                and not has_install(self.dir)):
            src = previous_data_dir(base, exclude=self.dir)
            if src:
                copy_install(src, self.dir)
                self.moved_from = src
        self.db_path = self.dir / "eaveluxos.db"
        self.last_good_path = self.dir / "settings.last-good.json"
        for old_name in ("lumaos.db", "trimlight.db"):    # earlier names: LumaOS, Trimlight Scheduler
            legacy_db = self.dir / old_name
            if legacy_db.exists() and not self.db_path.exists():
                for suffix in ("", "-wal", "-shm"):
                    f = Path(str(legacy_db) + suffix)
                    if f.exists():
                        os.replace(f, Path(str(self.db_path) + suffix))
        self.lock = threading.RLock()
        self.warnings: list[str] = []   # shown in the app (e.g. a recovered database)
        if self.moved_from:
            self.warnings.append(f"Your settings were brought over from {self.moved_from} to {self.dir}. Every version of "
                                 "EaveLuxOS now uses that folder, so to update you just unzip the new version and start it. "
                                 "The old data folder isn't used any more; you can delete it once everything looks right.")
        self._cache, self._cache_rev = None, None
        self._sec_cache, self._sec_rev = None, None
        self._sec_unreadable: set[str] = set()
        self.on_close = []          # 4.45.7: called first by close()
        self.con = self._open()
        self.box = self._open_secretbox()
        if self._get_meta("schema") is None:
            self._first_run()
        self._seal_plain_secrets()
        self._migrate_accounts()
        if not self.last_good_path.exists():
            _atomic_write(self.last_good_path, self.settings)
        # one-time code for finishing setup from another device
        self.setup_code = f"{pysecrets.randbelow(10**6):06d}"
        self._setup_wrong = 0

    SETUP_CODE_TRIES = 20

    def wrong_setup_code(self) -> bool:
        """4.45.22 (audit): the setup code is six digits, and wrong tries
        were only counted per address (10 in 10 minutes). Someone on the home
        network using many addresses could have worked through all million
        codes in a few days of a house left half set up, and a setup session
        is an Administrator. Now 20 wrong tries in all, from anywhere, and
        the code is replaced; the new one is in the log (and the window the
        app was started in), where the owner reads it. True when it changed."""
        with self.lock:
            self._setup_wrong += 1
            if self._setup_wrong < self.SETUP_CODE_TRIES:
                return False
            self._setup_wrong = 0
            self.setup_code = f"{pysecrets.randbelow(10**6):06d}"
            return True

    # ---------------------------------------------------------------- database
    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False, isolation_level=None)
        try:
            self._prepare(con)
        except BaseException:
            con.close()   # otherwise Windows can't move a damaged file aside
            raise
        return con

    @staticmethod
    def _prepare(con):
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=FULL")      # survive a power cut mid-save
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript(_SCHEMA)
        if "user_id" not in {r[1] for r in con.execute("PRAGMA table_info(sessions)")}:
            con.execute("ALTER TABLE sessions ADD COLUMN user_id TEXT")   # accounts (3.4)

    def _open(self):
        new = not self.db_path.exists()
        if new:
            # create the file private before anything is written to it
            self.db_path.touch(mode=0o600)
            if os.name == "nt":
                _restrict_windows(self.dir, folder=True)
        try:
            con = self._connect()
            ok = con.execute("PRAGMA quick_check").fetchone()[0]
            if ok != "ok":
                raise _Damaged(ok)
        except sqlite3.DatabaseError as e:
            try:
                con.close()
            except Exception:
                pass
            if not _is_damage(e):
                raise sqlite3.OperationalError(
                    f"The settings database {self.db_path} couldn't be opened ({e}). It wasn't changed. "
                    "Check that the disk isn't full and the folder can be written, then start the app again.") from e
            stamp = time.strftime("%Y%m%d-%H%M%S")
            for suffix in ("", "-wal", "-shm"):
                f = Path(str(self.db_path) + suffix)
                if f.exists():
                    os.replace(f, f.with_name(f"eaveluxos.damaged-{stamp}.db{suffix}"))
            self.db_path.touch(mode=0o600)
            con = self._connect()
            restored = self._read(self.last_good_path)
            msg = f"The settings database couldn't be read ({e}). It was kept as eaveluxos.damaged-{stamp}.db"
            if isinstance(restored, dict):
                self._write_settings(con, restored, 0)
                msg += ", and your settings were restored from the last good copy. Enter your Trimlight account details and app password again under Settings."
            else:
                msg += ". No good copy was found, so the app started with the starter settings."
            self._set_meta("schema", str(SCHEMA_VERSION), con)
            self.warnings.append(msg)
            import logging
            logging.getLogger("eaveluxos").error(msg)
        if os.name != "nt":
            try:
                os.chmod(self.db_path, 0o600)
            except OSError:
                pass
        return con

    # ---------------------------------------------------------------- encryption at rest
    def _open_secretbox(self):
        if not secretbox.available():
            self.warnings.append("Your Trimlight secret is stored unencrypted because the \"cryptography\" package "
                                 "isn't installed. Install it (python3 -m pip install cryptography, or on Raspberry Pi "
                                 "OS / Debian: sudo apt install python3-cryptography) and restart the app.")
            return secretbox.SecretBox(None)
        sealed = any(secretbox.is_sealed(v) for (v,) in self.con.execute("SELECT value FROM secrets"))
        key_missing = not os.environ.get(secretbox.KEY_ENV) and not (self.dir / "secret.key").exists()
        try:
            key = secretbox.load_key(self.dir, restrict=_restrict_windows)
        except (secretbox.SecretKeyError, OSError) as e:
            self.warnings.append(f"Stored secrets can't be decrypted: {e}")
            return secretbox.SecretBox(None)
        if sealed and key_missing:
            self.warnings.append("The encryption key (secret.key) is missing, so your saved Trimlight details and app "
                                 "password can't be read. Restore secret.key from a backup, or enter them again.")
        return secretbox.SecretBox(key)

    def _seal_plain_secrets(self):
        """Encrypt values saved before encryption existed (once, at start)."""
        if not self.box.active:
            return
        with self.lock:
            rows = [(k, v) for k, v in self.con.execute("SELECT key, value FROM secrets") if not secretbox.is_sealed(v)]
            if not rows:
                return
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                for k, v in rows:
                    con.execute("UPDATE secrets SET value=? WHERE key=?", (self.box.seal(k, v), k))
                self._set_meta("secrets_rev", pysecrets.token_hex(8), con)
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise
            # SQLite may keep the old plain pages in free space; clear them.
            try:
                con.execute("VACUUM")
                con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error:
                pass
            self._sec_cache = None

    # ---------------------------------------------------------------- accounts (3.4)
    def _migrate_accounts(self):
        """Before 3.4 there was one shared app password. It becomes the
        password of an Administrator account named "admin", and devices that
        were signed in stay signed in as that account."""
        with self.lock:
            if self.con.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                return
            ph = self.secrets.get("password_hash")
            if not ph:
                return
            uid = pysecrets.token_hex(8)
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                con.execute("INSERT INTO users VALUES(?, 'admin', ?, 'admin', 0, ?)", (uid, ph, time.time()))
                con.execute("UPDATE sessions SET user_id=? WHERE user_id IS NULL", (uid,))
                con.execute("DELETE FROM secrets WHERE key='password_hash'")
                self._set_meta("secrets_rev", pysecrets.token_hex(8), con)
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise
            self._sec_cache = None
            self.warnings.append("EaveLuxOS now has user accounts. Your app password is now the password of the "
                                 "Administrator account \u201cadmin\u201d. Add accounts for other people under Settings \u203a Accounts.")

    @staticmethod
    def _public(row) -> dict:
        return {"id": row[0], "username": row[1], "role": row[3], "disabled": bool(row[4]), "created": row[5]}

    def has_users(self) -> bool:
        with self.lock:
            return self.con.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None

    def users(self) -> list[dict]:
        with self.lock:
            return [self._public(r) for r in self.con.execute("SELECT * FROM users ORDER BY username")]

    def user(self, uid: str | None) -> dict | None:
        if not uid:
            return None
        with self.lock:
            row = self.con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        return self._public(row) if row else None

    def user_by_name(self, username: str) -> tuple[dict, str] | None:
        """(public user, password hash) for sign-in, or None."""
        with self.lock:
            row = self.con.execute("SELECT * FROM users WHERE username=?", (str(username).strip().lower(),)).fetchone()
        return (self._public(row), row[2]) if row else None

    def password_hash_of(self, uid: str) -> str | None:
        with self.lock:
            row = self.con.execute("SELECT password_hash FROM users WHERE id=?", (uid,)).fetchone()
        return row[0] if row else None

    def _active_admins(self, con) -> int:
        return con.execute("SELECT count(*) FROM users WHERE role='admin' AND disabled=0").fetchone()[0]

    def save_user(self, uid: str | None, username: str, role: str, disabled: bool = False,
                  password: str | None = None, keep_token: str | None = None, checked_hash: str | None = None) -> dict:
        """Create (uid None) or change an account. Raises ValueError with a
        message for the person. At least one active Administrator always
        remains. Any change to an existing account signs it out everywhere
        (except keep_token, the device making the change to its own account)."""
        username = str(username or "").strip().lower()
        if not re.fullmatch(USERNAME_RE, username):
            raise ValueError("Use 1-64 lowercase letters, numbers, dots, underscores or hyphens for the user name.")
        if role not in ROLES:
            raise ValueError("Choose Administrator, Editor or Viewer.")
        if password is not None and not 8 <= len(password) <= 256:
            raise ValueError("Passwords need 8-256 characters.")
        new_hash = hash_password(password) if password is not None else None   # slow: outside the lock
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                old = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None
                if uid and not old:
                    raise ValueError("That account no longer exists.")
                if old and checked_hash is not None and not hmac.compare_digest(str(old[2]), str(checked_hash)):
                    # 4.45.26: "my current password is..." was checked against
                    # a password that has been changed since
                    raise ValueError("Your password was changed somewhere else a moment ago. Sign in again.")
                dup = con.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
                if dup and dup[0] != uid:
                    raise ValueError("That user name is taken.")
                if not old and new_hash is None:
                    raise ValueError("Set a password for the new account.")
                if old:
                    con.execute("UPDATE users SET username=?, role=?, disabled=?, password_hash=COALESCE(?, password_hash) WHERE id=?",
                                (username, role, int(bool(disabled)), new_hash, uid))
                    if self._active_admins(con) < 1:
                        raise ValueError("At least one active Administrator must remain.")
                    keep = hashlib.sha256(keep_token.encode()).hexdigest() if keep_token else None
                    con.execute("DELETE FROM sessions WHERE user_id=? AND hash IS NOT ?", (uid, keep))
                else:
                    uid = pysecrets.token_hex(8)
                    con.execute("INSERT INTO users VALUES(?, ?, ?, ?, ?, ?)",
                                (uid, username, new_hash, role, int(bool(disabled)), time.time()))
                    if self._active_admins(con) < 1:
                        raise ValueError("The first account must be an active Administrator.")
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise
        return self.user(uid)

    def delete_user(self, uid: str):
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                if not con.execute("DELETE FROM users WHERE id=?", (uid,)).rowcount:
                    raise ValueError("That account no longer exists.")
                if self._active_admins(con) < 1:
                    raise ValueError("At least one active Administrator must remain.")
                con.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
                con.execute("DELETE FROM devices WHERE user_id=?", (uid,))
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise

    def change_own_password(self, uid: str, password: str, checked_hash: str, keep_token: str | None = None):
        """4.45.37: a person's own new password, and nothing else of the
        account. In one step with the checks: the account still exists, is
        still on, and still has the password that was just checked. Its
        name, role and on/off are whatever they are now, not what they were
        when the request arrived. Signs the account out everywhere except
        keep_token. Raises ValueError with a message for the person."""
        if not 8 <= len(password or "") <= 256:
            raise ValueError("Passwords need 8-256 characters.")
        new_hash = hash_password(password)             # slow: outside the lock
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                row = con.execute("SELECT password_hash, disabled FROM users WHERE id=?", (uid,)).fetchone()
                if not row:
                    raise ValueError("That account no longer exists.")
                if row[1]:
                    raise ValueError("That account has been turned off.")
                if not hmac.compare_digest(str(row[0]), str(checked_hash)):
                    raise ValueError("Your password was changed somewhere else a moment ago. Sign in again.")
                con.execute("UPDATE users SET password_hash=? WHERE id=?", (new_hash, uid))
                keep = hashlib.sha256(keep_token.encode()).hexdigest() if keep_token else None
                con.execute("DELETE FROM sessions WHERE user_id=? AND hash IS NOT ?", (uid, keep))
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise

    def set_password_hash(self, uid: str, new_hash: str, was: str | None = None) -> bool:
        """Silent upgrade of an older hash at sign-in (no sign-outs).
        4.45.26: only over the hash that was checked (`was`). A password
        changed while the old one was being checked is not written over
        with the old one again. True when it was stored."""
        with self.lock:
            if was is None:
                return bool(self.con.execute("UPDATE users SET password_hash=? WHERE id=?", (new_hash, uid)).rowcount)
            return bool(self.con.execute("UPDATE users SET password_hash=? WHERE id=? AND password_hash=?",
                                         (new_hash, uid, was)).rowcount)

    def end_user_sessions(self, uid: str, keep_token: str | None = None):
        keep = hashlib.sha256(keep_token.encode()).hexdigest() if keep_token else None
        with self.lock:
            self.con.execute("DELETE FROM sessions WHERE user_id=? AND hash IS NOT ?", (uid, keep))

    # ---------------------------------------------------------------- session policy
    def session_idle_hours(self) -> int:
        v = self.secrets.get("session_idle_hours")
        return v if v in SESSION_IDLE_CHOICES else SESSION_IDLE_HOURS

    def set_session_idle_hours(self, hours: int):
        if hours not in SESSION_IDLE_CHOICES:
            raise ValueError("Choose one of: " + ", ".join(f"{h} h" for h in SESSION_IDLE_CHOICES))
        self.save_secrets(session_idle_hours=hours)

    def access_hours(self) -> tuple[int, int] | None:
        return parse_access_hours(self.secrets.get("access_hours"))

    def set_access_hours(self, span: str | None):
        """span: "HH:MM-HH:MM", or None for any time."""
        if span is not None and parse_access_hours(span) is None:
            raise ValueError("Give the hours as a start and an end time that differ, such as 07:00 and 22:00.")
        self.save_secrets(access_hours=span)

    # ---------------------------------------------------------------- known devices (4.45.38)
    def note_device(self, user_id: str, device_id, label: str = "") -> bool:
        """Remember that this account signed in from this device. True when
        it hadn't before. A device that gives no usable name of its own is
        new every time, and nothing is kept for it."""
        if not (isinstance(device_id, str) and DEVICE_ID.match(device_id)):
            return True
        h = hashlib.sha256(device_id.encode()).hexdigest()
        now = time.time()
        with self.lock:
            con = self.con
            if con.execute("UPDATE devices SET last=? WHERE user_id=? AND hash=?", (now, user_id, h)).rowcount:
                return False
            con.execute("INSERT INTO devices(user_id, hash, first, last, label) VALUES(?, ?, ?, ?, ?)",
                        (user_id, h, now, now, str(label)[:80]))
            con.execute("DELETE FROM devices WHERE user_id=? AND hash NOT IN "
                        "(SELECT hash FROM devices WHERE user_id=? ORDER BY last DESC LIMIT ?)",
                        (user_id, user_id, DEVICES_KEPT))
        return True

    def forget_devices(self, user_id: str | None = None):
        with self.lock:
            if user_id is None:
                self.con.execute("DELETE FROM devices")
            else:
                self.con.execute("DELETE FROM devices WHERE user_id=?", (user_id,))

    def _get_meta(self, key, con=None):
        row = (con or self.con).execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def _set_meta(self, key, value, con=None):
        (con or self.con).execute("INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                                  (key, str(value)))

    @staticmethod
    def _read(path: Path):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError, OSError):
            return None

    # ---------------------------------------------------------------- import of older installs
    def _load_legacy(self, label: str, path: Path, fallback: Path | None = None):
        """Read a pre-3.0 JSON file. A damaged one is kept (renamed), the last
        good copy is used if there is one, and the app shows a warning."""
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("the file must contain a JSON object { ... }")
            return data
        except (ValueError, UnicodeDecodeError, OSError) as e:
            where = f" (line {e.lineno}, column {e.colno}: {e.msg})" if isinstance(e, json.JSONDecodeError) else f" ({e})"
            keep = path.with_name(f"{path.stem}.damaged-{time.strftime('%Y%m%d-%H%M%S')}.json")
            try:
                os.replace(path, keep)
            except OSError:
                keep = path
        if label == "sessions":
            return None
        restored = self._read(fallback) if fallback else None
        msg = f"{path.name} couldn't be read{where}. Your file was kept as {keep.name}"
        if isinstance(restored, dict):
            msg += ", and the last good copy of your settings was restored."
        elif label == "secrets":
            msg += ". Enter your Trimlight account details again under Settings."
        else:
            msg += ". No good copy was found, so the app started with the starter settings."
        self.warnings.append(msg)
        import logging
        logging.getLogger("eaveluxos").error(msg)
        return restored if isinstance(restored, dict) else None

    def _first_run(self):
        """Fill a new database: import an older install if there is one."""
        settings = secrets = sessions = None
        legacy = [self.dir / "settings.json", self.dir / "secrets.json", self.dir / "sessions.json"]
        if legacy[0].exists():
            settings = self._load_legacy("settings", legacy[0], self.last_good_path)
        elif (self.base / "config.toml").exists():
            settings = read_toml(self.base / "config.toml")
        if legacy[1].exists():
            secrets = self._load_legacy("secrets", legacy[1])
        elif (self.base / ".env").exists():
            _load_dotenv(self.base / ".env")
            secrets = {k2: v for k2, v in {"client_id": os.environ.get("TRIMLIGHT_CLIENT_ID", ""),
                                            "client_secret": os.environ.get("TRIMLIGHT_CLIENT_SECRET", ""),
                                            "webhook_token": os.environ.get("TRIMLIGHT_WEBHOOK_TOKEN", "")}.items() if v}
            pw = os.environ.get("TRIMLIGHT_UI_PASSWORD")
            if pw:
                secrets["password_hash"] = hash_password(pw)
            for k2 in ("TRIMLIGHT_CLIENT_ID", "TRIMLIGHT_CLIENT_SECRET", "TRIMLIGHT_WEBHOOK_TOKEN", "TRIMLIGHT_UI_PASSWORD"):
                os.environ.pop(k2, None)
        if legacy[2].exists():
            sessions = self._load_legacy("sessions", legacy[2])
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                data = settings if isinstance(settings, dict) else json.loads(json.dumps(DEFAULT_SETTINGS))
                rev = int(data.get("_rev", 0) or 0)
                self._write_settings(con, data, rev)
                for k2, v in (secrets or {}).items():
                    if isinstance(v, (str, int, float, bool)):
                        con.execute("INSERT OR REPLACE INTO secrets(key, value) VALUES(?, ?)", (k2, json.dumps(v)))
                for h, v in (sessions or {}).items():
                    if isinstance(v, dict) and "expires" in v:
                        con.execute("INSERT OR REPLACE INTO sessions VALUES(?, ?, ?, ?)",
                                    (h, v.get("label", ""), v.get("created", time.time()), v["expires"]))
                self._set_meta("schema", SCHEMA_VERSION, con)
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for f in legacy:     # keep the old files, out of the way
            if f.exists():
                os.replace(f, f.with_name(f"{f.stem}.migrated-{stamp}.json"))

    # ---------------------------------------------------------------- settings
    def _write_settings(self, con, data: dict, rev: int):
        """Write the whole settings document as rows (inside a transaction)."""
        con.execute("DELETE FROM sections")
        con.execute("DELETE FROM patterns")
        con.execute("DELETE FROM rules")
        for i, (k, v) in enumerate((data.get("effects") or {}).items()):
            con.execute("INSERT INTO patterns(key, position, json) VALUES(?, ?, ?)", (k, i, json.dumps(v)))
        for kind in _RULE_KINDS:
            for i, r in enumerate(data.get(kind) or []):
                con.execute("INSERT INTO rules(kind, position, name, json) VALUES(?, ?, ?, ?)",
                            (kind, i, str(r.get("name", "")) if isinstance(r, dict) else "", json.dumps(r)))
        for k, v in data.items():
            if k not in ("effects", "_rev") + _RULE_KINDS:
                con.execute("INSERT INTO sections(name, json) VALUES(?, ?)", (k, json.dumps(v)))
        self._set_meta("rev", rev, con)

    def _assemble(self) -> dict:
        con = self.con
        data = {name: json.loads(j) for name, j in con.execute("SELECT name, json FROM sections")}
        data["effects"] = {k: json.loads(j) for k, j in con.execute("SELECT key, json FROM patterns ORDER BY position")}
        for kind in _RULE_KINDS:
            data[kind] = [json.loads(j) for (j,) in con.execute("SELECT json FROM rules WHERE kind=? ORDER BY position", (kind,))]
        data["_rev"] = int(self._get_meta("rev") or 0)
        return data

    @property
    def rev(self) -> int:
        with self.lock:
            return int(self._get_meta("rev") or 0)

    @property
    def settings(self) -> dict:
        """The settings document. Re-read when another process (a command-line
        tool, or a second copy of the app) has saved since we last looked."""
        with self.lock:
            rev = self.rev
            if self._cache is None or self._cache_rev != rev:
                self._cache, self._cache_rev = self._assemble(), rev
            return self._cache

    def save_settings(self, data: dict, expect_rev: int | None = None, secrets: dict | None = None):
        """expect_rev: the _rev the editor started from; a mismatch means
        another device or tool saved in between, so refuse instead of
        overwriting. The check and the write are one database transaction.
        secrets (4.45.17): {name: value or None} saved in that same
        transaction, so a panel's settings and its password go in together
        or not at all."""
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                cur = int(self._get_meta("rev") or 0)
                # 4.45.16: a copy of the settings carries the revision it was
                # copied at. Saves made inside the app (a panel's own save)
                # passed no expect_rev, so one made from a copy that another
                # save had overtaken wrote the older settings back over it.
                held = data.get("_rev") if isinstance(data, dict) else None
                if expect_rev is None and isinstance(held, int) and not isinstance(held, bool):
                    expect_rev = held
                if expect_rev is not None and int(expect_rev) != cur:
                    raise Conflict()
                data = self._settings_in(con, data, cur)
                if secrets:
                    self._secrets_in(con, secrets)
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise
            if secrets:
                self._sec_cache = None
            self._settings_saved(data, cur + 1)
            return cur + 1

    def _settings_in(self, con, data: dict, cur: int) -> dict:
        """The settings document written as revision cur + 1 (inside a transaction)."""
        data = dict(data)
        data["_rev"] = cur + 1
        self._write_settings(con, data, cur + 1)
        con.execute("INSERT OR REPLACE INTO history(rev, saved_at, summary, json) VALUES(?, ?, ?, ?)",
                    (cur + 1, time.strftime("%Y-%m-%dT%H:%M:%S"), _summary(data), json.dumps(data)))
        con.execute("DELETE FROM history WHERE rev <= ?", (cur + 1 - HISTORY_KEEP,))
        return data

    def _settings_saved(self, data: dict, rev: int):
        self._cache, self._cache_rev = data, rev
        try:
            _atomic_write(self.last_good_path, data)  # plain-text recovery copy
        except OSError as e:
            # The save itself is committed; failing here would make the
            # caller skip applying it. Report and carry on.
            import logging
            logging.getLogger("eaveluxos").warning("Couldn't update %s (%s); the settings were saved.",
                                                   self.last_good_path.name, e)

    def stamp(self) -> str:
        """Changes whenever the settings, a secret or an account does
        (4.45.19): what a look at a backup was made against."""
        with self.lock:
            users = json.dumps(self.export_users(), sort_keys=True)
            text = f"{self._get_meta('rev')}|{self._get_meta('secrets_rev')}|{users}"
        return hashlib.sha256(text.encode()).hexdigest()[:24]

    def restore_all(self, settings: dict, secrets: dict | None = None, users: list | None = None,
                    before_commit=None, on_rollback=None, expect_stamp: str | None = None) -> int:
        """4.45.16: a backup's settings, secrets and accounts in ONE database
        transaction, so a backup that is refused part-way (an account list
        with no Administrator) changes nothing. They used to be three saves:
        the settings and secrets were already replaced when the accounts
        were refused. users None: the accounts here are kept.
        before_commit (4.45.17): called with the revision about to be
        committed, everything written and not yet committed (the photos are
        swapped in there); if it or the commit fails, on_rollback is called
        after the database is put back."""
        clean = self.check_users(users) if users is not None else None
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                cur = int(self._get_meta("rev") or 0)
                # 4.45.18: a restore is made from the settings as they were
                # when it began (it keeps this computer's address and port);
                # a save that came in since is not written over
                held = settings.get("_rev")
                if isinstance(held, int) and not isinstance(held, bool) and held != cur:
                    raise Conflict()
                if expect_stamp is not None and expect_stamp != self.stamp():
                    raise Conflict()                 # a secret or an account changed since the look
                data = self._settings_in(con, settings, cur)
                if secrets:
                    self._secrets_in(con, secrets)
                if clean is not None:
                    self._users_in(con, clean)
                if before_commit is not None:
                    before_commit(cur + 1)
                con.execute("COMMIT")
            except BaseException:
                try:
                    con.execute("ROLLBACK")
                finally:
                    if on_rollback is not None:
                        on_rollback()
                raise
            self._sec_cache = None
            self._settings_saved(data, cur + 1)
            return cur + 1

    # ---------------------------------------------------------------- history
    def installed_on(self, runtime_months=()) -> str:
        """4.42: the day EaveLuxOS started keeping this home's settings
        (YYYY-MM-DD), recorded once. A copy from before 4.42 works it out:
        the oldest saved version while all are still kept (fewer than
        HISTORY_KEEP), else the first month with hours of light."""
        with self.lock:
            v = self._get_meta("installed")
            if v:
                return v
            rows = self.con.execute("SELECT COUNT(*), MIN(saved_at) FROM history").fetchone()
            day = None
            if rows and rows[0] and rows[0] < HISTORY_KEEP and rows[1]:
                day = str(rows[1])[:10]
            elif runtime_months:
                day = min(runtime_months) + "-01"
            day = day or time.strftime("%Y-%m-%d")
            self._set_meta("installed", day)
            self.con.commit()
            return day

    def history(self, limit: int = 30) -> list[dict]:
        with self.lock:
            return [{"rev": r, "saved_at": t, "summary": s}
                    for r, t, s in self.con.execute("SELECT rev, saved_at, summary FROM history ORDER BY rev DESC LIMIT ?", (limit,))]

    def history_version(self, rev: int) -> dict | None:
        with self.lock:
            row = self.con.execute("SELECT json FROM history WHERE rev=?", (rev,)).fetchone()
            return json.loads(row[0]) if row else None

    # ---------------------------------------------------------------- secrets
    @property
    def secrets(self) -> dict:
        with self.lock:
            srev = self._get_meta("secrets_rev")
            if self._sec_cache is None or self._sec_rev != srev:
                out, unreadable = {}, set()
                for k, v in self.con.execute("SELECT key, value FROM secrets"):
                    try:
                        out[k] = json.loads(self.box.open(k, v))
                    except (secretbox.SecretKeyError, ValueError):
                        unreadable.add(k)   # key missing/wrong: treated as not set; a warning is shown
                self._sec_cache = out
                self._sec_unreadable = unreadable
                self._sec_rev = srev
            return self._sec_cache

    def local_login_required(self) -> bool:
        """Must a browser on this computer sign in? A setting that can't be
        decrypted (secret.key lost or replaced) counts as on: losing the key
        must never quietly remove a protection. It only applies once an
        account exists, so this computer can't be locked out of setup."""
        sec = self.secrets
        return bool(sec.get("local_login") or "local_login" in self._sec_unreadable) and self.has_users()

    def save_secrets(self, **changes):
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                self._secrets_in(con, changes)
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise
            self._sec_cache = None

    def _secrets_in(self, con, changes: dict):
        for k, v in changes.items():
            if v is None:
                con.execute("DELETE FROM secrets WHERE key=?", (k,))
            else:
                con.execute("INSERT OR REPLACE INTO secrets(key, value) VALUES(?, ?)",
                            (k, self.box.seal(k, json.dumps(v))))
        self._set_meta("secrets_rev", pysecrets.token_hex(8), con)

    # ---------------------------------------------------------------- sessions
    def new_session(self, label: str, user_id: str | None = None) -> str:
        """user_id None is a setup session (setup code, before any account
        exists); it stops working as soon as an account exists."""
        token = pysecrets.token_urlsafe(32)
        now = time.time()
        idle = self.session_idle_hours() * 3600
        with self.lock:
            self.con.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
            self.con.execute("INSERT INTO sessions(hash, label, created, expires, user_id) VALUES(?, ?, ?, ?, ?)",
                             (hashlib.sha256(token.encode()).hexdigest(), label[:80], now, now + idle, user_id))
        return token

    def new_session_for(self, label: str, user_id: str, checked_hash: str) -> str | None:
        """4.45.26: a sign-in's session, made only if the account is still
        there, still turned on, and still has the password that was just
        checked. Checking a password takes a moment and is done outside the
        lock; a sign-in begun with the old password could finish after the
        password was changed (or the account turned off or deleted) and be
        given a session all the same. None when it no longer holds."""
        token = pysecrets.token_urlsafe(32)
        now = time.time()
        idle = self.session_idle_hours() * 3600
        with self.lock:
            row = self.con.execute("SELECT password_hash, disabled FROM users WHERE id=?", (user_id,)).fetchone()
            if not row or row[1] or not hmac.compare_digest(str(row[0]), str(checked_hash)):
                return None
            self.con.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
            self.con.execute("INSERT INTO sessions(hash, label, created, expires, user_id) VALUES(?, ?, ?, ?, ?)",
                             (hashlib.sha256(token.encode()).hexdigest(), label[:80], now, now + idle, user_id))
        return token

    SETUP_USER = {"id": None, "username": "setup", "role": "admin", "disabled": False, "setup": True}

    def session_user(self, token: str | None) -> dict | None:
        """The account signed in with this token, or None. Sessions slide
        forward by the idle time, never past SESSION_MAX_DAYS after sign-in
        (or past the idle time, if that's longer). Sessions of disabled or
        deleted accounts don't count."""
        if not token:
            return None
        h = hashlib.sha256(token.encode()).hexdigest()
        now = time.time()
        idle = self.session_idle_hours() * 3600
        with self.lock:
            row = self.con.execute("SELECT expires, created, user_id FROM sessions WHERE hash=?", (h,)).fetchone()
            if not (row and row[0] > now):
                return None
            expires, created, uid = row
            if uid is None:
                user = None if self.has_users() else dict(self.SETUP_USER)
            else:
                user = self.user(uid)
                if user and user["disabled"]:
                    user = None
            if user is None:
                return None
            fresh = min(now + idle, created + max(SESSION_MAX_DAYS * 86400, idle))
            if fresh <= now:
                self.con.execute("DELETE FROM sessions WHERE hash=?", (h,))
                return None
            if expires > fresh or fresh - expires > 60:
                self.con.execute("UPDATE sessions SET expires=? WHERE hash=?", (fresh, h))
        return user

    def valid_session(self, token: str | None) -> bool:
        return self.session_user(token) is not None

    # ---------------------------------------------------------------- encrypted backups (4.17)
    def export_users(self) -> list[dict]:
        """The accounts with their password hashes (scrypt), for an encrypted backup only."""
        with self.lock:
            return [{"id": r[0], "username": r[1], "password_hash": r[2], "role": r[3], "disabled": bool(r[4]), "created": r[5]}
                    for r in self.con.execute("SELECT id, username, password_hash, role, disabled, created FROM users")]

    def replace_users(self, rows: list[dict]):
        """All accounts from a backup, replacing these; everyone signs in again."""
        clean = self.check_users(rows)
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                self._users_in(con, clean)
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise

    @staticmethod
    def check_users(rows: list) -> list:
        """A backup's accounts as rows to store, or ValueError. Nothing is changed."""
        if not isinstance(rows, list):
            raise ValueError("An account in the backup is malformed.")
        clean = []
        for u in rows:
            if not (isinstance(u, dict) and isinstance(u.get("id"), str) and isinstance(u.get("username"), str)
                    and isinstance(u.get("password_hash"), str) and u.get("role") in ("viewer", "editor", "admin")):
                raise ValueError("An account in the backup is malformed.")
            try:
                created = float(u.get("created") or time.time())
            except (TypeError, ValueError):
                raise ValueError("An account in the backup is malformed.") from None
            # 4.45.26: refused, not cut to fit. An empty id was taken (its
            # sign-in then led nowhere), and a name or password longer than
            # the app keeps was cut short and stored as something else.
            name = u["username"].strip().lower()
            if not (1 <= len(u["id"]) <= 64 and u["id"] == u["id"].strip() and u["id"].isprintable()
                    and 1 <= len(name) <= 64 and name.isprintable() and not any(ch.isspace() for ch in name)
                    and len(u["password_hash"]) <= 400 and created == created and abs(created) != float("inf")
                    and isinstance(u.get("disabled", False), (bool, int))):
                raise ValueError("An account in the backup is malformed.")
            if not usable_hash(u["password_hash"]):
                # 4.45.18: any text was taken as a password, so a damaged
                # backup could put back an Administrator nobody can sign in
                # as, or one whose sign-in asks for gigabytes of memory
                raise ValueError("An account in the backup has a password that can't be used.")
            clean.append((u["id"][:64], u["username"].strip().lower()[:64], u["password_hash"][:400], u["role"],
                          1 if u.get("disabled") else 0, created))
        if clean and not any(r[3] == "admin" and not r[4] for r in clean):
            raise ValueError("The backup has no Administrator account that's turned on.")
        # 4.45.17: said before anything is written (the database refused it
        # too, with nothing changed, but as "Something went wrong")
        if len({r[0] for r in clean}) != len(clean) or len({r[1] for r in clean}) != len(clean):
            raise ValueError("The backup has the same account in it twice.")
        return clean

    @staticmethod
    def _users_in(con, clean: list):
        con.execute("DELETE FROM sessions")
        con.execute("DELETE FROM invites")      # Review #3 (4.29): links made for the accounts before
        con.execute("DELETE FROM users")
        con.executemany("INSERT INTO users (id, username, password_hash, role, disabled, created) VALUES (?,?,?,?,?,?)",
                        clean)

    # ---------------------------------------------------------------- audit log (4.17)
    def audit(self, who: str, what: str, detail: str = "", role: str | None = None, via: str | None = None,
              ok: bool = True, at: float | None = None):
        """One line of who changed what. Kept a year (at most AUDIT_KEEP_ROWS)."""
        now = time.time() if at is None else at
        with self.lock:
            self.con.execute("INSERT INTO audit (at, who, role, via, what, detail, ok) VALUES (?,?,?,?,?,?,?)",
                             (now, str(who)[:80], role, (via or "")[:80], str(what)[:120], str(detail or "")[:500], 1 if ok else 0))
            n = self.con.execute("SELECT COUNT(*) FROM audit").fetchone()[0]
            if n > AUDIT_KEEP_ROWS or (n % 200 == 0):
                self.con.execute("DELETE FROM audit WHERE at < ?", (now - AUDIT_KEEP_DAYS * 86400,))
                self.con.execute("DELETE FROM audit WHERE id <= (SELECT id FROM audit ORDER BY id DESC LIMIT 1 OFFSET ?)",
                                 (AUDIT_KEEP_ROWS,))

    def audit_rows(self, limit: int = 200, before: int | None = None, who: str | None = None, q: str | None = None) -> list[dict]:
        sql, args = "SELECT id, at, who, role, via, what, detail, ok FROM audit WHERE 1=1", []
        if before:
            sql += " AND id < ?"; args.append(int(before))
        if who:
            sql += " AND who = ?"; args.append(str(who))
        if q:
            sql += " AND (what LIKE ? ESCAPE '\\' OR detail LIKE ? ESCAPE '\\')"
            like = "%" + str(q).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            args += [like, like]
        sql += " ORDER BY id DESC LIMIT ?"; args.append(max(1, min(int(limit), 2000)))
        with self.lock:
            rows = self.con.execute(sql, args).fetchall()
        return [{"id": r[0], "at": r[1], "who": r[2], "role": r[3], "via": r[4], "what": r[5], "detail": r[6], "ok": bool(r[7])}
                for r in rows]

    # ---------------------------------------------------------------- API tokens (4.17)
    def new_token(self, name: str, role: str, days: int | None = None) -> dict:
        """A token for an integration; the token itself is returned once and
        only its hash is kept."""
        tok = TOKEN_PREFIX + pysecrets.token_urlsafe(32)
        tid = pysecrets.token_hex(6)
        now = time.time()
        with self.lock:
            self.con.execute("INSERT INTO tokens (hash, id, name, role, created, expires, hint) VALUES (?,?,?,?,?,?,?)",
                             (hashlib.sha256(tok.encode()).hexdigest(), tid, str(name)[:60], role, now,
                              now + days * 86400 if days else None, tok[-4:]))
        return {"token": tok, **next(t for t in self.tokens() if t["id"] == tid)}

    def tokens(self) -> list[dict]:
        with self.lock:
            rows = self.con.execute("SELECT id, name, role, created, expires, last_used, last_from, hint FROM tokens "
                                    "ORDER BY created").fetchall()
        now = time.time()
        return [{"id": r[0], "name": r[1], "role": r[2], "created": r[3], "expires": r[4], "last_used": r[5],
                 "last_from": r[6], "hint": r[7], "expired": bool(r[4] and r[4] <= now)} for r in rows]

    def revoke_token(self, tid: str) -> bool:
        with self.lock:
            return self.con.execute("DELETE FROM tokens WHERE id=?", (str(tid),)).rowcount > 0

    def token_user(self, token: str | None, ip: str | None = None) -> dict | None:
        """The integration behind a bearer token, as a user, or None."""
        if not token or not token.startswith(TOKEN_PREFIX) or len(token) > 200:
            return None
        h = hashlib.sha256(token.encode()).hexdigest()
        now = time.time()
        with self.lock:
            row = self.con.execute("SELECT id, name, role, expires, last_used FROM tokens WHERE hash=?", (h,)).fetchone()
            if not row or (row[3] and row[3] <= now):
                return None
            if not row[4] or now - row[4] > 60:
                self.con.execute("UPDATE tokens SET last_used=?, last_from=? WHERE hash=?", (now, (ip or "")[:60], h))
        return {"id": None, "token_id": row[0], "username": f"token: {row[1]}", "role": row[2], "disabled": False, "token": True}

    # ---------------------------------------------------------------- invites (4.29)
    def new_invite(self, role: str, days: int, created_by: str | None, note: str = "") -> dict:
        """An invite link's secret, returned once; only its hash is kept."""
        if role not in INVITE_ROLES:
            raise ValueError("An invite is for a Viewer or an Editor. Make an Administrator by hand.")
        if days not in INVITE_DAYS:
            raise ValueError("Choose how long the link works: " + ", ".join(f"{d} day{'s' if d > 1 else ''}" for d in INVITE_DAYS) + ".")
        note = " ".join(str(note or "").split())[:60]
        tok = INVITE_PREFIX + pysecrets.token_urlsafe(24)
        iid = pysecrets.token_hex(6)
        now = time.time()
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                con.execute("DELETE FROM invites WHERE expires <= ?", (now,))
                # Review #1 (4.29): only once an Administrator account exists.
                # From setup (a setup code, no accounts yet), a link would make
                # a Viewer the first account, with no Administrator at all.
                if self._active_admins(con) < 1:
                    raise ValueError("Make your own Administrator account first (Setup \u203a Accounts & access).")
                if con.execute("SELECT count(*) FROM invites").fetchone()[0] >= INVITE_MAX:
                    raise ValueError(f"{INVITE_MAX} invites are waiting already. Cancel some first.")
                con.execute("INSERT INTO invites (hash, id, role, created, expires, created_by, note) VALUES (?,?,?,?,?,?,?)",
                            (hashlib.sha256(tok.encode()).hexdigest(), iid, role, now, now + days * 86400, created_by, note))
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise
        return {"token": tok, "id": iid, "role": role, "created": now, "expires": now + days * 86400, "note": note}

    def invites(self) -> list[dict]:
        """The invites still waiting (not used, not expired)."""
        now = time.time()
        with self.lock:
            rows = self.con.execute("SELECT i.id, i.role, i.created, i.expires, i.note, u.username FROM invites i "
                                    "LEFT JOIN users u ON u.id = i.created_by WHERE i.expires > ? ORDER BY i.created",
                                    (now,)).fetchall()
        return [{"id": r[0], "role": r[1], "created": r[2], "expires": r[3], "note": r[4] or "", "by": r[5] or ""} for r in rows]

    def cancel_invite(self, iid: str) -> bool:
        with self.lock:
            return self.con.execute("DELETE FROM invites WHERE id=?", (str(iid),)).rowcount > 0

    def _invite_row(self, con, token):
        if not isinstance(token, str) or not token.startswith(INVITE_PREFIX) or len(token) > 100:
            return None
        row = con.execute("SELECT hash, id, role, expires, created_by, note FROM invites WHERE hash=?",
                          (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
        if not row or row[3] <= time.time():
            return None
        by = row[4]
        if by is not None:
            # Made by an account that's since been removed, disabled or is no
            # longer an Administrator: no longer valid.
            who = con.execute("SELECT role, disabled FROM users WHERE id=?", (by,)).fetchone()
            if not who or who[0] != "admin" or who[1]:
                return None
        return row

    def invite_info(self, token) -> dict | None:
        """What an invite is for (role, until when), or None if it isn't valid."""
        with self.lock:
            row = self._invite_row(self.con, token)
        return {"role": row[2], "expires": row[3], "note": row[5] or ""} if row else None

    def accept_invite(self, token, username: str, password: str) -> dict:
        """Make the account an invite is for, and use the invite up, at once.
        Raises LookupError when the invite isn't valid (any more), ValueError
        with a message for the person otherwise."""
        username = str(username or "").strip().lower()
        if not re.fullmatch(USERNAME_RE, username):
            raise ValueError("Use 1-64 lowercase letters, numbers, dots, underscores or hyphens for the user name.")
        if not isinstance(password, str) or not 8 <= len(password) <= 256:
            raise ValueError("Passwords need 8-256 characters.")
        with self.lock:   # a cheap look first: no slow password hashing for a wrong link
            if self._invite_row(self.con, token) is None:
                raise LookupError("This invite link isn't valid any more.")
        new_hash = hash_password(password)                  # slow: outside the lock
        with self.lock:
            con = self.con
            con.execute("BEGIN IMMEDIATE")
            try:
                row = self._invite_row(con, token)          # again: used or canceled meanwhile?
                if row is None or self._active_admins(con) < 1:
                    raise LookupError("This invite link isn't valid any more.")
                if con.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                    raise ValueError("That user name is taken. Choose another.")
                if not con.execute("DELETE FROM invites WHERE hash=?", (row[0],)).rowcount:
                    raise LookupError("This invite link isn't valid any more.")
                uid = pysecrets.token_hex(8)
                con.execute("INSERT INTO users VALUES(?, ?, ?, ?, 0, ?)", (uid, username, new_hash, row[2], time.time()))
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise
        return self.user(uid)

    def end_session(self, token: str):
        with self.lock:
            self.con.execute("DELETE FROM sessions WHERE hash=?", (hashlib.sha256(token.encode()).hexdigest(),))

    def end_other_sessions(self, keep_token: str | None):
        """Sign out every device except the one making the change."""
        keep = hashlib.sha256(keep_token.encode()).hexdigest() if keep_token else None
        with self.lock:
            self.con.execute("DELETE FROM sessions WHERE hash IS NOT ?", (keep,))

    def end_all_sessions(self):
        with self.lock:
            self.con.execute("DELETE FROM sessions")

    def close(self):
        # 4.45.7: tell the threads that read settings to stop first; they
        # used to fail with "Cannot operate on a closed database"
        for stop in self.on_close:
            try:
                stop()
            except Exception:
                pass
        with self.lock:
            try:
                self.con.close()
            except Exception:
                pass
