"""Offline tests. The only writable home is created under a temporary directory."""
from contextlib import closing, redirect_stdout
from configparser import ConfigParser
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from gi.repository import Gio, GLib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import backups
import battery
import shortcuts
import themes
from profile import appearance, desktop_entry, settings, splash_settings, verify_preview


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        state = self.home / ".local/state/plasma-windows11"
        db = self.home / "database"
        self.enterContext(patch.multiple(backups, HOME=self.home, STATE=state,
                                         ACTIVE=state / "active.json", DATABASE=db))
        self.enterContext(patch.object(backups.shutil, "which", return_value=None))
        self.enterContext(patch.object(backups.subprocess, "run", return_value=type("Result", (), {"returncode": 1})))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.file = ".config/kwinrc"
        self.added = ".local/share/icons/PlasmaW11/index.theme"
        with closing(sqlite3.connect(db)) as conn, conn:
            conn.execute("CREATE TABLE ResourceLink(usedActivity,initiatingAgent,targettedResource)")
            conn.execute("INSERT INTO ResourceLink VALUES (':global',?,'first')", (backups.AGENT,))
            conn.execute("INSERT INTO ResourceLink VALUES ('work',?,'other')", (backups.AGENT,))
        backups.write(self.home / self.file, b"[Wayland]\nInputMethod=keyboard\n")
        self.first = backups.capture([self.file])
        backups.save_json(backups.ACTIVE, {"latest": self.first, "original": self.first})
        backups.write(self.home / self.file, b"version 1")
        self.second = backups.capture([self.file, self.added])
        backups.save_json(backups.ACTIVE, {"latest": self.second, "original": self.first})
        backups.write(self.home / self.file, b"version 2")
        backups.write(self.home / self.added, b"icons")
        with closing(sqlite3.connect(db)) as conn, conn:
            conn.execute("UPDATE ResourceLink SET targettedResource='new' WHERE usedActivity=':global'")

    def test_dry_run_and_two_versions(self):
        backups.restore(True, True)
        self.assertEqual((self.home / self.file).read_bytes(), b"version 2")
        self.assertTrue((self.home / self.added).exists())
        backups.restore(False, False)
        self.assertEqual((self.home / self.file).read_bytes(), b"version 1")
        self.assertFalse((self.home / self.added).exists())
        self.assertEqual(backups.read_json(backups.ACTIVE)["latest"], self.first)
        backups.restore(True, False)
        self.assertFalse(backups.ACTIVE.exists())

    def test_original_also_removes_newer_additions(self):
        backups.restore(True, False)
        self.assertEqual((self.home / self.file).read_bytes(), b"[Wayland]\nInputMethod=keyboard\n")
        self.assertFalse((self.home / self.added).exists())
        self.assertEqual(backups.favorites(), ["first"])
        with closing(sqlite3.connect(backups.DATABASE)) as db:
            self.assertEqual(db.execute("SELECT targettedResource FROM ResourceLink "
                                        "WHERE usedActivity='work'").fetchone(), ("other",))

    def test_restore_named_copy_only_from_active_history(self):
        with self.assertRaises(ValueError):
            backups.restore(False, False, "../other")
        backups.restore(False, False, self.second)
        self.assertEqual((self.home / self.file).read_bytes(), b"version 1")
        with self.assertRaises(ValueError):
            backups.restore(False, False, self.second)

    def test_abort_before_bad_snapshot(self):
        (backups.STATE / "snapshots" / self.first / "home" / self.file).write_bytes(b"damaged")
        with self.assertRaises(RuntimeError):
            backups.restore(True, False)
        self.assertEqual((self.home / self.file).read_bytes(), b"version 2")

    def test_restore_kde_defaults_when_upgrading_from_first_release(self):
        config = ".config/kdedefaults/package"
        theme = ".local/share/plasma/look-and-feel/org.plasmaw11.dark.desktop/metadata.json"
        self.assertIn(config, backups.CONFIGS)
        backups.write(self.home / config, b"org.cachyos.desktop")
        latest = backups.capture(backups.CONFIGS | {theme})
        backups.save_json(backups.ACTIVE, {"original": self.first, "latest": latest})
        backups.write(self.home / config, b"org.plasmaw11.dark.desktop")
        backups.write(self.home / theme, b"{}")
        backups.restore(True, False)
        self.assertEqual((self.home / config).read_bytes(), b"org.cachyos.desktop")
        self.assertFalse((self.home / theme).exists())

    def test_reject_external_paths(self):
        with self.assertRaises(ValueError):
            backups.safe_path(".config/../something")
        (self.home / ".config/link").symlink_to(self.home / self.file)
        with self.assertRaises(RuntimeError):
            backups.safe_path(".config/link")

    def test_battery_rollback_keeps_new_favorites(self):
        app = f".local/share/plasma/plasmoids/{battery.DETAILS}/metadata.json"
        backups.write(self.home / battery.LAYOUT, b"stock")
        copy = backups.capture({app, battery.LAYOUT})
        backups.save_json(backups.ACTIVE, {"original": self.first, "latest": copy})
        backups.write(self.home / battery.LAYOUT, b"extended")
        backups.write(self.home / app, b"{}")
        with closing(sqlite3.connect(backups.DATABASE)) as db, db:
            db.execute("UPDATE ResourceLink SET targettedResource='latest' WHERE usedActivity=':global'")
        backups.restore(False, False)
        self.assertEqual((self.home / battery.LAYOUT).read_bytes(), b"stock")
        self.assertFalse((self.home / app).exists())
        self.assertEqual(backups.favorites(), ["latest"])
        self.assertEqual(backups.read_json(backups.ACTIVE)["latest"], self.second)

    def test_preserve_desktop_actions(self):
        path = self.home / "test.desktop"
        path.write_text("[Desktop Entry]\nKeywords=Old;\nIcon=old\n[Desktop Action new]\nIcon=other\n")
        text = desktop_entry(path, "New;", "/asset.svg").decode()
        self.assertIn("Keywords=Old;New;", text)
        self.assertIn("Keywords[es]=New;", text)
        self.assertIn("Icon=/asset.svg", text)
        self.assertTrue(text.endswith("[Desktop Action new]\nIcon=other\n"))


