"""4.45.16 repro: a Viewer account is refused /api/presence ("Viewers can't
see who's home"), but the same was sent to it elsewhere: the settings (who
lives here, away mode and the day you're back) and the recent events
("Sam left."). Hiding it on the page isn't enough; the server has to leave
it out. Made-up household. Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
SETTINGS = {"effects": {"warm": {}}, "presence": {"people": ["Sam", "Alex"]}, "away": {"enabled": True, "until": "2027-01-05"}}
EVENTS = [{"msg": "Lights on (Warm)"}, {"msg": "Sam left.", "private": True}]


def get(path, role):
    if path == "/api/presence":
        return "403 Viewers can't see who's home." if role == "viewer" else {"home": ["Alex"]}
    out = SETTINGS if path == "/api/settings" else {"events": EVENTS}
    if fixed and role == "viewer":                                                   # 4.45.16
        out = {k: v for k, v in out.items() if k not in ("away", "presence")}
        if "events" in out:
            out = {"events": [e for e in out["events"] if not e.get("private")]}
    return out


seen = str(get("/api/settings", "viewer")) + str(get("/api/status", "viewer"))
leaks = [w for w in ("Sam", "Alex", "2027-01-05") if w in seen]
print("OK: a Viewer is sent nothing about who's home" if not leaks and str(get("/api/presence", "viewer")).startswith("403")
      else "BUG: /api/presence is refused, yet a Viewer is sent: " + ", ".join(leaks))
