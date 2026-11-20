#!/usr/bin/env python3
"""Review, deploy or restore only /etc/pam.d/system-auth (Arch Linux)."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import difflib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


PAM_DIR = Path("/etc/pam.d")
SOURCE = Path(__file__).resolve().parents[1] / "system/pam.d/system-auth"
BACKUP_NAME = ".dotfiles-system-auth.backup"


@dataclass(frozen=True)
class Snapshot:
    """Content and metadata captured from one open regular file."""

    data: bytes
    info: os.stat_result
    attrs: dict

    def fingerprint(self):
        metadata = [stat.S_IMODE(self.info.st_mode), self.info.st_uid, self.info.st_gid,
                    sorted((key, value.hex()) for key, value in self.attrs.items())]
        return hashlib.sha256(json.dumps(metadata).encode() + b"\0" + self.data).hexdigest()


def read_snapshot(path):
    # NONBLOCK prevents a substituted FIFO from hanging before fstat rejects it.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError(f"Expected a regular, non-hardlinked file: {path}")
        data = stream.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise ValueError(f"Oversized PAM file: {path}")
        attrs = {key: os.getxattr(stream.fileno(), key) for key in os.listxattr(stream.fileno())}
        after = os.fstat(stream.fileno())
        if (before.st_mtime_ns, before.st_ctime_ns, before.st_size) != (
            after.st_mtime_ns, after.st_ctime_ns, after.st_size
        ):
            raise ValueError(f"File changed while reading: {path}")
        return Snapshot(data, after, attrs)


@contextmanager
def directory(path, *, exclusive=False):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_mode & 0o022 or (exclusive and info.st_uid != os.geteuid()):
            raise ValueError(f"Unsafe directory ownership or permissions: {path}")
        if exclusive:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("Another PAM deployment holds the directory lock") from None
        yield fd, info.st_uid
    finally:
        os.close(fd)


def trusted_file(snapshot, owner, label):
    if snapshot.info.st_uid != owner or snapshot.info.st_mode & 0o022:
        raise ValueError(f"Unsafe ownership or writable by other users: {label}")


def validate_candidate(data):
    """Reject obvious truncation; this is NOT a PAM policy/authentication test."""
    groups = set()
    for number, line in enumerate(data.decode("utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(
            r"\s*-?(auth|account|password|session)\s+(\[[^\]]+\]|\S+)\s+\S+(?:\s+.*)?", line
        )
        if not match:
            raise ValueError(f"Unsupported or malformed system-auth rule at line {number}")
        groups.add(match[1])
    if groups != {"auth", "account", "password", "session"}:
        raise ValueError("Candidate must contain all four PAM management groups")


def write_new(path, data, metadata=None):
    """Create exclusively, preserve metadata, and flush before publishing."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        if metadata is not None:
            os.fchown(stream.fileno(), metadata.info.st_uid, metadata.info.st_gid)
            os.fchmod(stream.fileno(), stat.S_IMODE(metadata.info.st_mode))
            for key in os.listxattr(stream.fileno()):
                if key not in metadata.attrs:
                    os.removexattr(stream.fileno(), key)
            for key, value in metadata.attrs.items():
                os.setxattr(stream.fileno(), key, value)
            os.utime(stream.fileno(), ns=(metadata.info.st_atime_ns, metadata.info.st_mtime_ns))
        os.fsync(stream.fileno())


def read_backup(pam_dir):
    backup = pam_dir / BACKUP_NAME
    with directory(backup) as (fd, owner):
        if stat.S_IMODE(os.fstat(fd).st_mode) != 0o700 or owner != pam_dir.stat().st_uid:
            raise ValueError(f"Backup must be private and owned by the PAM directory owner: {backup}")
        original = read_snapshot(backup / "system-auth")
        checksum = read_snapshot(backup / "fingerprint")
        trusted_file(original, owner, backup / "system-auth")
        trusted_file(checksum, owner, backup / "fingerprint")
        if checksum.data.decode().strip() != original.fingerprint():
            raise ValueError(f"Backup content or metadata changed: {backup}")
        return original


def ensure_backup(pam_dir, original):
    backup = pam_dir / BACKUP_NAME
    if os.path.lexists(backup):
        if read_backup(pam_dir).fingerprint() != original.fingerprint():
            raise ValueError(f"A different original backup already exists: {backup}")
        return
    # mkdir is exclusive: a racing file, link or directory is never overwritten.
    backup.mkdir(mode=0o700)
    try:
        write_new(backup / "system-auth", original.data, original)
        write_new(backup / "fingerprint", (original.fingerprint() + "\n").encode())
        if read_backup(pam_dir).fingerprint() != original.fingerprint():
            raise ValueError("Backup verification failed")
        with directory(backup) as (fd, _):
            os.fsync(fd)
    except BaseException:
        # Only remove files in the directory just created by this attempt.
        for name in ("system-auth", "fingerprint"):
            (backup / name).unlink(missing_ok=True)
        backup.rmdir()
        raise


