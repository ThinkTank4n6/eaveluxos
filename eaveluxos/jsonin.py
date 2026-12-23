# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.23: JSON read from outside is strict about numbers.

Python reads NaN, Infinity and 1e999 as numbers; JSON has no such
numbers, and a browser refuses a document that contains one. A request (or
a backup file) with one was taken, saved, and from then on every screen
failed to load, because the settings the app sent back were no longer
JSON. Nothing in the app's own pages sends one; a program using the API or
a hand-edited file can.
"""
import json
import math


def _no_constant(name):
    raise ValueError(f"{name} isn't a number JSON can hold")


def _finite(text):
    v = float(text)
    if not math.isfinite(v):
        raise ValueError(f"{text} is too large a number")
    return v


def loads(raw):
    """json.loads, refusing NaN, Infinity and numbers too large to hold."""
    return json.loads(raw, parse_constant=_no_constant, parse_float=_finite)


def clean(obj):
    """obj with any NaN or infinity (already stored by an older version)
    replaced by None, so what is sent stays JSON."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    return obj
