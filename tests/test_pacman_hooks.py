import importlib.util
from pathlib import Path
import shlex
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("hooks", ROOT / "lib/install-pacman-hooks.py")
hooks = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hooks)


class HookTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.target = self.root / "installed" / "packages.hook"

    def test_render_repository_template(self):
        template = hooks.SOURCE / "update-dotfiles-packages-list.hook"
        home = "/home/test & user"
        rendered = hooks.render(template, "test", home).decode()
        command, = (line.removeprefix("Exec = ") for line in rendered.splitlines() if line.startswith("Exec = "))
        self.assertEqual(shlex.split(command), [
            "/usr/bin/runuser", "-u", "test", "--", home + "/.local/bin/scripts/update-packages.sh",
        ])

    def test_install_repeat_and_upgrade(self):
        hooks.publish(self.target, b"first\n")
        before = self.target.stat()
        hooks.publish(self.target, b"first\n")
        self.assertEqual(self.target.stat().st_ino, before.st_ino)
        self.assertEqual(self.target.stat().st_mtime_ns, before.st_mtime_ns)
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])
        for content in (b"second\n", b"third\n"):
            hooks.publish(self.target, content)
        self.assertEqual(self.target.read_bytes(), b"third\n")
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o644)
        backups = self.target.parent.glob("packages.hook.bak.*")
        self.assertCountEqual([p.read_bytes() for p in backups], [b"first\n", b"second\n"])

    def test_render_failure_preserves_installed_file(self):
        self.target.parent.mkdir()
        self.target.write_bytes(b"installed")
        source = self.root / "templates"
        source.mkdir()
        template = source / self.target.name
        with mock.patch.object(hooks, "SOURCE", source), mock.patch.object(hooks, "DESTINATION", self.target.parent):
            with mock.patch.object(hooks.subprocess, "run") as sudo:
                with self.assertRaisesRegex(ValueError, "No hook templates"):
                    hooks.main([])
                template.symlink_to(source / "missing")
                with self.assertRaises(FileNotFoundError):
                    hooks.main([])
                template.unlink()
                for invalid in (" \n", "Exec = __UNKNOWN__\n"):
                    template.write_text(invalid)
                    with self.assertRaises(ValueError):
                        hooks.main([])
                sudo.assert_not_called()
        self.assertEqual(self.target.read_bytes(), b"installed")

    def test_staging_backup_or_replacement_failure_preserves_old_hook(self):
        self.target.parent.mkdir()
        self.target.write_bytes(b"working")
        original = self.target.stat()
        for operation in ("fsync", "link", "replace"):
            with self.subTest(operation=operation), mock.patch.object(hooks.os, operation, side_effect=OSError):
                with self.assertRaises(OSError):
                    hooks.publish(self.target, b"updated")
                self.assertEqual(self.target.read_bytes(), b"working")
                self.assertEqual(self.target.stat().st_ino, original.st_ino)
                self.assertFalse(list(self.target.parent.glob(".dotfiles-hook-*")))
        backup, = self.target.parent.glob("*.bak.*")
        self.target.write_bytes(b"later local edit")
        self.assertEqual(backup.read_bytes(), b"working")

    def test_preserves_symlink_override(self):
        self.target.parent.mkdir()
        self.target.symlink_to("/dev/null")
        with self.assertRaises(ValueError):
            hooks.publish(self.target, b"updated")
        self.assertEqual(self.target.readlink(), Path("/dev/null"))
