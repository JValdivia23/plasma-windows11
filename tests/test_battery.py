"""Power and battery integration with a simulated Plasma tray."""
from copy import deepcopy
import gettext
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import battery
from battery import DETAILS, STOCK


class TrayTests(unittest.TestCase):
    def setUp(self):
        self.state = {"knownItems": ["network", STOCK, "audio"],
                      "extraItems": ["network", STOCK, "audio"],
                      "hiddenItems": ["other"], "shownItems": [STOCK],
                      "entries": {STOCK: {"showPercentage": True, "ready": False}}}
        self.ready = True
        self.enterContext(patch.object(battery.time, "sleep"))
        self.enterContext(patch.object(battery, "tray", side_effect=self.tray))
        self.register = self.enterContext(patch.object(battery, "notify_install"))

    def tray(self, shell, changes=None, percentage="", *, reset_ready=False):
        for key, value in (changes or {}).items():
            self.assertEqual(self.state[key], value["before"])
            self.state[key] = value["after"]
        entries = self.state["entries"]
        for plugin in (STOCK, DETAILS):
            if plugin in self.state["extraItems"]:
                entries.setdefault(plugin, {"ready": self.ready, "showPercentage": False})
            else:
                entries.pop(plugin, None)
        if percentage:
            entries[percentage]["showPercentage"] = True
        if reset_ready:
            entries[DETAILS]["ready"] = False
        return deepcopy(self.state)

    def test_round_trip_preserves_visibility_percentage_and_other_icons(self):
        original = deepcopy(self.state)
        battery.configure(None, "extended")
        battery.configure(None, "extended")
        self.register.assert_called_once()
        self.assertEqual(self.state["extraItems"], ["network", DETAILS, "audio"])
        self.assertEqual(self.state["shownItems"], [DETAILS])
        self.assertTrue(self.state["entries"][DETAILS]["showPercentage"])
        battery.configure(None, "stock")
        for key in ("extraItems", "shownItems", "hiddenItems"):
            self.assertEqual(self.state[key], original[key])
        self.assertTrue(self.state["entries"][STOCK]["showPercentage"])

    def test_failure_keeps_original(self):
        self.ready = False
        before = deepcopy(self.state)
        with self.assertRaises(RuntimeError):
            battery.configure(None, "extended")
        self.assertEqual(before, self.state)

    def test_update_waits_for_new_instance(self):
        battery.configure(None, "extended")
        self.register.side_effect = lambda **kw: self.state["entries"][DETAILS].update(ready=True)
        battery.configure(None, "extended", updating=True)
        self.register.assert_called_with(updating=True)
        self.assertEqual(self.state["extraItems"], ["network", DETAILS, "audio"])
        self.register.side_effect = None
        with self.assertRaises(RuntimeError):
            battery.configure(None, "extended", updating=True)

    def test_no_battery_or_disabled_icon(self):
        with patch.object(battery, "available", return_value=False):
            self.assertIsNone(battery.initial_mode(None))
        with patch.object(battery, "available", return_value=True):
            self.assertEqual(battery.initial_mode(None), "extended")
            self.state["extraItems"].remove(STOCK)
            self.assertIsNone(battery.initial_mode(None))

    def test_app_and_translation_are_scoped(self):
        files = [f for f in (ROOT / "vendor").rglob("*") if f.is_file() and
                 battery.owns(".local/share/" + str(f.relative_to(ROOT / "vendor")))]
        meta, = [p for p in files if p.name == "metadata.json"]
        info = json.loads(meta.read_text())
        self.assertEqual(info["KPlugin"]["Id"], DETAILS)
        self.assertFalse(info["KPlugin"]["EnabledByDefault"])
        self.assertEqual(info["X-Plasma-NotificationAreaCategory"], "Hardware")
        self.assertFalse(battery.owns(f".local/share/plasma/plasmoids/{STOCK}/metadata.json"))
        catalog, = [p for p in files if p.suffix == ".mo"]
        with catalog.open("rb") as fp:
            es = gettext.GNUTranslations(fp)
        self.assertEqual(es.gettext("Idle Power:"), "En reposo:")
        self.assertEqual(es.gettext("Deep Sleep:"), "Consumo en suspensión:")
        self.assertEqual(es.gettext("Standby:"), "Autonomía en espera:")
