"""Test terminal paste without reading a real clipboard, process or keyboard."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / "desktop/xremap"
sys.path.insert(0, str(SOURCE))
import paste


PNG = b"\x89PNG\r\n\x1a\nexample"


class PasteTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.enterContext(patch.object(paste, "RUNTIME", self.folder))

    def save(self, data):
        with tempfile.TemporaryFile() as stream:
            stream.write(data)
            stream.seek(0)
            return paste.save_image("image/png", stream, self.folder)

    def test_spectacle_offers_png_and_text_and_file_pastes_keep_priority(self):
        types = ["application/x-kde-suggestedfilename", "image/jpeg", "application/x-qt-image", "image/png"]
        self.assertEqual(paste.image_type(types), "image/png")
        for other in ("text/plain", "text/plain;charset=utf-8", "text/uri-list"):
            self.assertIsNone(paste.image_type([*types, other]))
        self.assertIsNone(paste.image_type(["application/pdf"]))

    def test_private_unique_paths_and_cleanup_on_failure(self):
        first, second = self.save(PNG), self.save(PNG)
        self.assertNotEqual(first, second)
        self.assertEqual(first.stat().st_mode & 0o777, 0o600)
        self.assertEqual(first.read_bytes(), PNG)
        self.assertEqual(first.suffix, ".png")
        with self.assertRaises(ValueError):
            self.save(b"echo malicious\n")
        with patch.object(paste, "MAX_BYTES", 8), self.assertRaises(ValueError):
            self.save(PNG)
        with patch.object(paste.select, "select", return_value=([], [], [])), self.assertRaises(TimeoutError):
            self.save(PNG)
        self.assertEqual(set(self.folder.iterdir()), {first, second})

    def test_konsole_uses_active_window_and_tab_without_reading_title(self):
        xml = '<node><node name="1"/><node name="2"/></node>'
        bus = Mock()
        with patch.object(paste, "call", side_effect=[xml, False, True, 5, 123]) as call:
            self.assertEqual(paste.foreground(bus, "org.kde.konsole", 42), 123)
        call.assert_any_call(bus, "org.kde.konsole-42", "/Windows/2", "org.kde.konsole.Window", "currentSession")
        call.assert_called_with(bus, "org.kde.konsole-42", "/Sessions/5", "org.kde.konsole.Session",
                                "foregroundProcessId")
        with patch.object(paste, "call", side_effect=[xml, False, False]):
            self.assertIsNone(paste.foreground(bus, "konsole", 42))

    def test_keyboard_only_types_our_path_and_never_an_enter(self):
        keyboard = paste.Keyboard.__new__(paste.Keyboard)
        keyboard.modifiers = {}
        keyboard.device = Mock()
        keyboard.display = Mock()
        path = self.save(PNG)
        keyboard.send(path)
        events = keyboard.device.keyboard_keysym.call_args_list
        self.assertEqual([e.args for e in events], [(ord(c), state) for c in str(path) for state in (1, 0)])
        for path in (Path("/etc/passwd"), self.folder / "$(echo untrusted)", self.folder / "foo\n"):
            with self.assertRaises(ValueError):
                keyboard.send(path)
        for action, keys in [("attach", [29, 47]), ("paste", [29, 42, 47])]:
            keyboard.device.reset_mock()
            keyboard.send(action)
            events = keyboard.device.keyboard_key.call_args_list
            self.assertEqual([e.args for e in events], [(k, 1) for k in keys] + [(k, 0) for k in reversed(keys)])
            keyboard.device.keyboard_keysym.assert_not_called()

    def helper(self, types="image/png\n"):
        self.call = self.enterContext(patch.object(paste, "call", return_value=":1.5"))
        self.enterContext(patch.object(paste.GLib, "timeout_add"))
        self.types = self.enterContext(patch.object(paste.subprocess, "run",
                                                    return_value=subprocess.CompletedProcess([], 0, types)))
        self.program = self.enterContext(patch.object(paste, "program"))
        self.foreground = self.enterContext(patch.object(paste, "foreground", return_value=10))
        self.file = self.enterContext(patch.object(paste, "clipboard_file", side_effect=lambda _: self.save(PNG)))
        return paste.Paste(Mock(), Mock(), paste.terminal_patterns(SOURCE / "clipboard.toml"))

    def test_paste_text_uses_native_shortcut_and_leaves_other_apps_alone(self):
        helper = self.helper("text/plain;charset=utf-8\n")
        self.assertEqual(helper.prepare("org.kde.kwrite", 42), "")
        self.types.assert_not_called()
        helper.send(helper.prepare("Alacritty", 42))
        helper.keyboard.send.assert_called_once_with("paste")
        self.foreground.assert_not_called()
        self.file.assert_not_called()

    def test_chat_gets_one_direct_paste_without_a_copy_on_disk(self):
        helper = self.helper()
        for name in ("codex", "claude", "opencode"):
            helper.keyboard.reset_mock()
            self.program.return_value = name
            token = helper.prepare("org.kde.konsole", 42)
            self.assertTrue(token)
            helper.send(token)
            helper.send(token)
            helper.keyboard.send.assert_called_once_with("attach")
        self.file.assert_not_called()
        self.types.assert_called_with(["wl-paste", "--list-types"], capture_output=True, text=True, timeout=1)

    def test_shell_gets_private_path_and_cancelled_paste_is_removed(self):
        helper = self.helper()
        self.program.return_value = "fish"
        helper.send(helper.prepare("kitty", 42))
        path, = self.folder.iterdir()
        helper.keyboard.send.assert_called_once_with(path)
        helper.keyboard.reset_mock()
        token = helper.prepare("konsole", 42)
        self.foreground.return_value = 11
        helper.send(token)
        helper.cancel(token)
        helper.keyboard.send.assert_not_called()
        self.assertEqual(list(self.folder.iterdir()), [path])

    def test_no_input_in_unknown_program_or_from_other_dbus_client(self):
        helper = self.helper()
        reply = Mock()
        helper.dispatch(None, ":1.6", "/Paste", paste.SERVICE, "Prepare", None, reply)
        reply.return_dbus_error.assert_called_once()
        self.types.assert_not_called()
        for name in (None, "ssh", "vim", "tmux"):
            self.program.return_value = name
            self.assertEqual(helper.prepare("konsole", 42), "")
        self.file.assert_not_called()
        helper.keyboard.send.assert_not_called()
