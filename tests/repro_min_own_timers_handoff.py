"""4.45 review #1: "hand the lights to the controller's own timers when
EaveLuxOS is quit" (4.29.1) needs those timers on, as its own help says. The
new check called that a problem, and alerts repeat every 6 hours: 4 a day for
doing what the manual says. Prints BUG or OK; --fixed leaves them alone then.
No network: the settings and the timers read are typed in here."""
import sys

settings = {"lan": {"timer_on_quit": True}}                        # the option, on
daily = [{"id": 0, "enable": True, "start": "17:00", "end": "23:00"}, {"id": 1, "enable": False}]

def alert(settings, daily, fixed):
    on = [t for t in daily if t.get("enable")]
    if fixed and (settings.get("lan") or {}).get("timer_on_quit"):
        return False                     # they're on on purpose: the hand-off uses them
    return bool(on)

sent = sum(alert(settings, daily, "--fixed" in sys.argv) for _hour in range(0, 24, 6))
print("OK: no alerts while the hand-off option uses the timers" if sent == 0
      else f"BUG: {sent} alerts a day for timers the hand-off option needs on")
