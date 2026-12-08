import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / ".local/bin/scripts/select-clipboard-history.sh"


class ClipboardHistoryTests(unittest.TestCase):
    def test_only_successfully_decoded_selection_reaches_clipboard(self):
        commands = r'''
            cliphist() {
                if [[ $1 == list ]]; then
                    printf '42\tpreview\n'
                else
                    read -r selection
                    [[ $selection == $'42\tpreview' ]] || return 1
                    printf 'first\0last\n'
                    [[ $scenario != decode_failure ]]
                fi
            }
            rofi() {
                case $scenario in
                    cancel) return 1 ;;
                    empty) return 0 ;;
                    *) cat ;;
                esac
            }
            wl-copy() { cat > "$XDG_RUNTIME_DIR/clipboard"; }
            source "$1"
        '''
        for scenario in ("cancel", "empty", "decode_failure", "select"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as tmp:
                clipboard = Path(tmp) / "clipboard"
                clipboard.write_bytes(b"previous")
                result = subprocess.run(
                    ["bash", "-c", commands, "test", SCRIPT],
                    env=dict(os.environ, XDG_RUNTIME_DIR=tmp, scenario=scenario),
                )
                self.assertEqual(result.returncode == 0, scenario != "decode_failure")
                expected = b"first\0last\n" if scenario == "select" else b"previous"
                self.assertEqual(clipboard.read_bytes(), expected)
                self.assertEqual(list(Path(tmp).iterdir()), [clipboard])
