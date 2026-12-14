import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
CUSTOM = ROOT / ".oh-my-zsh/custom"
HELPER = CUSTOM / "fzf-helper"


@unittest.skipUnless(all(shutil.which(x) for x in ("zsh", "fzf", "fd", "rg", "bat", "eza")),
                     "requires Zsh and the productivity tools")
class ProductivityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = dict(HOME=temp.name, PATH=os.defpath, LC_ALL="C.UTF-8",
                        SHELL="/usr/bin/zsh", TERM="xterm-256color", TMUX_TMPDIR=temp.name)
        self.project = self.home / "project"
        self.project.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.project, env=self.env, check=True)
        (self.project / ".git/hidden-example").write_text("HiddenContent\n")
        (self.project / ".gitignore").write_text("ignored/\n")
        (self.project / "ignored").mkdir()
        self.filename = "ignored/测试 file:1's.txt"
        (self.project / self.filename).write_text("before\n" * 49 + "SampleMatch(42)\n" + "after\n" * 300)

    def run_tool(self, *args, **env):
        return subprocess.check_output(args, cwd=self.project, env=self.env | env, text=True, timeout=5)

    def test_search_and_previews(self):
        def helper(*args, **env):
            return self.run_tool("zsh", "-f", HELPER, *args, **env)

        self.assertEqual(helper("search", ""), "")
        self.assertEqual(helper("search", "SAMPLEMATCH"), "")
        self.assertIn(".git/hidden-example", helper("search", "hiddencontent"))
        self.assertIn(f"{self.filename}\t50\tSampleMatch(42)", helper("search", "samplematch("))
        self.assertIn("SampleMatch(42)", helper("preview", self.filename, "50"))
        self.assertEqual(len(helper("preview", self.filename).splitlines()), 300)
        self.assertIn("hidden-example", helper("preview", "."))
        (self.project / "binary").write_bytes(b"\0" * 128)
        self.assertIn("128 bytes", helper("preview", "binary"))

    def test_missing_dependencies(self):
        tools = self.home / "bin"
        tools.mkdir()
        for name in ("file", "sed", "zsh"):
            (tools / name).symlink_to(shutil.which(name))
        script = '''
            alias ls=original
            source "$1/aliases.zsh"
            source "$1/fzf.zsh"
            [[ $aliases[ls] == original && ! -v aliases[b] && ! -v functions[ff] ]]
        '''
        self.run_tool("zsh", "-fc", script, "test", CUSTOM, PATH=str(tools))
        preview = self.run_tool("zsh", "-f", HELPER, "preview", self.filename, PATH=str(tools))
        self.assertEqual(preview.splitlines()[49], "SampleMatch(42)")
        (tools / "fzf").symlink_to(shutil.which("fzf"))
        result = subprocess.run(["zsh", "-fc", 'source "$1/fzf.zsh"; ff; ft', "test", CUSTOM],
                                env=self.env | {"PATH": str(tools)}, capture_output=True, text=True)
        self.assertEqual(result.returncode, 127)
        self.assertIn("Missing command: fd", result.stderr)
        self.assertIn("Missing command: rg", result.stderr)

    def test_aliases(self):
        def listing(cmd):
            return self.run_tool("zsh", "-fc", 'source "$1/aliases.zsh"; eval "$2"', "test", CUSTOM, cmd)
        self.assertNotIn(".gitignore", listing("ls ."))
        self.assertIn(".gitignore", listing("l ."))
        self.assertIn("Git", listing("ll ."))
        self.assertIn(".gitignore", listing("la ."))
        self.assertIn("hidden-example", listing("lt ."))
        self.assertIn("GNU coreutils", listing("command ls --version"))
        self.assertEqual(listing("b .gitignore"), "ignored/\n")
        os.utime(self.project / ".gitignore", (0, 0))
        (self.project / "latest").touch()
        output = listing("lmt .")
        self.assertLess(output.index("latest"), output.index(".gitignore"))

    @unittest.skipUnless(shutil.which("tmux"), "requires tmux")
    def test_interactive_search(self):
        # Load the real .zshrc with a minimal Oh My Zsh loader. No network or user history.
        (self.home / ".dotfiles").symlink_to(ROOT)
        (self.home / ".zshrc").symlink_to(ROOT / ".zshrc")
        omz = self.home / ".oh-my-zsh"
        omz.mkdir()
        (omz / "oh-my-zsh.sh").write_text('''
            for config in "$ZSH_CUSTOM"/*.zsh; do source "$config"; done
            PS1="ready> "
        ''')
        editor = self.home / "nvim"
        editor.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$HOME/args"\n')
        editor.chmod(0o755)
        self.env["PATH"] = f"{self.home}:{os.defpath}"

        def tmux(*args):
            return self.run_tool("tmux", *args)

        def wait_for(text, *, visible=True):
            for _ in range(100):
                screen = tmux("capture-pane", "-p")
                if (text in screen) == visible:
                    return
                time.sleep(0.04)
            self.fail(f"Expected {text!r} visible={visible} in {screen!r}")

        def finish(key="Enter"):
            tmux("send-keys", key)
            wait_for("╭─", visible=False)

        tmux("-f", "/dev/null", "new-session", "-d", "-x", "120", "-y", "32", "exec zsh -i")
        self.addCleanup(tmux, "kill-server")
        wait_for("ready>")
        tmux("send-keys", "source ~/.zshrc; bindkey -M viins '^R'; bindkey -M vicmd '^R'", "Enter")
        wait_for('"^R" redo')
        wait_for('"^R" fzf-history-widget')
        tmux("send-keys", "echo keep", "C-t")
        wait_for("╭─")
        tmux("send-keys", "hidden-example")
        wait_for("HiddenContent")
        finish("Escape")
        tmux("send-keys", "Enter")
        wait_for("\nkeep\n")
        tmux("send-keys", "echo ignored/**", "Tab")
        wait_for("before")
        finish()
        tmux("send-keys", "Enter")
        wait_for(self.filename)
        tmux("send-keys", "ff hidden-example", "Enter")
        wait_for("HiddenContent")
        finish()
        tmux("send-keys", "cat ~/args", "Enter")
        wait_for("./.git/hidden-example")
        tmux("resize-window", "-x", "80")
        tmux("send-keys", "ft", "Enter")
        wait_for("0/0")
        tmux("send-keys", "samplematch(")
        wait_for("before")
        finish()
        tmux("send-keys", "cat ~/args", "Enter")
        wait_for("+50")
        self.assertEqual((self.home / "args").read_text().splitlines(), ["+50", "--", "./" + self.filename])
        tmux("send-keys", "fcd ignored", "Enter")
        wait_for("└──")
        finish()
        tmux("send-keys", "pwd", "Enter")
        wait_for(str(self.project / "ignored"))
