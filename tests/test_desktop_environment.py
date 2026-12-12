import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / ".local/bin/scripts/sync-desktop-environment.sh"


class DesktopEnvironmentTests(unittest.TestCase):
    def test_relogin_refreshes_new_panes_and_removes_old_audio_address(self):
        self.check_relogin("main")

    def test_relogin_without_main_refreshes_survivor_and_future_main(self):
        self.check_relogin("work")

    def check_relogin(self, survivor):
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "HOME": tmp, "PATH": os.defpath, "TMUX_TMPDIR": tmp,
                "DISPLAY": ":0", "PULSE_SERVER": "unix:/old/audio",
            }
            def tmux(*args):
                return subprocess.check_output(["tmux", *args], env=env, text=True)

            tmux("-f", "/dev/null", "new-session", "-d", "-s", survivor, "sleep 60")
            try:
                # An existing session can override the server's environment.
                tmux("set-environment", "-t", survivor, "HYPRLAND_INSTANCE_SIGNATURE", "old")
                tmux("set-environment", "-t", survivor, "PULSE_SERVER", "unix:/old/session")
                env.update(WAYLAND_DISPLAY="wayland-7", DISPLAY=":3",
                           HYPRLAND_INSTANCE_SIGNATURE="new-instance", QT_IM_MODULE="fcitx")
                del env["PULSE_SERVER"]
                # Only replace the manager and activation bus. Use a real private tmux server.
                subprocess.run(["bash", "-c", '''
                    systemctl() { printf '%s\\n' "$@" > "$HOME/removed"; }
                    dbus-update-activation-environment() { printf '%s\\n' "$@" > "$HOME/imported"; }
                    source "$1"
                ''', "test", str(SCRIPT)], env=env, check=True)
                imported = (Path(tmp) / "imported").read_text().splitlines()
                for name in ("WAYLAND_DISPLAY", "QT_IM_MODULE", "DOTFILES_TMUX_DESKTOP_READY=1"):
                    self.assertIn(name, imported)
                self.assertIn("PULSE_SERVER", (Path(tmp) / "removed").read_text().splitlines())
                if survivor != "main":
                    tmux("new-session", "-d", "-s", "main", "sleep 60")
                for session in dict.fromkeys(("main", survivor)):
                    with self.subTest(session=session):
                        tmux("new-window", "-d", "-t", session + ":",
                             'env > "$HOME/pane"; tmux wait-for -S captured')
                        subprocess.run(["tmux", "wait-for", "captured"], env=env, timeout=5, check=True)
                        pane = dict(line.split("=", 1) for line in (Path(tmp) / "pane").read_text().splitlines())
                        for name in ("DISPLAY", "WAYLAND_DISPLAY", "QT_IM_MODULE", "HYPRLAND_INSTANCE_SIGNATURE"):
                            self.assertEqual(pane[name], env[name])
                        self.assertNotIn("PULSE_SERVER", pane)
            finally:
                tmux("kill-server")
