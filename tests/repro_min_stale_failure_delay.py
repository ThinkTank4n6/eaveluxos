"""4.45.19 repro: you press a button while the scheduler's own send is
failing (Trimlight's cloud timing out). The button clears the wait before
the next try. Then the failing send, which your choice has already
replaced, finishes and sets the wait again: your choice sits for 30
seconds or more behind a send that no longer matters.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
state = {"wish": 0, "next_try": 0.0, "fails": 0}
NOW = 1000.0


def press_a_button():                       # Controller._kick
    state.update(wish=state["wish"] + 1, next_try=0.0, fails=0)


def a_send_fails(wish_when_it_began):       # the end of Controller.tick, in short
    if fixed and state["wish"] != wish_when_it_began:           # 4.45.19: a newer wish: don't wait
        return
    state["fails"] += 1
    state["next_try"] = NOW + min(300, 30 * 2 ** (state["fails"] - 1))


began = state["wish"]                       # the schedule's send goes out and hangs on a timeout...
press_a_button()                            # ...you choose a pattern meanwhile...
a_send_fails(began)                         # ...and the old send gives up
wait = max(0, state["next_try"] - NOW)
print("OK: the button's choice is sent on the next pass, with no wait" if wait == 0
      else f"BUG: the button's choice waits {wait:.0f} seconds behind a send it had replaced")
