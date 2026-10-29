"""Opt-in network integration check; tools/parsers are installed only in a temporary directory."""

import json
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
PLUGINS = ("mason.nvim", "mason-lspconfig.nvim", "nvim-lspconfig", "cmp-nvim-lsp",
           "conform.nvim", "nvim-treesitter")


def main():
    data = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
    plugins = data / "nvim/lazy"
    lock = json.loads((ROOT / ".config/nvim/lazy-lock.json").read_text())
    for name in PLUGINS:
        revision = subprocess.check_output(
            ["git", "-C", str(plugins / name), "rev-parse", "HEAD"], text=True).strip()
        if revision != lock[name]["commit"]:
            raise RuntimeError(f"{name} does not match lazy-lock.json")
    with tempfile.TemporaryDirectory(prefix="dotfiles-nvim-cold-") as tmp:
        env = dict(os.environ, REVIEW_ROOT=str(ROOT), REVIEW_NVIM_PLUGINS=str(plugins), REVIEW_TMP=tmp)
        for kind in ("CONFIG", "DATA", "CACHE", "STATE"):
            env[f"XDG_{kind}_HOME"] = str(Path(tmp) / kind.lower())
        # npm otherwise uses a cache in the real home directory.
        env["npm_config_cache"] = str(Path(tmp) / "npm-cache")
        result = subprocess.run(["nvim", "--headless", "-u", "NONE", "-i", "NONE", "-l",
                                 str(ROOT / "tests/check_nvim_cold.lua")], env=env, timeout=900)
        return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
