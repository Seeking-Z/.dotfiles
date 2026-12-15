"""Run only from a verified root-owned staging directory."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

BASE = Path("/usr/local/lib/sandbox-network")
UNIT = Path("/etc/systemd/system/sandbox-network.service")
OLD_SOCKET = UNIT.with_suffix(".socket")
BACKUP = Path("/var/lib/sandbox-network")
OLD_BASE = BASE.with_name("dotfiles-sandbox")
OLD_UNIT = UNIT.with_name("dotfiles-sandbox.service")
RUN = Path("/run")
ASSETS = ("network/manager.py", "network/policy.py", "firewall/guard.nft")
SOURCE = Path(__file__).resolve().parent


def contents(uid):
    files = {BASE / p: (SOURCE / p).read_bytes() for p in ASSETS}
    files[UNIT] = (SOURCE / "systemd" / UNIT.name).read_bytes().replace(b"@UID@", str(uid).encode())
    return files


def service(*args, check=True):
    return subprocess.run(["/usr/bin/systemctl", *args], check=check, timeout=45)


def validate():
    if OLD_SOCKET.is_symlink() or (OLD_SOCKET.exists() and (
            not UNIT.is_file() or not OLD_SOCKET.is_file()
            or "Requires=sandbox-network.socket" not in UNIT.read_text().splitlines()
            or "ListenSequentialPacket=/run/sandbox-network/control" not in OLD_SOCKET.read_text().splitlines())):
        raise ValueError("保留非托管的同名套接字单元")
    for base, units in ((BASE, (UNIT,)), (OLD_BASE, (OLD_UNIT,))):
        if (RUN / base.name / "owned.json").exists():
            raise ValueError("请先关闭网络实例")
        if any(path.is_symlink() for path in (base, *units)):
            raise ValueError("系统目标为符号链接")
        if not base.exists() and not any(unit.exists() for unit in units):
            continue
        expected = {".managed", "network", "firewall", *ASSETS}
        if (not (base / ".managed").is_file() or not all(unit.is_file() for unit in units)
                or any(p.is_symlink() or str(p.relative_to(base)) not in expected for p in base.rglob("*"))):
            raise ValueError(f"系统目标有非托管内容，保留原件 {base}")
    if BASE.exists() and OLD_BASE.exists():
        raise ValueError("新旧部署同时存在，请先核实")


def save():
    saved = Path(tempfile.mkdtemp(prefix="before-", dir=BACKUP))
    flags = {}
    for base in (BASE, OLD_BASE):
        if base.exists():
            shutil.copytree(base, saved / base.name)
    for unit in (UNIT, OLD_SOCKET, OLD_UNIT):
        if unit.exists():
            shutil.copy2(unit, saved / unit.name)
            if unit != UNIT or not OLD_SOCKET.exists():
                active = service("is-active", "--quiet", unit.name, check=False).returncode == 0
                enabled = unit == OLD_UNIT and service("is-enabled", "--quiet", unit.name, check=False).returncode == 0
                flags[unit.name] = [active, enabled]
    (saved / "state").write_text(json.dumps(flags))
    return saved


def remove():
    if OLD_SOCKET.exists() and service("is-active", "--quiet", OLD_SOCKET.name, check=False).returncode == 0:
        service("stop", OLD_SOCKET.name)
    if UNIT.exists() and service("is-active", "--quiet", UNIT.name, check=False).returncode == 0:
        service("stop", UNIT.name)
    if OLD_UNIT.exists():
        service("disable", "--now", OLD_UNIT.name)
    for path in (BASE, OLD_BASE):
        if path.exists():
            shutil.rmtree(path)
    for unit in (UNIT, OLD_SOCKET, OLD_UNIT):
        unit.unlink(missing_ok=True)


def restore(saved):
    flags = json.loads((saved / "state").read_text())
    remove()
    for path in (BASE, OLD_BASE, UNIT, OLD_SOCKET, OLD_UNIT):
        src = saved / path.name
        if src.is_dir():
            shutil.copytree(src, path)
        elif src.is_file():
            shutil.copy2(src, path)
    service("daemon-reload")
    for unit, (active, enabled) in flags.items():
        if enabled:
            service("enable", unit)
        if active:
            service("start", unit)


def update(action, uid):
    validate()
    files = contents(uid)
    current = all(p.is_file() and p.read_bytes() == data and p.stat().st_uid == os.geteuid()
                  and not p.stat().st_mode & 0o022 for p, data in files.items())
    latest = BACKUP / "latest"
    if action == "restore":
        if not current:
            raise ValueError("已安装版本与当前版本有差异，拒绝覆盖")
        saved = BACKUP / latest.read_text()
        if saved.parent != BACKUP or not saved.name.startswith("before-"):
            raise ValueError("备份路径异常")
        rollback = save()
        try:
            restore(saved)
        except BaseException:
            restore(rollback)
            raise
        latest.unlink()
    elif action == "apply":
        if current:
            return
        saved = save()
        try:
            remove()
            for target, data in files.items():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                target.chmod(0o644)
            (BASE / ".managed").touch()
            service("daemon-reload")
            service("cat", "--quiet", UNIT.name)
            temp = latest.with_suffix(".new")
            temp.write_text(saved.name)
            temp.replace(latest)
        except BaseException:
            restore(saved)
            raise
        print("备份", saved)
    else:
        raise ValueError("操作无效")


def deploy(action, uid):
    if uid < 1000 or uid >= 65534:
        raise ValueError("无效用户")
    if BACKUP.is_symlink():
        raise ValueError("备份路径为符号链接")
    BACKUP.mkdir(mode=0o700, exist_ok=True)
    with (BACKUP / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        update(action, uid)


if __name__ == "__main__":
    if os.geteuid() or SOURCE.stat().st_uid or SOURCE.stat().st_mode & 0o077:
        sys.exit("拒绝从非受保护暂存目录执行")
    deploy(sys.argv[1], int(sys.argv[2]))
