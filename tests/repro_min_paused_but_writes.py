"""4.45.24 repro: the backup timer is paused so that this app writes no
timers through Trimlight's cloud (each "can't read the controller", 12006,
came minutes after it did). One button still did: "Turn them off" set the
Trimlight app's daily timers through that cloud.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
PAUSED = True                      # eaveluxos/safety.py, since 4.3.9
cloud_timer_writes = []


def backup_timer_sync():
    if PAUSED:
        return "paused"
    cloud_timer_writes.append("calendar/save")
    return "written"


def turn_daily_timers_off(daily):
    """POST /api/safety/daily_off"""
    if fixed and PAUSED:
        return 409
    for t in daily:
        if t["enable"]:
            cloud_timer_writes.append(f"daily/save timer {t['id']}")
    return 200


backup_timer_sync()
code = turn_daily_timers_off([{"id": 0, "enable": True}, {"id": 1, "enable": True}])
print(f"{'BUG' if cloud_timer_writes else 'OK'}: paused, and the button was answered {code} with "
      f"{len(cloud_timer_writes)} timer writes through the cloud")
