"""Real D-Bus/fd integration; never contacts the host login manager."""
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time
import unittest

from fake_logind import FakeLogind

WATCHER = Path(__file__).resolve().parents[1]/".local/bin/scripts/desktop-shutdown.py"
WORKER = """
import importlib.util, sys
from gi.repository import Gio
spec = importlib.util.spec_from_file_location('watcher', sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
connection = Gio.DBusConnection.new_for_address_sync(sys.argv[2],
    Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
watcher = module.ShutdownWatcher(connection, [sys.executable, sys.argv[3]])
sys.exit(watcher.run())
"""
ACTION = """
from pathlib import Path
import subprocess, sys, time
root = Path(__file__).parent
action = sys.argv[1]
with (root/'events').open('a') as stream:
    stream.write(action+'\\n')
mode = (root/'mode').read_text()
if action == 'freeze' and mode == 'timeout':
    subprocess.Popen([sys.executable, '-c',
        'import time,pathlib,sys; time.sleep(1.5); pathlib.Path(sys.argv[1]).touch()', str(root/'late-write')])
    time.sleep(5)
if action == 'freeze' and mode == 'fail':
    sys.exit(7)
if action == 'thaw' and mode == 'fail-thaw':
    sys.exit(8)
"""


class ShutdownTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="dotfiles-shutdown-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root/"action.py").write_text(ACTION)
        (self.root/"mode").write_text("success")
        self.bus = FakeLogind()
        self.worker = None

    def tearDown(self):
        if self.worker:
            if self.worker.poll() is None:
                self.worker.terminate()
            self.worker.wait(timeout=5)
            self.worker.stdout.close()
            self.worker.stderr.close()
        self.bus.close()

    def start(self, ready=True):
        self.worker = subprocess.Popen(
            [sys.executable, "-c", WORKER, str(WATCHER), self.bus.address, str(self.root/"action.py")],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        if ready:
            self.assertTrue(select.select([self.worker.stdout], [], [], 5)[0])
            line = self.worker.stdout.readline()
            self.assertIn("watching logind", line)
            self.assertFalse(self.bus.released(-1))

    def wait(self, condition):
        deadline = time.monotonic()+4
        while time.monotonic() < deadline:
            if condition():
                return
            time.sleep(.02)
        self.fail("expected state did not arrive")

    def events(self):
        path = self.root/"events"
        return path.read_text().splitlines() if path.exists() else []

    def test_shutdown_duplicate_cancel_and_reacquire(self):
        self.start()
        self.assertEqual(self.bus.requests[0][0], "shutdown")
        self.assertEqual(self.bus.requests[0][3], "delay")
        self.bus.emit(True, "PrepareForSleep")
        time.sleep(.1)
        self.assertEqual(self.events(), ["thaw"])
        self.bus.emit(True)
        self.wait(lambda: self.bus.released())
        self.assertEqual(self.events(), ["thaw", "freeze"])
        self.bus.emit(True)
        self.bus.emit(False)
        self.wait(lambda: self.events() == ["thaw", "freeze", "thaw"])
        self.assertEqual(len(self.bus.readers), 2)
        self.assertFalse(self.bus.released(1))
        self.bus.emit(True)
        self.wait(lambda: self.bus.released(1))
        self.assertEqual(self.events(), ["thaw", "freeze", "thaw", "freeze"])

    def test_failed_save_releases_lock_and_can_resume(self):
        (self.root/"mode").write_text("fail")
        self.start()
        self.bus.emit(True)
        self.wait(lambda: self.bus.released())
        self.assertIsNone(self.worker.poll())
        self.bus.emit(False)
        self.wait(lambda: self.events() == ["thaw", "freeze", "thaw"])

    def test_restart_retries_failed_thaw_before_ready(self):
        self.start()
        self.bus.emit(True)
        self.wait(lambda: self.bus.released())
        (self.root/"mode").write_text("fail-thaw")
        self.bus.emit(False)
        self.assertNotEqual(self.worker.wait(timeout=5), 0)
        self.worker.stdout.close()
        self.worker.stderr.close()
        self.start(ready=False)
        self.assertNotEqual(self.worker.wait(timeout=5), 0)
        self.assertNotIn("watching logind", self.worker.stdout.read())
        self.worker.stdout.close()
        self.worker.stderr.close()
        (self.root/"mode").write_text("success")
        self.start()
        self.assertEqual(self.events(), ["thaw", "freeze", "thaw", "thaw", "thaw"])

    def test_timeout_kills_descendants_before_late_write(self):
        (self.root/"mode").write_text("timeout")
        self.start()
        began = time.monotonic()
        self.bus.emit(True)
        self.wait(lambda: self.bus.released())
        self.assertLess(time.monotonic()-began, 1.5)
        time.sleep(.8)
        self.assertFalse((self.root/"late-write").exists())

    def test_already_shutting_down_does_not_capture(self):
        self.bus.preparing = True
        self.start(ready=False)
        self.assertNotEqual(self.worker.wait(timeout=5), 0)
        self.assertEqual(self.events(), [])
        self.assertTrue(self.bus.released())

    def test_bus_disconnect_exits_for_systemd_restart(self):
        self.start()
        self.bus.daemon.terminate()
        self.bus.daemon.wait(timeout=3)
        self.assertNotEqual(self.worker.wait(timeout=5), 0)
        self.assertEqual(self.events(), ["thaw"])


if __name__ == "__main__":
    unittest.main()
