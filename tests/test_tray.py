"""The tray controller changes presentation, leaving KDE's applets and personal settings intact."""
from copy import deepcopy
import gettext
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import battery
import tray


class CompactTrayTests(unittest.TestCase):
    def setUp(self):
        self.state = {"pin": False, "knownItems": ["original"], "extraItems": ["sound", battery.DETAILS],
                      "shownItems": ["app"], "hiddenItems": ["other"],
                      "entries": {battery.DETAILS: {"ready": True, "showPercentage": True}}}
        self.can_load = True
        self.enterContext(patch.object(tray.time, "sleep"))
        self.enterContext(patch.object(battery, "tray", side_effect=self.fake))
        self.notify = self.enterContext(patch.object(battery, "notify_install"))

    def fake(self, shell, changes=None):
        for key, change in (changes or {}).items():
            self.assertIn(key, ("extraItems", "pin"))
            self.assertEqual(self.state[key], change["before"])
            self.state[key] = change["after"]
        if tray.ID in self.state["extraItems"]:
            self.state["entries"][tray.ID] = {"ready": self.can_load}
        else:
            self.state["entries"].pop(tray.ID, None)
        return deepcopy(self.state)

    def test_activate_update_and_disable(self):
        original = deepcopy(self.state)
        tray.switch(None, True)
        tray.switch(None, True)
        self.notify.assert_called_once_with(plugin=tray.ID, updating=False)
        self.assertEqual(self.state["extraItems"], original["extraItems"] + [tray.ID])
        tray.check(self.state, True)
        battery.check(self.state, "extended")
        tray.switch(None, True, updating=True)
        self.notify.assert_called_with(plugin=tray.ID, updating=True)
        self.state["extraItems"].append("new")
        tray.switch(None, False)
        original["extraItems"].append("new")
        self.assertEqual(self.state, original)
        tray.check(self.state, False)

    def test_unavailable_view_keeps_standard_tray(self):
        self.state["pin"] = True
        original = deepcopy(self.state)
        self.can_load = False
        with self.assertRaises(RuntimeError):
            tray.switch(None, True)
        self.assertEqual(self.state, original)

    def test_click_outside_by_default_and_restore_original_pin(self):
        self.state["pin"] = True
        original = deepcopy(self.state)
        saved = tray.switch(None, True)
        self.assertIs(saved, True)
        self.assertIs(self.state["pin"], False)
        self.assertIsNone(tray.switch(None, False, stock_pin=saved))
        self.assertEqual(self.state, original)

    def test_upgrade_unpins_once_and_later_respects_the_pushpin(self):
        self.state["extraItems"].append(tray.ID)
        self.state["pin"] = True
        saved = tray.switch(None, True)
        self.assertIs(saved, True)
        self.assertIs(self.state["pin"], False)
        self.notify.assert_not_called()
        self.state["pin"] = True
        tray.switch(None, True, stock_pin=saved)
        tray.switch(None, True, stock_pin=saved, updating=True)
        self.assertIs(self.state["pin"], True)

    def test_unpinned_stock_setting_is_distinct_from_first_activation(self):
        saved = tray.switch(None, True)
        self.assertIs(saved, False)
        self.state["pin"] = True
        tray.switch(None, True, stock_pin=saved)
        self.assertIs(self.state["pin"], True)
        tray.switch(None, False, stock_pin=saved)
        self.assertIs(self.state["pin"], False)

    def test_package(self):
        meta = json.loads((ROOT / "desktop/tray/metadata.json").read_bytes())
        self.assertEqual(meta["KPlugin"]["Id"], tray.ID)
        self.assertFalse(meta["KPlugin"]["EnabledByDefault"])
        self.assertTrue(tray.owns(".local/share/" + tray.FOLDER + "/contents/ui/main.qml"))
        self.assertFalse(tray.owns(".local/share/plasma/plasmoids/org.kde.plasma.systemtray/metadata.json"))
        with (ROOT / "desktop/tray-es.mo").open("rb") as file:
            self.assertEqual(gettext.GNUTranslations(file).gettext("More controls and apps"),
                             "Más controles y aplicaciones")

    def test_live_delegates_and_rollback(self):
        runner = Path("/usr/lib/qt6/bin/qmltestrunner")
        paths = os.getenv("QML_IMPORT_PATH", "").split(os.pathsep) + ["/usr/lib/qt6/qml"]
        if not runner.is_file() or not any((Path(p) / "org/kde/plasma/core/qmldir").is_file() for p in paths if p):
            self.skipTest("Se necesitan Qt Quick Test y los módulos QML de Plasma.")
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: os.environ[k] for k in ("PATH", "QML_IMPORT_PATH", "LD_LIBRARY_PATH") if k in os.environ}
            env.update(HOME=tmp, XDG_RUNTIME_DIR=tmp, XDG_DATA_DIRS=tmp, TMPDIR=tmp, LANG="C.UTF-8",
                       QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                       DBUS_SYSTEM_BUS_ADDRESS="unix:path=/nonexistent", DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent")
            catalog = Path(tmp) / tray.CATALOG
            catalog.parent.mkdir(parents=True)
            catalog.write_bytes((ROOT / "desktop/tray-es.mo").read_bytes())
            subprocess.run(["localedef", "--no-archive", "-i", "es_ES", "-f", "UTF-8",
                            Path(tmp) / "es_ES.UTF-8"], check=True, timeout=30)
            for locale in ("C.UTF-8", "es_ES.UTF-8"):
                with self.subTest(locale=locale):
                    test = subprocess.run([runner, "-nocrashhandler", "-input", ROOT / "tests/tst_tray.qml"],
                                          env=dict(env, LANG=locale, LOCPATH=tmp), cwd=tmp, timeout=25,
                                          text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    self.assertEqual(test.returncode, 0, test.stdout)
                    self.assertNotIn("TypeError:", test.stdout)
