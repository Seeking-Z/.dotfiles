"""Swap the focused window with the adjacent container in a given direction."""
import json
import subprocess
import sys


def focused(node):
    if node["focused"]:
        return node["id"] if node["type"] in ("con", "floating_con") else None
    for child in node["nodes"] + node["floating_nodes"]:
        found = focused(child)
        if found is not None:
            return found


def active():
    return focused(json.loads(subprocess.check_output(["swaymsg", "-rt", "get_tree"])))


direction = sys.argv[1]
if direction not in {"left", "right", "up", "down"}:
    sys.exit(2)
original = active()
if original is not None:
    subprocess.run(["swaymsg", "-q", "focus", direction], check=True)
    target = active()
    if target is not None and target != original:
        subprocess.run(["swaymsg", "-q", f"swap container with con_id {original}; [con_id={original}] focus"],
                       check=True)
