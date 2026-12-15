import os
import subprocess
from itertools import product
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import call, patch

ROOT = Path(__file__).resolve().parents[1] / "system/sandbox"
sys.path[:0] = [str(ROOT), str(ROOT / "network")]
import deploy
import policy
sys.path.insert(0, str(ROOT.parents[1] / "lib/sandbox"))
import network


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
            self.assertIn('iifname "sb-p*" drop', rules)
            self.assertIn('ct status dnat drop', rules)

    def test_names(self):
        item = policy.allocate(dict(name="demo", online=True, lan=False, group=["lab"]), {})
        self.assertEqual(item["exit"]["dev"], "sb-ext1")
        self.assertEqual(item["groups"]["lab"]["bridge"], "sb-br1")
        self.assertEqual(item["groups"]["lab"]["dev"], "sb-p1g1")

    def test_first_request_needs_authentication(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(network,
                UNIT=Path(tmp) / deploy.UNIT.name, SOCKET=str(Path(tmp) / "control")), \
                patch.dict(os.environ, WAYLAND_DISPLAY="wayland-1"), \
                patch.object(network.subprocess, "run") as run:
            network.UNIT.touch()
            run.return_value.returncode = 1
            with self.assertRaises(ValueError):
                network.authorize(Path(tmp))
            run.assert_called_once_with(["/usr/bin/pkexec", "--disable-internal-agent",
                                         "/usr/bin/systemctl", "start", "sandbox-network.service"], timeout=120)
            with patch.object(Path, "is_socket", return_value=True):
                network.authorize(Path(tmp))
                self.assertEqual(run.call_count, 1)


class Deployment(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        paths = {key: self.base / getattr(deploy, key).name
                 for key in ("BASE", "UNIT", "OLD_SOCKET", "OLD_BASE", "OLD_UNIT", "BACKUP", "RUN")}
        paths["BACKUP"] = self.base / "backup"
        self.enterContext(patch.multiple(deploy, **paths))
        self.service = self.enterContext(patch.object(deploy, "service"))
        self.service.return_value = subprocess.CompletedProcess([], 0)

    def legacy(self):
        deploy.OLD_BASE.mkdir()
        (deploy.OLD_BASE / ".managed").touch()
        deploy.OLD_UNIT.write_text("previous deployment")

    def test_deployment(self):
        deploy.deploy("apply", 1000)
        self.assertIn("manager.py 1000", deploy.UNIT.read_text())
        self.assertFalse(deploy.OLD_SOCKET.exists())
        self.assertNotIn("sandbox-network.socket", deploy.UNIT.read_text())
        self.assertNotIn("[Install]", deploy.UNIT.read_text())
        self.assertIn("Type=notify", deploy.UNIT.read_text())
        self.assertFalse(any(c.args[0] in ("enable", "start") for c in self.service.call_args_list))
        latest = (deploy.BACKUP / "latest").read_text()
        deploy.deploy("apply", 1000)
        self.assertEqual((deploy.BACKUP / "latest").read_text(), latest)
        deploy.deploy("restore", 1000)
        self.assertFalse(any(path.exists() for path in (deploy.BASE, deploy.UNIT, deploy.OLD_SOCKET)))

    def test_migration_and_restore(self):
        self.legacy()
        deploy.deploy("apply", 1000)
        self.assertFalse(deploy.OLD_UNIT.exists() or deploy.OLD_BASE.exists())
        self.assertIn(call("disable", "--now", deploy.OLD_UNIT.name), self.service.call_args_list)
        deploy.deploy("restore", 1000)
        self.assertEqual(deploy.OLD_UNIT.read_text(), "previous deployment")
        self.assertIn(call("enable", deploy.OLD_UNIT.name), self.service.call_args_list)
        self.assertIn(call("start", deploy.OLD_UNIT.name), self.service.call_args_list)

    def test_socket_migration_and_restore(self):
        deploy.BASE.mkdir()
        (deploy.BASE / ".managed").touch()
        deploy.UNIT.write_text("Requires=sandbox-network.socket\n")
        deploy.OLD_SOCKET.write_text("ListenSequentialPacket=/run/sandbox-network/control\n")
        deploy.deploy("apply", 1000)
        self.assertFalse(deploy.OLD_SOCKET.exists())
        self.assertIn(call("stop", deploy.OLD_SOCKET.name), self.service.call_args_list)
        self.assertNotIn("sandbox-network.socket", deploy.UNIT.read_text())
        deploy.deploy("restore", 1000)
        self.assertTrue(deploy.OLD_SOCKET.is_file())
        self.assertIn(call("start", deploy.OLD_SOCKET.name), self.service.call_args_list)

    def test_busy_or_unmanaged(self):
        self.legacy()
        state = deploy.RUN / deploy.OLD_BASE.name / "owned.json"
        state.parent.mkdir(parents=True)
        state.touch()
        with self.assertRaises(ValueError):
            deploy.deploy("apply", 1000)
        state.unlink()
        deploy.OLD_SOCKET.write_text("unmanaged")
        with self.assertRaises(ValueError):
            deploy.deploy("apply", 1000)
        self.assertEqual(deploy.OLD_SOCKET.read_text(), "unmanaged")
        self.service.assert_not_called()

    def test_failed_reload_restores_files(self):
        self.legacy()
        def fail(*args, **kwargs):
            if args[0] == "cat":
                raise RuntimeError("injected unit error")
            return subprocess.CompletedProcess(args, 0)
        self.service.side_effect = fail
        with self.assertRaises(RuntimeError):
            deploy.deploy("apply", 1000)
        self.assertEqual(deploy.OLD_UNIT.read_text(), "previous deployment")
        self.assertFalse(deploy.UNIT.exists() or deploy.BASE.exists() or deploy.OLD_SOCKET.exists())
