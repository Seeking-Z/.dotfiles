"""User CLI, one lifetime lock per instance, no privileged code."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import resource
import secrets
import shutil
import signal
import subprocess
import sys
import tomllib
from contextlib import contextmanager

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import snapshot
import check
from environment import clean

BASE = Path(clean()["XDG_RUNTIME_DIR"]) / "dotfiles-sandbox"
PROFILE = snapshot.ROOT / ".config/firejail/sandbox.profile"


def parse(argv):
    p = argparse.ArgumentParser(prog="sandbox", allow_abbrev=False, description="隔离测试环境，默认离线",
                                epilog="用 -- 程序 参数… 直接执行命令。首次使用先运行 sandbox --sync-deps。")
    actions = p.add_mutually_exclusive_group()
    for flag, help_text in (("check", "实测隔离"), ("list", "列出实例"), ("groups", "列出网络组"),
                            ("sync-deps", "从本地插件仓库同步可信代码")):
        actions.add_argument("--" + flag, action="store_true", help=help_text)
    for flag, help_text in (("online", "公网"), ("lan", "物理局域网"), ("share", "文件交换"), ("gui", "Hyprland 桌面及 GPU 渲染")):
        p.add_argument("--" + flag, action="store_true", help=help_text)
    p.add_argument("--software", action="store_true", help="配合 --gui 使用 Weston/Sway 软件渲染，禁用 GPU")
    p.add_argument("--group", action="append", default=[], help="实验组，可重复")
    p.add_argument("--name", help="实例名")
    pos = argv.index("--") if "--" in argv else len(argv)
    opts = p.parse_args(argv[:pos])
    if opts.software and not opts.gui:
        p.error("--software 需要 --gui")
    opts.command = argv[pos+1:]
    if pos < len(argv) and (not opts.command or opts.check):
        p.error("-- 后需要程序，检查模式不接受程序")
    if (opts.list or opts.groups or opts.sync_deps) and (opts.name or opts.group or opts.command
            or opts.online or opts.lan or opts.gui or opts.share):
        p.error("管理命令不能组合启动参数")
    opts.group = list(dict.fromkeys(opts.group))
    if opts.name is None:
        opts.name = "box-" + secrets.token_hex(4)
    if not all(re.fullmatch("[a-z0-9_-]{1,32}", n) for n in [opts.name, *opts.group]):
        p.error("名称仅允许 1–32 个小写字母、数字、连字符或下划线")
    if len(opts.group) + int(opts.online or opts.lan) > 4:
        p.error("最多四个网络接口，启用外网出口时最多三个组")
    return opts


@contextmanager
def registry():
    BASE.mkdir(exist_ok=True, mode=0o700)
    if BASE.is_symlink() or BASE.stat().st_uid != os.getuid() or BASE.stat().st_mode & 0o077:
        raise ValueError("运行目录权限异常")
    with (BASE / ".lock").open("a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        # A killed scope cannot remove its keyboard registration on exit.
        for marker in BASE.glob("window-*"):
            pid = marker.name.removeprefix("window-")
            if pid.isdecimal() and not Path("/proc", pid).exists():
                marker.unlink(missing_ok=True)
        live = {}
        for work in BASE.glob("instance-*"):
            with (work / "lock").open("a") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    live[work.name[9:]] = work
                else:
                    shutil.rmtree(work)
        yield live


def network_label(opts):
    return "+".join(key.upper() for key in ("online", "lan") if opts[key]) or "OFFLINE"


def prompt_label(opts):
    parts = ["sandbox/" + opts["name"], network_label(opts)]
    if opts["group"]:
        parts.append("GROUP=" + ",".join(opts["group"]))
    parts.extend(key.upper() for key in ("share", "gui") if opts[key])
    if opts["gui"]:
        parts.append("SW" if opts["software"] else "GPU")
    return " ".join(parts)


def show(live, groups):
    print("GROUP\tSUBNET\tMEMBERS" if groups else "NAME\tNETWORK\tGROUPS\tGUI\tSHARE")
    if groups:
        from groups import membership
        return membership(live)
    for name, work in live.items():
        opts = json.loads((work / "request").read_text())
        print(name, network_label(opts), ",".join(opts["group"]) or "-", *("yes" if opts[k] else "no"
              for k in ("gui", "share")), sep="\t")


def run(opts):
    if os.getuid() == 0:
        raise ValueError("请使用普通用户")
    os.umask(0o077)
    with registry() as live:
        if opts.list or opts.groups:
            return show(live, opts.groups)
        if opts.sync_deps:
            if live:
                raise ValueError("请先关闭活动实例")
            snapshot.sync()
            print("PASS 本地依赖同步完成")
            return
        if opts.name in live:
            raise ValueError("实例重名 " + opts.name)
        work = BASE / ("instance-" + opts.name)
        work.mkdir()
        lock = (work / "lock").open("w")
        fcntl.flock(lock, fcntl.LOCK_EX)
        command = opts.command or ([] if opts.gui else ["/usr/bin/zsh"])
        request = dict(vars(opts), host=check.namespaces(), supervisor=os.getpid())
        del request["command"]
        (work / "request").write_text(json.dumps(request))
    try:
        if opts.online or opts.lan or opts.group:
            from network import authorize
            authorize(BASE)
        if opts.share and (opts.online or opts.lan or opts.group):
            print("WARN 共享目录中可读取的数据可通过授权网络传输", file=sys.stderr)
        snapshot.prepare(work, prompt_label(request))
        policy = tomllib.loads((snapshot.CONFIG / "config.toml").read_text())["gui" if opts.gui else "terminal"]
        if live:
            memory = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
            free = int(memory["MemAvailable"].split()[0]) // 1024
            if free < policy["memory_mib"] or os.getloadavg()[0] >= len(os.sched_getaffinity(0)):
                print(f"WARN 当前负载 {os.getloadavg()[0]:.1f}，可用内存 {free} MiB", file=sys.stderr)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        env = clean()
        if opts.gui:
            env["WAYLAND_DISPLAY"] = os.environ.get("WAYLAND_DISPLAY", "")
        env["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=" + env["XDG_RUNTIME_DIR"] + "/bus"
        cmd = ["systemd-run", "--quiet", "--user", "--scope", "-p", f"CPUQuota={policy['cpu']}%",
               "-p", f"MemoryMax={policy['memory_mib']}M", "-p", f"TasksMax={policy['tasks']}",
               "/usr/bin/python3", "-IB", HERE / "scope.py", json.dumps(policy), work, *command]
        with subprocess.Popen(cmd, cwd=snapshot.HOME, env=env) as proc:
            def stop(sig, frame):
                proc.terminate()
            for sig in (signal.SIGTERM, signal.SIGHUP):
                signal.signal(sig, stop)
            # The foreground terminal group forwards Ctrl-C to the interactive shell.
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            code = proc.wait()
            if opts.check and code:
                print("FAIL 隔离或运行检查未完成", file=sys.stderr)
            return code
    finally:
        with registry():
            shutil.rmtree(work)
            lock.close()


if __name__ == "__main__":
    try:
        sys.exit(run(parse(sys.argv[1:])))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f"FAIL {exc}")
