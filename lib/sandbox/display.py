"""Isolate the compositor that connects to the outer Wayland display."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import time

from environment import clean
import gpu
from snapshot import CACHE, CONFIG, ROOT

GUI = CACHE / "gui"


def software(args, env):
    if GUI.is_dir():
        args.extend(["--ro-bind", GUI, "/opt/gui"])
        backend = next((GUI / "lib").glob("libweston-*/wayland-backend.so"))
        env.update(PATH="/opt/gui/bin:/usr/bin", LD_LIBRARY_PATH="/opt/gui/lib:/opt/gui/lib/weston",
                   WESTON_DATA_DIR="/opt/gui/share",
                   WESTON_MODULE_MAP=f"wayland-backend.so=/opt/gui/{backend.relative_to(GUI)};"
                                     "kiosk-shell.so=/opt/gui/lib/weston/kiosk-shell.so")
    return ["weston", "--no-config", f"--log={env['XDG_RUNTIME_DIR']}/weston.log",
            "--backend=wayland", "--renderer=pixman", "--socket=inside", "--shell=kiosk",
            "--width=1280", "--height=800", "--idle-time=0"]


def accelerated(work, args, env, check):
    name = gpu.prepare(work)
    (work / "render").write_text(name)
    # FamilyWild matches both private hostnames. The cookie is unique to this instance.
    fields = (b"", b"0", b"MIT-MAGIC-COOKIE-1", os.urandom(16))
    (work / "Xauthority").write_bytes(b"\xff\xff" + b"".join(
        len(field).to_bytes(2, "big") + field for field in fields))
    (work / "x11").mkdir()
    (work / "display/events").touch()
    args += gpu.mounts(work, name)
    args += ["--bind", work / "x11", "/tmp/.X11-unix", "--ro-bind", "/etc/fonts", "/etc/fonts",
             "--ro-bind", work / "Xauthority", "/Xauthority",
             "--ro-bind", CONFIG / "desktop/Xwayland", "/tools/Xwayland",
             "--ro-bind", ROOT / ".config/hypr/modules/look_and_feel.lua", "/appearance.lua",
             "--ro-bind", CONFIG / "desktop/hyprland.lua", "/desktop.lua"]
    env.update(PATH="/tools:/usr/bin", XAUTHORITY="/Xauthority",
               __EGL_VENDOR_LIBRARY_FILENAMES=gpu.MESA, HYPRLAND_NO_SD_NOTIFY="1",
               SANDBOX_CHECK=str(int(check)), GSETTINGS_BACKEND="memory")
    return ["start-hyprland", "--", "--config", "/desktop.lua"]


def check_hyprland(private):
    # The watchdog owns PID 1. Authenticate the actual compositor behind its
    # private control socket. Use a directory FD for long instance paths.
    control, = (private / "hypr").glob("*/.socket.sock")
    directory = os.open(control.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(3)
            client.connect(f"/proc/self/fd/{directory}/.socket.sock")
            pid, uid, _ = struct.unpack("3i", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != os.getuid() or Path(f"/proc/{pid}/comm").read_text().strip() != "Hyprland":
                raise RuntimeError("无法确认嵌套 Hyprland 窗口身份")
            client.sendall(b"j/configerrors")
            errors = [msg for msg in json.loads(client.recv(65536)) if msg.strip()]
            if errors:
                raise RuntimeError("Hyprland 配置错误 " + " ".join(errors))
            return pid
    finally:
        os.close(directory)


def wait_until_ready(work, proc, soft):
    private = work / "display"
    for _ in range(160):
        if proc.poll() is not None:
            break
        if soft:
            if (private / "inside").is_socket():
                return
        elif ("ready" in (private / "events").read_text().splitlines() and
              (work / "x11/X0").is_socket()):
            sockets = [p for p in private.glob("wayland-*") if p.is_socket()]
            if len(sockets) == 1:
                (work / "wayland").write_text(sockets[0].name)
                return
        time.sleep(.05)
    detail = (work / "display.log").read_text(errors="replace")[-600:]
    raise RuntimeError(f"嵌套桌面未启动 {detail}")


@contextmanager
def display(work, opts):
    session = Path(clean()["XDG_RUNTIME_DIR"])
    parent = session / os.environ["WAYLAND_DISPLAY"]
    if parent.parent != session or not parent.is_socket() or parent.stat().st_uid != os.getuid():
        raise ValueError("无效宿主显示")
    private = work / "display"
    private.mkdir()
    info = work / "display-info"
    args = ["/usr/bin/bwrap", "--die-with-parent", "--unshare-all", "--as-pid-1",
            "--cap-drop", "ALL", "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib64",
            "--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--dir", "/home/desktop", "--ro-bind", parent, "/parent",
            "--bind", private, session, "--chdir", "/home/desktop"]
    env = dict(PATH="/usr/bin", HOME="/home/desktop", XDG_RUNTIME_DIR=str(session),
               WAYLAND_DISPLAY="/parent", LANG="C.UTF-8")
    command = software(args, env) if opts["software"] else accelerated(work, args, env, opts["check"])
    with info.open("w") as stream, (work / "display.log").open("wb") as log:
        args.extend(["--info-fd", str(stream.fileno()), "--", *command])
        compositor = subprocess.Popen(args, env=env, pass_fds=(stream.fileno(),),
                                      stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    marker = None
    window = None
    try:
        wait_until_ready(work, compositor, opts["software"])
        pid = json.loads(info.read_text())["child-pid"] if opts["software"] else check_hyprland(private)
        # A restarted compositor cannot reuse the sockets mounted in the guest.
        window = os.pidfd_open(pid)
        marker = work.parent / f"window-{pid}"
        marker.write_text(Path(f"/proc/{pid}/stat").read_text().split()[21])
        yield window
    finally:
        if window is not None:
            os.close(window)
        if marker:
            marker.unlink(missing_ok=True)
        compositor.kill()
        compositor.wait()
