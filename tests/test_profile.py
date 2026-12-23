"""Offline tests. The only writable home is created under a temporary directory."""
from contextlib import closing, redirect_stdout
import io
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import backups
import shortcuts
from profile import desktop_entry, settings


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

    def test_abort_before_bad_snapshot(self):
        (backups.STATE / "snapshots" / self.first / "home" / self.file).write_bytes(b"damaged")
        with self.assertRaises(RuntimeError):
            backups.restore(True, False)
        self.assertEqual((self.home / self.file).read_bytes(), b"version 2")

    def test_reject_external_paths(self):
        with self.assertRaises(ValueError):
            backups.safe_path(".config/../something")
        (self.home / ".config/link").symlink_to(self.home / self.file)
        with self.assertRaises(RuntimeError):
            backups.safe_path(".config/link")

    def test_preserve_desktop_actions(self):
        path = self.home / "test.desktop"
        path.write_text("[Desktop Entry]\nKeywords=Old;\nIcon=old\n[Desktop Action new]\nIcon=other\n")
        text = desktop_entry(path, "New;", "/asset.svg").decode()
        self.assertIn("Keywords=Old;New;", text)
        self.assertIn("Keywords[es]=New;", text)
        self.assertIn("Icon=/asset.svg", text)
        self.assertTrue(text.endswith("[Desktop Action new]\nIcon=other\n"))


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
