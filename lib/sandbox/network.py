"""The broker derives namespace and process lifetime from this socket's peer."""
import json
from pathlib import Path
import socket
import struct

SOCKET = "/run/dotfiles-sandbox/control"


def join(work, opts):
    req = {k: opts[k] for k in ("name", "online", "lan", "group")}
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
        client.settimeout(25)
        if not Path(SOCKET).is_socket():
            raise ValueError("网络服务未部署或不可用，拒绝降级启动")
        client.connect(SOCKET)
        _, uid, _ = struct.unpack("3i", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if uid != 0:
            raise ValueError("网络服务身份异常")
        client.sendall(json.dumps(req).encode())
        reply = json.loads(client.recv(8192))
    if any(reply.get(k) != v for k, v in req.items()):
        raise ValueError("网络请求被拒绝，请查看 dotfiles-sandbox.service 日志")
    opts["links"] = [f"lab{i}" for i in range(len(req["group"]))]
    if req["online"] or req["lan"]:
        opts["links"].append("external")
    if req["online"]:
        (work / "etc/resolv.conf").write_text("nameserver 223.5.5.5\nnameserver 119.29.29.29\n")
    (work / "lease.tmp").write_text(json.dumps(reply))
    (work / "lease.tmp").replace(work / "lease")
