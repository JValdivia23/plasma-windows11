"""Check the real installer and snapshots against a private home and a simulated Plasma session."""
from argparse import Namespace
from contextlib import closing, redirect_stdout
from configparser import ConfigParser
import hashlib
import io
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import artcraft
import backups
import dialogs
import meet
import profile
import store
import xremap

ENTRY = """[Desktop Entry]
Name=Shelly
Name[es_MX]=Shelly
Name[en_GB]=Shelly
Name[sv]=Shelly
Type=Application
Exec=/usr/bin/shelly-ui %u
Icon=shelly
Categories=System;Utility;
Keywords=package;store;pacman;
Keywords[es_MX]=paquetes;
MimeType=x-scheme-handler/appstream;
Actions=FlatpakInstall;

[Desktop Action FlatpakInstall]
Name=Flatpak Install
Name[es]=Instalar Flatpak
Icon=flatpak-symbolic
Exec=/usr/bin/shelly-ui --page flatpak-install
"""


class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.apps = self.home / "system/applications"
        self.apps.mkdir(parents=True)
        self.desktop = self.apps / store.APP
        self.desktop.write_text(ENTRY)

    def test_localized_launcher_keeps_links_and_actions(self):
        target = self.home / store.APP
        target.write_bytes(store.launcher(self.desktop))
        self.assertEqual(store.launcher(target), target.read_bytes())
        self.assertEqual(self.desktop.read_text(), ENTRY)
        self.assertEqual(target.read_text().split("[Desktop Action ")[1], ENTRY.split("[Desktop Action ")[1])
        cfg = ConfigParser(interpolation=None)
        cfg.read(target)
        app = cfg["Desktop Entry"]
        self.assertEqual((app["Name"], app["Name[es]"], app["Name[sv]"]), ("Store", "Tienda", "Shelly"))
        self.assertNotIn("Name[es_MX]", app)
        self.assertNotIn("Name[en_GB]", app)
        self.assertEqual(app["Exec"], "/usr/bin/shelly-ui %u")
        self.assertEqual(app["TryExec"], "/usr/bin/shelly-ui")
        self.assertEqual(app["Icon"], "shelly")
        self.assertEqual(app["MimeType"], "x-scheme-handler/appstream;")
        self.assertIn("paquetes;", app["Keywords[es_MX]"])
        for key in ("Keywords", "Keywords[es]", "Keywords[es_MX]"):
            words = app[key].lower().split(";")
            for query in ("shelly", "store", "tienda", "microsoft store"):
                for token in query.split():
                    self.assertTrue(any(word.startswith(token) for word in words), (key, query))
        if shutil.which("desktop-file-validate"):
            self.assertFalse(subprocess.check_output(["desktop-file-validate", target]))
        self.desktop.write_text(ENTRY.replace("shelly-ui", "other"))
        with self.assertRaises(RuntimeError):
            store.launcher(self.desktop)

    def test_selection_uses_only_preinstalled_or_repository_package(self):
        missing = []
        with patch.object(store, "UI", self.home / "shelly-ui"), patch("store.subprocess.run") as run:
            self.assertFalse(store.select(False, self.apps, missing))
            run.assert_not_called()
            run.return_value.returncode = 1
            self.assertFalse(store.select(None, self.apps, missing))
            with self.assertRaises(RuntimeError):
                store.select(True, self.apps, missing)
            self.assertEqual(missing, [])
            run.return_value.returncode = 0
            self.assertTrue(store.select(None, self.apps, missing))
            run.assert_called_with(["pacman", "-Si", "shelly"], capture_output=True)
            self.assertEqual(missing, ["shelly"])

    def test_pins_for_every_profile_and_discover_fallback(self):
        for name in ("base", "surface-go3", "huawei-d14"):
            cfg = profile.settings(name)
            for app in [*cfg["pins"], store.DISCOVER]:
                if not app.startswith("preferred://"):
                    (self.apps / app).touch()
            with self.subTest(profile=name), patch.object(profile, "APPS", self.apps), \
                    patch.object(profile, "SHARE", self.home), patch.object(profile, "dbus") as dbus, \
                    patch.object(profile, "favorites", return_value=["applications:" + store.DISCOVER]):
                pins = profile.pin_apps(cfg, shelly=True, launcher=False, previous={})
                self.assertEqual(len(set(pins)), 12)
                self.assertIn(store.APP, pins[:6])
                self.assertNotIn(store.DISCOVER, pins)
                self.assertEqual(dbus.call_args_list[0].args[2:],
                                 ("UnlinkResourceFromActivity", backups.AGENT, "applications:" + store.DISCOVER, ":global"))
                self.assertIn(store.DISCOVER, profile.pin_apps(cfg, shelly=False, launcher=False, previous={}))
        self.assertEqual(profile.task_launchers(True), profile.task_launchers(False) + ["applications:" + store.APP])
        (self.apps / store.DISCOVER).unlink()
        with patch.object(profile, "APPS", self.apps), patch.object(profile, "SHARE", self.home), \
                patch.object(profile, "dbus"), patch.object(profile, "favorites", return_value=[]):
            pins = profile.pin_apps(cfg, shelly=False, launcher=False, previous={})
            self.assertNotIn(store.DISCOVER, pins)
            self.assertNotIn(store.APP, pins)

    def test_first_run_preferences_and_foreign_launchers(self):
        with patch.object(backups, "HOME", self.home):
            self.assertEqual(profile.store_changes(True, {}), {store.SETTINGS: store.DEFAULTS})
            backups.write(self.home / store.SETTINGS, b'{"DefaultPageDropDown":"update"}')
            self.assertEqual(profile.store_changes(True, {}), {})
            self.assertEqual(profile.store_changes(False, {"managed": [store.SETTINGS]}), {})
            backups.write(self.home / store.LAUNCHER, b"custom")
            with self.assertRaisesRegex(RuntimeError, "personalización ajena"):
                profile.validate_files({store.LAUNCHER: b"new"}, {})
            self.assertNotIn(store.LAUNCHER, profile.store_changes(False, {}))

    def dialog_command(self, *cmd):
        unit = self.home / dialogs.UNIT
        if cmd == ("qdbus6", "org.kde.KWin", "/Scripting", "isScriptLoaded", dialogs.SCRIPT):
            return "true" if self.dialog_running else "false"
        self.assertEqual(cmd[:2], ("systemctl", "--user"))
        action, *args = cmd[2:]
        if action == "show":
            if args[-1] == dialogs.SERVICE:
                state = "active" if self.dialog_running else "inactive"
                return f"FragmentPath={unit if unit.exists() else ''}\nDropInPaths=\nActiveState={state}"
            self.assertEqual(args[-1], dialogs.TARGET)
            if args[1] == "ActiveState":
                return "active"
            self.assertEqual(args[1], "Wants")
            return dialogs.SERVICE if (self.home / dialogs.WANTS).is_file() else ""
        self.dialog_actions.append(action)
        if action != "daemon-reload":
            self.assertIn(action, ("start", "stop"))
            self.assertEqual(args, [dialogs.SERVICE])
            self.assertTrue(unit.is_file())
            self.dialog_running = action == "start"
        return ""

    def simulated_session(self):
        state = self.home / ".local/state/plasma-windows11"
        active = state / "active.json"
        service = self.home / "org.freedesktop.FileManager1.service"
        service.write_text("Exec=/usr/bin/nautilus --gapplication-service\n")
        ui = self.home / "shelly-ui"
        database = self.home / "database"
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("CREATE TABLE ResourceLink(usedActivity,initiatingAgent,targettedResource)")
            db.execute("INSERT INTO ResourceLink VALUES (':global',?,?)", (backups.AGENT, "applications:" + store.DISCOVER))
        self.enterContext(patch.multiple(backups, HOME=self.home, STATE=state, ACTIVE=active, DATABASE=database))
        self.enterContext(patch.multiple(profile, HOME=self.home, APPS=self.apps, SHARE=self.home / ".local/share",
                                         FILE_MANAGER_SERVICE=service, STATE=state, ACTIVE=active))
        self.dialog_running = False
        self.dialog_actions = []
        self.enterContext(patch.multiple(dialogs, STATE=state, ACTIVE=active))
        self.enterContext(patch.object(dialogs, "run", side_effect=self.dialog_command))
        self.enterContext(patch.object(store, "UI", ui))
        self.keys = self.enterContext(patch("shortcuts.Shortcuts")).return_value
        self.keys.klipper_owner.return_value = None
        self.pending = self.enterContext(patch("profile.touchpad.pending", return_value=[]))
        self.preview = self.enterContext(patch("profile.verify_preview"))
        self.enterContext(patch("profile.battery.initial_mode", return_value=None))
        self.tray_switch = self.enterContext(patch(
            "profile.tray.switch", side_effect=lambda shell, compact, **kw: False if compact else None))
        self.enterContext(patch("profile.splash_settings", return_value={"splash": "None", "guard_splash": False}))
        self.enterContext(patch("profile.theme_mode", return_value="dark"))
        self.enterContext(patch("profile.themes.previews", return_value={"preview.png": b"preview"}))
        for name in ("check_session", "configure_kwin", "appearance", "refresh_apps", "shell", "dbus", "verify"):
            self.enterContext(patch.object(profile, name, return_value=""))
        self.enterContext(patch("profile.loaded", side_effect=lambda name: (self.home / xremap.USER_UNIT).is_file()))
        panel = self.enterContext(patch("profile.configure_panel"))
        self.enterContext(patch("backups.shutil.which", return_value=None))
        proc = self.enterContext(patch("subprocess.run"))
        proc.return_value.returncode = 0
        self.enterContext(redirect_stdout(io.StringIO()))
        args = Namespace(profile="base", native=False, shelly=None, xremap=False, artcraft_launcher=False,
                         artcraft_apps=None, dry_run=True, reapply=False,
                         install_deps=False, wallpaper="sky", bloom_dir=None)
        return args, active, ui, proc, panel

    def test_new_profiles_start_with_dark_bloom_even_on_light_plasma(self):
        args, active, ui, _, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.wallpaper = None
        profile.theme_mode.return_value = "light"
        network = self.enterContext(patch("profile.themes.urlopen"))
        for args.profile in ("base", "surface-go3", "huawei-d14"):
            with self.subTest(profile=args.profile), redirect_stdout(io.StringIO()) as output:
                profile.install(args)
                self.assertIn("Windows 11 Dark · fondo: Bloom adaptable", output.getvalue())
        network.assert_not_called()
        self.assertFalse(active.exists())

        images = {"light": b"day", "dark": b"night"}
        self.enterContext(patch.dict(profile.themes.BLOOM_SHA256,
                                     {k: hashlib.sha256(v).hexdigest() for k, v in images.items()}))
        network.side_effect = [io.BytesIO(images[mode]) for mode in profile.themes.MODES]
        args.dry_run = False
        profile.install(args)
        first = backups.read_json(active)
        self.assertEqual(first["wallpaper"], "bloom")
        self.assertTrue(first["bloom"])
        self.assertEqual(network.call_count, 2)
        profile.appearance.assert_called_once_with("dark")
        self.assertEqual(panel.call_args.args[-1], "bloom")
        share = self.home / ".local/share"
        for mode, group in (("light", "images"), ("dark", "images_dark")):
            path = share / f"wallpapers/PlasmaW11Bloom/contents/{group}/3840x2400.jpg"
            self.assertEqual(path.read_bytes(), images[mode])
            defaults = share / "plasma/look-and-feel" / profile.themes.package(mode) / "contents/defaults"
            self.assertIn("[Wallpaper]\nImage=PlasmaW11Bloom", defaults.read_text())
        # A switch to light in Quick Settings survives both an update and an explicit reapply.
        profile.install(args)
        self.assertEqual(backups.read_json(active), first)
        profile.appearance.assert_called_once_with("dark")
        panel.assert_called_once()
        args.reapply = True
        profile.install(args)
        profile.appearance.assert_called_with("light")
        self.assertEqual(panel.call_args.args[-1], "bloom")
        self.assertEqual(network.call_count, 2)

    def test_huawei_services_install_profile_switch_and_uninstall(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.profile = "huawei-d14"
        profile.install(args)
        proc.assert_any_call(["pacman", "-Qq", "pipewire"], capture_output=True)
        proc.assert_any_call(["pacman", "-Qq", "xdg-desktop-portal-kde"], capture_output=True)
        self.assertFalse(dialogs.installed())
        self.assertFalse(self.dialog_actions)
        self.assertFalse(any((self.home / n).exists() for n in meet.FILES))
        args.dry_run = False
        profile.install(args)
        first = backups.read_json(active)
        self.assertTrue(first["meet_window"])
        self.assertTrue(first["file_dialogs"])
        self.assertTrue(dialogs.FILES <= set(first["managed"]))
        self.assertEqual(dialogs.installed(), dialogs.files())
        self.assertEqual(first["dialog_hashes"], dialogs.hashes(dialogs.files()))
        self.assertNotIn(dialogs.SCRIPT, profile.kwin_scripts(first))  # systemd loads it
        self.assertIn(meet.SCRIPT, profile.kwin_scripts(first))
        self.assertTrue(meet.FILES <= set(first["managed"]))
        for name, raw in meet.user_files(self.home).items():
            self.assertEqual((self.home / name).read_bytes(), raw)
        profile.install(args)
        self.assertEqual(backups.read_json(active), first)
        self.assertEqual(self.dialog_actions, ["daemon-reload", "start"])
        panel.assert_called_once()
        args.profile = "base"
        with patch("profile.kset") as kset:
            profile.install(args)
            kset.assert_any_call("kwinrc", "Plugins", meet.KEY, "--delete")
        self.assertFalse((self.home / meet.PACKAGE).exists())
        self.assertFalse((self.home / meet.SERVICE).exists())
        self.assertNotIn(meet.SCRIPT, profile.kwin_scripts(backups.read_json(active)))
        self.assertFalse(dialogs.installed())
        self.assertEqual(self.dialog_actions[-2:], ["stop", "daemon-reload"])
        self.assertFalse(backups.read_json(active).get("file_dialogs"))
        args.profile = "huawei-d14"
        profile.install(args)
        proc.return_value.returncode = 1
        backups.restore(True, False)
        self.assertFalse(any((self.home / n).exists() for n in meet.FILES))
        self.assertFalse(dialogs.installed())
        self.assertFalse(active.exists())

    def test_dialogs_adopt_running_standalone_and_preserve_local_restart_menu(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.profile, args.dry_run = "huawei-d14", False
        with patch("profile.settings", return_value=dict(profile.settings(args.profile),
                                                         fileDialogs=False, meetWindow=False)):
            profile.install(args)
        old = backups.read_json(active)
        local = self.home / profile.SHUTDOWN_MENU
        local.write_bytes(local.read_bytes().replace(b"sessionManager.requestReboot();",
                                                     b'restartDialog.connectSource("local");'))
        data = {**meet.user_files(self.home), **dialogs.files()}
        for name, raw in data.items():
            backups.write(self.home / name, raw)
        data[profile.SHUTDOWN_MENU] = local.read_bytes()
        before = {n: (self.home / n).stat().st_ino for n in data}
        profile.loaded.side_effect = lambda name: name == meet.SCRIPT
        self.dialog_running = True
        with patch("profile.kget", return_value="true"):
            profile.install(args)
            first = backups.read_json(active)
            profile.install(args)
        self.assertEqual(first, backups.read_json(active))
        self.assertTrue(first["file_dialogs"])
        self.assertTrue(first["meet_window"])
        self.assertEqual(profile.payload(first)[profile.SHUTDOWN_MENU], local.read_bytes())
        self.assertEqual(before, {n: (self.home / n).stat().st_ino for n in data})
        panel.assert_called_once()
        self.assertFalse(self.dialog_actions)
        self.assertEqual(set(backups.restore_plan(False)[1]), dialogs.FILES | meet.FILES | {meet.KWINRC})
        proc.return_value.returncode = 1
        backups.restore(False, False)
        self.assertEqual(backups.read_json(active), old)
        for name, raw in data.items():
            self.assertEqual((self.home / name).read_bytes(), raw)

    def test_dialogs_partial_install_upgrade_and_restore_preserve_favorites(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.profile, args.dry_run = "huawei-d14", False
        with patch("profile.settings", return_value=dict(profile.settings(args.profile), fileDialogs=False)):
            profile.install(args)
        old = backups.read_json(active)
        profile.install(args)
        self.assertEqual(set(backups.restore_plan(False)[1]), dialogs.FILES)
        self.assertEqual(dialogs.installed(), dialogs.files())
        with closing(sqlite3.connect(backups.DATABASE)) as db, db:
            db.execute("INSERT INTO ResourceLink VALUES (':global',?,?)", (backups.AGENT, "added"))
        upgrade = dialogs.files()
        upgrade[dialogs.JS] += b"\n// newer build"
        with patch.object(dialogs, "files", return_value=upgrade):
            profile.install(args)
            self.assertEqual(dialogs.installed(), upgrade)
            self.assertEqual(self.dialog_actions[-3:], ["stop", "daemon-reload", "start"])
        panel.assert_called_once()
        proc.return_value.returncode = 1
        with patch("backups.shutil.which", side_effect=lambda cmd: cmd if cmd == "systemctl" else None):
            backups.restore(False, False)
            proc.assert_any_call(["systemctl", "--user", "daemon-reload"])
            self.assertEqual(dialogs.installed(), dialogs.files())
            backups.restore(False, False)
        self.assertFalse(dialogs.installed())
        self.assertIn("added", backups.favorites())
        self.assertEqual(backups.read_json(active), old)

    def test_dialogs_refuse_partial_foreign_or_modified_installs(self):
        args, active, ui, _, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.profile, args.dry_run = "huawei-d14", False
        path = self.home / dialogs.JS
        backups.write(path, dialogs.files()[dialogs.JS])
        with self.assertRaisesRegex(RuntimeError, "personalización ajena"):
            profile.install(args)
        path.unlink()
        with patch.object(dialogs, "loaded", return_value=True), self.assertRaisesRegex(RuntimeError, "KWin"):
            profile.install(args)
        self.assertFalse(active.exists())
        panel.assert_not_called()
        profile.install(args)
        path.write_bytes(b"local edits")
        for args.profile in ("huawei-d14", "base"):
            with self.assertRaisesRegex(RuntimeError, "personalización local"):
                profile.install(args)
        self.assertEqual(path.read_bytes(), b"local edits")
        self.assertEqual(self.dialog_actions, ["daemon-reload", "start"])
        panel.assert_called_once()

    def test_dialogs_standalone_is_optional_elsewhere_and_rolls_back_on_failure(self):
        args, _, ui, _, _ = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        for args.profile in ("base", "surface-go3"):
            profile.install(args)
            self.assertFalse(dialogs.installed())
            self.assertFalse(self.dialog_actions)
        standalone = Namespace(dry_run=False, check=False, stock=False)
        with patch.object(dialogs, "verify", side_effect=RuntimeError("failed")), self.assertRaises(RuntimeError):
            dialogs.configure(standalone)
        self.assertFalse(self.dialog_running)
        self.assertFalse(dialogs.installed())
        dialogs.configure(standalone)
        self.dialog_actions.clear()
        args.profile = "base"
        profile.install(args)
        self.assertFalse(self.dialog_actions)
        self.assertEqual(dialogs.installed(), dialogs.files())
        standalone.stock = True
        dialogs.configure(standalone)
        self.assertFalse(dialogs.installed())

    def test_huawei_adopts_only_identical_standalone_build_without_restarting_it(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.profile, args.dry_run = "huawei-d14", False
        with patch("profile.settings", return_value=dict(profile.settings(args.profile), meetWindow=False)):
            profile.install(args)
        old = backups.read_json(active)
        data = meet.user_files(self.home)
        for name, raw in data.items():
            backups.write(self.home / name, raw)
        before = {n: (self.home / n).stat().st_ino for n in data}
        profile.loaded.side_effect = lambda name: name == meet.SCRIPT
        profile.dbus.reset_mock()
        with patch("profile.kget", return_value="true"), patch("profile.kset") as kset:
            profile.install(args)
            kset.assert_not_called()
        profile.dbus.assert_not_called()
        panel.assert_called_once()
        self.assertEqual(before, {n: (self.home / n).stat().st_ino for n in data})
        self.assertTrue(meet.FILES <= set(backups.read_json(active)["managed"]))
        self.assertEqual(set(backups.restore_plan(False)[1]), meet.FILES | {meet.KWINRC})
        with closing(sqlite3.connect(backups.DATABASE)) as db, db:
            db.execute("INSERT INTO ResourceLink VALUES (':global',?,?)", (backups.AGENT, "added"))
        proc.return_value.returncode = 1
        backups.restore(False, False)
        self.assertIn("added", backups.favorites())
        self.assertEqual(backups.read_json(active), old)
        for name, raw in data.items():
            self.assertEqual((self.home / name).read_bytes(), raw)

    def test_meet_partial_upgrade_preserves_the_panel_and_other_plugins(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.profile, args.dry_run = "huawei-d14", False
        with patch("profile.settings", return_value=dict(profile.settings(args.profile), meetWindow=False)):
            profile.install(args)
        old = backups.read_json(active)
        with patch("profile.kset") as kset:
            profile.install(args)
            kset.assert_called_once_with("kwinrc", "Plugins", meet.KEY, "true")
        profile.dbus.assert_any_call(profile.KWIN, "/KWin", "reconfigure")
        profile.dbus.assert_any_call(profile.KWIN, "/Scripting", "start")
        panel.assert_called_once()
        self.assertTrue(backups.read_json(active)["complete"])
        self.assertEqual(set(backups.restore_plan(False)[1]), meet.FILES | {meet.KWINRC})
        backups.write(self.home / meet.KWINRC, b"[Plugins]\notherEnabled=true\nmeet-windowEnabled=true\n")
        proc.return_value.returncode = 1
        backups.restore(False, False)
        proc.assert_any_call(["kwriteconfig6", "--file", str(self.home / meet.KWINRC), "--group", "Plugins",
                              "--key", meet.KEY, "--delete"], check=True)
        self.assertIn("otherEnabled=true", (self.home / meet.KWINRC).read_text())
        self.assertFalse(any((self.home / n).exists() for n in meet.FILES))
        self.assertEqual(backups.read_json(active), old)

    def test_bloom_download_failure_leaves_desktop_untouched_and_sky_works_offline(self):
        args, active, ui, _, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        args.wallpaper = None
        with patch("profile.themes.urlopen", side_effect=OSError("offline")) as network:
            with self.assertRaisesRegex(RuntimeError, "--bloom-dir.*--wallpaper sky"):
                profile.install(args)
            self.assertFalse(active.exists())
            panel.assert_not_called()
            profile.appearance.assert_not_called()
            args.wallpaper = "sky"
            profile.install(args)
            network.assert_called_once()
        self.assertFalse(backups.read_json(active)["bloom"])
        self.assertEqual(panel.call_args.args[-1], "sky")

    def test_local_bloom_needs_no_wallpaper_flag_or_network(self):
        args, active, ui, _, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        args.wallpaper = None
        args.bloom_dir = self.home / "offline"
        args.bloom_dir.mkdir()
        hashes = {}
        for mode in profile.themes.MODES:
            (args.bloom_dir / f"{mode}.jpg").write_bytes(mode.encode())
            hashes[mode] = hashlib.sha256(mode.encode()).hexdigest()
        with patch.dict(profile.themes.BLOOM_SHA256, hashes), patch("profile.themes.urlopen") as network:
            profile.install(args)
            self.assertEqual(backups.read_json(active)["wallpaper"], "bloom")
            args.wallpaper = "sky"
            with self.assertRaisesRegex(RuntimeError, "--bloom-dir"):
                profile.install(args)
            network.assert_not_called()
        panel.assert_called_once()

    def test_defaults_update_keeps_existing_sky_light_layout_and_restore_point(self):
        args, active, ui, _, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        original = backups.read_json(active)
        previous = dict(original, revision="before-bloom-default")
        backups.save_json(active, previous)
        args.wallpaper = None
        profile.theme_mode.return_value = "light"
        with patch("profile.themes.urlopen") as network, patch("profile.capture") as capture:
            profile.verify.side_effect = RuntimeError("failed check")
            with self.assertRaisesRegex(RuntimeError, "failed check"):
                profile.install(args)
            self.assertEqual(backups.read_json(active), previous)
            profile.verify.side_effect = None
            with redirect_stdout(io.StringIO()) as output:
                profile.install(args)
            self.assertIn("Windows 11 Light · fondo: Sky adaptable", output.getvalue())
            self.assertEqual(backups.read_json(active), original)
            with patch("profile.save_json", side_effect=AssertionError("unexpected rewrite")):
                profile.install(args)
            network.assert_not_called()
            capture.assert_not_called()
        profile.appearance.assert_called_once()
        panel.assert_called_once()
        profile.configure_kwin.assert_called_once()

    def test_sushi_install_requires_consent_and_a_working_service(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        sudo = ["sudo", "pacman", "-S", "--needed", "sushi"]
        proc.side_effect = lambda cmd, **kw: subprocess.CompletedProcess(cmd, int(cmd == ["pacman", "-Qq", "sushi"]))
        for args.profile in ("base", "surface-go3", "huawei-d14"):
            with self.subTest(profile=args.profile), redirect_stdout(io.StringIO()) as out:
                profile.install(args)
                self.assertIn("Paquetes necesarios: sushi", out.getvalue())
        self.preview.assert_not_called()
        self.assertFalse(active.exists())
        args.dry_run = False
        with self.assertRaisesRegex(RuntimeError, "--install-deps"):
            profile.install(args)
        self.assertFalse(any(call.args[0][0] == "sudo" for call in proc.call_args_list))
        args.install_deps = True
        self.preview.side_effect = RuntimeError("Sushi")
        with self.assertRaisesRegex(RuntimeError, "Sushi"):
            profile.install(args)
        proc.assert_any_call(sudo, check=True)
        profile.dbus.assert_called_once_with("org.freedesktop.DBus", "/org/freedesktop/DBus",
                                            "org.freedesktop.DBus.ReloadConfig")
        self.assertFalse(active.exists())
        panel.assert_not_called()

    def test_xremap_only_change_and_restoration_keep_the_panel_and_favorites(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        first = backups.read_json(active)
        self.assertFalse(first.get("xremap"))
        self.assertFalse(set(first["managed"]) & xremap.FILES)
        with closing(sqlite3.connect(backups.DATABASE)) as db, db:
            db.execute("INSERT INTO ResourceLink VALUES (':global',?,?)", (backups.AGENT, "custom"))
        args.xremap = args.dry_run = True
        self.keys.klipper_owner.return_value = "plasmashell"
        exe = str(ui)
        with patch.object(xremap, "PACKAGED", ui), patch.object(xremap, "configure") as configure, \
                patch.object(xremap, "disable") as disable, \
                patch.object(xremap, "installed_files", return_value=set()), \
                patch.object(xremap, "check_available"), patch.object(xremap, "validate"), \
                patch.object(xremap, "select", side_effect=lambda choice, old, keys:
                             old if choice is None else exe if choice else None), \
                patch.object(xremap, "enable_system") as enable, patch.object(xremap, "remove_system") as remove, \
                patch("profile.shutil.which", side_effect=lambda cmd: cmd if cmd == "setfacl" else None):
            profile.install(args)
            configure.assert_not_called()
            self.keys.set_klipper.assert_not_called()
            self.assertEqual(backups.read_json(active), first)
            args.dry_run = False
            configure.side_effect = RuntimeError("falló el puente")
            with self.assertRaisesRegex(RuntimeError, "falló el puente"):
                profile.install(args)
            self.assertEqual(backups.read_json(active), first)
            self.assertFalse(any((self.home / name).exists() for name in xremap.FILES))
            configure.reset_mock(side_effect=True)
            profile.install(args)
            configure.assert_called_once_with(None, exe)
            second = backups.read_json(active)
            self.assertEqual(second["xremap"], exe)
            self.assertEqual(second["klipper"], "plasmashell")
            self.keys.set_klipper.assert_called_with("plasmashell", restore=False)
            self.keys.klipper_owner.return_value = None
            self.assertEqual(set(backups.restore_plan(False)[1]), xremap.FILES | xremap.SHORTCUT_FILES)
            for path, data in xremap.user_files(exe).items():
                self.assertEqual((self.home / path).read_bytes(), data)
            args.xremap = None
            profile.install(args)
            configure.assert_called_once()
            self.assertEqual(backups.read_json(active), second)
            args.xremap = False
            disable.side_effect = RuntimeError("sudo cancelado")
            with self.assertRaisesRegex(RuntimeError, "sudo cancelado"):
                profile.install(args)
            self.assertEqual(backups.read_json(active), second)
            self.assertTrue(all((self.home / path).is_file() for path in xremap.FILES))
            disable.side_effect = None
            profile.install(args)
            disable.assert_called_with(exe)
            self.keys.set_klipper.assert_called_with("plasmashell", restore=True)
            self.keys.remove_terminal.assert_called()
            configure.assert_called_with(exe, None)
            disabled = backups.read_json(active)
            args.xremap = None
            profile.install(args)
            self.assertEqual(backups.read_json(active), disabled)
            self.assertFalse(set(backups.read_json(active)["managed"]) & xremap.FILES)
            self.assertFalse(any((self.home / path).exists() for path in xremap.FILES))
            proc.return_value.returncode = 1
            backups.restore(False, True)
            enable.assert_not_called()
            write = backups.write

            def fail_bridge(path, *args):
                if path == self.home / xremap.USER_UNIT:
                    raise OSError("sin espacio")
                return write(path, *args)

            with patch.object(backups, "write", side_effect=fail_bridge):
                with self.assertRaisesRegex(OSError, "sin espacio"):
                    backups.restore(False, False)
            enable.assert_called_once_with(exe, legacy=False)
            remove.assert_called_once_with(exe)
            enable.reset_mock()
            remove.reset_mock()
            self.assertFalse(backups.read_json(active)["xremap"])
            self.assertFalse(any((self.home / path).exists() for path in xremap.FILES))
            backups.restore(False, False)
            enable.assert_called_once_with(exe, legacy=False)
            self.assertEqual(backups.read_json(active), second)
            self.assertTrue(all((self.home / path).is_file() for path in xremap.FILES))
            backups.restore(False, False)
            remove.assert_called_once_with(exe)
            self.assertEqual(backups.read_json(active), first)
            self.assertIn("custom", backups.favorites())
        panel.assert_called_once()
        self.tray_switch.assert_called_once()
        profile.configure_kwin.assert_called_once()

    def test_xremap_is_default_for_all_profiles_and_dependencies_require_consent(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.xremap = None
        exe = self.home / "missing-xremap"
        with patch.object(xremap, "STANDALONE", exe), patch.object(xremap, "select", return_value=str(exe)) as select, \
                patch.object(xremap, "install_dependency") as install, patch.object(xremap, "configure") as setup:
            for args.profile in ("base", "surface-go3", "huawei-d14"):
                profile.install(args)
                select.assert_called_with(True, None, self.keys)
            for package in xremap.PACKAGES:
                proc.assert_any_call(["pacman", "-Qq", package], capture_output=True)
            args.dry_run = False
            with self.assertRaisesRegex(RuntimeError, "--install-deps"):
                profile.install(args)
            install.assert_not_called()
            setup.assert_not_called()
            self.assertFalse(active.exists())
            args.install_deps = True
            profile.install(args)
            install.assert_called_once_with(str(exe))
            setup.assert_called_once_with(None, str(exe))
            self.assertEqual(backups.read_json(active)["xremap"], str(exe))
            panel.assert_called_once()
            proc.return_value.returncode = 1
            with patch.object(xremap, "installed_files", return_value=set()), \
                    patch.object(xremap, "remove_system") as remove:
                backups.restore(True, True)
                remove.assert_not_called()
                backups.restore(True, False)
                remove.assert_called_once_with(str(exe))
            self.assertFalse(active.exists())
            self.assertFalse(any((self.home / path).exists() for path in xremap.FILES))

    def test_existing_profile_gets_default_and_remembers_opt_out(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        previous = backups.read_json(active)
        del previous["xremap_enabled"]
        backups.save_json(active, previous)
        args.xremap = None
        with patch.object(xremap, "PACKAGED", ui), patch.object(xremap, "configure") as configure, \
                patch.object(xremap, "select", side_effect=lambda choice, old, keys: str(ui) if choice else None), \
                patch.object(xremap, "disable"), \
                patch("profile.shutil.which", side_effect=lambda cmd: cmd if cmd == "setfacl" else None):
            profile.install(args)
            configure.assert_called_once_with(None, str(ui))
            self.assertTrue(backups.read_json(active)["xremap_enabled"])
            args.xremap = False
            profile.install(args)
            args.xremap = None
            profile.install(args)
            self.assertFalse(backups.read_json(active)["xremap_enabled"])
            self.assertFalse((self.home / xremap.PASTE_UNIT).exists())
        panel.assert_called_once()

    def test_upgrade_and_restore_of_the_text_only_bridge(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        previous = backups.read_json(active)
        del previous["xremap_enabled"]
        previous.update(xremap=str(ui), managed=previous["managed"] + sorted(xremap.LEGACY_FILES))
        backups.save_json(active, previous)
        args.xremap = None
        self.keys.klipper_owner.return_value = "plasmashell"
        profile.loaded.side_effect = lambda name: name == "xremap" or (self.home / xremap.PASTE_UNIT).exists()
        with patch.object(xremap, "PACKAGED", ui), patch.object(xremap, "configure") as configure, \
                patch.object(xremap, "select", return_value=str(ui)), \
                patch.object(xremap, "enable_system") as enable, patch.object(xremap, "remove_system") as remove, \
                patch.object(xremap, "installed_files", return_value=set()), patch.object(xremap, "validate"), \
                patch("profile.shutil.which", side_effect=lambda cmd: cmd if cmd == "setfacl" else None):
            backups.write(self.home / xremap.USER_UNIT, b"previous unit")
            backups.write(self.home / xremap.WANTS, xremap.user_files(str(ui))[xremap.WANTS])
            configure.side_effect = RuntimeError("no se pudo activar")
            with self.assertRaisesRegex(RuntimeError, "no se pudo activar"):
                profile.install(args)
            enable.assert_called_once_with(str(ui), legacy=True)
            self.assertEqual(backups.read_json(active), previous)
            self.assertEqual((self.home / xremap.USER_UNIT).read_bytes(), b"previous unit")
            self.assertFalse((self.home / xremap.PASTE_UNIT).exists())
            enable.reset_mock()
            configure.reset_mock(side_effect=True)
            profile.install(args)
            configure.assert_called_once_with(str(ui), str(ui))
            self.keys.set_klipper.assert_called_with("plasmashell", restore=False)
            self.assertEqual(backups.read_json(active)["klipper"], "plasmashell")
            self.assertTrue((self.home / xremap.PASTE_UNIT).exists())
            proc.return_value.returncode = 1
            backups.restore(False, False)
            remove.assert_called_once_with(str(ui))
            enable.assert_called_once_with(str(ui), legacy=True)
            self.assertEqual(backups.read_json(active), previous)
            self.assertEqual((self.home / xremap.USER_UNIT).read_bytes(), b"previous unit")
            self.assertFalse((self.home / xremap.PASTE_UNIT).exists())
        panel.assert_called_once()

    def test_preview_only_upgrade_keeps_layout_favorites_and_restore_point(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        previous = json.loads(active.read_bytes())
        self.assertTrue(previous.pop("file_preview"))
        previous["revision"] = "before"
        backups.save_json(active, previous)
        with closing(sqlite3.connect(backups.DATABASE)) as db, db:
            db.execute("INSERT INTO ResourceLink VALUES (':global',?,?)", (backups.AGENT, "custom"))
        with patch("profile.capture", side_effect=AssertionError("unexpected backup")), \
                patch("profile.write", side_effect=AssertionError("desktop changed")):
            profile.verify.side_effect = RuntimeError("failed check")
            with self.assertRaisesRegex(RuntimeError, "failed check"):
                profile.install(args)
            self.assertEqual(json.loads(active.read_bytes()), previous)
            profile.verify.side_effect = None
            profile.install(args)
            current = json.loads(active.read_bytes())
            self.assertTrue(current["file_preview"])
            self.assertEqual(current, dict(previous, file_preview=True, revision=current["revision"]))
            with patch("profile.save_json", side_effect=AssertionError("not idempotent")):
                profile.install(args)
        self.assertIn("custom", backups.favorites())
        self.assertFalse(any(call.args[0][0] == "sudo" for call in proc.call_args_list))
        panel.assert_called_once()
        self.tray_switch.assert_called_once()
        profile.configure_kwin.assert_called_once()

    def test_add_office_preview_to_pre_sushi_desktop_and_restore_only_the_plugin(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        previous = json.loads(active.read_bytes())
        plugin = self.home / backups.OFFICE_PREVIEW
        self.assertEqual(plugin.read_bytes(), (profile.DESKTOP / "office.js").read_bytes())
        plugin.unlink()
        previous["managed"].remove(backups.OFFICE_PREVIEW)
        del previous["office_preview"], previous["file_preview"]
        previous["revision"] = "before"
        backups.save_json(active, previous)
        args.dry_run = True
        profile.install(args)
        self.assertFalse(plugin.exists())
        self.assertEqual(json.loads(active.read_bytes()), previous)
        args.dry_run = False
        profile.install(args)
        first = active.read_bytes()
        self.assertTrue(json.loads(first)["office_preview"])
        self.assertTrue(json.loads(first)["file_preview"])
        self.assertEqual(backups.restore_plan(False)[1], {backups.OFFICE_PREVIEW: None})
        profile.install(args)
        self.assertEqual(active.read_bytes(), first)
        panel.assert_called_once()
        self.tray_switch.assert_called_once()
        profile.configure_kwin.assert_called_once()
        self.assertFalse(any(call.args[0][0] == "sudo" for call in proc.call_args_list))
        with closing(sqlite3.connect(backups.DATABASE)) as db, db:
            db.execute("INSERT INTO ResourceLink VALUES (':global',?,?)", (backups.AGENT, "custom"))
        proc.return_value.returncode = 1
        backups.restore(False, False)
        self.assertFalse(plugin.exists())
        self.assertIn("custom", backups.favorites())
        self.assertEqual(json.loads(active.read_bytes()), previous)

    def test_office_preview_preserves_foreign_plugin(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        plugin = self.home / backups.OFFICE_PREVIEW
        backups.write(plugin, b"custom")
        args.dry_run = False
        with self.assertRaisesRegex(RuntimeError, "personalización ajena"):
            profile.install(args)
        self.assertFalse(active.exists())
        self.assertEqual(plugin.read_bytes(), b"custom")
        panel.assert_not_called()

    def test_scroll_repair_leaves_existing_panel_and_pins_alone(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        before = active.read_bytes()
        pins = backups.favorites()
        self.pending.return_value = [profile.touchpad.DEFAULT]
        with patch("profile.touchpad.configure") as update:
            args.dry_run = True
            profile.install(args)
            update.assert_not_called()
            self.assertEqual(active.read_bytes(), before)
            args.dry_run = False
            profile.install(args)
            update.assert_called_once_with(self.home / profile.touchpad.FILE, self.pending.return_value)
        panel.assert_called_once()
        self.assertEqual(backups.favorites(), pins)
        self.assertTrue(json.loads(active.read_bytes())["natural_scroll"])
        root, files, manifest = backups.restore_plan(False)
        self.assertEqual(set(files), {profile.touchpad.FILE})
        self.assertEqual(manifest["previous"], json.loads(before))

    def test_compact_tray_upgrade_and_restore(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        previous = json.loads(active.read_bytes())
        self.assertTrue(previous.pop("compact_tray"))
        previous.pop("stock_tray_pin")
        package = {name for name in previous["managed"] if profile.tray.owns(name)}
        self.assertIn(".local/share/" + profile.tray.CATALOG, package)
        for name in package:
            previous["managed"].remove(name)
            (self.home / name).unlink()
        shutil.rmtree(self.home / ".local/share" / profile.tray.FOLDER)
        previous["revision"] = "before"
        backups.save_json(active, previous)
        layout = self.home / profile.battery.LAYOUT
        backups.write(layout, b"original")
        self.tray_switch.reset_mock()
        args.dry_run = True
        profile.install(args)
        self.tray_switch.assert_not_called()
        self.assertEqual(json.loads(active.read_bytes()), previous)
        args.dry_run = False
        profile.install(args)
        profile.install(args)
        self.tray_switch.assert_called_once_with(profile.shell, True, updating=False, stock_pin=None)
        panel.assert_called_once()
        self.assertEqual(set(backups.restore_plan(False)[1]), package | {profile.battery.LAYOUT})
        layout.write_bytes(b"new")
        proc.return_value.returncode = 1
        with patch("backups.sqlite3.connect", side_effect=AssertionError("favorites changed")), \
                patch("backups.favorites", return_value=[]):
            backups.restore(False, False)
        self.assertEqual(json.loads(active.read_bytes()), previous)
        self.assertEqual(layout.read_bytes(), b"original")
        self.assertFalse(any((self.home / name).exists() for name in package))

    def test_stock_tray_persists_and_failed_retry_leaves_profile_usable(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        profile.update_tray(Namespace(stock=True, dry_run=False))
        previous = json.loads(active.read_bytes())
        self.assertFalse(previous["compact_tray"])
        self.tray_switch.reset_mock()
        profile.install(args)
        self.tray_switch.assert_not_called()
        panel.assert_called_once()
        self.tray_switch.side_effect = RuntimeError("unsupported view")
        with patch("profile.battery.tray", return_value={"extraItems": [], "entries": {}}):
            with self.assertRaisesRegex(RuntimeError, "unsupported view"):
                profile.update_tray(Namespace(stock=False, dry_run=False))
        current = json.loads(active.read_bytes())
        self.assertTrue(current["complete"])
        self.assertFalse(current["compact_tray"])
        self.assertEqual(backups.restore_plan(False)[2]["previous"], previous)

    def test_existing_compact_tray_migrates_once_without_reapplying_the_panel(self):
        args, active, ui, _, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        previous = backups.read_json(active)
        previous.pop("stock_tray_pin")
        backups.save_json(active, previous)
        self.tray_switch.reset_mock()
        self.tray_switch.side_effect = [True, None]
        current = {"extraItems": [profile.tray.ID], "entries": {profile.tray.ID: {"ready": True}}, "pin": True}
        with patch("profile.battery.tray", return_value=current):
            profile.update_tray(Namespace(stock=False, dry_run=True))
            self.tray_switch.assert_not_called()
            self.assertEqual(backups.read_json(active), previous)
            profile.install(args)
            migrated = backups.read_json(active)
            self.assertIs(migrated["stock_tray_pin"], True)
            self.assertEqual(set(backups.restore_plan(False)[1]), {profile.battery.LAYOUT})
            # A user can pin it again. Neither update path should reset that choice.
            profile.install(args)
            profile.update_tray(Namespace(stock=False, dry_run=False))
            self.tray_switch.assert_called_once_with(profile.shell, True, updating=False, stock_pin=None)
            self.assertEqual(backups.read_json(active), migrated)
            profile.update_tray(Namespace(stock=True, dry_run=False))
            self.tray_switch.assert_called_with(profile.shell, False, updating=False, stock_pin=True)
            self.assertIsNone(backups.read_json(active)["stock_tray_pin"])
        panel.assert_called_once()

    def test_unpinned_compact_tray_upgrade_keeps_the_last_restore_point(self):
        args, active, ui, _, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        profile.install(args)
        previous = backups.read_json(active)
        previous.pop("stock_tray_pin")
        backups.save_json(active, previous)
        self.tray_switch.reset_mock()
        current = {"extraItems": [profile.tray.ID], "entries": {profile.tray.ID: {"ready": True}}, "pin": False}
        with patch("profile.battery.tray", return_value=current):
            profile.update_tray(Namespace(stock=False, dry_run=False))
            self.assertEqual(backups.read_json(active), dict(previous, stock_tray_pin=False))
            current["pin"] = True
            profile.update_tray(Namespace(stock=False, dry_run=False))
            self.tray_switch.assert_not_called()
        panel.assert_called_once()

    def test_install_repeat_disable_and_restore(self):
        args, active, ui, proc, panel = self.simulated_session()
        profile.install(args)
        self.assertFalse(active.exists())
        self.assertFalse((self.home / store.LAUNCHER).exists())
        args.dry_run = False
        with self.assertRaisesRegex(RuntimeError, "--install-deps"):
            profile.install(args)
        self.assertFalse(any(call.args[0][0] == "sudo" for call in proc.call_args_list))

        def install_package(cmd, **kwargs):
            if cmd[0] == "sudo":
                self.assertEqual(cmd, ["sudo", "pacman", "-S", "--needed", "shelly"])
                ui.touch(mode=0o755)
            return proc.return_value

        args.install_deps = True
        proc.side_effect = install_package
        profile.install(args)
        proc.side_effect = None
        first = active.read_bytes()
        self.assertIn(store.APP, panel.call_args.args[2])
        self.assertEqual((self.home / store.SETTINGS).read_bytes(), store.DEFAULTS)
        self.assertEqual((self.home / store.ICON).read_bytes(), (profile.ASSETS / "store.svg").read_bytes())
        profile.install(args)
        self.assertEqual(active.read_bytes(), first)
        panel.assert_called_once()
        args.shelly = False
        profile.install(args)
        for name in (store.SETTINGS, store.LAUNCHER, store.ICON):
            self.assertFalse((self.home / name).exists())
        proc.return_value.returncode = 1  # No active session during restoration.
        backups.restore(False, False)
        self.assertEqual(active.read_bytes(), first)
        self.assertEqual((self.home / store.SETTINGS).read_bytes(), store.DEFAULTS)
        self.assertTrue((self.home / store.LAUNCHER).exists())
        prefs = {"DefaultPageDropDown": "packages", "NewInstall": False}
        backups.save_json(self.home / store.SETTINGS, prefs)
        backups.restore(True, False)
        self.assertEqual(json.loads((self.home / store.SETTINGS).read_text()), prefs)
        self.assertFalse((self.home / store.ICON).exists())
        self.assertFalse((self.home / store.LAUNCHER).exists())
        self.assertEqual(self.desktop.read_text(), ENTRY)
        self.assertEqual(backups.favorites(), ["applications:" + store.DISCOVER])

    def test_default_office_upgrade_from_word_only_and_minimal_choice(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.artcraft_launcher = True
        self.enterContext(patch("artcraft.platform.machine", return_value="x86_64"))
        self.enterContext(patch("artcraft.installed", return_value=True))
        self.enterContext(patch("artcraft.GLib.get_user_data_dir", return_value=str(self.home / "local")))
        self.enterContext(patch("artcraft.GLib.get_system_data_dirs", return_value=[str(self.apps.parent)]))
        self.enterContext(patch("artcraft.executable", return_value=True))
        install = self.enterContext(patch("artcraft.install_releases"))
        for args.profile in ("base", "surface-go3", "huawei-d14"):
            with self.subTest(profile=args.profile), redirect_stdout(io.StringIO()) as output:
                profile.install(args)
                for slug in ("wordcraft", "gridcraft", "deckcraft"):
                    self.assertIn(slug + "-", output.getvalue())
        install.assert_not_called()
        args.dry_run = False
        with self.assertRaisesRegex(RuntimeError, "--install-deps"):
            profile.install(args)
        self.assertFalse(active.exists())
        args.artcraft_apps = False
        profile.install(args)
        minimal = backups.read_json(active)
        self.assertFalse(minimal["artcraft_apps"])
        args.artcraft_apps = None
        profile.install(args)
        self.assertEqual(backups.read_json(active), minimal)
        install.assert_not_called()

        # Upgrade the exact layout of a profile that predates office installation.
        old = dict(minimal, revision="old", word_preview=True)
        del old["office_preview"], old["artcraft_apps"]
        backups.save_json(active, old)
        plugin = self.home / backups.OFFICE_PREVIEW
        plugin.write_bytes(b"previous Word renderer")
        app_entry = "[Desktop Entry]\nName=Office\nType=Application\nExec=/usr/bin/true\n"
        (self.apps / "ai.storyteller.wordcraft.desktop").write_text(app_entry)
        args.install_deps = True
        install.side_effect = RuntimeError("download failed")
        with self.assertRaisesRegex(RuntimeError, "download failed"):
            profile.install(args)
        self.assertEqual(backups.read_json(active), old)
        self.assertEqual(plugin.read_bytes(), b"previous Word renderer")

        def install_missing(items):
            self.assertEqual([i.slug for i in items], ["gridcraft", "deckcraft"])
            for item in items:
                (self.apps / f"ai.storyteller.{item.slug}.desktop").write_text(app_entry)

        install.reset_mock()
        install.side_effect = install_missing
        profile.install(args)
        new = backups.read_json(active)
        self.assertTrue(new["office_preview"] and new["artcraft_apps"])
        self.assertNotIn("word_preview", new)
        self.assertEqual(plugin.read_bytes(), (profile.DESKTOP / "office.js").read_bytes())
        self.assertEqual(set(backups.restore_plan(False)[1]), {backups.OFFICE_PREVIEW})
        profile.install(args)
        self.assertEqual(backups.read_json(active), new)
        args.artcraft_apps = False
        profile.install(args)
        self.assertEqual(backups.read_json(active), dict(new, artcraft_apps=False))
        install.assert_called_once()
        panel.assert_called_once()
        profile.configure_kwin.assert_called_once()
        proc.return_value.returncode = 1
        backups.restore(False, False)
        self.assertEqual(plugin.read_bytes(), b"previous Word renderer")
        self.assertEqual(backups.read_json(active), old)
        self.assertTrue((self.apps / "ai.storyteller.deckcraft.desktop").exists())

    def test_office_sandbox_dependencies_and_launcher_opt_out(self):
        args, active, *_ = self.simulated_session()
        select = self.enterContext(patch("artcraft.select", return_value=[]))
        self.enterContext(patch("artcraft.installed", return_value=True))
        self.enterContext(patch("artcraft.executable", return_value=False))
        profile.install(args)
        select.assert_not_called()
        args.artcraft_apps = True
        with self.assertRaisesRegex(RuntimeError, "--no-artcraft-launcher"):
            profile.install(args)
        args.artcraft_launcher = True
        with redirect_stdout(io.StringIO()) as out:
            profile.install(args)
        self.assertIn("bubblewrap, util-linux", out.getvalue())
        args.artcraft_apps = False
        with redirect_stdout(io.StringIO()) as out:
            profile.install(args)
        self.assertNotIn("bubblewrap", out.getvalue())
        self.assertFalse(active.exists())

    def test_artcraft_with_store_and_later_app_installation(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.artcraft_launcher = True
        args.artcraft_apps = False
        entry = self.apps / artcraft.APP
        self.enterContext(patch("artcraft.installed", side_effect=entry.is_file))
        self.enterContext(patch("artcraft.platform.machine", return_value="x86_64"))
        proc.side_effect = lambda cmd, **kw: subprocess.CompletedProcess(cmd, int(cmd[1] == "-Si"))
        release = self.enterContext(patch("artcraft.install_releases"))
        profile.install(args)
        args.dry_run = False
        with self.assertRaisesRegex(RuntimeError, "--install-deps"):
            profile.install(args)
        release.assert_not_called()
        self.assertFalse(active.exists())
        args.install_deps = True
        release.side_effect = lambda items: entry.touch()
        profile.install(args)
        release.assert_called_once_with([artcraft.release("artcraft-launcher")])
        pins = panel.call_args.args[2]
        self.assertIn(artcraft.APP, pins)
        self.assertIn(store.APP, pins)
        first = active.read_bytes()
        self.assertTrue(json.loads(first)["added_artcraft_pin"])
        search = artcraft.search_files(self.home)
        self.assertTrue(artcraft.SEARCH_FILES.issubset(json.loads(first)["managed"]))
        for name, data in search.items():
            self.assertEqual((self.home / name).read_bytes(), data)
        icons = list((self.home / ".local/share/icons/PlasmaW11/apps").glob("ai.storyteller.*.svg"))
        self.assertEqual(len(icons), 3)
        local = self.home / ".local/share/applications/ai.storyteller.wordcraft.desktop"
        self.assertFalse(local.exists())
        local.write_bytes(b"X-ArtCraft-Launcher=true\n")
        profile.install(args)
        self.assertEqual(active.read_bytes(), first)
        panel.assert_called_once()
        release.assert_called_once()
        args.artcraft_launcher = False
        profile.install(args)
        self.assertNotIn(artcraft.APP, panel.call_args.args[2])
        self.assertFalse(any((self.home / name).exists() for name in search))
        self.assertTrue(all(icon.exists() for icon in icons))
        proc.side_effect = None
        proc.return_value.returncode = 1
        backups.restore(False, False)
        self.assertEqual(active.read_bytes(), first)
        for name, data in search.items():
            self.assertEqual((self.home / name).read_bytes(), data)
        backups.restore(True, False)
        self.assertFalse(any((self.home / name).exists() for name in search))
        self.assertFalse(any(icon.exists() for icon in icons))
        self.assertTrue(entry.exists())
        self.assertEqual(local.read_bytes(), b"X-ArtCraft-Launcher=true\n")

    def test_add_search_to_previous_profile_without_reapplying_desktop(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        args.artcraft_launcher = True
        args.artcraft_apps = False
        self.enterContext(patch("artcraft.installed", return_value=True))
        profile.install(args)
        previous = json.loads(active.read_text())
        del previous["artcraft_search"]
        previous["revision"] = "previous"
        page = self.home / backups.SEARCH_PAGE
        page.write_text("previous search page")
        for name in artcraft.SEARCH_FILES:
            previous["managed"].remove(name)
            (self.home / name).unlink()
        backups.save_json(active, previous)
        with patch("profile.refresh_search") as reload:
            args.dry_run = True
            profile.install(args)
            self.assertEqual(json.loads(active.read_text()), previous)
            args.dry_run = False
            profile.install(args)
            profile.install(args)
            reload.assert_called_once()
        panel.assert_called_once()
        self.assertEqual(set(backups.restore_plan(False)[1]), artcraft.SEARCH_FILES | {backups.SEARCH_PAGE})
        self.assertIn("wmSearchCategory", page.read_text())
        self.assertTrue(json.loads(active.read_text())["artcraft_search"])
        proc.return_value.returncode = 1
        with closing(sqlite3.connect(backups.DATABASE)) as db, db:
            db.execute("INSERT INTO ResourceLink VALUES (':global',?,?)", (backups.AGENT, "custom"))
        backups.restore(False, False)
        self.assertIn("custom", backups.favorites())
        self.assertEqual(json.loads(active.read_text()), previous)
        self.assertFalse(any((self.home / name).exists() for name in artcraft.SEARCH_FILES))
        self.assertEqual(page.read_text(), "previous search page")

    def test_predictive_search_update_and_rollback(self):
        args, active, ui, proc, panel = self.simulated_session()
        ui.touch(mode=0o755)
        args.dry_run = False
        args.artcraft_launcher = True
        args.artcraft_apps = False
        self.enterContext(patch("artcraft.installed", return_value=True))
        profile.install(args)
        previous = json.loads(active.read_text())
        previous["revision"] = "exact"
        backups.save_json(active, previous)
        changed = {artcraft.RUNNER, artcraft.SCRIPT} | backups.SEARCH_UI
        expected = {name: (self.home / name).read_bytes() for name in changed}
        for name in changed:
            (self.home / name).write_text("previous " + name)
        with patch("profile.refresh_search") as reload:
            profile.install(args)
            profile.install(args)
            reload.assert_called_once()
        panel.assert_called_once()
        self.assertEqual(set(backups.restore_plan(False)[1]), changed)
        for name in changed:
            self.assertEqual((self.home / name).read_bytes(), expected[name])
        proc.return_value.returncode = 1
        with patch("backups.sqlite3.connect", side_effect=AssertionError("favorites changed")), \
                patch("backups.favorites", return_value=[]):
            backups.restore(False, False)
        self.assertEqual(json.loads(active.read_text()), previous)
        for name in changed:
            self.assertEqual((self.home / name).read_text(), "previous " + name)
