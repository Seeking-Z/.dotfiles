"""Last gate, executed by isolated Python before any user-supplied command."""
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys
import tempfile


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def namespaces():
    return {name: os.stat("/proc/self/ns/" + name).st_ino for name in
            ("pid", "net", "mnt", "ipc", "user", "uts")}


def limits(policy):
    group = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("::")[1].lstrip("/")
    quota, period = (group / "cpu.max").read_text().split()
    require(int(quota) * 100 == policy["cpu"] * int(period), "CPUQuota")
    require(int((group / "memory.max").read_text()) == policy["memory_mib"] << 20, "MemoryMax")
    require(int((group / "pids.max").read_text()) == policy["tasks"], "TasksMax")


def baseline(opts):
    home = Path.home()
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines())
    for key in ("CapEff", "CapPrm", "CapBnd", "CapAmb", "CapInh"):
        require(int(status[key], 16) == 0, key)
    require(int(status["NoNewPrivs"]) == 1 and int(status["Seccomp"]) == 2, "seccomp/nonewprivs")
    require(resource.getrlimit(resource.RLIMIT_CORE) == (0, 0), "core")
    for name, inode in namespaces().items():
        require(inode != opts["host"][name], "未隔离 " + name)
    for process in Path("/proc").glob("[0-9]*"):
        try:
            require((process / "root").samefile("/"), "可访问外层进程文件系统")
        except (PermissionError, FileNotFoundError):
            pass
    if opts["gui"] and not opts["software"]:
        node = Path("/dev/dri") / opts["render"]
        require(node.is_char_device() and list(node.parent.iterdir()) == [node], "GPU 节点异常")
        require(os.statvfs("/sys").f_flag & os.ST_RDONLY and not Path("/sys/kernel").exists(),
                "GPU 元数据挂载异常")
        require(os.statvfs("/desktop-events").f_flag & os.ST_RDONLY, "桌面请求通道可写")
    else:
        require(not os.path.lexists("/dev/dri") and not os.path.lexists("/sys"), "意外 GPU 权限")
    for path in ("/run/dbus", "/parent", Path(os.environ["XDG_RUNTIME_DIR"]) / "hypr",
                 "/dev/input", "/dev/snd", "/dev/video0", "/mnt", "/media", home / ".ssh", home / ".codex", home / ".dotfiles/.git"):
        require(not os.path.lexists(path), f"发现外部资源 {path}")
    require(os.statvfs(home / ".dotfiles").f_flag & os.ST_RDONLY, "快照可写")
    require(not any("PROXY" in k.upper() or k in ("SSH_AUTH_SOCK", "TMUX") for k in os.environ), "环境泄露")
    require((home / "Sandbox").exists() == opts["share"], "文件交换权限")
    if opts["share"]:
        for name, readonly in (("input", True), ("output", False)):
            path = home / "Sandbox" / name
            require(bool(os.statvfs(path).f_flag & os.ST_RDONLY) == readonly, str(path))
            require([path.stat().st_dev, path.stat().st_ino] == opts["inodes"][name], "交换目录已替换")
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            for name in ("input", "output"):
                require(not line.split()[4].startswith(str(home / "Sandbox" / name) + "/"),
                        "交换目录包含额外挂载")
        if opts["check"]:
            with tempfile.TemporaryFile(dir=home / "Sandbox/output") as probe:
                probe.write(b"ok")
            print("PASS 输入只读、输出可写、目录身份", flush=True)
    links = {name for _, name in socket.if_nameindex()}
    require(links == {"lo", *opts["links"]}, f"网络接口不符 {links}")
    require(Path("/proc/sys/net/ipv4/ip_forward").read_text().strip() == "0", "内核转发")
    if opts["links"]:
        require(Path("/proc/sys/net/ipv6/conf/all/disable_ipv6").read_text().strip() == "1", "IPv6")
    if not opts["online"]:
        require(not Path("/etc/resolv.conf").read_text(), "意外的 DNS 出口")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))


def check_tools():
    for cmd in (["zsh", "-ic", "(( $+functions[ff] && $+functions[ft] )) && command -v fzf"],
                ["tmux", "-L", "check", "new-session", "-d", ";", "show", "-gv", "prefix"],
                ["nvim", "--headless", "+lua assert(package.loaded.lazy and vim.v.errmsg == '')", "+qa"]):
        result = subprocess.run(cmd, timeout=15, capture_output=True, text=True)
        if cmd[0] == "tmux":
            subprocess.run(["tmux", "-L", "check", "kill-server"], timeout=5, check=True)
        require(result.returncode == 0 and not result.stderr.strip()
                and (cmd[0] != "tmux" or result.stdout.strip() == "C-a"),
                f"{cmd[0]} {result.stderr[:500]}")
        print("PASS", cmd[0], flush=True)


def main():
    opts = json.loads(sys.argv[1])
    baseline(opts)
    if opts["check"]:
        if opts["links"]:
            print("PASS 网络接口、禁用转发与 IPv6", flush=True)
        print("PASS 命名空间、设备、文件边界、回环、权限与资源限制", flush=True)
        if opts["online"]:
            # Only an explicit online self-test makes this external connection.
            subprocess.run(["python3", "-IB", "-c",
                            "import socket; socket.create_connection(('www.baidu.com',443),5).close()"],
                           timeout=15, check=True)
            print("PASS 公网 DNS 与 TCP www.baidu.com:443", flush=True)
        else:
            print("SKIP 未授权公网，不发起外部探测", flush=True)
        check_tools()
    if opts["gui"]:
        os.execv("/usr/bin/dbus-run-session", ["dbus-run-session", "--config-file=/session.conf", "--", "python3", "-IB",
                                              "/desktop.py", *sys.argv[1:]])
    if not opts["check"]:
        os.execvp(sys.argv[2], sys.argv[2:])


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"FAIL {exc}")
