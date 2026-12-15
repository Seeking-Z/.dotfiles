"""Single-writer broker. No caller-specified commands, paths, PIDs or interfaces."""
import fcntl
import json
import os
from pathlib import Path
import select
import signal
import socket
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import policy

RUN = Path("/run/sandbox-network")
STATE = RUN / "owned.json"
SOCKET = RUN / "control"
FAMILIES = ("inet", "bridge")
SYS = Path("/proc/sys/net")


def cmd(*args, data=None, fd=None, check=True):
    return subprocess.run(args, text=True, capture_output=True, input=data, check=check,
                          pass_fds=() if fd is None else (fd,), timeout=8).stdout


def physical():
    return {d.name for d in Path("/sys/class/net").iterdir() if (d / "device").exists()
            and (d / "type").read_text().strip() == "1" and not (d / "master").exists()}


def link():
    return policy.uplink(json.loads(cmd("ip", "-j", "-4", "route", "show", "table", "all")), physical())


def ns(fd, *args):
    return cmd("nsenter", f"--net=/proc/self/fd/{fd}", "--", *args, fd=fd)


def peer(conn, uid):
    pid, caller, _ = struct.unpack("3i", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    if caller != uid or pid <= 1:
        raise ValueError("调用身份无效")
    pidfd = os.pidfd_open(pid)
    try:
        p = Path(f"/proc/{pid}")
        status = dict(s.split(":", 1) for s in (p / "status").read_text().splitlines())
        if (int(status["NoNewPrivs"]) != 1 or int(status["CapEff"], 16) or
                (p / "ns/pid").samefile("/proc/self/ns/pid") or
                not (p / "ns/user").samefile("/proc/self/ns/user")):
            raise ValueError("需要独立 PID 空间和降权进程")
        net = os.open(p / "ns/net", os.O_RDONLY)
        try:
            owner = fcntl.ioctl(net, 0xb701)  # NS_GET_USERNS
            with open(owner, "rb", buffering=0):
                if (os.fstat(owner).st_ino != os.stat("/proc/self/ns/user").st_ino or
                        os.fstat(net).st_ino == os.stat("/proc/self/ns/net").st_ino or
                        select.select([pidfd], [], [], 0)[0]):
                    raise ValueError("网络空间无效")
            if [i["ifname"] for i in json.loads(ns(net, "ip", "-j", "link"))] != ["lo"]:
                raise ValueError("需要空网络空间")
            return pidfd, net
        except BaseException:
            os.close(net)
            raise
    except BaseException:
        os.close(pidfd)
        raise


def tables():
    return {f for f in FAMILIES if f"table {f} {policy.TABLE}" in
            cmd("nft", "list", "tables").splitlines()}


def firewall(active, uplink):
    delete = "".join(f"delete table {f} {policy.TABLE}\n" for f in tables())
    cmd("nft", "-f", "-", data=delete + policy.rules(active, uplink))


def forwarding(dev):
    return SYS / "ipv4/conf" / dev / "forwarding"


def exception(port, dev, add):
    for direction in (["-i", port, "-o", dev], ["-i", dev, "-o", port, "-m", "conntrack",
                                                "--ctstate", "ESTABLISHED,RELATED"]):
        args = ["FORWARD", *direction, "-m", "comment", "--comment", "sandbox-network", "-j", "ACCEPT"]
        if add:
            cmd("iptables", "-w", "3", "-I", *args)
        else:
            cmd("iptables", "-w", "3", "-D", *args, check=False)


def save(resources):
    temp = STATE.with_suffix(".new")
    temp.write_text(json.dumps(resources))
    temp.replace(STATE)


def delete(dev):
    path = Path("/sys/class/net") / dev
    try:
        if (path / "ifalias").read_text().strip() != policy.TABLE:
            raise RuntimeError("拒绝删除非托管设备 " + dev)
        cmd("ip", "link", "del", dev)
    except (FileNotFoundError, subprocess.CalledProcessError):
        # The kernel may have removed a veth with its peer namespace.
        if path.exists():
            raise


def cleanup():
    if not STATE.exists():
        return
    owned = json.loads(STATE.read_text())
    for dev in owned["ports"]:
        delete(dev)
        if dev.startswith("sb-ext"):
            exception(dev, owned["phy"], False)
    for br in owned["bridges"]:
        delete(br)
    if owned["restore"] and forwarding(owned["phy"]).exists():
        forwarding(owned["phy"]).write_text("0")
    for family in tables():
        cmd("nft", "delete", "table", family, policy.TABLE)
    STATE.unlink()


def resources(active, uplink, restore):
    groups = [g for item in active.values() for g in item["groups"].values()]
    ports = [g["dev"] for g in groups] + [i["exit"]["dev"] for i in active.values() if "exit" in i]
    return dict(ports=ports, bridges=sorted({g["bridge"] for g in groups}),
                phy=uplink[0] if uplink else None, restore=restore)


def attach(fd, port, name, prefix, master=None):
    dev = port["dev"]
    cmd("ip", "link", "add", dev, "type", "veth", "peer", "name", name,
        "netns", f"/proc/self/fd/{fd}", fd=fd)
    cmd("ip", "link", "set", dev, "alias", policy.TABLE)
    (SYS / "ipv6/conf" / dev / "disable_ipv6").write_text("1")
    if master:
        cmd("ip", "link", "set", dev, "master", master)
    else:
        cmd("ip", "addr", "add", port["gateway"] + "/30", "dev", dev)
        forwarding(dev).write_text("1")
    cmd("ip", "link", "set", dev, "up")
    ns(fd, "ip", "addr", "add", f"{port['addr']}/{prefix}", "dev", name)
    ns(fd, "ip", "link", "set", name, "up")


class Broker:
    def __init__(self):
        cleanup()
        if tables() or any(p.name.startswith(("sb-br", "sb-ext", "sb-p")) for p in Path("/sys/class/net").iterdir()):
            raise RuntimeError("沙箱专用资源名称冲突")
        self.active = {}
        self.watches = {}
        self.uplink = None
        self.restore = False

    def add(self, req, pidfd, fd):
        item = policy.allocate(req, self.active)
        current = link()
        if "exit" in item and not current:
            raise ValueError("没有可用物理出口")
        if self.uplink and current != self.uplink:
            raise ValueError("物理出口已变更")
        if "exit" in item and not self.uplink:
            self.uplink = current
            self.restore = forwarding(current[0]).read_text().strip() == "0"
        previous = resources(self.active, self.uplink, self.restore)
        self.active[item["name"]] = item
        state = resources(self.active, self.uplink, self.restore)
        save(state)
        try:
            firewall(self.active, self.uplink)
            ns(fd, "sysctl", "-qw", "net.ipv4.ip_forward=0", "net.ipv6.conf.all.disable_ipv6=1",
               "net.ipv6.conf.default.disable_ipv6=1", "net.ipv4.conf.all.arp_ignore=1",
               "net.ipv4.conf.all.rp_filter=1")
            for br in set(state["bridges"]) - set(previous["bridges"]):
                cmd("ip", "link", "add", br, "type", "bridge")
                cmd("ip", "link", "set", br, "alias", policy.TABLE)
                (SYS / "ipv6/conf" / br / "disable_ipv6").write_text("1")
                cmd("ip", "link", "set", br, "up")
            for i, group in enumerate(item["groups"].values()):
                attach(fd, group, f"lab{i}", 24, group["bridge"])
            if "exit" in item:
                port = item["exit"]
                attach(fd, port, "external", 30)
                dev = current[0]
                exception(port["dev"], dev, True)
                forwarding(dev).write_text("1")
                ns(fd, "ip", "route", "add", "default", "via", port["gateway"])
            self.watches[pidfd] = item["name"]
            return item
        except BaseException:
            self.remove(item["name"])
            raise

    def remove(self, name):
        print("释放网络", name, flush=True)
        item = self.active.pop(name)
        if "exit" in item:
            dev = item["exit"]["dev"]
            delete(dev)
            exception(dev, self.uplink[0], False)
        if not any("exit" in i for i in self.active.values()) and self.uplink:
            if self.restore and forwarding(self.uplink[0]).exists():
                forwarding(self.uplink[0]).write_text("0")
            self.restore = False
            self.uplink = None
        state = resources(self.active, self.uplink, self.restore)
        for group in item["groups"].values():
            delete(group["dev"])
            if group["bridge"] not in state["bridges"]:
                delete(group["bridge"])
        save(state)
        if self.active:
            firewall(self.active, self.uplink)
        else:
            cleanup()

    def handle(self, conn, uid):
        conn.settimeout(2)
        pidfd, net = peer(conn, uid)
        try:
            raw = conn.recv(2049)
            if len(raw) > 2048:
                raise ValueError("网络请求过长")
            try:
                req = json.loads(raw)
            except RecursionError as exc:
                raise ValueError("网络请求嵌套过深") from exc
            item = self.add(req, pidfd, net)
            conn.sendall(json.dumps(item).encode())
        finally:
            os.close(net)
            if pidfd not in self.watches:
                os.close(pidfd)

    def serve(self, uid, server):
        # Only poll the uplink while it is in use. Stay blocked when idle.
        while True:
            ready = select.select([*self.watches, server], [], [], 2 if self.active else None)[0]
            for fd in ready:
                if fd is server:
                    with server.accept()[0] as conn:
                        try:
                            self.handle(conn, uid)
                        except (OSError, ValueError, subprocess.SubprocessError) as e:
                            print("拒绝请求", e, getattr(e, "stderr", ""), file=sys.stderr, flush=True)
                            try:
                                conn.sendall(b'{"error":true}')
                            except OSError:
                                pass
                else:
                    self.remove(self.watches.pop(fd))
                    os.close(fd)
            if self.active:
                try:
                    current = link()
                except ValueError:
                    current = False
                if current is False or (self.uplink and current != self.uplink):
                    # Disconnect before reclassification. Never silently widen an existing lease.
                    raise RuntimeError("路由变更，断开实验网络，请重新启动实例")


def listener(uid):
    # The service exclusively owns its root-managed runtime directory.
    SOCKET.unlink(missing_ok=True)
    server = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    server.bind(str(SOCKET))
    SOCKET.chmod(0o600)
    server.listen(16)
    os.chown(SOCKET, uid, -1)
    return server


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) == 3 and sys.argv[2] == "clean":
        SOCKET.unlink(missing_ok=True)
        cleanup()
    else:
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        uid = int(sys.argv[1])
        notify = os.environ.pop("NOTIFY_SOCKET")
        broker = Broker()
        with listener(uid) as server:
            try:
                # systemctl start must wait for a usable control socket.
                with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as ready:
                    ready.sendto(b"READY=1", "\0" + notify[1:] if notify.startswith("@") else notify)
                broker.serve(uid, server)
            finally:
                SOCKET.unlink(missing_ok=True)
                cleanup()
