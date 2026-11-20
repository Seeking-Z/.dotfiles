#!/usr/bin/env python3
"""Hold logind's delay inhibitor until the existing session saver finishes."""

import os
from pathlib import Path
import signal
import socket
import subprocess
import sys

from gi.repository import Gio, GLib

BUS_NAME = "org.freedesktop.login1"
BUS_PATH = "/org/freedesktop/login1"
INTERFACE = "org.freedesktop.login1.Manager"


class ShutdownWatcher:
    def __init__(self, connection, command):
        self.connection = connection
        self.command = command
        self.loop = GLib.MainLoop()
        self.fd = None
        self.preparing = False
        self.failed = False
        self.proxy = Gio.DBusProxy.new_sync(
            connection, Gio.DBusProxyFlags.DO_NOT_AUTO_START, None,
            BUS_NAME, BUS_PATH, INTERFACE, None,
        )
        if not self.proxy.get_name_owner():
            raise RuntimeError("systemd-logind is unavailable")
        self.proxy.connect("g-signal", self.on_signal)
        self.proxy.connect("notify::g-name-owner", self.on_owner_changed)
        connection.connect("closed", self.on_bus_closed)
        self.delay = self.property("InhibitDelayMaxUSec") / 1_000_000
        if self.delay <= 0.5:
            raise RuntimeError("logind shutdown delay must be greater than 0.5 seconds")

    def property(self, name):
        reply = self.connection.call_sync(
            BUS_NAME, BUS_PATH, "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", (INTERFACE, name)), GLib.VariantType.new("(v)"),
            Gio.DBusCallFlags.NONE, 2000, None,
        )
        return reply.get_child_value(0).get_variant().unpack()

    def acquire(self):
        if self.fd is not None:
            return
        reply, descriptors = self.proxy.call_with_unix_fd_list_sync(
            "Inhibit", GLib.Variant("(ssss)", (
                "shutdown", "dotfiles-desktop-session",
                "Save desktop windows and quit Chrome before shutdown", "delay",
            )), Gio.DBusCallFlags.NONE, 2000, None, None,
        )
        self.fd = descriptors.get(reply.unpack()[0])
        os.set_inheritable(self.fd, False)

    def release(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def run_command(self, action, timeout):
        # A bounded process group prevents a timed-out saver from writing a late
        # snapshot after logind has already started tearing down the desktop.
        child = subprocess.Popen([*self.command, action], start_new_session=True)
        try:
            status = child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            print(f"desktop-session: {action} timed out; keeping available snapshots", file=sys.stderr, flush=True)
            return False
        if status:
            print(f"desktop-session: {action} failed ({status})", file=sys.stderr, flush=True)
        return status == 0

    def on_signal(self, proxy, sender, name, parameters):
        if name != "PrepareForShutdown":
            return
        starting = parameters.unpack()[0]
        try:
            if starting and not self.preparing:
                self.preparing = True
                try:
                    self.run_command("freeze", self.delay - 0.5)
                finally:
                    self.release()
            elif not starting and self.preparing:
                self.acquire()
                if not self.run_command("thaw", 10):
                    raise RuntimeError("could not resume automatic saving after cancellation")
                self.preparing = False
        except Exception as error:
            self.fail(str(error))

    def fail(self, reason):
        print(f"desktop-session: {reason}", file=sys.stderr, flush=True)
        self.failed = True
        self.release()
        self.loop.quit()

    def on_owner_changed(self, proxy, spec):
        self.fail("logind owner changed; restart to reacquire the inhibitor")

    def on_bus_closed(self, connection, remote, error):
        self.fail("system bus disconnected")

    def run(self):
        try:
            # Subscribe before acquiring, then check the non-notifying property
            # explicitly. Never capture a desktop whose shutdown already began.
            self.acquire()
            if self.property("PreparingForShutdown"):
                raise RuntimeError("shutdown is already in progress")
            if not self.run_command("thaw", 10):
                raise RuntimeError("could not finish recovering automatic saving")
            notify = os.environ.get("NOTIFY_SOCKET")
            if notify:
                address = "\0" + notify[1:] if notify.startswith("@") else notify
                with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
                    sock.sendto(b"READY=1", address)
            print(f"desktop-session: watching logind (delay budget {self.delay:g}s)", flush=True)
            self.loop.run()
            return 1 if self.failed else 0
        finally:
            self.release()


def main():
    connection = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    command = [str(Path(__file__).resolve().with_name("desktop-session.sh"))]
    watcher = ShutdownWatcher(connection, command)
    for signum in (signal.SIGTERM, signal.SIGINT):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signum, watcher.loop.quit)
    return watcher.run()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (GLib.Error, OSError, RuntimeError) as error:
        print(f"desktop-session: {error}", file=sys.stderr)
        sys.exit(1)
