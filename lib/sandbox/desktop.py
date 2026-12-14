"""Inner session. Runs entirely inside the sandbox, including application launch."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def run(*cmd):
    return subprocess.check_output(cmd, text=True, timeout=6, stderr=subprocess.PIPE).strip()


def ready(test, name):
    for _ in range(100):
        if sway.poll() is not None:
            raise RuntimeError("Sway 启动失败")
        try:
            if test():
                return
        except (OSError, subprocess.CalledProcessError):
            pass
        time.sleep(.08)
    raise RuntimeError(name + " 未就绪")


def start():
    opts = json.loads(sys.argv[1])
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    ready(lambda: list(runtime.glob("sway-ipc.*.sock")) and list(runtime.glob("wayland-[0-9]")), "Wayland")
    os.environ.update(SWAYSOCK=str(next(runtime.glob("sway-ipc.*.sock"))),
                      WAYLAND_DISPLAY=next(runtime.glob("wayland-[0-9]")).name, DISPLAY=":0")
    ready(lambda: run("swaymsg", "-t", "get_version"), "Sway IPC")
    ready(lambda: run("xprop", "-root", "_NET_SUPPORTED"), "Xwayland")
    subprocess.Popen(["fcitx5", "--disable=notifications,cloudpinyin"], stderr=subprocess.DEVNULL)
    ready(lambda: run("fcitx5-remote", "--check", "-m", "pinyin") == "pinyin", "Fcitx5")
    if opts["check"]:
        terminal = subprocess.Popen(["kitty", "-e", "sleep", "20"], stderr=subprocess.DEVNULL)
        ready(lambda: "kitty" in run("swaymsg", "-rt", "get_tree"), "Kitty")
        run("fcitx5-remote", "-o")
        ready(lambda: run("fcitx5-remote", "-n") == "pinyin", "拼音")
        run("fcitx5-remote", "-c")
        clip = subprocess.Popen(["wl-copy", "--foreground", "sandbox-check"], stderr=log)
        try:
            ready(lambda: run("wl-paste", "-n") == "sandbox-check", "内层剪贴板")
        finally:
            clip.terminate()
            clip.wait(timeout=3)
        terminal.terminate()
        terminal.wait(timeout=4)
        run("swaymsg", "workspace", "2")
        if not any(w["num"] == 2 and w["focused"] for w in json.loads(run("swaymsg", "-rt", "get_workspaces"))):
            raise RuntimeError("工作区切换失败")
        print("PASS Wayland、Xwayland、会话总线、拼音、剪贴板与窗口管理", flush=True)
        return 0
    if len(sys.argv) > 2:
        return subprocess.call(sys.argv[2:])
    return subprocess.call(["kitty"], stderr=log)


if __name__ == "__main__":
    os.environ.update(WLR_BACKENDS="wayland", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1",
                      LIBGL_ALWAYS_SOFTWARE="1", __EGL_VENDOR_LIBRARY_FILENAMES="/usr/share/glvnd/egl_vendor.d/50_mesa.json", QT_IM_MODULE="fcitx", XMODIFIERS="@im=fcitx",
                      GTK_IM_MODULE="fcitx", XDG_SESSION_TYPE="wayland", XDG_CURRENT_DESKTOP="sway")
    log = open("/tmp/display.log", "wb")
    sway = subprocess.Popen(["sway", "-c", "/desktop.conf"], stderr=log,
                            env=dict(os.environ, WAYLAND_DISPLAY="/weston"))
    try:
        sys.exit(start())
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(Path("/tmp/display.log").read_text(errors="replace")[-1000:], file=sys.stderr)
        sys.exit(f"FAIL {exc}")
    finally:
        sway.terminate()
        try:
            sway.wait(timeout=3)
        except subprocess.TimeoutExpired:
            sway.kill()
