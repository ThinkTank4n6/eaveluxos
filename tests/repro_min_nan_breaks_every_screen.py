"""4.45.23 repro: one request holding NaN (Python reads it as a number;
JSON has no such number) was saved, and the settings the app then sent to
its own page were no longer JSON, so no screen could load.
Prints BUG, or OK with --fixed. Nothing is contacted."""
import json
import sys

fixed = "--fixed" in sys.argv
saved = {"effects": {"warm_white": {"label": "Warm white", "brightness": 200}}}


def no_such_number(name):
    raise ValueError(name)


def post(body: str) -> int:
    """The app taking a settings request."""
    try:
        doc = json.loads(body, parse_constant=no_such_number) if fixed else json.loads(body)
    except ValueError:
        return 400
    saved.update(doc)
    return 200


def page_loads() -> bool:
    """The browser reading the settings back (it is strict, as JSON is)."""
    try:
        json.loads(json.dumps(saved), parse_constant=no_such_number)
        return True
    except ValueError:
        return False


code = post('{"effects": {"warm_white": {"label": "Warm white", "brightness": NaN}}}')
print(f"{'OK' if page_loads() else 'BUG'}: the request was answered {code}; "
      f"the page {'loads' if page_loads() else 'can no longer load its settings'}")
