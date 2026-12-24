"""Offline tests for the launcher and optional applications. Never install packages."""
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from gi.repository import GLib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import artcraft
import profile

SUITE = ["ai.storyteller." + app for app in ("wordcraft", "gridcraft", "deckcraft")]
ENTRY = "[Desktop Entry]\nType=Application\nName=ArtCraft Launcher\nExec=/usr/bin/true\n"


class ArtCraftTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.local = self.home / ".local/share"
        self.system = self.home / "system"
        for path in (self.local, self.system):
            (path / "applications").mkdir(parents=True)
        self.enterContext(patch.object(GLib, "get_user_data_dir", return_value=str(self.local)))
        self.enterContext(patch.object(GLib, "get_system_data_dirs", return_value=[str(self.system)]))
        self.which = self.enterContext(patch("artcraft.shutil.which", return_value=None))
        self.run = self.enterContext(patch("artcraft.subprocess.run"))
        self.run.return_value.returncode = 1
        self.network = self.enterContext(patch("artcraft.urlopen"))

    def test_existing_launcher_and_local_overrides(self):
        packaged = self.system / "applications" / artcraft.APP
        packaged.write_text(ENTRY)
        self.assertIsNone(artcraft.select([]))
        local = self.local / "applications" / artcraft.APP
        for extra in ("Hidden=true", "NoDisplay=true", "TryExec=/missing/launcher"):
            local.write_text(ENTRY + extra + "\n")
            with self.assertRaisesRegex(RuntimeError, "--no-artcraft-launcher"):
                artcraft.select([])
        packaged.unlink()
        local.write_text(ENTRY)
        self.assertTrue(artcraft.installed())
        local.unlink()
        self.which.return_value = "/usr/bin/artcraft-launcher"
        with self.assertRaisesRegex(RuntimeError, "Ya existe"):
            artcraft.select([])
        self.run.assert_not_called()
        self.network.assert_not_called()

    def test_only_the_launcher_is_selected(self):
        for name in (artcraft.PACKAGE, "artcraft-launcher", "artcraft-launcher-bin"):
            pending = ["nautilus"]
            self.run.side_effect = lambda cmd, **kw: subprocess.CompletedProcess(cmd, int(cmd[-1] != name))
            self.assertIsNone(artcraft.select(pending))
            self.assertEqual(pending, ["nautilus", name])
        self.run.side_effect = None
        for arch in ("x86_64", "aarch64", "riscv64"):
            with patch("artcraft.platform.machine", return_value=arch):
                if arch == "riscv64":
                    with self.assertRaisesRegex(RuntimeError, "riscv64"):
                        artcraft.select([])
                else:
                    self.assertEqual(artcraft.select([]), arch)
        self.assertTrue(all(c.args[0][:2] == ["pacman", "-Si"] for c in self.run.call_args_list))
        self.network.assert_not_called()

    def test_release_size_hash_and_cleanup(self):
        data = b"test package"
        release = (len(data), hashlib.sha256(data).hexdigest())
        with patch.dict(artcraft.PACKAGES, {"x86_64": release}):
            for invalid in (data[:-1], data + b"!", data.upper()):
                self.network.return_value = io.BytesIO(invalid)
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    artcraft.install_release("x86_64")
            self.run.assert_not_called()

            def pacman(cmd, *, check):
                self.assertTrue(check)
                self.assertEqual(cmd[:-1], ["sudo", "pacman", "-U", "--needed"])
                file = Path(cmd[-1])
                self.assertEqual(file.read_bytes(), data)
                self.assertEqual(self.network.call_args.args[0], artcraft.RELEASE + file.name)
                self.assertTrue(file.name.endswith("-linux-x86_64.pkg.tar.zst"))
                raise subprocess.CalledProcessError(1, cmd)

            self.network.return_value = io.BytesIO(data)
            self.run.side_effect = pacman
            with self.assertRaises(subprocess.CalledProcessError):
                artcraft.install_release("x86_64")
            self.assertFalse(Path(self.run.call_args.args[0][-1]).parent.exists())

    def test_only_launcher_is_pinned_even_with_all_apps(self):
        apps = self.system / "applications"
        with patch.multiple(profile, APPS=apps, SHARE=self.local), patch("profile.dbus") as dbus, \
                patch("profile.favorites", return_value=["applications:" + artcraft.APP]):
            for name in ("base", "surface-go3", "huawei-d14"):
                cfg = profile.settings(name)
                for file in cfg["pins"] + [app + ".desktop" for app in SUITE]:
                    if not file.startswith("preferred://"):
                        (apps / file).touch()
                pins = profile.pin_apps(cfg, shelly=True, launcher=True, previous={})
                self.assertEqual(len(set(pins)), 12)
                self.assertIn(artcraft.APP, pins[:6])
                self.assertFalse(any(app + ".desktop" in pins for app in SUITE))
                self.assertFalse(any("storyteller" in item for item in profile.task_launchers(True)))
                profile.pin_apps(cfg, shelly=True, launcher=False, previous={"added_artcraft_pin": False})
                self.assertNotIn(artcraft.APP, str(dbus.call_args_list))
                profile.pin_apps(cfg, shelly=True, launcher=False, previous={"added_artcraft_pin": True})
                unlinks = [c.args[4] for c in dbus.call_args_list if c.args[2] == "UnlinkResourceFromActivity"]
                self.assertEqual(unlinks, ["applications:" + artcraft.APP])
                dbus.reset_mock()

    def test_icons_are_confined_to_the_theme(self):
        icons = profile.ASSETS / "icons/PlasmaW11/apps"
        self.assertCountEqual([p.stem for p in icons.glob("ai.storyteller.*.svg")], SUITE)
        for app in SUITE:
            svg = ET.parse(icons / (app + ".svg")).getroot()
            self.assertEqual(svg.get("viewBox"), "0 0 64 64")
            self.assertFalse(any(node.tag.endswith(("image", "text", "script")) for node in svg.iter()))
            self.assertNotIn(app, profile.KEYWORDS)
