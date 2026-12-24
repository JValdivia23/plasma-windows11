"""Real KConfig in a private home, with simulated KWin pointers and no session bus."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import backups
import touchpad


PAD = dict(vendor=1118, product=2485, name="Microsoft Surface Keyboard Touchpad", sysName="event12",
           touchpad=True, supportsNaturalScroll=True, naturalScroll=False, naturalScrollEnabledByDefault=False)
MOUSE = dict(PAD, name="Microsoft Surface Keyboard Mouse", sysName="event11", touchpad=False)
GROUP = touchpad.identity(PAD)


@unittest.skipUnless(shutil.which("kreadconfig6") and shutil.which("kwriteconfig6"), "Se necesita KConfig 6.")
class TouchpadTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        home = Path(directory.name).resolve()
        state = home / ".local/state/plasma-windows11"
        self.path = home / touchpad.FILE
        self.path.parent.mkdir()
        self.enterContext(patch.dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(self.path.parent),
                                     XDG_CONFIG_DIRS=str(home / "etc"), DBUS_SESSION_BUS_ADDRESS="unix:path=" + str(home / "none")))
        self.enterContext(patch.multiple(backups, HOME=home, STATE=state, ACTIVE=state / "active.json"))
        self.enterContext(patch.object(backups, "favorites", return_value=[]))
        self.enterContext(patch.object(backups.shutil, "which", return_value=None))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.devices = self.enterContext(patch.object(touchpad, "devices", return_value=[MOUSE, PAD]))
        real_run = subprocess.run

        def run(argv, **kwargs):
            if argv[0] == "gdbus":
                self.assertEqual(argv[1:], ["emit", "--session", "--object-path", "/KGlobalSettings",
                                            "--signal", "org.kde.KGlobalSettings.notifyChange", "3", "0"])
                self.devices.return_value = [MOUSE, dict(PAD, naturalScroll=True, naturalScrollEnabledByDefault=True)]
                return subprocess.CompletedProcess(argv, 0)
            if argv[0] == "pgrep":
                return subprocess.CompletedProcess(argv, 1)
            self.assertIn(argv[0], ("kreadconfig6", "kwriteconfig6"))
            self.assertTrue(Path(argv[argv.index("--file") + 1]).is_relative_to(home))
            return real_run(argv, **kwargs)

        self.enterContext(patch("subprocess.run", side_effect=run))

    def test_only_supported_touchpads_and_no_event_numbers_in_settings(self):
        self.path.write_text("[Libinput][1118][2485][Microsoft Surface Keyboard Mouse]\nNaturalScroll=false\n"
                             "[Libinput][1118][2485][Microsoft Surface Keyboard Touchpad]\nScrollFactor=1.3\n")
        self.devices.return_value += [dict(PAD, name="Other", supportsNaturalScroll=False),
                                      dict(MOUSE, name="External Touchpad")]
        before = self.path.read_bytes()
        groups = touchpad.pending(self.path)
        self.assertEqual(set(groups), {touchpad.DEFAULT, GROUP})
        self.assertEqual(self.path.read_bytes(), before)
        touchpad.configure(self.path, groups)
        self.assertEqual(touchpad.read(self.path, GROUP), "true")
        self.assertEqual(touchpad.read(self.path, touchpad.DEFAULT), "true")
        self.assertEqual(touchpad.read(self.path, touchpad.identity(MOUSE)), "false")
        self.assertIn("ScrollFactor=1.3", self.path.read_text())
        self.assertNotIn("event12", self.path.read_text())
        self.devices.return_value[1]["sysName"] = "event23"
        self.assertEqual(touchpad.pending(self.path), [])

    def test_disconnected_cover_and_future_touchpad(self):
        self.devices.return_value = [MOUSE]
        self.assertEqual(touchpad.pending(self.path), [touchpad.DEFAULT])
        self.assertFalse(self.path.exists())
        touchpad.configure(self.path, [touchpad.DEFAULT])
        self.assertEqual(touchpad.pending(self.path), [])
        self.assertIsNone(touchpad.read(self.path, GROUP))
        touchpad.restore(self.path, {touchpad.DEFAULT: None})
        self.assertFalse(self.path.exists())

    def test_require_live_confirmation_after_reload(self):
        self.devices.side_effect = lambda: [PAD]
        with patch("touchpad.time.sleep"), self.assertRaisesRegex(RuntimeError, "KWin"):
            touchpad.configure(self.path, [touchpad.DEFAULT, GROUP])
        self.assertEqual(touchpad.read(self.path, GROUP), "true")
        self.assertEqual(set(touchpad.pending(self.path)), {touchpad.DEFAULT, GROUP})

    def test_drift_in_kwin_or_on_disk_and_shared_pointer(self):
        touchpad.configure(self.path, [touchpad.DEFAULT])
        self.devices.return_value = [MOUSE, dict(PAD, naturalScrollEnabledByDefault=True)]
        self.assertEqual(touchpad.pending(self.path), [GROUP])
        with self.path.open("a") as file:
            file.write("\n[Libinput][1118][2485][Microsoft Surface Keyboard Touchpad]\nNaturalScroll=false\n")
        self.devices.return_value[1]["naturalScroll"] = True
        self.assertEqual(touchpad.pending(self.path), [GROUP])
        self.devices.return_value.append(dict(MOUSE, name=PAD["name"]))
        with self.assertRaisesRegex(RuntimeError, "ratón"):
            touchpad.pending(self.path)
        with self.assertRaises(ValueError):
            touchpad.arguments(self.path, ("Defaults", "Pointer"))

    def test_rollback_merges_only_managed_keys_across_snapshots(self):
        self.path.write_text("[Libinput][Defaults][Touchpad]\nNaturalScroll=false\n")
        first = backups.capture([], touchpad_groups=[touchpad.DEFAULT])
        backups.save_json(backups.ACTIVE, {"original": first, "latest": first})
        touchpad.configure(self.path, [touchpad.DEFAULT])
        second = backups.capture([], touchpad_groups=[GROUP])
        backups.save_json(backups.ACTIVE, {"original": first, "latest": second})
        touchpad.configure(self.path, [GROUP])
        with self.path.open("a") as file:
            file.write("\n[Mouse]\ncursorSize=32\n\n[Libinput][1118][2485][Microsoft Surface Keyboard Mouse]\nNaturalScroll=true\n")
        before = self.path.read_bytes()
        backups.restore(True, True)
        self.assertEqual(self.path.read_bytes(), before)
        with patch.object(backups.sqlite3, "connect", side_effect=AssertionError("No tocar favoritos")):
            backups.restore(True, False)
        self.assertEqual(touchpad.read(self.path, touchpad.DEFAULT), "false")
        self.assertIsNone(touchpad.read(self.path, GROUP))
        self.assertEqual(touchpad.read(self.path, touchpad.identity(MOUSE)), "true")
        self.assertIn("cursorSize=32", self.path.read_text())
        self.assertFalse(backups.ACTIVE.exists())
