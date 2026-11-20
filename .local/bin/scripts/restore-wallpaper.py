#!/usr/bin/env python3
"""Restore Waypaper's saved wallpapers on connected Hyprland outputs only."""

import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys


def assignments(monitors, wallpapers, connected):
    """Expand All first; explicit output choices take precedence."""
    saved = dict(zip(monitors, wallpapers, strict=True))
    return {
        monitor: saved.get(monitor, saved.get("All"))
        for monitor in connected
        if saved.get(monitor, saved.get("All")) is not None
    }


def hypr_json(command):
    result = subprocess.run(
        ["hyprctl", command, "-j"],
        check=True, capture_output=True, text=True, timeout=5,
    )
    return json.loads(result.stdout)


def restore():
    # Reuse Waypaper 2.9's settings and backend options without saving config:
    # an unplugged monitor must retain its wallpaper assignment for next time.
    from waypaper.config import Config
    from waypaper.changer import change_with_linux_wallpaperengine, seek_and_destroy

    config = Config()
    config.read()
    config.read_state()
    if config.backend != "linux-wallpaperengine":
        subprocess.run(["waypaper", "--restore"], check=True, timeout=30)
        return

    connected = [m["name"] for m in hypr_json("monitors") if m["name"] != "FALLBACK"]
    selected = assignments(config.monitors, config.wallpapers, connected)
    for monitor, wallpaper in list(selected.items()):
        if not Path(wallpaper).is_file():
            print(f"{monitor}: wallpaper file missing: {wallpaper}", file=sys.stderr)
            del selected[monitor]
    if not selected:
        return

    if len(selected) == len(connected):
        seek_and_destroy("linux-wallpaperengine")
    else:
        # Waypaper stops the previous process even on a single-output change.
        # Keep a shared renderer alive if another output still needs its layer.
        renderers = {
            monitor: {layer["pid"] for level in data["levels"].values() for layer in level
                      if layer["namespace"] == "linux-wallpaperengine"}
            for monitor, data in hypr_json("layers").items()
        }
        protected = {pid for monitor in set(connected) - selected.keys()
                     for pid in renderers.get(monitor, ())}
        for monitor in list(selected):
            if protected.intersection(renderers.get(monitor, ())):
                print(f"{monitor}: retaining shared wallpaper renderer", file=sys.stderr)
                del selected[monitor]
    for monitor, wallpaper in selected.items():
        change_with_linux_wallpaperengine(wallpaper, config, monitor)


if __name__ == "__main__":
    lock_path = Path(os.environ["XDG_RUNTIME_DIR"]) / "waypaper-restore.lock"
    with lock_path.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        restore()
