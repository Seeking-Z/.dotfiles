"""Runs only in the disposable guest. Emulate both public and physical targets."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

assert Path("/proc/1/comm").read_text().strip() == "init" and Path("/sandbox").exists()
sys.path.insert(0, "/sandbox/network")
import manager as m

m.physical = lambda: {"wire"}
m.RUN.mkdir()
m.cmd("iptables", "-P", "FORWARD", "DROP")
for line in [
    "netns add outside", "link add wire type veth peer name router netns outside",
    "addr add 192.168.30.50/23 dev wire", "link set wire up",
    "-n outside link set lo up", "-n outside link set router up",
    "-n outside addr add 192.168.30.1/23 dev router",
    "-n outside addr add 223.5.5.5/32 dev lo",
    "route add default via 192.168.30.1", "link add docker0 type dummy",
    "addr add 172.17.0.1/16 dev docker0", "link set docker0 up",
]:
    subprocess.run(["ip", *line.split()], check=True)
listen = """
import socket
s=socket.socket()
s.bind(('', 8000))
s.listen()
print('ready', flush=True)
"""
server = subprocess.Popen(["ip", "netns", "exec", "outside", "python3", "-c",
                           listen + "\nwhile True: s.accept()[0].close()"], stdout=subprocess.PIPE)
assert server.stdout.readline().strip() == b"ready"
exec(listen)
broker = m.Broker()
print("VM network ready", m.link(), flush=True)
child = """
import socket, sys, json, os
s=socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
s.connect('/run/sandbox-network/control')
s.send(sys.argv[1].encode())
print(s.recv(4096).decode(), flush=True)
""" + listen + """
for dest in sys.stdin:
    c=socket.socket()
    c.settimeout(.45)
    print(int(c.connect_ex((dest.strip(), 8000)) == 0), flush=True)
    c.close()
"""


def launch(name, online, lan, *group):
    req = dict(name=name, online=online, lan=lan, group=group)
    p = subprocess.Popen(["unshare", "--net", "--pid", "--fork", "--kill-child", "setpriv",
                          "--reuid=1000", "--regid=1000", "--clear-groups", "--no-new-privs",
                          "python3", "-c", child, json.dumps(req)],
                         text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    item = json.loads(p.stdout.readline())
    assert p.stdout.readline().strip() == "ready", item
    print("VM joined", item, flush=True)
    return p, item


def connect(src, dest, ok):
    p, item = src
    print(dest, file=p.stdin, flush=True)
    assert p.stdout.readline().strip() == str(int(ok)), (item["name"], dest, ok)


listener = m.listener(1000)
assert m.SOCKET.stat().st_uid == 1000 and m.SOCKET.stat().st_mode & 0o777 == 0o600
pid = os.fork()
if not pid:
    try:
        broker.serve(1000, listener)
    finally:
        m.cleanup()
    sys.exit()
a = launch("web", True, False, "web")
b = launch("api", False, False, "web", "db")
c = launch("db", False, True, "db")
d = launch("other", True, True, "other")
for src in (a, b, c, d):
    connect(src, "223.5.5.5", src[1]["online"])
    connect(src, "192.168.30.1", src[1]["lan"])
    connect(src, "192.168.30.50", False)
    connect(src, "172.17.0.1", False)
    for dst in (a, b, c, d):
        if src == dst:
            continue
        for name, g in dst[1]["groups"].items():
            connect(src, g["addr"], name in src[1]["groups"])
print("PASS controlled TCP matrix", flush=True)
for p, _ in (a, b, c, d):
    child_pid = int(Path(f"/proc/{p.pid}/task/{p.pid}/children").read_text())
    os.kill(child_pid, 9)
    p.wait()
for i in range(250):
    if not m.STATE.exists():
        break
    time.sleep(.2)
if m.STATE.exists():
    print(m.STATE.read_text(), m.cmd("ip", "-br", "link"), flush=True)
    subprocess.run(["ps", "-ef"])
assert not m.STATE.exists() and not m.tables()
assert m.forwarding("wire").read_text().strip() == "0"
assert "sb-ext" not in m.cmd("iptables", "-S")
assert not any(p.name.startswith(("sb-ext", "sb-br", "sb-p")) for p in Path("/sys/class/net").iterdir())
listener.close()
time.sleep(11)
assert os.waitpid(pid, os.WNOHANG) == (0, 0)
again, _ = launch("again", False, False, "web")
again.stdin.close()
assert again.wait(timeout=10) == 0
for _ in range(100):
    if not m.STATE.exists():
        break
    time.sleep(.1)
assert not m.STATE.exists() and not m.tables()
os.kill(pid, 15)
os.waitpid(pid, 0)
print("PASS same manager after idle", flush=True)
# PID 1 here is the RAM-root test harness. Exercise real root file operations,
# substituting only the systemd control plane.
sys.path.insert(0, "/sandbox")
import deploy
deploy.BASE = Path("/opt/sandbox-network")
deploy.OLD_BASE = Path("/opt/dotfiles-sandbox")
actions = []
def systemctl(*args, **kwargs):
    actions.append(args)
    return subprocess.CompletedProcess(args, 1 if args[0].startswith("is-") else 0)
deploy.service = systemctl
deploy.deploy("apply", 1000)
first = (deploy.BACKUP / "latest").read_text()
deploy.deploy("apply", 1000)
assert (deploy.BACKUP / "latest").read_text() == first
assert all(p.stat().st_uid == 0 and p.read_bytes() == data for p, data in deploy.contents(1000).items())
deploy.deploy("restore", 1000)
assert not deploy.BASE.exists() and not deploy.UNIT.exists() and not deploy.OLD_SOCKET.exists()
assert not any(a[0] in ("enable", "start") for a in actions)
print("PASS sandbox-vm", flush=True)
