"""4.45.18 repro: the network self-check (4.45.17) starts after two requests
to Trimlight's cloud in a row end in a network error. Only requests that
name a controller were reported to it. The request for the list of
controllers names none, and it's the one the app makes first and keeps
making when it starts with no network, so there the check never started.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import sys

fixed = "--fixed" in sys.argv
seen = []


def request(path, body):                      # api.py, in short: every request fails, as with no network
    dev = body.get("deviceId")
    if dev or fixed:                                                  # 4.45.18: reported either way
        seen.append(path)
    raise OSError("Network error calling " + path + ": timed out")


for _ in range(5):                            # the app starting up: it asks for the list, again and again
    try:
        request("/v1/oauth/resources/devices", {})
    except OSError:
        pass
print(f"OK: {len(seen)} failures reported, so the network check starts after the second" if len(seen) >= 2
      else "BUG: 5 requests failed and the network check heard of none of them")
