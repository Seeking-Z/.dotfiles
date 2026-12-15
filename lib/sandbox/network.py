"""The broker derives namespace and process lifetime from this socket's peer."""
import fcntl
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys

SOCKET = "/run/sandbox-network/control"
LEGACY_SOCKET = "/run/dotfiles-sandbox/control"
UNIT = Path("/etc/systemd/system/sandbox-network.socket")


def endpoint():
    return SOCKET if UNIT.exists() else LEGACY_SOCKET


def authorize(base):
    # Serialize the first prompt without holding the instance registry lock.
    with (base / ".network-auth").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if Path(endpoint()).is_socket():
            return
        if not UNIT.is_file():
            raise ValueError("沙箱网络服务未部署")
        print("本次开机首次使用沙箱网络，请验证管理员身份。", file=sys.stderr)
        if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"):
            auth = ["/usr/bin/pkexec", "--disable-internal-agent"]
        else:
            auth = ["/usr/bin/sudo", "-k", "--"]
        result = subprocess.run([*auth, "/usr/bin/systemctl", "start", UNIT.name], timeout=120)
        if result.returncode or not Path(SOCKET).is_socket():
            raise ValueError("沙箱网络未获授权或启动失败，已取消本次启动")


def join(work, opts):
    req = {k: opts[k] for k in ("name", "online", "lan", "group")}
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
        client.settimeout(25)
        # The previous deployment may still be in use before upgrade or after restore.
        path = endpoint()
        if not Path(path).is_socket():
            raise ValueError("网络服务未部署或不可用，拒绝降级启动")
        client.connect(path)
        _, uid, _ = struct.unpack("3i", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if uid != 0:
            raise ValueError("网络服务身份异常")
        client.sendall(json.dumps(req).encode())
        reply = json.loads(client.recv(8192))
    if any(reply.get(k) != v for k, v in req.items()):
        raise ValueError("网络请求被拒绝，请查看 sandbox-network.service 日志")
    opts["links"] = [f"lab{i}" for i in range(len(req["group"]))]
    if req["online"] or req["lan"]:
        opts["links"].append("external")
    if req["online"]:
        (work / "etc/resolv.conf").write_text("nameserver 223.5.5.5\nnameserver 119.29.29.29\n")
    (work / "lease.tmp").write_text(json.dumps(reply))
    (work / "lease.tmp").replace(work / "lease")
