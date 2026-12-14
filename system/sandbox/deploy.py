"""Run only from a verified root-owned staging directory."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

BASE = Path("/usr/local/lib/dotfiles-sandbox")
UNIT = Path("/etc/systemd/system/dotfiles-sandbox.service")
BACKUP = Path("/var/lib/dotfiles-sandbox")
ASSETS = ("network/manager.py", "network/policy.py", "firewall/guard.nft")
SOURCE = Path(__file__).resolve().parent


def contents(uid):
    files = {BASE / p: (SOURCE / p).read_bytes() for p in ASSETS}
    files[UNIT] = (SOURCE / "systemd" / UNIT.name).read_bytes().replace(b"@UID@", str(uid).encode())
    return files


def service(*args):
    return subprocess.run(["/usr/bin/systemctl", *args], check=True, timeout=45)


def switch(previous, active, enabled):
    if UNIT.exists():
        service("disable", "--now", UNIT.name)
    for path in (BASE, UNIT):
        saved = previous / path.name
        if path == BASE and path.exists():
            shutil.rmtree(path)
        elif path == UNIT:
            path.unlink(missing_ok=True)
        if saved.exists():
            if saved.is_dir():
                shutil.copytree(saved, path)
            else:
                shutil.copy2(saved, path)
    service("daemon-reload")
    if enabled:
        service("enable", UNIT.name)
    if active:
        service("start", UNIT.name)


def deploy(action, uid):
    if uid < 1000 or uid >= 65534:
        raise ValueError("无效用户")
    if BASE.is_symlink() or UNIT.is_symlink() or BACKUP.is_symlink():
        raise ValueError("系统目标为符号链接")
    if Path("/run/dotfiles-sandbox/owned.json").exists():
        raise ValueError("请先关闭网络实例")
    files = contents(uid)
    if action == "apply":
        if all(p.is_file() and p.read_bytes() == data and p.stat().st_uid == 0 and
               not p.stat().st_mode & 0o022 for p, data in files.items()):
            service("enable", "--now", UNIT.name)
            return
        if BASE.exists() and not (BASE / ".managed").is_file() or UNIT.exists() != BASE.exists():
            raise ValueError("系统目标有非托管内容，保留原件")
        BACKUP.mkdir(mode=0o700, exist_ok=True)
        import tempfile
        saved = Path(tempfile.mkdtemp(prefix="before-", dir=BACKUP))
        flags = [False, False]
        if UNIT.exists():
            shutil.copytree(BASE, saved / BASE.name)
            shutil.copy2(UNIT, saved / UNIT.name)
            flags = [subprocess.run(["systemctl", flag, "--quiet", UNIT.name]).returncode == 0
                     for flag in ("is-active", "is-enabled")]
        (saved / "state").write_text(json.dumps(flags))
        (BACKUP / "latest").write_text(saved.name)
        try:
            if UNIT.exists():
                service("stop", UNIT.name)
            for target, data in files.items():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                target.chmod(0o644)
            (BASE / ".managed").touch()
            service("daemon-reload")
            service("enable", "--now", UNIT.name)
            service("is-active", UNIT.name)
        except BaseException:
            switch(saved, *flags)
            raise
        print("备份", saved)
    elif action == "restore":
        saved = BACKUP / (BACKUP / "latest").read_text()
        if not (BASE / ".managed").is_file() or not all(
                p.is_file() and p.read_bytes() == data for p, data in files.items()):
            raise ValueError("已安装版本与当前版本有差异，拒绝覆盖")
        switch(saved, *json.loads((saved / "state").read_text()))
        (BACKUP / "latest").unlink()


if __name__ == "__main__":
    if os.geteuid() or SOURCE.stat().st_uid or SOURCE.stat().st_mode & 0o077:
        sys.exit("拒绝从非受保护暂存目录执行")
    deploy(sys.argv[1], int(sys.argv[2]))
