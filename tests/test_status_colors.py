import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POWERLINE = ROOT / ".config/tmux-powerline"


class StatusColorsTests(unittest.TestCase):
    def test_shared_colors(self):
        lua = (ROOT / ".config/nvim/lua/colors.lua").read_text()
        theme = (POWERLINE / "themes/my-themes.sh").read_text()
        tmux = (ROOT / ".tmux.conf").read_text()
        colors = dict(re.findall(r'(\w+)\s*=\s*"(#[0-9a-f]{6})"', lua))
        roles = "bar text muted ink active normal command selection warning error teal surface"
        for role in roles.split():
            with self.subTest(role=role):
                self.assertIn(f"{role}='{colors[role]}'", theme)
        for option, role in {
            "pane-active-border-style": "active",
            "pane-border-style": "surface",
            "message-command-style": "command",
            "window-status-activity-style": "warning",
            "window-status-bell-style": "error",
        }.items():
            self.assertRegex(tmux, rf"(?m)^set -g {option} .*{colors[role]}")
        self.assertIn(f"set -g mode-style 'fg={colors['text']},bg={colors['selection']}'", tmux)

    def test_path_width_and_literal_text(self):
        for width, directory, expected in [
            (120, "/home/test/a project/src", "~/a project/src"),
            (60, "/home/test/a project/src", "src"),
            (60, "/", "/"),
            (60, "/tmp/abcdefghijklmnop", "…defghijklmnop"),
            (60, "/tmp/#{pane_id}", "##{pane_id}"),
        ]:
            with self.subTest(width=width, directory=directory):
                result = subprocess.check_output(
                    ["bash", "-c", '''
                        HOME=/home/test
                        TMUX_POWERLINE_SEG_PWD_MAX_LEN=40
                        source "$1"
                        row="$2 $3"
                        tmux() { printf '%s' "$row"; }
                        run_segment
                    ''', "test", str(POWERLINE / "segments/status_path.sh"), str(width), directory],
                    text=True,
                )
                self.assertEqual(result, expected)
