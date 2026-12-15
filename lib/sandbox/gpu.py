"""An individual Mesa render node and a static view of its DRM/PCI metadata."""
import os
from pathlib import Path
import re
import stat

MESA = "/usr/share/glvnd/egl_vendor.d/50_mesa.json"


def select_device():
    for entry in sorted(Path("/sys/class/drm").glob("renderD[0-9]*")):
        driver = (entry / "device/driver").resolve().name
        if driver not in {"amdgpu", "i915", "xe"}:
            continue
        node = Path("/dev/dri") / entry.name
        if os.access(node, os.R_OK | os.W_OK):
            return entry
    raise ValueError("找不到可访问的 AMD/Intel 渲染节点，可使用 --gui --software")


def prepare(work):
    entry = select_device()
    pci = (entry / "device").resolve(strict=True)
    fs = work / "gpu-sys"
    device = fs / pci.relative_to("/sys")
    driver = (pci / "driver").resolve(strict=True)
    for directory in (device / "drm", fs / driver.relative_to("/sys"), fs / "dev/char", fs / "class/drm"):
        directory.mkdir(parents=True, exist_ok=True)
    for name in ("device", "vendor", "subsystem_device", "subsystem_vendor", "class", "revision", "uevent"):
        (device / name).write_bytes((pci / name).read_bytes())
    (device / "driver").symlink_to(driver)
    (device / "subsystem").symlink_to("/sys/bus/pci")
    # libdrm resolves the compositor's primary device number to its render node.
    # The card's metadata is needed, but its display-control node stays hidden.
    for minor in (pci / "drm").iterdir():
        if minor.name != entry.name and not re.fullmatch("card[0-9]+", minor.name):
            continue
        stub = device / "drm" / minor.name
        stub.mkdir()
        for name in ("dev", "uevent"):
            (stub / name).write_bytes((minor / name).read_bytes())
        (stub / "device").symlink_to(pci)
        (stub / "subsystem").symlink_to("/sys/class/drm")
        (fs / "dev/char" / (stub / "dev").read_text().strip()).symlink_to(minor)
        (fs / "class/drm" / minor.name).symlink_to(minor)
    return entry.name


def mounts(work, name):
    if not re.fullmatch("renderD[0-9]+", name):
        raise ValueError("渲染节点名称无效")
    node = Path("/dev/dri") / name
    info = node.lstat()
    metadata = work / "gpu-sys"
    major, minor = os.major(info.st_rdev), os.minor(info.st_rdev)
    if (not stat.S_ISCHR(info.st_mode) or major != 226 or minor < 128 or
            (metadata / "dev/char" / f"{major}:{minor}").readlink().name != name):
        raise ValueError("渲染设备已更换")
    return ["--dev-bind", node, node, "--ro-bind", metadata, "/sys"]
