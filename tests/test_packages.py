"""Package transactions use command substitutes; locking and file publication are real."""

import fcntl
import os
from pathlib import Path
import shlex
import signal
import subprocess
import time
import unittest

from test_shell_p1 import ROOT, ShellFixture


class PackageTests(ShellFixture):
    def setUp(self):
        super().setUp()
        self.packages = self.work / "package lists"
        self.packages.mkdir()
        self.native = self.packages / "pacman.txt"
        self.foreign = self.packages / "aur.txt"
        self.native.write_text("original-native\n")
        self.foreign.write_text("desired-aur\n")
        self.native.chmod(0o640)
        self.scripts = {}
        # Change only the data path in fixture copies; never repurpose HOME.
        for name in ("install-packages", "update-packages"):
            code = (ROOT / f".local/bin/scripts/{name}.sh").read_text()
            code = code.replace('pkg_dir="$HOME/.dotfiles/packages"',
                                'pkg_dir=' + shlex.quote(str(self.packages)))
            script = self.work / f"{name}.sh"
            script.write_text(code)
            self.scripts[name] = script
        self.env["REVIEW_UPDATE"] = str(self.scripts["update-packages"])
        self.env["TMPDIR"] = str(self.work)
        self.command("sudo", 'exec "$@"\n')
        self.command("pacman", '''
case "$1" in
    -Qqen) printf 'z-native\na-native\n' ;;
    -Qqem) printf 'current-aur\n' ;;
    -S)
        [[ ! -e /proc/$$/fd/9 ]] || exit 91
        printf '%s\\n' "$*" >> "$REVIEW_DIR/transactions"
        if [[ ${@: -1} == - ]]; then cat > "$REVIEW_DIR/native-input"; fi
        bash "$REVIEW_UPDATE" || exit
        exit "${REVIEW_INSTALL_EXIT:-0}"
        ;;
    *) exit 92 ;;
esac
''')
        self.command("yay", '''
[[ ! -e /proc/$$/fd/9 ]] || exit 91
cat > "$REVIEW_DIR/aur-input"
bash "$REVIEW_UPDATE" || exit
exit "${REVIEW_AUR_EXIT:-0}"
''')

    def run_script(self, name, **kwargs):
        return subprocess.run(["bash", str(self.scripts[name])], env=self.env,
                              capture_output=True, text=True, timeout=5, **kwargs)

    def assert_original(self):
        self.assertEqual(self.native.read_text(), "original-native\n")
        self.assertEqual(self.foreign.read_text(), "desired-aur\n")
        self.assertFalse(list(self.packages.glob(".update-packages.*")))

    def test_update_sorts_preserves_mode_and_skips_identical_files(self):
        result = self.run_script("update-packages")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.native.read_text(), "a-native\nz-native\n")
        self.assertEqual(self.foreign.read_text(), "current-aur\n")
        self.assertEqual(self.native.stat().st_mode & 0o777, 0o640)
        before = (self.native.stat().st_ino, self.foreign.stat().st_ino)
        self.assertEqual(self.run_script("update-packages").returncode, 0)
        self.assertEqual(before, (self.native.stat().st_ino, self.foreign.stat().st_ino))

    def test_each_query_failure_preserves_both_lists(self):
        for flags in ("-Qqen", "-Qqem"):
            for status, stdout, stderr in ((23, "partial", "failed"), (1, "", "bad db"),
                                           (1, "partial", ""), (0, "data", "db warning")):
                with self.subTest(flags=flags, status=status, stdout=stdout, stderr=stderr):
                    self.command("pacman", f'''if [[ $1 == {flags} ]]; then
printf %s {shlex.quote(stdout)}
printf %s {shlex.quote(stderr)} >&2
exit {status}
fi
echo new-native
''')
                    result = self.run_script("update-packages")
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn("Package lists updated.", result.stdout)
                    self.assert_original()

    def test_no_matching_packages_is_valid_empty_list(self):
        self.command("pacman", 'if [[ $1 == -Qqem ]]; then exit 1; fi\necho native\n')
        result = self.run_script("update-packages")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.foreign.read_text(), "")

    def test_sort_failure_preserves_both_lists(self):
        self.command("sort", "exit 17\n")
        self.assertNotEqual(self.run_script("update-packages").returncode, 0)
        self.assert_original()

    def test_second_publish_failure_reports_partial_update(self):
        self.command("mv", '''[[ ${@: -1} != */aur.txt ]] || exit 19
exec /usr/bin/mv "$@"
''')
        result = self.run_script("update-packages")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already updated: pacman.txt", result.stderr)
        self.assertEqual(self.foreign.read_text(), "desired-aur\n")
        self.assertEqual(self.native.read_text(), "a-native\nz-native\n")

    def test_lock_conflict_skips_update_and_rejects_install(self):
        fd = os.open(self.packages, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = self.run_script("update-packages")
            self.assertEqual(result.returncode, 0)
            self.assertIn("skipped", result.stdout)
            self.assertNotEqual(self.run_script("install-packages").returncode, 0)
            self.assert_original()
        finally:
            os.close(fd)
        self.assertEqual(self.run_script("update-packages").returncode, 0)

    def test_lock_error_is_not_reported_as_skip(self):
        self.command("flock", "exit 66\n")
        result = self.run_script("update-packages")
        self.assertEqual(result.returncode, 66)
        self.assertNotIn("skipped", result.stdout)
        self.assert_original()

    def test_install_hooks_cannot_shrink_aur_input(self):
        result = self.run_script("install-packages")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.work / "native-input").read_text(), "original-native\n")
        self.assertEqual((self.work / "aur-input").read_text(), "desired-aur\n")
        self.assertEqual(result.stdout.count("update skipped"), 2)
        self.assert_original()

    def test_install_failure_keeps_source_lists_and_releases_lock(self):
        for variable in ("REVIEW_INSTALL_EXIT", "REVIEW_AUR_EXIT"):
            with self.subTest(stage=variable):
                self.env[variable] = "24"
                result = self.run_script("install-packages")
                self.env.pop(variable)
                self.assertEqual(result.returncode, 24, result.stderr)
                self.assertNotIn("Package installation completed.", result.stdout)
                self.assert_original()
        self.assertEqual(self.run_script("update-packages").returncode, 0)

    def test_missing_input_fails_before_any_transaction(self):
        self.foreign.unlink()
        result = self.run_script("install-packages")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.work / "transactions").exists())

    def test_empty_lists_skip_all_package_managers(self):
        self.native.write_text("")
        self.foreign.write_text("")
        result = self.run_script("install-packages")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.work / "transactions").exists())
        self.assertFalse((self.work / "aur-input").exists())

    def test_yay_bootstrap_also_protects_lists(self):
        # The fixture command shadows the host yay but hides it from the initial lookup.
        code = self.scripts["install-packages"].read_text().replace(
            'if command -v yay >/dev/null 2>&1; then', 'if false; then')
        self.scripts["install-packages"].write_text(code)
        self.command("git", 'mkdir -p -- "${@: -1}"\n')
        self.command("makepkg", 'bash "$REVIEW_UPDATE"\n')
        result = self.run_script("install-packages")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("update skipped"), 4)
        self.assertEqual((self.work / "aur-input").read_text(), "desired-aur\n")
        self.assert_original()

    def test_interrupted_install_preserves_lists_and_releases_lock(self):
        self.command("pacman", 'touch "$REVIEW_DIR/started"\nexec sleep 30\n')
        process = subprocess.Popen(["bash", str(self.scripts["install-packages"])],
                                   env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, start_new_session=True)
        try:
            deadline = time.monotonic() + 3
            while not (self.work / "started").exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue((self.work / "started").exists())
            os.killpg(process.pid, signal.SIGTERM)
            process.communicate(timeout=3)
            self.assertNotEqual(process.returncode, 0)
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate()
        self.assert_original()
        fd = os.open(self.packages, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(fd)


if __name__ == "__main__":
    unittest.main()
