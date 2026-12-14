from itertools import product
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "system/sandbox"
sys.path[:0] = [str(ROOT), str(ROOT / "network")]
import deploy
import policy


class Networking(unittest.TestCase):
    def test_matrix(self):
        routes = [dict(dst="default", dev="wire"), dict(dst="192.168.30.0/23",
                  protocol="kernel", dev="wire", scope="link")]
        link = policy.uplink(routes, {"wire"})
        self.assertIsNone(policy.uplink(routes, {"different"}))
        with self.assertRaises(ValueError):
            policy.uplink([*routes, dict(dst="10.232.0.0/16")], {"wire"})
        for online, lan, group, gui, share in product((False, True), repeat=5):
            req = dict(name="client", online=online, lan=lan, group=["lab"] if group else [])
            active = {"client": policy.allocate(req, {})} if online or lan or group else {}
            rules = policy.rules(active, link)
            self.assertEqual("masquerade" in rules, online or lan)
            self.assertEqual("ip daddr 10.0.0.0/8 drop" in rules, online)
            self.assertEqual("ip daddr { 192.168.30.0/23 } accept" in rules, lan)
            self.assertNotIn("@", rules)
            self.assertIn('iifname "dsp*" drop', rules)
            self.assertIn('ct status dnat drop', rules)

    def test_deployment(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(deploy,
                BASE=Path(tmp) / "base", UNIT=Path(tmp) / deploy.UNIT.name,
                BACKUP=Path(tmp) / "backup"), patch.object(deploy, "service"):
            # No system file or manager is involved. Only the real staging tree is read.
            deploy.deploy("apply", 1000)
            self.assertIn("manager.py 1000", deploy.UNIT.read_text())
            self.assertTrue((deploy.BASE / ".managed").exists())
            deploy.deploy("restore", 1000)
            self.assertFalse(deploy.UNIT.exists())
            self.assertFalse(deploy.BASE.exists())

    def test_failed_activation_restores_files(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(deploy,
                BASE=Path(tmp) / "base", UNIT=Path(tmp) / deploy.UNIT.name,
                BACKUP=Path(tmp) / "backup"), patch.object(deploy, "service") as service:
            def activate(*args):
                if args[0] == "enable":
                    raise RuntimeError("injected activation failure")
            service.side_effect = activate
            with self.assertRaises(RuntimeError):
                deploy.deploy("apply", 1000)
            self.assertFalse(deploy.UNIT.exists())
            self.assertFalse(deploy.BASE.exists())
