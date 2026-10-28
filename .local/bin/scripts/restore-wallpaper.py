#!/usr/bin/env python3
"""Restore Waypaper's saved wallpapers on connected Hyprland outputs only."""

import fcntl
import json
import os
from pathlib import Path
import subprocess


def assignments(monitors, wallpapers, connected):
    """Expand All first; explicit output choices take precedence."""
    saved = dict(zip(monitors, wallpapers, strict=True))
    return {
        monitor: saved.get(monitor, saved.get("All"))
        for monitor in connected
        if saved.get(monitor, saved.get("All")) is not None
    }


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

    result = subprocess.run(
        ["hyprctl", "monitors", "-j"],
        check=True, capture_output=True, text=True, timeout=5,
    )
    connected = [m["name"] for m in json.loads(result.stdout) if m["name"] != "FALLBACK"]
    selected = assignments(config.monitors, config.wallpapers, connected)
    if not selected:
        return
    for wallpaper in selected.values():
        if not Path(wallpaper).is_file():
            raise FileNotFoundError(wallpaper)

    # Clear old shared/multi-output instances before starting one per output.
    # Otherwise a per-output restore can leave an old surface underneath it.
    seek_and_destroy("linux-wallpaperengine")
    for monitor, wallpaper in selected.items():
        change_with_linux_wallpaperengine(wallpaper, config, monitor)


if __name__ == "__main__":
    lock_path = Path(os.environ["XDG_RUNTIME_DIR"]) / "waypaper-restore.lock"
    with lock_path.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        restore()
