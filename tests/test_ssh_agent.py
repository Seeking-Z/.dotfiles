"""Load the real shell configs with isolated agent values; never contact an agent."""

import os
import subprocess
import tempfile
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class AgentEnvironmentTests(unittest.TestCase):
    def test_inheritance_and_local_fallback_in_both_shells(self):
        with tempfile.TemporaryDirectory(prefix="dotfiles-agent-") as tmp:
            for shell, config, flags in (("bash", ".bashrc", ["--noprofile", "--norc", "-ic"]),
                                          ("zsh", ".zshenv", ["-dfc"])):
                for inherited, runtime, expected in (
                    ("/forwarded/socket", tmp, "/forwarded/socket"),
                    ("/other/agent", None, "/other/agent"),
                    (None, tmp, tmp + "/ssh-agent.socket"),
                    ("", tmp, tmp + "/ssh-agent.socket"),
                    (None, None, "<unset>"),
                    (None, "relative", "<unset>"),
                    (None, tmp + "/missing", "<unset>"),
                ):
                    with self.subTest(shell=shell, inherited=inherited, runtime=runtime):
                        env = dict(os.environ)
                        env.pop("SSH_AUTH_SOCK", None)
                        env.pop("XDG_RUNTIME_DIR", None)
                        if inherited is not None:
                            env["SSH_AUTH_SOCK"] = inherited
                        if runtime is not None:
                            env["XDG_RUNTIME_DIR"] = runtime
                        code = 'source "$1"; printf "agent=%s\\n" "${SSH_AUTH_SOCK-<unset>}"'
                        result = subprocess.run([shell, *flags, code, "review", str(ROOT / config)],
                                                env=env, capture_output=True, text=True, timeout=5)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertIn("agent=" + expected + "\n", result.stdout)


if __name__ == "__main__":
    unittest.main()
