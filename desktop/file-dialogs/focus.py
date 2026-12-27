"""Associate an unparented KDE chooser with the process waiting for it."""
from pathlib import Path
import re
import time
from xml.etree import ElementTree

from gi.repository import Gio, GLib


NAME = "org.plasmaw11.FileDialogs"
SCRIPT = "plasma-w11-file-dialogs"
KWIN = "org.kde.KWin"
DBUS = "org.freedesktop.DBus"
DESKTOP = "org.freedesktop.portal.Desktop"
KDE = "org.freedesktop.impl.portal.desktop.kde"
CHOOSER = "org.freedesktop.impl.portal.FileChooser"
ROOT = "/org/freedesktop/portal/desktop"
REQUEST = ROOT + "/request"
METHODS = ("OpenFile", "SaveFile", "SaveFiles")
INTERFACE = f"""<node><interface name="{NAME}">
  <method name="Pair"><arg type="s" direction="out"/></method>
</interface></node>"""


def call(bus, name, path, interface, method, signature=None, *args):
    params = GLib.Variant(signature, args) if signature else None
    result = bus.call_sync(name, path, interface, method, params, None,
                           Gio.DBusCallFlags.NO_AUTO_START, 1000, None).unpack()
    return result[0] if result else None


def broker(bus, method, *args):
    return call(bus, DBUS, "/org/freedesktop/DBus", DBUS, method, *args)


class Choosers:
    def __init__(self, bus):
        self.bus = bus
        self.kwin = broker(bus, "GetNameOwner", "(s)", KWIN)
        self.recent = None

    def observe(self, connection, message, incoming, data=None):
        # Dispatch runs on GIO's worker thread. Read only the first argument
        # (the portal object path), never the title, options or file selection.
        if not incoming or message.get_message_type() != Gio.DBusMessageType.METHOD_CALL:
            return message
        if (message.get_interface() == CHOOSER and message.get_member() in METHODS
                and message.get_path() == ROOT and message.get_signature().startswith("o")):
            handle = message.get_body().get_child_value(0).get_string()
            if re.fullmatch(REQUEST + r"/[0-9]+_[0-9]+/[A-Za-z0-9_]+", handle):
                GLib.idle_add(self.remember, message.get_sender(), message.get_destination(), handle)
        return None

    def remember(self, sender, destination, handle):
        entry = (sender, destination, handle, time.monotonic())
        self.recent = entry

        def expire():
            if self.recent is entry:
                self.recent = None
            return False

        GLib.timeout_add(5000, expire)
        return False

    def single_child(self, path, expected):
        xml = call(self.bus, KDE, path, DBUS + ".Introspectable", "Introspect")
        return [n.get("name") for n in ElementTree.fromstring(xml).findall("node")] == [expected]

    def pair(self):
        if not self.recent:
            return ""
        sender, target, handle, created = self.recent
        self.recent = None
        if time.monotonic() - created > 5 or sender != broker(self.bus, "GetNameOwner", "(s)", DESKTOP):
            return ""
        backend = broker(self.bus, "GetNameOwner", "(s)", KDE)
        if target not in (KDE, backend):
            return ""
        # The broker-generated request path encodes the original client's
        # unique bus name. Check the live request, including its last component.
        client, leaf = handle.split("/")[-2:]
        if not self.single_child(REQUEST, client) or not self.single_child(REQUEST + "/" + client, leaf):
            return ""
        owner = broker(self.bus, "GetConnectionUnixProcessID", "(s)", ":" + client.replace("_", "."))
        portal = broker(self.bus, "GetConnectionUnixProcessID", "(s)", backend)
        return f"{owner}:{portal}"

    def dispatch(self, bus, sender, path, interface, method, params, reply):
        result = ""
        if sender == self.kwin and method == "Pair":
            try:
                result = self.pair()
            except (GLib.Error, ElementTree.ParseError, ValueError):
                pass  # The caller or request may have disappeared already.
        reply.return_value(GLib.Variant("(s)", (result,)))


def subscribe(handler):
    # The broker filters the private connection to these three calls. Request
    # objects alone do not distinguish file dialogs from screen sharing etc.
    rules = [f"type='method_call',sender='{DESKTOP}',path='{ROOT}',interface='{CHOOSER}',member='{m}'"
             for m in METHODS]
    flags = Gio.DBusConnectionFlags
    monitor = Gio.DBusConnection.new_for_address_sync(
        Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None),
        flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None, None)
    monitor.add_filter(handler.observe, None)
    call(monitor, DBUS, "/org/freedesktop/DBus", DBUS + ".Monitoring", "BecomeMonitor", "(asu)", rules, 0)
    return monitor


def main():
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    handler = Choosers(bus)
    monitor = subscribe(handler)
    loop = GLib.MainLoop()
    monitor.connect("closed", lambda *_: loop.quit())
    bus.signal_subscribe(DBUS, DBUS, "NameOwnerChanged", "/org/freedesktop/DBus", KWIN,
                         Gio.DBusSignalFlags.NONE, lambda *_: loop.quit())
    schema = Gio.DBusNodeInfo.new_for_xml(INTERFACE)
    bus.register_object("/FileDialogs", schema.interfaces[0], handler.dispatch)
    script = call(bus, KWIN, "/Scripting", "org.kde.kwin.Scripting", "loadScript",
                  "(ss)", str(Path(__file__).with_suffix(".js")), SCRIPT)
    if script < 0:
        raise RuntimeError("KWin could not load the file dialog script")
    try:
        call(bus, KWIN, f"/Scripting/Script{script}", "org.kde.kwin.Script", "run")
        if broker(bus, "RequestName", "(su)", NAME, 4) != 1:
            raise RuntimeError("File dialog service already running")
    except Exception:
        call(bus, KWIN, "/Scripting", "org.kde.kwin.Scripting", "unloadScript", "(s)", SCRIPT)
        raise
    loop.run()
    raise SystemExit(1)  # Reconnect to the new compositor through systemd.


if __name__ == "__main__":
    main()