class ThemeTests(unittest.TestCase):
    def test_preserve_splash_preference(self):
        with patch("profile.kget", side_effect=["KSplashQML", "org.cachyos.desktop"]):
            self.assertEqual(splash_settings({}), {"splash": "org.cachyos.desktop", "guard_splash": False})
        with patch("profile.kget", return_value="none"), patch("profile.shutil.which", return_value=True), \
                patch("profile.run", return_value="active"):
            self.assertEqual(splash_settings({}), {"splash": "None", "guard_splash": True})
        with self.assertRaises(ValueError):
            themes.resources("sky", splash="None\n[KDE]", dry_run=True)

    def test_kde_variants_and_previews(self):
        data = themes.resources("sky", splash="org.cachyos.desktop")
        for mode in themes.MODES:
            folder = f"plasma/look-and-feel/{themes.package(mode)}/"
            meta = json.loads(data[folder + "metadata.json"])
            self.assertEqual(meta["KPlugin"]["Id"], themes.package(mode))
            self.assertEqual(meta["KPackageStructure"], "Plasma/LookAndFeel")
            defaults = data[folder + "contents/defaults"].decode()
            self.assertIn("ColorScheme=" + themes.scheme(mode), defaults)
            self.assertIn("theme=" + themes.decoration(mode), defaults)
            self.assertIn("[Wallpaper]\nImage=PlasmaW11Sky", defaults)
            self.assertIn("[ksplashrc][KSplash]\nTheme=org.cachyos.desktop", defaults)
            self.assertFalse(any(f.startswith(folder + "contents/splash/") for f in data))
            self.assertFalse(any(f.startswith(folder + "contents/layout") for f in data))
            previews = folder + "contents/previews/"
            self.assertTrue(data[previews + "preview.png"].startswith(b"\x89PNG"))
            self.assertTrue(data[previews + "fullscreenpreview.jpg"].startswith(b"\xff\xd8"))
            group = "images_dark" if mode == "dark" else "images"
            self.assertIn(f"wallpapers/PlasmaW11Sky/contents/{group}/2560x1440.png", data)

    def test_dark_choice_survives_reapplication(self):
        self.assertEqual(themes.current_mode(themes.package("dark"), ""), "dark")
        self.assertEqual(themes.current_mode("org.cachyos.desktop", "WindowsModernDark"), "dark")
        self.assertEqual(themes.current_mode("org.cachyos.desktop", "WindowsModernLight"), "light")
        with patch("profile.run", return_value="\n".join(map(themes.package, themes.MODES))) as run:
            appearance("dark")
            run.assert_any_call("plasma-apply-lookandfeel", "-k", "-a", themes.package("dark"))
            for mode in themes.MODES:
                run.assert_any_call("kwriteconfig6", "--notify", "--file", "kdeglobals", "--group", "KDE",
                                    "--key", f"Default{mode.title()}LookAndFeel", themes.package(mode))
            self.assertNotIn("--resetLayout", str(run.call_args_list))

    def test_adaptive_only(self):
        settings = {"Image": themes.wallpaper_uri("bloom"), "DynamicMode": "0"}
        self.assertEqual(themes.adaptive_wallpaper(settings, themes.WALLPAPERS), "bloom")
        for override in [{"Image": settings["Image"] + "#dark"}, {"DynamicMode": "2"}]:
            with self.assertRaises(RuntimeError):
                themes.adaptive_wallpaper(settings | override, themes.WALLPAPERS)

    def test_bloom_integrity_and_offline_checks(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(backups, "HOME", Path(tmp).resolve()), \
                patch.object(themes, "urlopen") as network:
            data = themes.resources("bloom", splash="None", dry_run=True, download=True)
            self.assertIn("wallpapers/PlasmaW11Bloom/contents/images_dark/3840x2400.jpg", data)
            self.assertIn(b"[ksplashrc][KSplash]\nTheme=None", data[
                f"plasma/look-and-feel/{themes.package('dark')}/contents/defaults"])
            with self.assertRaises(RuntimeError):
                themes.resources("bloom", splash="None")
            (Path(tmp) / "light.jpg").write_bytes(b"invalid image")
            with self.assertRaises(RuntimeError):
                themes.resources("bloom", splash="None", bloom_dir=Path(tmp))
            network.assert_not_called()
            network.return_value = io.BytesIO(b"unexpected response")
            with self.assertRaises(RuntimeError):
                themes.resources("bloom", splash="None", download=True)

    def test_kde_classification_and_selection_contrast(self):
        def rgb(value):
            return [int(v) for v in value.split(",")]

        def luminance(value):
            components = [v / 255 for v in rgb(value)]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in components]
            return sum(v * k for v, k in zip(linear, (.2126, .7152, .0722)))

        for mode in themes.MODES:
            colors = ConfigParser()
            colors.read(themes.ASSETS / (themes.scheme(mode) + ".colors"))
            r, g, b = rgb(colors["Colors:Window"]["BackgroundNormal"])
            self.assertEqual((r * 11 + g * 16 + b * 5) // 32 < 192, mode == "dark")
            selection = colors["Colors:Selection"]
            for key, value in selection.items():
                if key.startswith("foreground"):
                    a, b = sorted(map(luminance, (selection["BackgroundNormal"], value)))
                    self.assertGreaterEqual((b + .05) / (a + .05), 4.5, key)


class PreviewTests(unittest.TestCase):
    XML = """<node><interface name="org.gnome.NautilusPreviewer2">
      <method name="ShowFile"><arg type="s"/><arg type="s"/><arg type="b"/><arg type="s"/></method>
      <method name="Close"/><signal name="SelectionEvent"><arg type="u"/></signal>
    </interface></node>"""

    def test_probe_only_introspects_and_requires_the_nautilus_protocol(self):
        with patch.object(Gio, "bus_get_sync") as connect:
            call = connect.return_value.call_sync
            call.return_value.unpack.return_value = (self.XML,)
            verify_preview()
            call.assert_called_once()
            self.assertEqual(call.call_args.args[:5], ("org.gnome.NautilusPreviewer", "/org/gnome/NautilusPreviewer",
                                                       "org.freedesktop.DBus.Introspectable", "Introspect", None))
            for invalid in ("<node/>", self.XML.replace('type="b"', 'type="s"'),
                            self.XML.replace("SelectionEvent", "Other"), self.XML.replace("Close", "Other")):
                call.return_value.unpack.return_value = (invalid,)
                with self.assertRaisesRegex(RuntimeError, "Sushi"):
                    verify_preview()
            call.side_effect = GLib.Error("ServiceUnknown")
            with self.assertRaisesRegex(RuntimeError, "sushi"):
                verify_preview()


class FakeShortcuts(shortcuts.Shortcuts):
    def __init__(self):
        self.values = {}
        for code, old, new in shortcuts.MOVES:
            self.values.setdefault(new, set())
            if old:
                self.values.setdefault(old, set()).add((code, 0, 0, 0))
        self.actions = self.values
        self.fail = None

    def refresh(self):
        pass

    def keys(self, action):
        return self.values[action].copy()

    def owners(self, code):
        return {k for k, v in self.values.items() if (code, 0, 0, 0) in v}

    def write(self, action, keys):
        if self.fail == action and keys:
            self.fail = None
            raise RuntimeError("Simulated D-Bus failure")
        self.values[action] = keys.copy()


class ShortcutTests(unittest.TestCase):
    def test_xremap_moves_only_super_v_and_detects_conflicts_on_both_sides(self):
        bus = FakeShortcuts()
        klipper = ("plasmashell", "show-on-mouse-pos")
        alt = (shortcuts.META | shortcuts.SHIFT | ord("V"), 0, 0, 0)
        bus.values[klipper] = {(shortcuts.WIN_V, 0, 0, 0), alt}
        bus.check_clipboard()
        bus.apply()
        self.assertEqual(bus.klipper_owner(), "plasmashell")
        with self.assertRaisesRegex(RuntimeError, "Win\\+V"):
            bus.check_clipboard(installed=True)
        bus.set_klipper("plasmashell", restore=False)
        self.assertEqual(bus.values[klipper], {alt})
        self.assertIsNone(bus.klipper_owner())
        with self.assertRaisesRegex(RuntimeError, "KWin"):
            bus.check_clipboard(installed=True)
        bus.values[shortcuts.TERMINAL] = {(shortcuts.PASTE, 0, 0, 0)}
        bus.check_clipboard(installed=True)
        bus.set_klipper(None, restore=True)
        self.assertEqual(bus.values[klipper], {alt})
        bus.set_klipper("plasmashell", restore=True)
        self.assertEqual(bus.values[klipper], {alt, (shortcuts.WIN_V, 0, 0, 0)})
        other = ("other", "show-on-mouse-pos")
        for code in (shortcuts.META | ord("C"), shortcuts.WIN_V, shortcuts.PASTE,
                     shortcuts.CTRL | shortcuts.INSERT, shortcuts.CTRL | shortcuts.SHIFT | ord("C")):
            bus.values[other] = {(code, 0, 0, 0)}
            with self.assertRaisesRegex(RuntimeError, "Conflicto con xremap"):
                bus.check_clipboard()
            self.assertIn(other, bus.owners(code))

    def test_file_selection_stays_local_and_reports_global_conflicts(self):
        bus = FakeShortcuts()
        self.assertFalse({key for key, _, _ in shortcuts.MOVES} & set(shortcuts.FILE_KEYS.values()))
        with redirect_stdout(io.StringIO()) as out:
            bus.check_file_keys()
            self.assertEqual(out.getvalue(), "")
            foreign = ("custom", "input")
            code = shortcuts.CTRL | ord(" ")
            bus.values[foreign] = {(code, 0, 0, 0)}
            bus.apply()
            bus.check_file_keys()
        self.assertIn("Ctrl+Espacio", out.getvalue())
        self.assertEqual(bus.owners(code), {foreign})

    def test_preserve_alt_tab_and_idempotence(self):
        bus = FakeShortcuts()
        walk = ("kwin", "Walk Through Windows")
        tab = (shortcuts.ALT | shortcuts.TAB, 0, 0, 0)
        bus.values[walk].add(tab)
        bus.apply()
        bus.apply()
        self.assertEqual(bus.values[walk], {tab})
        self.assertEqual(bus.owners(shortcuts.ALT | shortcuts.F4), {shortcuts.CLOSE})

    def test_refuse_foreign_key(self):
        bus = FakeShortcuts()
        bus.values[("app", "custom")] = {(shortcuts.META | ord("R"), 0, 0, 0)}
        with self.assertRaises(RuntimeError):
            bus.apply()

    def test_restore_when_assignment_fails(self):
        bus = FakeShortcuts()
        before = {k: v.copy() for k, v in bus.values.items()}
        bus.fail = shortcuts.CLOSE
        with self.assertRaises(RuntimeError):
            bus.apply()
        self.assertEqual(before, bus.values)

    def test_profiles_are_independent(self):
        self.assertEqual(settings("surface-go3")["panelHeight"], 48)
        self.assertTrue(settings("surface-go3")["touch"])
        self.assertNotIn("surface-go3-camera.desktop", settings("huawei-d14")["pins"])
        self.assertFalse(settings("base")["touch"])


if __name__ == "__main__":
    unittest.main()
