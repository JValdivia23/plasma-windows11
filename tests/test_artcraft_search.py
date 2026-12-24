"""Real desktop entries and a private session bus. The test launcher only writes a marker."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from gi.repository import Gio, GLib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import artcraft
import artcraft_search as search

ENTRY = "[Desktop Entry]\nType=Application\nName={}\nExec={}\n"
APPS = {"Word": "WordCraft", "Excel": "GridCraft", "PowerPoint": "DeckCraft"}


class SearchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="artcraft test ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.local = self.home / ".local/share/applications"
        self.system = self.home / "system/applications"
        for folder in (self.local, self.system):
            folder.mkdir(parents=True)
        self.enterContext(patch.object(GLib, "get_user_data_dir", return_value=str(self.local.parent)))
        self.enterContext(patch.object(GLib, "get_system_data_dirs", return_value=[str(self.system.parent)]))
        self.launcher = self.system / artcraft.APP
        self.launcher.write_text(ENTRY.format("ArtCraft Launcher", "/usr/bin/true"))
        metadata = artcraft.search_files(self.home)[artcraft.RUNNER].decode()
        self.pattern = re.search("^X-Plasma-Runner-Match-Regex=(.+)$", metadata, re.M)[1]
        self.assertIn("X-Plasma-Runner-Min-Letter-Count=3\n", metadata)

    def test_predictive_queries_and_localization(self):
        for locale, verb in (("en_US", "Install"), ("es_ES.UTF-8", "Instalar"), ("es_MX", "Instalar")):
            with patch.object(GLib, "get_language_names", return_value=[locale]):
                for alias, app in APPS.items():
                    for length in range(3, len(alias) + 1):
                        prefix = alias[:length]
                        spaced = prefix.replace("PowerP", "Power  P")
                        for text in (prefix.lower(), spaced.upper(), "Microsoft " + spaced):
                            with self.subTest(locale=locale, query=text):
                                self.assertRegex(text, self.pattern)
                                row, = search.matches(" " + text + " ")
                                self.assertEqual(row[:3], (alias.lower(), verb + " " + app,
                                                           "ai.storyteller." + app.lower()))
                                self.assertIn(app, row[5]["subtext"].unpack())
                                if text.lower() in ("pow", "powe", "power"):
                                    self.assertLess(row[3], 50)  # Below KDE's applications and power settings.
                                else:
                                    self.assertGreater(row[3], 50)

    def test_no_prediction_for_unrelated_queries(self):
        for text in ("", "wo", "ex", "po", "Microsoft", "Microsoft ex", "excellent", "work", "explorer",
                     "word report", "excel.xlsx", "password", "GridCraft", "power plan", "power off",
                     "powershell", "powerpoin.pdf", "powerp int", "Microsoft Power Platform", "word; ls"):
            self.assertNotRegex(text, self.pattern)
            self.assertEqual(search.matches(text), [])

    def test_only_missing_apps_across_xdg_locations(self):
        for folder in (self.local, self.system):
            for mask in range(8):
                for bit, (alias, app) in enumerate(APPS.items()):
                    desktop = folder / ("ai.storyteller." + app.lower() + ".desktop")
                    if mask & (1 << bit):
                        desktop.write_text(ENTRY.format(app, '"/usr/bin/true" %F'))
                    else:
                        desktop.unlink(missing_ok=True)
                    for length in range(3, len(alias) + 1):
                        self.assertEqual(bool(search.matches(alias[:length])), not mask & (1 << bit))
            for app in APPS.values():
                (folder / ("ai.storyteller." + app.lower() + ".desktop")).unlink()

    def test_hidden_entries_and_missing_or_unusable_launcher(self):
        grid = self.local / "ai.storyteller.gridcraft.desktop"
        grid.write_text(ENTRY.format("GridCraft", "/usr/bin/true") + "NoDisplay=true\n")
        self.assertFalse(search.matches("Excel"))
        grid.write_text(ENTRY.format("GridCraft", "/nonexistent/GridCraft.AppImage"))
        self.assertTrue(search.matches("Excel"))
        override = self.local / artcraft.APP
        for extra in ("Hidden=true", "NoDisplay=true", "TryExec=/nonexistent/launcher"):
            override.write_text(self.launcher.read_text() + extra + "\n")
            self.assertEqual(search.matches("Excel"), [])
        override.unlink()
        self.launcher.unlink()
        self.assertEqual(search.matches("Word"), [])

    def test_live_search_headings(self):
        runner = Path("/usr/lib/qt6/bin/qmltestrunner")
        imports = os.environ.get("QML_IMPORT_PATH", "").split(os.pathsep) + ["/usr/lib/qt6/qml"]
        if not runner.is_file() or not any((Path(p) / "org/kde/milou/qmldir").is_file() for p in imports if p):
            self.skipTest("Se necesitan Qt Quick Test y Milou.")
        # The view uses a controlled model. Milou still initializes its native
        # plugins, some of which require live KWin, KActivities or KGlobalAccel.
        config = self.home / "config"
        config.mkdir()
        plugins = Path("/usr/lib/qt6/plugins/kf6/krunner").glob("*.so")
        (config / "krunnerrc").write_text("[Plugins]\n" + "".join(f"{p.stem}Enabled=false\n" for p in plugins))
        env = {k: os.environ[k] for k in ("PATH", "LD_LIBRARY_PATH", "QML_IMPORT_PATH") if k in os.environ}
        env.update(HOME=str(self.home), XDG_RUNTIME_DIR=str(self.home), LANG="C.UTF-8",
                   XDG_CONFIG_HOME=str(config), XDG_DATA_DIRS=str(self.home / "data"),
                   QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                   DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent", DBUS_SYSTEM_BUS_ADDRESS="unix:path=/nonexistent")
        test = Path(__file__).resolve().with_name("tst_search.qml")
        result = subprocess.run([runner, "-input", test], cwd=self.home, env=env, timeout=25,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(result.returncode, 0, result.stdout)

    @unittest.skipUnless(shutil.which("dbus-daemon"), "Se necesita dbus-daemon.")
    def test_dbus_activation_and_install_between_match_and_run(self):
        for name, data in artcraft.search_files(self.home).items():
            file = self.home / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        marker = self.home / "launch"
        fake = self.home / "fake"
        fake.write_text('#!/bin/sh\nprintf "%s:%s\\n" "$XDG_ACTIVATION_TOKEN" "$#" >> "$HOME/launch"\n')
        fake.chmod(0o700)
        self.launcher.write_text(ENTRY.format("ArtCraft Launcher", f'"{fake}"'))
        env = dict(HOME=str(self.home), PATH="/usr/bin", XDG_DATA_HOME=str(self.local.parent),
                   XDG_DATA_DIRS=str(self.system.parent), XDG_RUNTIME_DIR=str(self.home),
                   DBUS_SYSTEM_BUS_ADDRESS="unix:path=/nonexistent", LANGUAGE="en_US", LANG="C.UTF-8")
        daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address=1"],
                                  stdout=subprocess.PIPE, text=True, env=env)
        self.addCleanup(daemon.stdout.close)
        self.addCleanup(daemon.wait, timeout=5)
        self.addCleanup(daemon.terminate)
        flags = Gio.DBusConnectionFlags
        bus = Gio.DBusConnection.new_for_address_sync(daemon.stdout.readline().strip(),
            flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None, None)
        self.addCleanup(bus.close_sync, None)

        def call(method, *args):
            params = GLib.Variant("(" + "s" * len(args) + ")", args)
            return bus.call_sync(search.SERVICE, "/runner", search.INTERFACE, method, params,
                                 None, Gio.DBusCallFlags.NONE, 5000, None).unpack()

        self.assertEqual(call("Actions"), ([],))
        with patch.object(Gio, "bus_get_sync", return_value=bus):
            artcraft.verify_search()
        self.assertEqual(call("Match", "powerpoin")[0][0][:2], ("powerpoint", "Install DeckCraft"))
        self.assertEqual(call("Match", "powerpoint.pdf"), ([],))
        self.assertEqual(call("Match", "Exce")[0][0][1], "Install GridCraft")
        grid = self.local / "ai.storyteller.gridcraft.desktop"
        grid.write_text(ENTRY.format("GridCraft", "/usr/bin/true"))
        self.assertEqual(call("Match", "Excel"), ([],))
        self.assertEqual(call("Match", "exc"), ([],))
        self.assertEqual(call("Match", "Word")[0][0][1], "Install WordCraft")
        call("Run", "excel", "")
        call("Run", "word", "unrecognized")
        call("Run", "unknown", "")
        grid.unlink()
        alias = call("Match", "exc")[0][0][0]
        self.assertEqual(alias, "excel")
        call("SetActivationToken", "wayland-token")
        call("Run", alias, "")
        call("Teardown")
        for _ in range(100):
            if marker.exists() and marker.stat().st_size:
                break
            time.sleep(0.01)
        self.assertEqual(marker.read_text(), "wayland-token:0\n")
