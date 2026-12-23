"""4.45.28 repro: a Viewer is sent nothing about who's home: not the
people, not the automations that start when someone arrives, not the
events. But while such an automation ran, its name and its pattern were
in the lights' status, which a Viewer is sent. Prints BUG, or OK with
--fixed. Nothing is contacted."""
import json
import sys

fixed = "--fixed" in sys.argv
status = {"target": {"on": True, "effect": "Welcome home \u00b7 Porch", "source": "Sam is home"},
          "flash": {"active": True, "label": "Sam is home", "private": True},
          "events": [{"msg": "Sam arrived."}]}


def viewer_view(out):
    out = {**out, "events": []}                                  # since 4.45.17
    if fixed and out["flash"].get("private"):
        out["flash"] = {**out["flash"], "label": "An automation"}
        out["target"] = {**out["target"], "effect": "An automation", "source": "An automation"}
    return out


sent = json.dumps(viewer_view(status))
told = [w for w in ("Sam", "Welcome home") if w in sent]
print(f"{'BUG' if told else 'OK'}: a Viewer was sent {told or 'nothing'} about who came home")
