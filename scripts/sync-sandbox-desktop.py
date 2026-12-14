#!/usr/bin/python3 -IB
"""Optional user-only Arch package cache for the software desktop."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

if os.getuid() == 0:
    raise SystemExit("请使用普通用户")
os.umask(0o077)
base = Path.home() / ".cache/dotfiles-sandbox"
base.mkdir(parents=True, exist_ok=True)
current = base / "gui"
packages = subprocess.check_output(["pacman", "-Sp", "--print-format", "%l %h", "weston", "sway"],
                                   text=True, timeout=30)
with tempfile.TemporaryDirectory(dir=base) as tmp:
    temp = Path(tmp)
    archive = temp / "package"
    for line in packages.splitlines():
        url, digest = line.split()
        subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                        "--max-time", "90", "-o", archive, url], check=True)
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise SystemExit("软件包摘要不符")
        subprocess.run(["bsdtar", "-C", temp, "-xf", archive, "usr"], check=True)
    for binary in ("weston", "sway", "swaymsg"):
        if not (temp / "usr/bin" / binary).is_file():
            raise SystemExit("缺少 " + binary)
    if current.exists():
        current.rename(temp / "previous")
    try:
        (temp / "usr").rename(current)
    except OSError:
        if (temp / "previous").exists():
            (temp / "previous").rename(current)
        raise
print("PASS", current)
