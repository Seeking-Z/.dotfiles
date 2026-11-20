"""Render pacman hooks as the installing user, then publish changed files atomically."""

import fcntl
import os
from pathlib import Path
import pwd
import re
import shlex
import stat
import subprocess
import sys
import tempfile


SOURCE = Path(__file__).resolve().parents[1] / "system/pacman.d/hooks"
DESTINATION = Path("/etc/pacman.d/hooks")
PLACEHOLDER = re.compile(r"__[A-Z][A-Z0-9_]*__")


def render(template, user, home):
    values = {"__USER__": user, "__HOME__": str(home)}

    def substitute(match):
        token = match.group()
        if token not in values:
            raise ValueError(f"{template}: unknown placeholder {token}")
        value = values[token]
        if "\n" in value or "\r" in value:
            raise ValueError(f"{template}: newline in {token}")
        return shlex.quote(value)

    content = PLACEHOLDER.sub(substitute, template.read_text(encoding="utf-8"))
    if not content.strip():
        raise ValueError(f"{template}: empty hook")
    return content.encode("utf-8")


def installed_content(target):
    try:
        mode = target.lstat().st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        raise ValueError(f"Expected a regular hook file: {target}")
    return target.read_bytes()


def publish(target, content):
    if not content.strip():
        raise ValueError(f"Empty hook: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        previous = installed_content(target)
        if previous == content:
            return
        with tempfile.TemporaryDirectory(prefix=".dotfiles-hook-", dir=target.parent) as tmp:
            work = Path(tmp)
            staged = work / "new"
            with staged.open("xb") as stream:
                stream.write(content)
                stream.flush()
                os.fchmod(stream.fileno(), 0o644)
                os.fsync(stream.fileno())
            if previous is not None:
                # Publish a complete independent backup without replacing an older one.
                saved = work / "old"
                subprocess.run(["cp", "--preserve=all", "--", target, saved], check=True)
                suffix = work.name.removeprefix(".dotfiles-hook-")
                backup = target.with_name(f"{target.name}.bak.{suffix}")
                os.link(saved, backup)
                print(f"Backup: {backup}", flush=True)
            os.replace(staged, target)
            print(f"Installed: {target}")
    finally:
        os.close(fd)


def main(args):
    if args:
        if len(args) != 2 or args[0] != "--publish":
            raise ValueError("Expected --publish BASENAME.hook")
        name = args[1]
        if Path(name).name != name or not name.endswith(".hook"):
            raise ValueError(f"Invalid hook name: {name}")
        publish(DESTINATION / name, sys.stdin.buffer.read())
        return

    user = pwd.getpwuid(os.getuid()).pw_name
    templates = sorted(path for path in SOURCE.iterdir() if path.suffix == ".hook")
    if not templates:
        raise ValueError(f"No hook templates in {SOURCE}")
    for template in templates:
        content = render(template, user, Path.home())
        target = DESTINATION / template.name
        try:
            if installed_content(target) == content:
                print(f"Already installed: {target}")
                continue
        except PermissionError:
            pass  # The privileged publisher repeats the comparison under its lock.
        subprocess.run(["sudo", "--", sys.executable, "-I", __file__, "--publish", template.name],
                       input=content, check=True)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Pacman hook deployment failed: {error}")
