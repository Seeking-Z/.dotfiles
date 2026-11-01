"""Exercise the shipped upstream patch without launching or modifying Chrome."""
import contextlib
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/desktop-session/chrome-video-driver.patch"
HELPER = ROOT / "lib/desktop-session-patch.sh"
UPSTREAM = Path(os.environ.get(
    "DESKTOP_SESSION_TEST_UPSTREAM",
    str(Path.home() / ".local/share/desktop-session/upstream"),
))


def clone(destination):
    subprocess.run(
        ["git", "clone", "--quiet", "--no-hardlinks", str(UPSTREAM), str(destination)],
        check=True, capture_output=True,
    )


def apply_patch(checkout):
    return subprocess.run(
        ["bash", "-eu", "-c", 'source "$1"; apply_desktop_session_patch "$2" "$3"',
         "test", str(HELPER), str(checkout), str(PATCH)],
        capture_output=True, text=True,
    )


class ChromeDriverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = tempfile.TemporaryDirectory(prefix="chrome-driver-source-")
        cls.addClassCleanup(cls.source.cleanup)
        checkout = Path(cls.source.name) / "upstream"
        clone(checkout)
        result = apply_patch(checkout)
        if result.returncode:
            raise RuntimeError(result.stderr)
        sys.path.insert(0, str(checkout))
        cls.addClassCleanup(sys.path.remove, str(checkout))
        from omarchy_last_session import config, chromium, hypr, relaunch
        from omarchy_last_session.restore import launch, pairing
        cls.config, cls.chromium, cls.hypr = config, chromium, hypr
        cls.relaunch, cls.launch, cls.pairing = relaunch, launch, pairing

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="chrome-driver-test-")
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        patcher = mock.patch.object(self.config, "DESKTOP_DIRS", (str(self.directory),))
        patcher.start()
        self.addCleanup(patcher.stop)

    def desktop(self, command):
        (self.directory / "google-chrome.desktop").write_text(
            "[Desktop Entry]\nExec=" + command + "\nStartupWMClass=Google-chrome\n"
            "[Desktop Action new-private-window]\nExec=env LIBVA_DRIVER_NAME=wrong chrome\n"
        )

    def test_restore_exec_uses_launcher_driver_and_keeps_matching_and_workspace(self):
        self.desktop("env LIBVA_DRIVER_NAME=radeonsi /usr/bin/google-chrome-stable %U")
        probe = self.directory / "probe.py"
        probe.write_text(
            "import os,json,sys\n"
            "print(json.dumps([os.environ['LIBVA_DRIVER_NAME'],sys.argv[1:]]))\n"
        )
        argv = [sys.executable, str(probe), "--restore-last-session", "--profile-directory=Profile 1"]
        cmd = shlex.join(argv)
        saved = {"class": "google-chrome", "cmd": cmd, "spawn": True,
                 "workspace": {"id": 4}, "floating": False, "pinned": False}
        commands = []
        quote = self.hypr.quote_lua_long

        def capture(command):
            commands.append(command)
            return quote(command)

        with (
            mock.patch.object(self.hypr, "quote_lua_long", side_effect=capture),
            mock.patch.object(self.hypr, "dispatch", return_value=True) as dispatch,
            mock.patch.object(self.chromium, "mark_clean_exit") as mark,
            mock.patch.object(self.launch.time, "sleep"),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.launch.launch_saved_windows([saved, dict(saved, spawn=False)], {}, set())
        self.assertEqual(len(commands), 1)
        self.assertIn("workspace = '4 silent'", dispatch.call_args.args[0])
        mark.assert_called_once_with("google-chrome", cmd)
        self.assertEqual(saved["cmd"], cmd)
        self.assertEqual(self.pairing.score_command_match(cmd, argv), 2)
        result = subprocess.run(
            ["sh", "-c", commands[0]], check=True, capture_output=True, text=True,
            env=dict(os.environ, LIBVA_DRIVER_NAME="nvidia"),
        )
        self.assertEqual(json.loads(result.stdout), ["radeonsi", argv[2:]])

    def test_absent_plain_or_malformed_launcher_preserves_command(self):
        cmd = "/opt/google/chrome/chrome --restore-last-session"
        self.assertEqual(self.launch.with_chrome_video_driver(cmd, "google-chrome"), cmd)
        for entry in ["/usr/bin/google-chrome-stable %U", 'env LIBVA_DRIVER_NAME="broken',
                      "env OTHER=value /usr/bin/google-chrome-stable %U"]:
            with self.subTest(entry=entry):
                self.desktop(entry)
                self.assertEqual(self.launch.with_chrome_video_driver(cmd, "google-chrome"), cmd)

    def test_other_apps_never_read_chrome_override(self):
        with mock.patch.object(self.relaunch, "find_desktop_command") as lookup:
            for cls in ["kitty", "org.pwmt.zathura", "brave-browser"]:
                self.assertEqual(self.launch.with_chrome_video_driver("original", cls), "original")
        lookup.assert_not_called()

    def test_only_driver_is_forwarded_and_value_is_shell_quoted(self):
        sentinel = self.directory / "must-not-exist"
        value = f"radeonsi; touch {sentinel}"
        self.desktop(shlex.join([
            "/usr/bin/env", "UNRELATED_SETTING=not-forwarded", "LIBVA_DRIVER_NAME=" + value,
            "/usr/bin/google-chrome-stable",
        ]))
        probe = shlex.join([sys.executable, "-c",
                              "import os,json; print(json.dumps([os.getenv('LIBVA_DRIVER_NAME'),"
                              "os.getenv('UNRELATED_SETTING')]))"])
        cmd = self.launch.with_chrome_video_driver(probe, "google-chrome")
        result = subprocess.run(["sh", "-c", cmd], check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(result.stdout), [value, None])
        self.assertFalse(sentinel.exists())


class PatchInstallTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="chrome-patch-install-")
        self.addCleanup(directory.cleanup)
        self.checkout = Path(directory.name) / "upstream"
        clone(self.checkout)

    def test_clean_install_and_repeat_install(self):
        for _ in range(2):
            result = apply_patch(self.checkout)
            self.assertEqual(result.returncode, 0, result.stderr)
        diff = subprocess.check_output([
            "git", "-C", str(self.checkout), "diff", "--no-ext-diff", "--no-textconv",
            "--no-color", "--binary", "--full-index", "HEAD",
        ])
        self.assertEqual(diff, PATCH.read_bytes())

    def test_unrelated_edits_are_preserved_and_rejected(self):
        file = self.checkout / "README.md"
        original = file.read_bytes() + b"\nlocal change\n"
        file.write_bytes(original)
        self.assertNotEqual(apply_patch(self.checkout).returncode, 0)
        self.assertEqual(file.read_bytes(), original)

    def test_staged_or_untracked_changes_are_rejected(self):
        file = self.checkout / "local-change.txt"
        file.write_text("local change\n")
        self.assertNotEqual(apply_patch(self.checkout).returncode, 0)
        subprocess.run(["git", "-C", str(self.checkout), "add", "local-change.txt"], check=True)
        self.assertNotEqual(apply_patch(self.checkout).returncode, 0)
        self.assertEqual(file.read_text(), "local change\n")


if __name__ == "__main__":
    unittest.main()
