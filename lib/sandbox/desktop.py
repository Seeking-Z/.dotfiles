"""All desktop applications and launch requests execute inside Firejail."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ACTIONS = {"terminal": ["kitty"], "files": ["dolphin"], "menu": ["rofi", "-show", "drun"]}


def run(*cmd):
    return subprocess.check_output(cmd, text=True, timeout=6, stderr=subprocess.PIPE).strip()


def ready(test, name):
    for _ in range(100):
        if sway and sway.poll() is not None:
            raise RuntimeError("Sway 启动失败")
        try:
            if test():
                return
        except (OSError, subprocess.CalledProcessError):
            pass
        time.sleep(.08)
    raise RuntimeError(name + " 未就绪")


def start_sway():
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    ready(lambda: list(runtime.glob("sway-ipc.*.sock")) and list(runtime.glob("wayland-[0-9]")), "Wayland")
    os.environ.update(SWAYSOCK=str(next(runtime.glob("sway-ipc.*.sock"))),
                      WAYLAND_DISPLAY=next(runtime.glob("wayland-[0-9]")).name, DISPLAY=":0")
    ready(lambda: run("swaymsg", "-t", "get_version"), "Sway IPC")


def check_session(opts):
    args = ["kitty", "--debug-rendering", "-e", "sleep", "25"]
    terminal = subprocess.Popen(args, stdout=log, stderr=log)
    try:
        if sway:
            ready(lambda: "kitty" in run("swaymsg", "-rt", "get_tree"), "Kitty")
        else:
            events = Path("/desktop-events")
            ready(lambda: "kitty-ok" in events.read_text().splitlines(), "Hyprland 下的 Kitty")
            if "workspace-ok" not in events.read_text().splitlines():
                raise RuntimeError("Hyprland 工作区切换失败")
            node = "/dev/dri/" + opts["render"]
            ready(lambda: any(str(f.readlink()) == node for f in Path(f"/proc/{terminal.pid}/fd").iterdir()),
                  "Kitty GPU 渲染节点")
            print("PASS Hyprland 工作区、Kitty GPU", node, flush=True)
        run("fcitx5-remote", "-o")
        ready(lambda: run("fcitx5-remote", "-n") == "pinyin", "拼音")
        run("fcitx5-remote", "-c")
        clip = subprocess.Popen(["wl-copy", "--foreground", "sandbox-check"], stderr=log)
        try:
            ready(lambda: run("wl-paste", "-n") == "sandbox-check", "内层剪贴板")
        finally:
            clip.terminate()
            clip.wait(timeout=3)
    finally:
        terminal.terminate()
        terminal.wait(timeout=4)
    if sway:
        run("swaymsg", "workspace", "2")
        if not any(w["num"] == 2 and w["focused"] for w in json.loads(run("swaymsg", "-rt", "get_workspaces"))):
            raise RuntimeError("工作区切换失败")
    print("PASS Wayland、Xwayland、会话总线、拼音、剪贴板与窗口管理", flush=True)


def start(opts):
    if sway:
        start_sway()
    ready(lambda: run("xprop", "-root", "_NET_SUPPORTED"), "Xwayland")
    subprocess.Popen(["fcitx5", "--disable=notifications,cloudpinyin"], stderr=log)
    ready(lambda: run("fcitx5-remote", "--check", "-m", "pinyin") == "pinyin", "Fcitx5")
    if opts["check"]:
        check_session(opts)
        return 0
    initial = subprocess.Popen(sys.argv[2:] or ACTIONS["terminal"], stderr=None if sys.argv[2:] else log)
    if sway:
        return initial.wait()
    children = []
    with open("/desktop-events") as events:
        while initial.poll() is None:
            for action in events:
                command = ACTIONS.get(action.strip())
                if command:
                    children.append(subprocess.Popen(command, stdin=subprocess.DEVNULL, stderr=log))
            children = [child for child in children if child.poll() is None]
            time.sleep(.08)
    return initial.returncode


if __name__ == "__main__":
    opts = json.loads(sys.argv[1])
    os.environ.update(QT_IM_MODULE="fcitx", XMODIFIERS="@im=fcitx",
                      GTK_IM_MODULE="fcitx", XDG_SESSION_TYPE="wayland")
    log = open("/tmp/display.log", "wb")
    sway = None
    if opts["software"]:
        os.environ.update(WLR_BACKENDS="wayland", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1",
                          LIBGL_ALWAYS_SOFTWARE="1", XDG_CURRENT_DESKTOP="sway",
                          __EGL_VENDOR_LIBRARY_FILENAMES="/usr/share/glvnd/egl_vendor.d/50_mesa.json")
        sway = subprocess.Popen(["sway", "-c", "/desktop.conf"], stderr=log,
                                env=dict(os.environ, WAYLAND_DISPLAY="/weston"))
    try:
        sys.exit(start(opts))
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(Path("/tmp/display.log").read_text(errors="replace")[-1300:], file=sys.stderr)
        sys.exit(f"FAIL {exc}")
    finally:
        if sway:
            sway.terminate()
            try:
                sway.wait(timeout=3)
            except subprocess.TimeoutExpired:
                sway.kill()
                sway.wait()
