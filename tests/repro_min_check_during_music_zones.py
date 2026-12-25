"""4.45.34 repro (Chris's log, Dec 24, 3:57 PM, on 4.45.33): a Music zones
show started 5 seconds after "on". The on/off check asked the controller
anyway, got no answer (the show holds its one connection), set the home
network aside and sent "on" through Trimlight's cloud during the show.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
shows = {"music from this computer": False, "music zones": True}     # what was running at 3:57 PM
done = []


def show_running():
    if fixed:
        return any(shows.values())
    return shows["music from this computer"]         # 4.45.33 looked at this one only


def check():
    if show_running():
        return                                       # nothing asked, nothing sent
    answer = None if shows["music zones"] else 1     # the show has the connection: no answer
    if answer is None:
        done.extend(["home network set aside for 5 minutes", "'on' sent through Trimlight's cloud"])


check()
print(f"{'BUG' if done else 'OK'}: during a Music zones show the check did: {', '.join(done) or 'nothing'}")
