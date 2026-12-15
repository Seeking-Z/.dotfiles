#!/usr/bin/python3 -IB
"""Unprivileged preview and checked staging for the standalone network service."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1] / "system/sandbox"
sys.path[:0] = [str(ROOT), str(ROOT / "network")]
import deploy
import manager
import policy


def digest(data):
    return hashlib.sha256(data).hexdigest()


def preview(uid):
    print("仅预览，用户", uid, "出口池", policy.EXIT, "实验组池", policy.LAB)
    for path, data in deploy.contents(uid).items():
        print("+" if not path.exists() else "=" if path.read_bytes() == data else "~", path, digest(data))
    print("备份目录", deploy.BACKUP)
    if deploy.OLD_UNIT.exists():
        print("迁移旧服务，备份后停用并移除", deploy.OLD_UNIT, deploy.OLD_BASE)
    if deploy.OLD_SOCKET.exists():
        print("备份并移除旧套接字单元", deploy.OLD_SOCKET)
    print(deploy.contents(uid)[deploy.UNIT].decode())
    print("首次使用网络需管理员验证，服务持续运行至关机或手动停止")
    link = manager.link()
    if not link:
        raise ValueError("当前没有可确认的物理默认出口")
    print("物理出口", link[0], *link[1], "当前转发", manager.forwarding(link[0]).read_text().strip())
    print("示例为首个仅公网实例。出口存续时只启用对应接口转发，退出恢复。")
    print("iptables FORWARD 临时加入 sb-ext1 →", link[0], "和反向 ESTABLISHED,RELATED 例外，不修改 UFW 默认策略")
    example = policy.allocate(dict(name="preview", lan=False, online=True, group=[]), {})
    print(policy.rules({"preview": example}, link))
    print("回退命令 python3 scripts/install-sandbox-network.py restore")


def sudo(*args):
    return subprocess.check_output(["/usr/bin/sudo", "--", *args], text=True).strip()


def stage(action, uid):
    paths = (*deploy.ASSETS, "systemd/" + deploy.UNIT.name, "deploy.py")
    hashes = {name: digest((ROOT / name).read_bytes()) for name in paths}
    tmp = Path(sudo("/usr/bin/mktemp", "-d", "/run/dotfiles-stage.XXXXXXXXXX"))
    if tmp.parent != Path("/run") or not tmp.name.startswith("dotfiles-stage."):
        raise ValueError("暂存路径异常")
    try:
        for name, expected in hashes.items():
            sudo("/usr/bin/install", "-D", "-o", "root", "-g", "root", "-m", "0644", ROOT / name, tmp / name)
            if sudo("/usr/bin/sha256sum", tmp / name).split()[0] != expected:
                raise ValueError("暂存校验失败 " + name)
        print(sudo("/usr/bin/python3", "-IB", tmp / "deploy.py", action, str(uid)))
    finally:
        sudo("/usr/bin/rm", "-rf", "--", tmp)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=("preview", "check", "apply", "restore"), default="preview", nargs="?")
    action = p.parse_args().action
    uid = os.getuid()
    if uid == 0:
        sys.exit("请用普通用户运行安装器，禁止 sudo 执行仓库脚本")
    if action == "preview":
        preview(uid)
    elif action == "check":
        for path, data in deploy.contents(uid).items():
            if not path.is_file() or path.stat().st_uid or path.stat().st_mode & 0o022 or path.read_bytes() != data:
                sys.exit(f"FAIL {path}")
        state = subprocess.check_output(["systemctl", "show", "-p", "UnitFileState", "--value", deploy.UNIT.name],
                                        text=True).strip()
        if state != "static":
            sys.exit(f"FAIL {deploy.UNIT.name} 状态异常 {state}")
        if deploy.OLD_SOCKET.exists() or deploy.OLD_UNIT.exists() or deploy.OLD_BASE.exists():
            sys.exit("FAIL 旧版网络服务未移除")
        active = subprocess.check_output(["systemctl", "show", "-p", "ActiveState", "--value", deploy.UNIT.name],
                                         text=True).strip()
        if active == "active":
            if (not manager.SOCKET.is_socket() or manager.SOCKET.stat().st_uid != uid
                    or manager.SOCKET.stat().st_mode & 0o777 != 0o600):
                sys.exit("FAIL 网络服务套接字")
            print("PASS 服务已启动，本地接口身份与权限正确")
        elif active != "inactive" or manager.SOCKET.exists():
            sys.exit(f"FAIL 服务或本地接口状态异常 {active}")
        else:
            print("PASS 未授权，首次使用沙箱网络时验证")
    else:
        if action == "apply":
            preview(uid)
        stage(action, uid)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"FAIL {exc}")
