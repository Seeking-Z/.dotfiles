import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
DISABLED = "[core]\n#[multilib-testing]\n#[multilib]\n#Include = /etc/pacman.d/mirrorlist\n"
ENABLED = DISABLED.replace("#[multilib]\n#", "[multilib]\n")


@unittest.skipIf(os.geteuid() == 0, "The package installer requires a regular user")
class PackageInstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        lists = self.home / ".dotfiles/packages"
        lists.mkdir(parents=True)
        (lists / "pacman.txt").write_text("base\n")  # No Steam dependency.
        (lists / "aur.txt").touch()
        (lists.parent / "lib").symlink_to(ROOT / "lib")
        self.config = self.home / "pacman.conf"
        self.config.write_text(DISABLED)

    def install(self, answer, *, upgrade_status=0):
        # Run the actual edit on a temporary file. No root or network access.
        result = subprocess.run(["bash", "-c", r'''
            uname() { echo x86_64; }
            pacman-conf() {
                local file="$HOME/pacman.conf"
                if [[ $1 == --config ]]; then file=$2; shift 2; fi
                case "$*" in
                    --repo-list) sed -n 's/^\[\(.*\)\]$/\1/p' "$file" ;;
                    "-r multilib Server") grep -Fxq '[multilib]' "$file" && echo mirror ;;
                    *) return 1 ;;
                esac
            }
            sudo() {
                echo "$*" >> "$HOME/calls"
                case "$1" in
                    bash) source "$2"; enable_multilib "$HOME/pacman.conf" ;;
                    pacman)
                        case "$2" in
                            -Syu) return "$UPGRADE_STATUS" ;;
                            -S) grep -Fxq base ;;
                            *) return 1 ;;
                        esac ;;
                    *) return 1 ;;
                esac
            }
            source "$1" --microcode=skip
        ''', "test", ROOT / "scripts/install-packages.sh"], env={
            "HOME": str(self.home), "TMPDIR": str(self.home),
            "PATH": os.defpath, "UPGRADE_STATUS": str(upgrade_status),
        }, input=answer, text=True, capture_output=True, timeout=5)
        calls = self.home / "calls"
        self.calls = calls.read_text().splitlines() if calls.exists() else []
        return result

    def test_enabled_does_not_prompt_or_upgrade(self):
        self.config.write_text(ENABLED)
        result = self.install("")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("[y/N]", result.stderr)
        self.assertEqual(self.calls, ["pacman -S --needed -"])

    def test_decline_default_and_eof_stop_before_sudo(self):
        for answer in ("n\n", "\n", ""):
            with self.subTest(answer=answer):
                result = self.install(answer)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("[y/N]", result.stderr)
                self.assertEqual(self.calls, [])
                self.assertEqual(self.config.read_text(), DISABLED)

    def test_confirm_backs_up_upgrades_then_installs(self):
        result = self.install("Y\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.config.read_text(), ENABLED)
        backup, = self.home.glob("pacman.conf.bak.*")
        self.assertEqual(backup.read_text(), DISABLED)
        self.assertEqual(self.calls[1:], ["pacman -Syu", "pacman -S --needed -"])

    def test_missing_block_and_interrupted_upgrade(self):
        self.config.write_text("[core]\n")
        result = self.install("yes\n", upgrade_status=1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("[multilib]\nInclude = /etc/pacman.d/mirrorlist", self.config.read_text())
        self.assertEqual(self.calls[1:], ["pacman -Syu"])

    def test_nonstandard_block_stops_before_upgrade(self):
        custom = DISABLED.replace("#Include", "#Custom")
        self.config.write_text(custom)
        result = self.install("y\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.config.read_text(), custom)
        self.assertEqual(self.calls[1:], [])
