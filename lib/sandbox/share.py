"""Pin exchange directories, starting from the account home, without following links."""
import os
from pathlib import Path
import stat


def mounts(home):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root = os.open(home, flags)
    args, identities = [], {}
    try:
        for part in ("Sandbox", "input", "output"):
            try:
                os.mkdir(part, mode=0o700, dir_fd=root)
            except FileExistsError:
                pass
            fd = os.open(part, flags, dir_fd=root)
            info = os.fstat(fd)
            parent = os.fstat(root)
            if (info.st_uid != os.getuid() or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
                    or info.st_dev != parent.st_dev or mount_id(fd) != mount_id(root)):
                os.close(fd)
                raise ValueError(f"不安全的交换目录 {part}")
            if part == "Sandbox":
                os.close(root)
                root = fd
            else:
                identities[part] = [info.st_dev, info.st_ino]
                os.set_inheritable(fd, True)
                args.extend(["--ro-bind-fd" if part == "input" else "--bind-fd", str(fd),
                             home / "Sandbox" / part])
        for part, expected in identities.items():
            actual = (home / "Sandbox" / part).lstat()
            if [actual.st_dev, actual.st_ino] != expected:
                raise ValueError("交换目录已替换")
        return args, identities
    finally:
        os.close(root)


def mount_id(fd):
    return next(line for line in Path(f"/proc/self/fdinfo/{fd}").read_text().splitlines()
                if line.startswith("mnt_id:"))
