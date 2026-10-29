"""Offline Neovim checks using the installed plugins at the repository's lock revisions."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class NvimConfigTests(unittest.TestCase):
    def test_parser_failures_and_service_commands(self):
        if not shutil.which("nvim"):
            self.skipTest("Neovim is required")
        data = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
        plugins = data / "nvim/lazy"
        ts = plugins / "nvim-treesitter"
        if not ts.is_dir():
            self.skipTest("Local nvim-treesitter checkout is required for offline checks")
        revision = subprocess.check_output(["git", "-C", str(ts), "rev-parse", "HEAD"], text=True).strip()
        locked = json.loads((ROOT / ".config/nvim/lazy-lock.json").read_text())["nvim-treesitter"]["commit"]
        self.assertEqual(revision, locked, "Validate against the locked plugin revision")
        with tempfile.TemporaryDirectory(prefix="dotfiles-nvim-offline-") as tmp:
            env = dict(os.environ, REVIEW_ROOT=str(ROOT), REVIEW_NVIM_PLUGINS=str(plugins))
            for kind in ("DATA", "CACHE", "STATE", "CONFIG"):
                env[f"XDG_{kind}_HOME"] = str(Path(tmp) / kind.lower())
            result = subprocess.run(["nvim", "--headless", "-u", "NONE", "-i", "NONE",
                                     "-l", str(ROOT / "tests/check_nvim.lua")],
                                    env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
