"""The remapper tests never open input devices or contact a real service manager."""
import hashlib
import io
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import xremap


class KeymapTests(unittest.TestCase):
    def test_only_exact_super_chords_and_first_matching_application(self):
        config = tomllib.loads(xremap.RULES.read_text())
        self.assertEqual(set(config), {"keymap"})
        for item in config["keymap"]:
            self.assertTrue(item["exact_match"])
            self.assertEqual(set(item["remap"]), {"Super-c", "Super-v"})
            self.assertIn(item["remap"]["Super-c"], {"Ctrl-Insert", "Ctrl-Shift-c"})

        def mapping(app):
            for item in config["keymap"]:
                if any(re.search(regex[1:-1], app) for regex in item["application"]["only"]):
                    return item["remap"]["Super-c"], item["remap"]["Super-v"]

        self.assertIsNone(mapping(""))
        for name in ("org.kde.konsole", "konsole", "Yakuake", "org.kde.yakuake", "com.mitchellh.ghostty", "Ghostty",
                     "org.gnome.Console", "org.gnome.Ptyxis", "gnome-terminal-server", "xfce4-terminal", "tilix"):
            self.assertEqual(mapping(name), ("Ctrl-Insert", "Ctrl-Alt-Shift-Insert"))
        for name in ("kitty", "Alacritty", "org.wezfurlong.wezterm", "foot"):
            self.assertEqual(mapping(name), ("Ctrl-Shift-c", "Ctrl-Alt-Shift-Insert"))
        for name in ("org.gnome.Nautilus", "firefox", "org.mozilla.firefox", "org.kde.kwrite",
                     "chromium", "google-chrome", "ai.storyteller.wordcraft",
                     "my-terminal", "fake-firefox", "konsole.Custom", "Code", "org.kde.kate"):
            self.assertEqual(mapping(name), ("Ctrl-Insert", "Ctrl-v"))

    def test_isolation_and_bridge(self):
        exe = str(xremap.STANDALONE)
        bridge = xremap.user_files(exe)[xremap.USER_UNIT].decode()
        service = xremap.system_files(exe)[xremap.SYSTEM_UNIT].decode()
        for text in (bridge, service):
            self.assertIn("--allow-launch=false", text)
            self.assertIn("--no-window-logging", text)
            self.assertNotIn("@UID@", text)
            self.assertNotIn("@BINARY@", text)
        self.assertIn("--bridge --desktop=kde", bridge)
        self.assertIn("Requires=" + xremap.PASTE, bridge)
        self.assertEqual(set(xremap.user_files(exe)), xremap.FILES)
        self.assertNotIn("Groups=input", bridge)
        self.assertIn("DynamicUser=yes", service)
        self.assertIn("RuntimeDirectoryPreserve=no", service)
        self.assertIn("d:u:pw11-xremap:rw,d:g::---", service)
        self.assertIn("--desktop=socket --watch=device", service)
        self.assertIn(str(xremap.SOCKET.parent), service)
        self.assertIn("ExecStopPost=", service)
        with self.assertRaises(ValueError):
            xremap.user_files("/bin/other")


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.enterContext(patch.multiple(xremap, PACKAGED=root / "xremap", STANDALONE=root / "full",
                                         SYSTEM_UNIT=root / "test.service", SYSTEM_RULES=root / "test.toml",
                                         SOCKET=root / "runtime/xremap.sock"))
        self.exe = str(xremap.PACKAGED)
        self.run = self.enterContext(patch("xremap.subprocess.run"))
        self.run.return_value.returncode = 1
        self.show = self.enterContext(patch("xremap.subprocess.check_output",
                                            return_value="FragmentPath=\nDropInPaths=\n"))
        self.network = self.enterContext(patch.object(xremap, "urlopen"))

    def test_release_authenticates_archive_and_executable_before_sudo(self):
        with io.BytesIO() as buf:
            with zipfile.ZipFile(buf, "w") as archive:
                archive.writestr("xremap", b"exe")
            data = buf.getvalue()
        package = len(data), hashlib.sha256(data).hexdigest(), hashlib.sha256(b"exe").hexdigest()
        with patch.dict(xremap.DOWNLOADS, {"test": package}):
            for invalid in (data[:-1], data + b"!", data.upper()):
                self.network.return_value = io.BytesIO(invalid)
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    xremap.download("test")
            self.network.return_value = io.BytesIO(data)
            self.assertEqual(xremap.download("test"), b"exe")
            xremap.DOWNLOADS["test"] = (*package[:2], "0" * 64)
            self.network.return_value = io.BytesIO(data)
            with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                xremap.download("test")
        self.run.assert_not_called()

    def test_never_overwrite_custom_files_or_symlinks(self):
        foreign = xremap.SYSTEM_RULES
        foreign.write_bytes(b"custom")
        with self.assertRaisesRegex(RuntimeError, "ajena|insegura|cambios locales"):
            xremap.remove_system(self.exe)
        with self.assertRaises(RuntimeError):
            xremap.install_file(foreign, b"new")
        self.assertEqual(foreign.read_bytes(), b"custom")
        xremap.STANDALONE.symlink_to(foreign)
        with self.assertRaises(RuntimeError):
            xremap.check_path(xremap.STANDALONE)
        self.run.assert_not_called()

    def test_preflight_and_variant_check(self):
        keys = Mock()
        self.assertIsNone(xremap.select(False, None, keys))
        self.run.assert_not_called()
        self.show.assert_not_called()
        with patch.object(xremap, "active", side_effect=lambda name, **kw: name == xremap.TARGET), \
                patch.object(xremap.pwd, "getpwnam", side_effect=KeyError), \
                patch.object(xremap, "check_path"), \
                patch.object(xremap.platform, "machine", return_value="x86_64"):
            self.assertEqual(xremap.select(True, None, keys), str(xremap.STANDALONE))
            self.assertEqual(xremap.select(None, None, keys), str(xremap.STANDALONE))
            self.network.assert_not_called()
            self.run.return_value.returncode = 0
            with self.assertRaisesRegex(RuntimeError, "otra instancia"):
                xremap.select(True, None, keys)
        with patch.object(xremap, "check_path"), patch("xremap.subprocess.check_output") as output:
            output.return_value = "KDE"
            with self.assertRaisesRegex(RuntimeError, "Socket"):
                xremap.validate(self.exe)
            output.return_value = "GNOME, KDE, Socket"
            xremap.validate(self.exe)
            self.assertEqual(self.run.call_args.args[0], [self.exe, "--validate-config", str(xremap.RULES)])

    def test_reject_shadowing_units_and_existing_keyboard_account(self):
        self.show.return_value = "FragmentPath=/etc/systemd/user/" + xremap.BRIDGE
        with self.assertRaisesRegex(RuntimeError, "otra unidad"):
            xremap.select(True, None, Mock())
        self.show.return_value = f"FragmentPath={xremap.SYSTEM_UNIT}\nDropInPaths={xremap.SYSTEM_UNIT}.d/test.conf"
        with self.assertRaisesRegex(RuntimeError, "ajustes locales"):
            xremap.remove_system(self.exe)
        self.run.assert_not_called()
        with patch.object(xremap.pwd, "getpwnam", return_value=Mock()):
            with self.assertRaisesRegex(RuntimeError, "cuenta pw11-xremap"):
                xremap.check_available()

    def test_only_the_exact_old_rules_can_be_migrated_and_rolled_back(self):
        def run(cmd, **kwargs):
            if cmd[:2] == ["sudo", "install"]:
                Path(cmd[-1]).write_bytes(Path(cmd[-2]).read_bytes())
            return subprocess.CompletedProcess(cmd, 0)

        self.run.side_effect = run
        old = xremap.system_files(self.exe, legacy=True)
        for path, raw in old.items():
            path.write_bytes(raw)
        with patch.object(xremap, "check_path"), patch.object(xremap, "validate"):
            xremap.enable_system(self.exe)
            self.assertEqual(xremap.SYSTEM_RULES.read_bytes(), xremap.RULES.read_bytes())
            self.run.assert_any_call(["sudo", "systemctl", "restart", xremap.SERVICE], check=True)
            xremap.enable_system(self.exe, legacy=True)
            self.assertEqual(xremap.SYSTEM_RULES.read_bytes(), old[xremap.SYSTEM_RULES])
            self.run.reset_mock()
            xremap.SYSTEM_RULES.write_bytes(old[xremap.SYSTEM_RULES] + b"# local\n")
            with self.assertRaisesRegex(RuntimeError, "cambios locales"):
                xremap.enable_system(self.exe)
            self.run.assert_not_called()

    def test_bridge_needs_a_private_socket_accessible_to_the_service(self):
        xremap.SOCKET.parent.mkdir()
        self.run.return_value.returncode = 0
        with socket.socket(socket.AF_UNIX) as sock, patch.object(xremap.pwd, "getpwnam", return_value=Mock(pw_uid=61234)):
            self.assertFalse(xremap.ready())
            sock.bind(str(xremap.SOCKET))
            acl = "user::rw-\nuser:61234:rw-\ngroup::---\nmask::rw-\nother::---\n"
            for bad in (acl.replace("61234", "1001"), acl.replace("mask::rw-", "mask::r--"),
                        acl + "user:1001:rw-\n"):
                self.show.return_value = bad
                self.assertFalse(xremap.ready())
            self.show.return_value = acl
            self.assertTrue(xremap.ready())

    def test_start_is_idempotent_and_failure_undoes_only_new_service(self):
        def run(cmd, **kwargs):
            if cmd[:2] == ["sudo", "install"]:
                Path(cmd[-1]).write_bytes(Path(cmd[-2]).read_bytes())
            elif cmd[:2] == ["sudo", "rm"]:
                for path in cmd[3:]:
                    Path(path).unlink()
            elif cmd[:3] == ["systemctl", "--user", "restart"]:
                raise subprocess.CalledProcessError(1, cmd)
            return subprocess.CompletedProcess(cmd, 0)

        self.run.side_effect = run
        with patch.object(xremap, "check_path"), patch.object(xremap, "validate"):
            with self.assertRaises(subprocess.CalledProcessError):
                xremap.configure(None, self.exe)
            self.assertFalse(xremap.installed_files(self.exe))
            self.run.assert_any_call(["sudo", "systemctl", "disable", "--now", xremap.SERVICE], check=True)
            xremap.enable_system(self.exe)
            self.assertEqual(xremap.installed_files(self.exe), {xremap.SYSTEM_UNIT, xremap.SYSTEM_RULES})
            self.run.reset_mock()
            xremap.enable_system(self.exe)
            self.assertFalse(any(c.args[0][0] == "sudo" for c in self.run.call_args_list))
            xremap.disable(self.exe)
            xremap.configure(self.exe, None)
            self.assertFalse(xremap.installed_files(self.exe))
