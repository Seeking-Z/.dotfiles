import contextlib
import io
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib/sandbox"))
import launcher
import snapshot


class Arguments(unittest.TestCase):
    def test_prompt_permissions(self):
        for flags, expected in (
            ("", "OFFLINE"),
            ("--lan", "LAN"),
            ("--gui --software", "OFFLINE GUI SW"),
            ("--online --share", "ONLINE SHARE"),
            ("--group web --group web", "OFFLINE GROUP=web"),
            ("--gui --share --online --lan --group web --group db",
             "ONLINE+LAN GROUP=web,db SHARE GUI GPU"),
        ):
            opts = launcher.parse(["--name", "api", *flags.split(), "--", "echo", "private"])
            self.assertEqual(launcher.prompt_label(vars(opts)), "sandbox/api " + expected)

    def test_permissions(self):
        for flags in product([False, True], repeat=5):
            args = [f"--{key}" for key, on in zip(("online", "lan", "share", "gui"), flags) if on]
            if flags[-1]:
                args.extend(["--group", "lab", "--group", "lab"])
            opts = launcher.parse([*args, "--", "printf", "%s", "--share"])
            self.assertEqual((opts.online, opts.lan, opts.share, opts.gui, bool(opts.group)), flags)
            self.assertLessEqual(len(opts.group), 1)
            self.assertEqual(opts.command, ["printf", "%s", "--share"])

    def test_invalid(self):
        groups = "--group a --group b --group c --group d"
        launcher.parse(groups.split())
        with contextlib.redirect_stderr(io.StringIO()):
            for invalid in ("--software", "--on", "--group A", "--name ../x", "--list --share",
                            "--group " + "x"*33, "--check -- sh", groups + " --online",
                            groups + " --lan", groups + " --group e"):
                with self.assertRaises(SystemExit, msg=invalid):
                    launcher.parse(invalid.split())


class Gate(unittest.TestCase):
    def test_no_exec_on_incomplete_isolation(self):
        from unittest.mock import patch
        with patch.object(launcher.check, "baseline", side_effect=RuntimeError("isolation")), \
                patch.object(sys, "argv", ["check", '{"check":false,"gui":false}', "true"]), \
                patch.object(launcher.check.os, "execvp") as execvp:
            with self.assertRaises(RuntimeError):
                launcher.check.main()
            execvp.assert_not_called()


class Snapshot(unittest.TestCase):
    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            src = base / "repo"
            dest = base / "copy"
            conf = src / "conf"
            conf.mkdir(parents=True)
            allow = base / "allow"
            allow.write_text("conf\n")
            subprocess.run(["git", "init", "-q", src], check=True)
            for name in ("staged", "ignored", "deleted"):
                (conf / name).write_text("old")
            subprocess.run(["git", "-C", src, "add", "."], check=True)
            (src / ".gitignore").write_text("ignored\n*.log\n")
            (conf / "deleted").unlink()
            (conf / "staged").write_text("current")
            (conf / "fresh").write_text("new")
            (conf / "external").symlink_to(base)
            (conf / "id_ed25519").write_text("test")
            (conf / "auth.lua").write_text('local api_key = "abc"')
            (conf / "key").write_text("-----BEGIN OPENSSH PRIVATE KEY-----")
            (conf / "config").write_text("AllowInputMethodForPassword=False")
            snapshot.export(dest, src, allow)
            self.assertEqual({p.name: p.read_text() for p in (dest / "conf").iterdir()},
                             {"staged": "current", "fresh": "new", "config": "AllowInputMethodForPassword=False"})


class Sharing(unittest.TestCase):
    def test_pin(self):
        import os
        import share
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            args, ids = share.mounts(home)
            os.close(int(args[1]))
            os.close(int(args[4]))
            self.assertEqual(args[0::3], ["--ro-bind-fd", "--bind-fd"])
            self.assertNotEqual(ids["input"], ids["output"])
            (home / "Sandbox/input").rmdir()
            (home / "Sandbox/input").symlink_to(home)
            with self.assertRaises(OSError):
                share.mounts(home)
            (home / "Sandbox").rename(home / "original")
            (home / "Sandbox").symlink_to(home / "original")
            with self.assertRaises(OSError):
                share.mounts(home)
