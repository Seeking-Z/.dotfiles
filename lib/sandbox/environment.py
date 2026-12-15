"""Trusted Firejail payload. Build a new root from an explicit mount list."""
import json
import os
from pathlib import Path
import pwd
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from snapshot import HOME, CACHE
from check import namespaces, require
from filter import policy


def clean():
    user = pwd.getpwuid(os.getuid()).pw_name
    return dict(PATH="/usr/bin", HOME=str(HOME), SHELL="/usr/bin/zsh", USER=user, LOGNAME=user,
                TERM="xterm-256color", LANG="C.UTF-8", XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}")


def filesystem(work):
    uid, gid = os.getuid(), os.getgid()
    user = clean()["USER"]
    etc = work / "etc"
    etc.mkdir()
    (etc / "passwd").write_text(f"root:x:0:0::/root:/bin/sh\n{user}:x:{uid}:{gid}::{HOME}:/bin/zsh\n")
    (etc / "group").write_text(f"root:x:0:\n{user}:x:{gid}:\n")
    (etc / "hosts").write_text("127.0.0.1 localhost sandbox\n::1 localhost\n")
    (etc / "nsswitch.conf").write_text("passwd: files\ngroup: files\nhosts: files dns\n")
    (etc / "machine-id").write_text(os.urandom(16).hex() + "\n")
    (etc / "resolv.conf").touch()
    args = ["/usr/bin/bwrap", "--unshare-user", "--unshare-uts",
            "--hostname", "sandbox", "--cap-drop", "ALL", "--die-with-parent",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--dir", "/var", "--symlink", "/tmp", "/var/tmp",
            "--perms", "0700", "--dir", clean()["XDG_RUNTIME_DIR"],
            "--ro-bind", etc, "/etc", "--chdir", HOME]
    for path in ("bin", "sbin", "lib", "lib64"):
        args += ["--symlink", "usr/" + path, "/" + path]
    for name in ("fonts", "ssl/certs", "ca-certificates/extracted", "ld.so.cache", "localtime"):
        src = Path("/etc") / name
        if src.exists():
            (etc / name).parent.mkdir(exist_ok=True, parents=True)
            if src.is_dir():
                (etc / name).mkdir()
            else:
                (etc / name).touch()
            args += ["--ro-bind", src, src]
    for path in ("seccomp", "seccomp.block_secondary"):
        fd = os.open("/usr/lib/firejail/" + path, os.O_RDONLY)
        os.set_inheritable(fd, True)
        args += ["--add-seccomp-fd", str(fd)]
    args += ["--add-seccomp-fd", str(policy())]
    return args


def main():
    work = Path(sys.argv[1])
    opts = json.loads((work / "request").read_text())
    for key in ("pid", "net", "ipc", "mnt"):
        require(namespaces()[key] != opts["host"][key], "Firejail 未建立隔离 " + key)
    args = filesystem(work)
    args += ["--tmpfs", HOME, "--ro-bind", HERE / "check.py", "/check.py"]
    for name in (".dotfiles", ".zshrc", ".tmux.conf", ".config"):
        args += ["--ro-bind", work / name, HOME / name]
    for name in (".oh-my-zsh", ".tmux/plugins", ".local/share/nvim/lazy", ".local/share/nvim/site",
                 ".local/share/nvim/mason"):
        args += ["--ro-bind", CACHE / "plugins" / name, HOME / name]
    if opts["share"]:
        from share import mounts
        files, opts["inodes"] = mounts(HOME)
        args += files
    opts["links"] = []
    if opts["online"] or opts["lan"] or opts["group"]:
        from network import join
        join(work, opts)
    env = clean()
    if opts["gui"]:
        from snapshot import CONFIG
        args += ["--ro-bind", HERE / "desktop.py", "/desktop.py",
                 "--ro-bind", CONFIG / "desktop/session.conf", "/session.conf"]
        if opts["software"]:
            args += ["--ro-bind", work / "display/inside", "/weston",
                     "--ro-bind", CONFIG / "desktop/swap.py", "/swap.py",
                     "--ro-bind", CONFIG / "desktop/sway.conf", "/desktop.conf"]
            if (CACHE / "gui").is_dir():
                args += ["--ro-bind", CACHE / "gui", "/opt/gui"]
                env.update(PATH="/opt/gui/bin:/usr/bin", LD_LIBRARY_PATH="/opt/gui/lib")
        else:
            import gpu
            opts["render"] = (work / "render").read_text()
            args += gpu.mounts(work, opts["render"])
            # Never expose the compositor runtime directory or its control socket.
            wayland = work / "display" / (work / "wayland").read_text()
            args += ["--ro-bind", wayland, Path(env["XDG_RUNTIME_DIR"]) / "wayland-0",
                     "--ro-bind", work / "display/events", "/desktop-events",
                     "--ro-bind", work / "Xauthority", "/Xauthority",
                     "--ro-bind", work / "x11/X0", "/tmp/.X11-unix/X0"]
            env.update(__EGL_VENDOR_LIBRARY_FILENAMES=gpu.MESA,
                       WAYLAND_DISPLAY="wayland-0", DISPLAY=":0", XAUTHORITY="/Xauthority", XDG_CURRENT_DESKTOP="Hyprland")
    args += ["--", "/usr/bin/python3", "-IB", "/check.py", json.dumps(opts), *sys.argv[2:]]
    os.execve(args[0], args, env)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError) as exc:
        sys.exit(f"FAIL {exc}")
