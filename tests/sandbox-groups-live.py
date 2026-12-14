"""Host opt-in. TCP traffic stays inside disposable Firejail instances."""
from contextlib import ExitStack
from pathlib import Path
import subprocess

sandbox = str(Path.home() / ".local/bin/scripts/sandbox")
code = """
import socket, sys
s = socket.socket()
s.bind(('', 17777))
s.listen()
print('ready', flush=True)
for line in sys.stdin:
    c = socket.socket()
    c.settimeout(.5)
    print(int(c.connect_ex((line.strip(), 17777)) == 0), flush=True)
    c.close()
"""
with ExitStack() as stack:
    peers = {}
    for name, groups in (("web", ("web",)), ("api", ("web", "db")), ("database", ("db",)),
                         ("other", ("separate",))):
        args = [sandbox, "--name", "test-" + name]
        for g in groups:
            args.extend(["--group", "test-" + g])
        p = stack.enter_context(subprocess.Popen([*args, "--", "python3", "-c", code],
                                text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE))
        stack.callback(p.stdin.close)
        assert p.stdout.readline().strip() == "ready"
        peers["test-" + name] = p, {"test-" + g for g in groups}
    lines = subprocess.check_output([sandbox, "--groups"], text=True).splitlines()
    print(*lines, sep="\n")
    count = 0
    for line in lines[1:]:
        group, subnet, members = line.split("\t")
        for member in members.split(", "):
            name, ip = member[:-1].split("(")
            if name not in peers:
                continue
            for sender, (peer, groups) in peers.items():
                if sender != name:
                    print(ip, file=peer.stdin, flush=True)
                    assert peer.stdout.readline().strip() == str(int(group in groups)), (sender, name, group)
                    count += 1
    assert count == 15
    print("PASS 4 个真实实例的 15 条直连路径")
