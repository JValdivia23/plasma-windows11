"""Google Meet integration in a temporary home with synthetic PipeWire metadata."""
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from gi.repository import Gio, GLib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import backups
import meet
import profile


class MeetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="meet test ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.share = self.home / ".local/share"
        self.enterContext(patch.object(backups, "HOME", self.home))
        self.enterContext(patch.multiple(profile, HOME=self.home, SHARE=self.share))
        self.data = meet.user_files(self.home)

    def test_only_huawei_keeps_chrome_pins_and_enables_meet(self):
        for name in ("base", "surface-go3", "huawei-d14"):
            cfg = profile.settings(name)
            for option in ("meetWindow", "keepChromeProfiles"):
                self.assertEqual(bool(cfg.get(option)), name == "huawei-d14")
        original = profile.task_launchers(True)
        profiles = [f"applications:google-chrome-Profile_{i}.desktop" for i in (8, 6)]
        for entry in profiles:
            backups.write(self.share / "applications" / entry.split(":")[1], b"")
        current = ",".join(profiles + ["applications:google-chrome-Profile_999.desktop",
                                       "applications:other.desktop", profiles[0]])
        self.assertEqual(profile.task_launchers(True, current), original[:2] + profiles + original[2:])
        self.assertEqual(profile.task_launchers(True), original)

    def test_foreign_partial_modified_or_linked_packages_are_preserved(self):
        with patch("profile.loaded", return_value=False):
            service = self.home / meet.SERVICE
            backups.write(service, self.data[meet.SERVICE])
            with self.assertRaises(RuntimeError):
                profile.validate_files(self.data, {})
            for name, raw in self.data.items():
                backups.write(self.home / name, raw)
            extra = self.home / meet.PACKAGE / "unrelated.js"
            extra.touch()
            with self.assertRaises(RuntimeError):
                profile.validate_files(self.data, {})
            extra.unlink()
            service.write_bytes(b"foreign")
            with self.assertRaises(RuntimeError):
                profile.validate_files(self.data, {})
            service.rename(extra)
            service.symlink_to(extra)
            with self.assertRaisesRegex(RuntimeError, "enlace"):
                profile.validate_files(self.data, {})
            self.assertEqual(extra.read_bytes(), b"foreign")

    def test_only_one_running_screencast_can_return_an_application_id(self):
        source = runpy.run_path(str(meet.SOURCE / "source.py"))["source"]

        def node(app, state="running"):
            return {"type": "PipeWire:Interface:Node",
                    "info": {"state": state, "props": {"media.name": "kwin-screencast-" + app}}}

        viewer = node("org.kde.gwenview")
        with patch("subprocess.check_output") as dump:
            dump.return_value = json.dumps([viewer, node("other", "idle"), {"type": "PipeWire:Interface:Port"}])
            self.assertEqual(source(), "org.kde.gwenview")
            dump.assert_called_once_with(["/usr/bin/pw-dump"], timeout=2)
            for objects in ([], [viewer, viewer], [viewer, node("other")], [node("app/title")],
                            [node("not an ID")], [node("")], [node("app", "paused")]):
                dump.return_value = json.dumps(objects)
                self.assertEqual(source(), "")

    @unittest.skipUnless(shutil.which("dbus-daemon"), "Se necesita dbus-daemon.")
    def test_private_bus_activates_helper_and_returns_app_only_to_kwin(self):
        # Substitute only pw-dump in the test copy. Both clients see the same active cast.
        fixture = self.home / "cast.json"
        fixture.write_text(json.dumps([{"type": "PipeWire:Interface:Node", "info": {
            "state": "running", "props": {"media.name": "kwin-screencast-org.test.Viewer"}}}]))
        helper = meet.PACKAGE + "/source.py"
        self.data[helper] = self.data[helper].replace(b'["/usr/bin/pw-dump"]',
                                                     json.dumps(["/usr/bin/cat", str(fixture)]).encode())
        for name, raw in self.data.items():
            backups.write(self.home / name, raw)
        env = dict(HOME=str(self.home), PATH="/usr/bin", XDG_DATA_HOME=str(self.share),
                   XDG_DATA_DIRS=str(self.home / "system"), XDG_RUNTIME_DIR=str(self.home),
                   DBUS_SYSTEM_BUS_ADDRESS="unix:path=/nonexistent", LANG="C.UTF-8")
        daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address=1"],
                                  stdout=subprocess.PIPE, text=True, env=env)
        self.addCleanup(daemon.stdout.close)
        self.addCleanup(daemon.wait, timeout=5)
        self.addCleanup(daemon.terminate)
        address = daemon.stdout.readline().strip()
        flags = Gio.DBusConnectionFlags

        def connect():
            bus = Gio.DBusConnection.new_for_address_sync(address,
                flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None, None)
            self.addCleanup(bus.close_sync, None)
            return bus

        kwin, client = connect(), connect()
        reply = kwin.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                               "RequestName", GLib.Variant("(su)", ("org.kde.KWin", 4)), None,
                               Gio.DBusCallFlags.NONE, 3000, None)
        self.assertEqual(reply.unpack(), (1,))
        with patch.object(Gio, "bus_get_sync", return_value=client), patch("profile.os.access", return_value=True):
            profile.verify_meet()
        reply = kwin.call_sync(meet.BUS, "/Meet", meet.BUS, "Source", None, GLib.VariantType("(s)"),
                               Gio.DBusCallFlags.NONE, 3000, None)
        self.assertEqual(reply.unpack(), ("org.test.Viewer",))
