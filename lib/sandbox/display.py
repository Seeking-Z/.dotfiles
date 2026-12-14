"""A trusted, single-client Weston window. Only Weston sees the outer display."""
import json
import os
from pathlib import Path
import signal
import subprocess
import time

from environment import clean
from snapshot import CACHE

GUI = CACHE / "gui"


def wait_until(proc, predicate, message):
    for _ in range(150):
        if proc.poll() is not None:
            break
        if predicate():
            return
        time.sleep(.05)
    raise RuntimeError(message)


def display(work, command):
    session = Path(clean()["XDG_RUNTIME_DIR"])
    parent = session / os.environ["WAYLAND_DISPLAY"]
    if parent.parent != session or not parent.is_socket() or parent.stat().st_uid != os.getuid():
        raise ValueError("无效宿主显示")
    private = work / "weston"
    private.mkdir()
    info = work / "display-info"
    args = ["/usr/bin/bwrap", "--die-with-parent", "--unshare-all", "--as-pid-1",
            "--cap-drop", "ALL", "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib64",
            "--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--dir", "/home/desktop", "--ro-bind", parent, "/parent",
            "--bind", private, "/run/desktop", "--chdir", "/home/desktop"]
    env = dict(PATH="/usr/bin", HOME="/home/desktop", XDG_RUNTIME_DIR="/run/desktop",
               WAYLAND_DISPLAY="/parent", LANG="C.UTF-8")
    if GUI.is_dir():
        args.extend(["--ro-bind", GUI, "/opt/gui"])
        backend = next((GUI / "lib").glob("libweston-*/wayland-backend.so"))
        env.update(PATH="/opt/gui/bin:/usr/bin", LD_LIBRARY_PATH="/opt/gui/lib:/opt/gui/lib/weston",
                   WESTON_DATA_DIR="/opt/gui/share",
                   WESTON_MODULE_MAP=f"wayland-backend.so=/opt/gui/{backend.relative_to(GUI)};"
                                     "kiosk-shell.so=/opt/gui/lib/weston/kiosk-shell.so")
    with info.open("w") as stream:
        args.extend(["--info-fd", str(stream.fileno()), "--", "weston", "--no-config", "--log=/run/desktop/weston.log",
                     "--backend=wayland", "--renderer=pixman", "--socket=inside", "--shell=kiosk",
                     "--width=1280", "--height=800", "--idle-time=0"])
        compositor = subprocess.Popen(args, env=env, pass_fds=(stream.fileno(),))
    marker = None
    app = None
    try:
        wait_until(compositor, (private / "inside").is_socket, "Weston 未启动")
        pid = json.loads(info.read_text())["child-pid"]
        marker = work.parent / f"window-{pid}"
        marker.write_text(Path(f"/proc/{pid}/stat").read_text().split()[21])
        app = subprocess.Popen(command, env=clean())
        def stop(*_):
            app.terminate()
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(sig, stop)
        while app.poll() is None:
            if compositor.poll() is not None:
                app.terminate()
                break
            time.sleep(.1)
        return app.wait(timeout=8)
    finally:
        if marker:
            marker.unlink(missing_ok=True)
        if app and app.poll() is None:
            app.kill()
            app.wait()
        compositor.kill()
        compositor.wait()
