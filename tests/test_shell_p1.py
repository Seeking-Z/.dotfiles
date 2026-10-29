"""P1 regressions; all external commands and target files are isolated."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ShellFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dotfiles-p1-")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.bin = self.work / "bin"
        self.bin.mkdir()
        self.env = dict(os.environ, PATH=f"{self.bin}:/usr/bin:/bin", REVIEW_DIR=str(self.work))

    def command(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/bash\n" + body)
        path.chmod(0o700)


class TranslationTests(ShellFixture):
    def translate(self, text, clipboard_exit=0, translator_exit=0):
        (self.work / "clipboard").write_text(text)
        self.command("wl-paste", f'cat "$REVIEW_DIR/clipboard"\nexit {clipboard_exit}\n')
        self.command("kitty", 'touch "$REVIEW_DIR/kitty-started"\nshift 3\nexec "$@"\n')
        self.command("trans", f'cat > "$REVIEW_DIR/received"\nexit {translator_exit}\n')
        return subprocess.run(
            ["bash", str(ROOT / ".local/bin/scripts/translate-detail.sh")],
            env=self.env, capture_output=True, text=True, timeout=5,
        )

    def test_clipboard_is_data(self):
        samples = [
            "你好，世界", "single ' double \" backslash \\",
            '$(touch "$REVIEW_DIR/injected")', '`touch "$REVIEW_DIR/injected"`',
            '\"; touch "$REVIEW_DIR/injected"; #',
            "first\nsecond\t100%", "", "-n --help", "tail\n\n",
        ]
        for sample in samples:
            with self.subTest(sample=sample):
                (self.work / "injected").unlink(missing_ok=True)
                (self.work / "received").unlink(missing_ok=True)
                result = self.translate(sample)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue((self.work / "received").exists(), "Translator was not called")
                # Preserve the existing command-substitution newline behavior.
                self.assertEqual((self.work / "received").read_text(), sample.rstrip("\n"))
                self.assertFalse((self.work / "injected").exists())

    def test_clipboard_failure_does_not_open_terminal(self):
        result = self.translate("partial clipboard", clipboard_exit=7)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.work / "kitty-started").exists())

    def test_translator_failure_is_reported_by_child(self):
        result = self.translate("hello", translator_exit=23)
        self.assertEqual(result.returncode, 23)
        self.assertIn("Translation failed", result.stderr)


class LinkTests(ShellFixture):
    def setUp(self):
        super().setUp()
        self.source = self.work / "repo source"
        self.source.write_text("repo")
        self.target = self.work / "target config"
        self.saved = Path(str(self.target) + ".bak")

    def link(self):
        return subprocess.run(
            ["bash", "-c", 'source "$1"; link "$2" "$3"', "review",
             str(ROOT / "lib/install-links.sh"), str(self.source), str(self.target)],
            env=self.env, capture_output=True, text=True, timeout=5,
        )

    def test_file_backup_and_restore(self):
        self.target.write_text("original")
        self.target.chmod(0o640)
        result = self.link()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.saved.read_text(), "original")
        self.assertEqual(self.saved.stat().st_mode & 0o777, 0o640)
        self.assertEqual(self.target.resolve(), self.source)
        self.target.unlink()
        self.saved.rename(self.target)
        self.assertEqual(self.target.read_text(), "original")

    def test_directory_backup(self):
        self.target.mkdir()
        (self.target / "config").write_text("directory content")
        self.assertEqual(self.link().returncode, 0)
        self.assertEqual((self.saved / "config").read_text(), "directory content")
        self.assertFalse((self.saved / self.target.name).exists())

    def test_existing_backup_types_stop_replacement(self):
        for kind in ("file", "directory", "dangling-link"):
            with self.subTest(kind=kind):
                self.target = self.work / f"target {kind}"
                self.saved = Path(str(self.target) + ".bak")
                self.target.write_text("current")
                if kind == "file":
                    self.saved.write_text("old backup")
                elif kind == "directory":
                    self.saved.mkdir()
                else:
                    self.saved.symlink_to(self.work / "missing")
                result = self.link()
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.target.is_symlink())
                self.assertEqual(self.target.read_text(), "current")
                if kind == "file":
                    self.assertEqual(self.saved.read_text(), "old backup")
                elif kind == "directory":
                    self.assertEqual(list(self.saved.iterdir()), [])
                else:
                    self.assertTrue(self.saved.is_symlink())

    def test_correct_link_is_idempotent_even_with_backup(self):
        self.target.symlink_to(self.source)
        self.saved.write_text("old backup")
        before = sorted(p.name for p in self.work.iterdir())
        self.assertEqual(self.link().returncode, 0)
        self.assertEqual(self.link().returncode, 0)
        self.assertEqual(before, sorted(p.name for p in self.work.iterdir()))
        self.assertEqual(self.saved.read_text(), "old backup")

    def test_recreated_regular_file_stops_on_second_backup(self):
        self.target.write_text("original")
        self.assertEqual(self.link().returncode, 0)
        self.target.unlink()
        self.target.write_text("new local config")
        self.assertNotEqual(self.link().returncode, 0)
        self.assertEqual(self.target.read_text(), "new local config")
        self.assertEqual(self.saved.read_text(), "original")

    def test_wrong_and_dangling_links_are_replaced(self):
        for destination in (self.work / "missing", self.work / "other"):
            if destination.name == "other":
                destination.write_text("unrelated")
            self.target.symlink_to(destination)
            self.assertEqual(self.link().returncode, 0)
            self.assertEqual(self.target.resolve(), self.source)
            self.assertFalse(self.saved.exists())
            self.target.unlink()

    def test_failed_backup_does_not_create_link(self):
        self.target.write_text("original")
        self.command("mv", "exit 17\n")
        self.assertNotEqual(self.link().returncode, 0)
        self.assertEqual(self.target.read_text(), "original")
        self.assertFalse(self.target.is_symlink())

    def test_backup_created_during_move_is_not_overwritten(self):
        self.target.write_text("original")
        self.command("mv", 'printf "other backup" > "${@: -1}"\nexec /usr/bin/mv "$@"\n')
        self.assertNotEqual(self.link().returncode, 0)
        self.assertEqual(self.target.read_text(), "original")
        self.assertEqual(self.saved.read_text(), "other backup")

    def test_failed_link_preserves_backup(self):
        self.target.write_text("original")
        self.command("ln", "exit 18\n")
        result = self.link()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.saved.read_text(), "original")
        self.assertFalse(self.target.exists())
        self.assertIn(str(self.saved), result.stderr)

    def test_special_target_is_rejected(self):
        os.mkfifo(self.target)
        self.assertNotEqual(self.link().returncode, 0)
        self.assertFalse(self.saved.exists())


if __name__ == "__main__":
    unittest.main()