def reviewed_files(pam_dir, source, *, restore=False):
    current = read_snapshot(pam_dir / "system-auth")
    trusted_file(current, pam_dir.stat().st_uid, pam_dir / "system-auth")
    candidate = read_backup(pam_dir) if restore else read_snapshot(source)
    if not restore:
        if not current.data:
            raise ValueError("Current system-auth is empty; inspect it before deploying")
        validate_candidate(candidate.data)
        # Repository permissions are not deployed; retain the system file's metadata.
        candidate = Snapshot(candidate.data, current.info, current.attrs)
    return current, candidate


def preview(pam_dir, source, *, restore=False):
    with directory(pam_dir):
        current, candidate = reviewed_files(pam_dir, source, restore=restore)
    print(f"Target: {pam_dir / 'system-auth'}")
    print(f"Backup: {pam_dir / BACKUP_NAME}")
    print(f"Current fingerprint:   {current.fingerprint()}")
    print(f"Candidate fingerprint: {candidate.fingerprint()}")
    for line in difflib.unified_diff(
        current.data.decode(errors="backslashreplace").splitlines(keepends=True),
        candidate.data.decode(errors="backslashreplace").splitlines(keepends=True),
        fromfile="current/system-auth", tofile="candidate/system-auth",
    ):
        print(line, end="")
    for label, item in (("Current", current), ("Candidate", candidate)):
        print(f"{label} metadata: uid={item.info.st_uid} gid={item.info.st_gid} "
              f"mode={stat.S_IMODE(item.info.st_mode):04o} xattrs={sorted(item.attrs)}")
    print("Read-only preview. Basic structure checks do not validate authentication.")
    return current, candidate


def deploy(pam_dir, source, expected_current, expected_candidate, *, restore=False):
    """Deploy into a trusted directory; CLI fixes it to /etc/pam.d and requires root."""
    target = pam_dir / "system-auth"
    with directory(pam_dir, exclusive=True) as (dir_fd, _):
        current, candidate = reviewed_files(pam_dir, source, restore=restore)
        if current.fingerprint() != expected_current or candidate.fingerprint() != expected_candidate:
            raise ValueError("Current file or candidate changed; review again before applying")
        if current.fingerprint() == candidate.fingerprint():
            print("Already matches; no files changed.")
            return
        # Temp files are in a private directory on the destination filesystem.
        with tempfile.TemporaryDirectory(prefix=".dotfiles-pam-", dir=pam_dir) as work:
            staged = Path(work) / "system-auth"
            write_new(staged, candidate.data, candidate)
            if read_snapshot(staged).fingerprint() != candidate.fingerprint():
                raise ValueError("Staged candidate verification failed")
            if not restore:
                ensure_backup(pam_dir, current)
                os.fsync(dir_fd)
            latest = read_snapshot(target)
            if (latest.fingerprint(), latest.info.st_ino, latest.info.st_ctime_ns) != (
                current.fingerprint(), current.info.st_ino, current.info.st_ctime_ns
            ):
                raise ValueError("Target changed during preparation; replacement cancelled")
            os.replace(staged, target)
            try:
                os.fsync(dir_fd)
            except OSError as error:
                raise RuntimeError("Replacement occurred, but directory sync failed; "
                                   f"inspect the target and backup before retrying: {error}") from error
    print(f"{'Restored' if restore else 'Installed'}: {target}")
    print(f"Original backup retained: {pam_dir / BACKUP_NAME}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="check",
                        choices=("check", "apply", "check-restore", "restore"))
    parser.add_argument("--expect-current", help="current fingerprint printed by the reviewed check")
    parser.add_argument("--expect-candidate", help="candidate fingerprint printed by the reviewed check")
    args = parser.parse_args(argv)
    writing = args.action in ("apply", "restore")
    if writing:
        if not all(re.fullmatch(r"[0-9a-f]{64}", value or "") for value in
                   (args.expect_current, args.expect_candidate)):
            parser.error("apply/restore require both reviewed 64-character fingerprints")
        if os.geteuid() != 0:
            parser.error("apply/restore require root; checks do not modify PAM")
    elif args.expect_current or args.expect_candidate:
        parser.error("fingerprints are only accepted by apply/restore")
    try:
        restoring = args.action in ("check-restore", "restore")
        if writing:
            deploy(PAM_DIR, SOURCE, args.expect_current, args.expect_candidate, restore=restoring)
        else:
            preview(PAM_DIR, SOURCE, restore=restoring)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"PAM operation failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
