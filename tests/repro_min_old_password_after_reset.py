"""4.45.26 repro: checking a password takes about a tenth of a second and
is done without holding the accounts still. A sign-in begun with the old
password, and still being checked when an Administrator changed that
password, was given a session afterward. Prints BUG, or OK with --fixed.
Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
account = {"hash": "hash-of-old-password", "sessions": []}


def sign_in(password, admin_acts_meanwhile):
    seen = account["hash"]                         # 1. read the account
    ok = f"hash-of-{password}" == seen             # 2. the slow check, outside the lock
    admin_acts_meanwhile()                         #    ...during which the password is changed
    if ok and (not fixed or account["hash"] == seen):
        account["sessions"].append("session")      # 3. the session
        return 200
    return 403


def reset():
    account["hash"], account["sessions"] = "hash-of-new-password", []    # signs everyone out


code = sign_in("old-password", reset)
print(f"{'BUG' if account['sessions'] else 'OK'}: after the reset, the sign-in with the old password was answered {code} "
      f"and {len(account['sessions'])} session exists")
