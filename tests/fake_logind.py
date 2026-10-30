"""A private D-Bus login1 fixture. It has no reboot/poweroff methods."""
import os
import subprocess
import threading

from gi.repository import Gio, GLib

NAME = "org.freedesktop.login1"
PATH = "/org/freedesktop/login1"
IFACE = "org.freedesktop.login1.Manager"
XML = """<node><interface name="org.freedesktop.login1.Manager">
<method name="Inhibit"><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="h" direction="out"/></method>
<property name="InhibitDelayMaxUSec" type="t" access="read"/>
<property name="PreparingForShutdown" type="b" access="read"/>
<signal name="PrepareForShutdown"><arg type="b"/></signal>
<signal name="PrepareForSleep"><arg type="b"/></signal>
</interface></node>"""


class FakeLogind:
    def __init__(self):
        self.daemon = subprocess.Popen(
            ["dbus-daemon", "--session", "--nofork", "--print-address=1"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.address = self.daemon.stdout.readline().strip()
        if not self.address:
            self.daemon.wait(timeout=5)
            error = self.daemon.stderr.read()
            self.daemon.stdout.close()
            self.daemon.stderr.close()
            raise RuntimeError(error)
        self.connection = Gio.DBusConnection.new_for_address_sync(
            self.address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT |
            Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None,
        )
        self.connection.call_sync(
            "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
            "RequestName", GLib.Variant("(su)", (NAME, 0)), None,
            Gio.DBusCallFlags.NONE, 2000, None,
        )
        self.preparing = False
        self.readers = []
        self.requests = []
        self.connection.register_object(
            PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0],
            self.method, self.property, None,
        )
        self.loop = GLib.MainLoop()
        self.thread = threading.Thread(target=self.loop.run)
        self.thread.start()

    def property(self, connection, sender, path, interface, name):
        if name == "InhibitDelayMaxUSec":
            return GLib.Variant("t", 1_500_000)
        return GLib.Variant("b", self.preparing)

    def method(self, connection, sender, path, interface, name, args, invocation):
        self.requests.append(args.unpack())
        reader, writer = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
        self.readers.append(reader)
        descriptors = Gio.UnixFDList.new()
        index = descriptors.append(writer)
        os.close(writer)
        invocation.return_value_with_unix_fd_list(GLib.Variant("(h)", (index,)), descriptors)

    def emit(self, starting, name="PrepareForShutdown"):
        if name == "PrepareForShutdown":
            self.preparing = starting
        self.connection.emit_signal(None, PATH, IFACE, name, GLib.Variant("(b)", (starting,)))
        self.connection.flush_sync(None)

    def released(self, index=0):
        try:
            return os.read(self.readers[index], 1) == b""
        except BlockingIOError:
            return False

    def close(self):
        if not self.connection.is_closed():
            self.connection.close_sync(None)
        self.loop.quit()
        self.thread.join(timeout=3)
        for reader in self.readers:
            os.close(reader)
        self.daemon.terminate()
        self.daemon.wait(timeout=3)
        self.daemon.stdout.close()
        self.daemon.stderr.close()
