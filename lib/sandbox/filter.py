"""Additional seccomp restrictions, applied only after the filesystem is ready."""
from ctypes import CDLL, Structure, c_int, c_uint, c_uint64, c_void_p, byref
import errno
import os


class Comparison(Structure):
    _fields_ = [("arg", c_uint), ("op", c_uint), ("a", c_uint64), ("b", c_uint64)]


def policy():
    lib = CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c_void_p
    ctx = c_void_p(lib.seccomp_init(0x7fff0000))  # SCMP_ACT_ALLOW
    if not ctx:
        raise MemoryError()

    def block(name, test=None, error=errno.EPERM):
        nr = lib.seccomp_syscall_resolve_name(name.encode())
        if nr < 0 or lib.seccomp_rule_add_array(ctx, 0x50000 | error, nr, int(test is not None),
                                                byref(test) if test else None):
            raise RuntimeError("seccomp " + name)

    for name in ("unshare", "setns", "io_uring_setup"):
        block(name)
    block("clone3", error=errno.ENOSYS)
    block("clone", Comparison(0, 7, 0x10000000, 0x10000000))  # masked equality CLONE_NEWUSER
    for family in range(0, 64):
        if family not in (1, 2, 10, 16):  # Unix, IPv4, IPv6 and netlink
            block("socket", Comparison(0, 7, 0xffffffff, family))
    block("ioctl", Comparison(1, 7, 0xffffffff, 0x5412))  # TIOCSTI
    fd = os.memfd_create("sandbox-seccomp")
    if lib.seccomp_export_bpf(ctx, fd):
        raise RuntimeError("seccomp export")
    os.lseek(fd, 0, 0)
    os.set_inheritable(fd, True)
    return fd
