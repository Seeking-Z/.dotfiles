"""Exercise the real PAM file transaction only inside disposable directories."""

from contextlib import redirect_stdout, redirect_stderr
import fcntl
import importlib.util
import io
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("install_pam", ROOT / "system/install-pam.py")
pam = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = pam
spec.loader.exec_module(pam)

POLICY = b"""#%PAM-1.0
auth required pam_unix.so
account required pam_unix.so
password required pam_unix.so
session required pam_unix.so
"""


class PamTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dotfiles-pam-test-")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.pam_dir = self.work / "pam.d"
        self.pam_dir.mkdir(mode=0o755)
        self.target = self.pam_dir / "system-auth"
        self.target.write_bytes(POLICY + b"# local customization\n")
        self.target.chmod(0o640)
        self.source = self.work / "candidate"
        self.source.write_bytes(POLICY + b"# reviewed candidate\n")
        self.backup = self.pam_dir / pam.BACKUP_NAME
        self.before = self.target.read_bytes()
        self.current, self.candidate = pam.reviewed_files(self.pam_dir, self.source)
        self.output = io.StringIO()
        self.addCleanup(mock.patch.stopall)

    def deploy(self, *, restore=False, current=None, candidate=None):
        with redirect_stdout(self.output):
            pam.deploy(self.pam_dir, self.source,
                       current or self.current.fingerprint(),
                       candidate or self.candidate.fingerprint(), restore=restore)

    def assert_original(self):
        self.assertEqual(self.target.read_bytes(), self.before)
        self.assertEqual(stat.S_IMODE(self.target.stat().st_mode), 0o640)

    def assert_no_staging_files(self):
        self.assertFalse(list(self.pam_dir.glob(".dotfiles-pam-*")))

    def test_preview_does_not_write(self):
        before = sorted(self.pam_dir.iterdir())
        with redirect_stdout(self.output):
            pam.preview(self.pam_dir, self.source)
        self.assertEqual(before, sorted(self.pam_dir.iterdir()))
        self.assert_original()
        self.assertIn(self.current.fingerprint(), self.output.getvalue())
        self.assertIn(self.candidate.fingerprint(), self.output.getvalue())

    def test_apply_backup_metadata_and_restore(self):
        os.setxattr(self.target, "user.review", b"preserve this")
        self.current, self.candidate = pam.reviewed_files(self.pam_dir, self.source)
        self.deploy()
        self.assertEqual(self.target.read_bytes(), self.source.read_bytes())
        self.assertEqual(pam.read_snapshot(self.target).fingerprint(), self.candidate.fingerprint())
        self.assertEqual(pam.read_backup(self.pam_dir).fingerprint(), self.current.fingerprint())
        self.assertEqual((self.backup / "system-auth").stat().st_mtime_ns, self.current.info.st_mtime_ns)
        self.assertEqual(stat.S_IMODE(self.backup.stat().st_mode), 0o700)
        old_hash = self.current.fingerprint()
        with redirect_stdout(self.output):
            current, saved = pam.preview(self.pam_dir, self.source, restore=True)
        self.deploy(restore=True, current=current.fingerprint(), candidate=saved.fingerprint())
        self.assertEqual(pam.read_snapshot(self.target).fingerprint(), old_hash)
        self.assertEqual(os.getxattr(self.target, "user.review"), b"preserve this")
        self.assert_original()
        self.assertTrue(self.backup.exists())
        self.assert_no_staging_files()

    def test_same_content_is_noop(self):
        self.source.write_bytes(self.before)
        self.current, self.candidate = pam.reviewed_files(self.pam_dir, self.source)
        inode = self.target.stat().st_ino
        self.deploy()
        self.assertEqual(self.target.stat().st_ino, inode)
        self.assertFalse(self.backup.exists())

    def test_repeated_apply_keeps_one_original_backup(self):
        self.deploy()
        backup_inode = (self.backup / "system-auth").stat().st_ino
        self.current, self.candidate = pam.reviewed_files(self.pam_dir, self.source)
        self.deploy()
        self.assertEqual((self.backup / "system-auth").stat().st_ino, backup_inode)
        self.assertEqual((self.backup / "system-auth").read_bytes(), self.before)

    def test_changes_since_review_are_rejected(self):
        for path in (self.target, self.source):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.write_bytes(original + b"# changed after preview\n")
                changed = self.target.read_bytes()
                with self.assertRaisesRegex(ValueError, "changed"):
                    self.deploy()
                self.assertEqual(self.target.read_bytes(), changed)
                self.assertFalse(self.backup.exists())
                path.write_bytes(original)

    def test_target_changed_during_preparation_is_not_overwritten(self):
        real_backup = pam.ensure_backup

        def change_after_backup(directory, current):
            real_backup(directory, current)
            self.target.write_bytes(POLICY + b"# another administrator\n")

        with mock.patch.object(pam, "ensure_backup", side_effect=change_after_backup):
            with self.assertRaisesRegex(ValueError, "during preparation"):
                self.deploy()
        self.assertIn(b"another administrator", self.target.read_bytes())
        self.assertEqual(pam.read_backup(self.pam_dir).data, self.before)

    def test_candidate_is_captured_before_staging(self):
        real_write = pam.write_new

        def change_source(path, data, metadata=None):
            self.source.write_bytes(POLICY + b"# not reviewed\n")
            return real_write(path, data, metadata)

        with mock.patch.object(pam, "write_new", side_effect=change_source):
            self.deploy()
        self.assertEqual(self.target.read_bytes(), self.candidate.data)

    def test_source_read_failure_keeps_original(self):
        self.source.unlink()
        with self.assertRaises(FileNotFoundError):
            self.deploy()
        self.assert_original()
        self.assertFalse(self.backup.exists())

    def test_malformed_candidate_keeps_original(self):
        for data in (b"", b"auth required\n", b"# only a comment\n"):
            self.source.write_bytes(data)
            with self.assertRaises(ValueError):
                self.deploy()
            self.assert_original()
            self.assertFalse(self.backup.exists())

    def test_candidate_write_failure_keeps_original(self):
        def partial_write(path, data, metadata=None):
            path.write_bytes(b"partial")
            raise OSError("injected full disk")

        with mock.patch.object(pam, "write_new", side_effect=partial_write):
            with self.assertRaises(OSError):
                self.deploy()
        self.assert_original()
        self.assertFalse(self.backup.exists())
        self.assert_no_staging_files()

    def test_metadata_failure_keeps_original(self):
        with mock.patch.object(pam.os, "fchmod", side_effect=PermissionError("injected chmod failure")):
            with self.assertRaises(PermissionError):
                self.deploy()
        self.assert_original()
        self.assert_no_staging_files()

    def test_backup_failure_keeps_original(self):
        real_write = pam.write_new

        def fail_backup(path, data, metadata=None):
            if path.parent == self.backup:
                path.write_bytes(b"partial")
                raise OSError("injected backup failure")
            return real_write(path, data, metadata)

        with mock.patch.object(pam, "write_new", side_effect=fail_backup):
            with self.assertRaises(OSError):
                self.deploy()
        self.assert_original()
        self.assertFalse(self.backup.exists())
        self.assert_no_staging_files()

    def test_replace_failure_keeps_original_and_allows_retry(self):
        with mock.patch.object(pam.os, "replace", side_effect=OSError("injected rename failure")):
            with self.assertRaises(OSError):
                self.deploy()
        self.assert_original()
        self.assertEqual(pam.read_backup(self.pam_dir).data, self.before)
        self.assert_no_staging_files()
        self.deploy()
        self.assertEqual(self.target.read_bytes(), self.candidate.data)

    def test_sync_failure_after_replace_reports_actual_state(self):
        real_sync = os.fsync
        real_replace = os.replace
        replaced = False

        def replace(*args):
            nonlocal replaced
            real_replace(*args)
            replaced = True

        def sync(fd):
            if replaced:
                raise OSError("injected sync failure")
            real_sync(fd)

        with mock.patch.object(pam.os, "replace", side_effect=replace), \
                mock.patch.object(pam.os, "fsync", side_effect=sync):
            with self.assertRaisesRegex(RuntimeError, "Replacement occurred"):
                self.deploy()
        self.assertEqual(self.target.read_bytes(), self.candidate.data)
        self.assertEqual(pam.read_backup(self.pam_dir).data, self.before)

    def test_existing_different_backup_is_preserved(self):
        self.deploy()
        backup_bytes = (self.backup / "system-auth").read_bytes()
        self.target.write_bytes(POLICY + b"# new baseline\n")
        self.current, self.candidate = pam.reviewed_files(self.pam_dir, self.source)
        with self.assertRaisesRegex(ValueError, "different original"):
            self.deploy()
        self.assertEqual(self.target.read_bytes(), self.current.data)
        self.assertEqual((self.backup / "system-auth").read_bytes(), backup_bytes)

    def test_modified_backup_is_not_restored(self):
        self.deploy()
        (self.backup / "system-auth").write_bytes(POLICY + b"# damaged backup\n")
        with self.assertRaisesRegex(ValueError, "Backup content or metadata changed"):
            self.deploy(restore=True)
        self.assertEqual(self.target.read_bytes(), self.candidate.data)

    def test_modified_backup_permissions_are_not_restored(self):
        self.deploy()
        (self.backup / "system-auth").chmod(0o600)
        with self.assertRaisesRegex(ValueError, "Backup content or metadata changed"):
            self.deploy(restore=True)
        self.assertEqual(self.target.read_bytes(), self.candidate.data)

    def test_restore_empty_current_file(self):
        self.deploy()
        self.target.write_bytes(b"")
        current, candidate = pam.reviewed_files(self.pam_dir, self.source, restore=True)
        self.deploy(restore=True, current=current.fingerprint(), candidate=candidate.fingerprint())
        self.assert_original()

    def test_concurrent_deployment_is_rejected(self):
        fd = os.open(self.pam_dir, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaisesRegex(ValueError, "directory lock"):
                self.deploy()
        finally:
            os.close(fd)
        self.assert_original()

    def test_symlinks_and_special_files_are_rejected(self):
        for kind in ("symlink", "fifo", "hardlink"):
            with self.subTest(kind=kind):
                self.target.unlink()
                if kind == "symlink":
                    self.target.symlink_to(self.source)
                elif kind == "fifo":
                    os.mkfifo(self.target)
                else:
                    os.link(self.source, self.target)
                with self.assertRaises((OSError, ValueError)):
                    self.deploy()
                self.assertFalse(self.backup.exists())

    def test_backup_symlink_is_rejected(self):
        self.backup.symlink_to(self.work / "absent")
        with self.assertRaises((OSError, ValueError)):
            self.deploy()
        self.assert_original()
        self.assertTrue(self.backup.is_symlink())

    def test_unsafe_directory_is_rejected(self):
        self.pam_dir.chmod(0o777)
        with self.assertRaisesRegex(ValueError, "Unsafe directory"):
            self.deploy()
        self.assert_original()

    def test_cli_defaults_to_read_only_check(self):
        with mock.patch.object(pam, "PAM_DIR", self.pam_dir), \
                mock.patch.object(pam, "SOURCE", self.source), redirect_stdout(self.output):
            self.assertEqual(pam.main([]), 0)
        self.assert_original()
        self.assertFalse(self.backup.exists())

    def test_cli_requires_reviewed_hashes_and_root(self):
        for args in (["apply"], ["restore"], ["apply", "--expect-current", "0" * 64,
                      "--expect-candidate", "1" * 64]):
            with self.subTest(args=args), redirect_stderr(self.output), \
                    mock.patch.object(pam.os, "geteuid", return_value=1000):
                with self.assertRaises(SystemExit) as error:
                    pam.main(args)
                self.assertEqual(error.exception.code, 2)
        self.assert_original()

    def test_default_installer_never_invokes_pam_deployment(self):
        # Run the real installer against fixture sources, replacing all effects
        # except its control flow with logging functions. HOME is never changed.
        for rel in (".config/systemd/user", "system/pacman.d/hooks", "system/pam.d"):
            (self.work / rel).mkdir(parents=True, exist_ok=True)
        (self.work / "system/pam.d/system-auth").write_bytes(POLICY)
        (self.work / "system/pacman.d/hooks/review.hook").write_text("[Action]\n")
        code = (ROOT / "install.sh").read_text()
        code = code.replace('dotfiles="$HOME/.dotfiles"', 'dotfiles="$REVIEW_DIR"')
        # Replace the imported link function after sourcing it; do not run links.
        code = code.replace('dotfiles="$REVIEW_DIR"', '''dotfiles="$REVIEW_DIR"
link() { :; }
mkdir() { :; }
chmod() { :; }
systemctl() { :; }
sudo() { printf '%s\\n' "$*" >> "$REVIEW_DIR/sudo-calls"; cat >/dev/null; }
''')
        result = subprocess.run(["bash", "-c", code, str(ROOT / "install.sh")],
                                cwd=ROOT, env=dict(os.environ, REVIEW_DIR=str(self.work)),
                                input="", capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = (self.work / "sudo-calls").read_text()
        self.assertNotIn("/etc/pam.d", calls)
        self.assertLess(result.stdout.index("Software packages and PAM authentication configuration are separate steps"),
                        result.stdout.index("Daemon reload"))
        self.assertIn("Configuration deployment completed.", result.stdout)
        self.assertIn("Software packages: not installed by this script.", result.stdout)
        self.assertIn("Neovim tools and parsers: not initialized by this script.", result.stdout)
        self.assertIn("PAM authentication configuration: not deployed", result.stdout)
        self.assertIn("install-pam.py check", result.stdout)
        self.assertNotIn("\nDone.\n", result.stdout)


if __name__ == "__main__":
    unittest.main()
