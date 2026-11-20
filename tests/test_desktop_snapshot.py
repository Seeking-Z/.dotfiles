"""Regression for Chrome disappearing before logind's snapshot callback runs."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1]/".local/bin/scripts/desktop-session.sh"


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="desktop-snapshot-test-")
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name)

    def action(self, action="freeze", active="active", failure=""):
        # Only systemd/locking are replaced. The production file handling runs.
        code = '''
source "$1"
state="$2"
prepared="$state/prepared"
lock_session() { :; }
unit_state="$4"
fail_action="$5"
systemctl() {
    printf '%s\n' "$*" >> "$state/commands"
    [[ "$2" != "$fail_action" ]] || return 1
    if [[ "$2" == show ]]; then echo "$unit_state"; fi
}
"$3"
'''
        return subprocess.run(
            ["bash", "-c", code, "test", str(SCRIPT), str(self.state), action, active, failure],
            text=True, capture_output=True,
        )

    def test_chrome_survives_when_it_already_closed_on_logind(self):
        snapshot = {"saved_at": 100, "windows": [
            {"class": "google-chrome", "workspace": {"id": 3}, "cmd": "chrome --restore-last-session"},
            {"class": "kitty", "workspace": {"id": 1}, "cmd": "kitty"},
        ]}
        source = json.dumps(snapshot).encode()
        (self.state/"session.json").write_bytes(source)
        result = self.action()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.state/"session.json").read_bytes(), source)
        self.assertEqual((self.state/"last-shutdown.json").read_bytes(), source)
        self.assertEqual((self.state/"last-shutdown.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.state/"commands").read_text().splitlines(), [
            "--user show --property=ActiveState --value desktop-autosave.service",
            "--user stop desktop-autosave.service",
        ])
        self.assertTrue((self.state/"prepared").exists())
        self.assertEqual(list(self.state.glob('.shutdown.*')), [])

    def test_repeated_freeze_does_not_replace_the_complete_snapshot(self):
        original = '{"windows":[{"class":"google-chrome"}]}'
        (self.state/"session.json").write_text(original)
        self.assertEqual(self.action().returncode, 0)
        (self.state/"session.json").write_text('{"windows":[]}')
        self.assertEqual(self.action().returncode, 0)
        self.assertEqual((self.state/"last-shutdown.json").read_text(), original)

    def test_invalid_or_missing_snapshot_preserves_previous_backup(self):
        backup = self.state/"last-shutdown.json"
        backup.write_text('{"windows":[{"class":"google-chrome"}]}')
        original = backup.read_bytes()
        self.assertNotEqual(self.action().returncode, 0)
        (self.state/"session.json").write_text('{broken')
        self.assertNotEqual(self.action().returncode, 0)
        self.assertEqual(backup.read_bytes(), original)
        self.assertFalse((self.state/"prepared").exists())

    def test_intentionally_empty_desktop_stays_empty(self):
        source = '{"windows":[]}'
        (self.state/"session.json").write_text(source)
        self.assertEqual(self.action().returncode, 0)
        self.assertEqual((self.state/"last-shutdown.json").read_text(), source)

    def test_failed_daemon_stop_does_not_copy_or_mark_success(self):
        (self.state/"session.json").write_text('{"windows":[]}')
        self.assertNotEqual(self.action(failure="stop").returncode, 0)
        self.assertFalse((self.state/"last-shutdown.json").exists())
        self.assertFalse((self.state/"prepared").exists())

    def test_thaw_keeps_intent_until_start_succeeds(self):
        (self.state/"session.json").write_text('{"windows":[]}')
        self.assertEqual(self.action().returncode, 0)
        self.assertNotEqual(self.action("thaw", failure="start").returncode, 0)
        self.assertTrue((self.state/"prepared.autosave").exists())
        self.assertEqual(self.action("thaw").returncode, 0)
        self.assertEqual(self.action("thaw").returncode, 0)
        self.assertEqual((self.state/"commands").read_text().count("--user start "), 2)
        self.assertFalse((self.state/"prepared.autosave").exists())
        self.assertFalse((self.state/"prepared").exists())

    def test_thaw_preserves_manual_stop_and_unrelated_logout(self):
        (self.state/"session.json").write_text('{"windows":[]}')
        self.assertEqual(self.action(active="inactive").returncode, 0)
        self.assertEqual(self.action("thaw").returncode, 0)
        self.assertFalse((self.state/"prepared").exists())
        (self.state/"prepared").touch()  # An explicit logout has prepared its snapshot.
        self.assertEqual(self.action("thaw").returncode, 0)
        self.assertTrue((self.state/"prepared").exists())
        self.assertNotIn("--user start ", (self.state/"commands").read_text())

    def test_incomplete_freeze_keeps_original_recovery_intent(self):
        self.assertNotEqual(self.action().returncode, 0)  # No snapshot yet.
        self.assertNotEqual(self.action(active="inactive").returncode, 0)
        self.assertEqual(self.action("thaw").returncode, 0)
        self.assertIn("--user start ", (self.state/"commands").read_text())


if __name__ == "__main__":
    unittest.main()
