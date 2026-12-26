from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

from gi.repository import Gio

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import backups
import icons


class IconsTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(backups, "HOME", self.home))
        self.enterContext(redirect_stdout(StringIO()))

    def test_mime_names_match_gio(self):
        files = icons.payload(None)
        for app, extensions in (("word", "doc docx docm"), ("grid", "xls xlsx xlsm"), ("deck", "ppt pptx pptm")):
            expected = (icons.THEME / f"apps/ai.storyteller.{app}craft.svg").read_bytes()
            for ext in extensions.split():
                mime = Gio.content_type_guess("test." + ext, None)[0]
                name = Gio.content_type_get_icon(mime).get_names()[0]
                self.assertEqual(files[icons.ROOT + f"PlasmaW11/explorer/scalable/{name}.svg"], expected)
        self.assertIn(b"Directories=explorer/scalable,places,apps", files[icons.INDEX])

    def test_office16_document_resources(self):
        # Groups selected by the Windows DefaultIcon values, in legacy,
        # Open XML and macro-enabled order. PPTICO group 1318 has a macro badge.
        for exe, family, groups in (
            ("WORDICON", "doc docx docm", (201, 215, 217)),
            ("XLICONS", "xls xlsx xlsm", (288, 258, 290)),
            ("PPTICO", "ppt pptx pptm", (1317, 1310, 1319)),
        ):
            for ext, group in zip(family.split(), groups, strict=True):
                mime = Gio.content_type_guess("sample." + ext, None)[0]
                self.assertEqual(icons.OFFICE[exe + ".EXE"][1][group], Gio.content_type_get_icon(mime).get_names()[0])

    def test_only_own_files_and_local_edits_are_protected(self):
        files = icons.payload(None)
        icons.apply({}, files, True)
        self.assertFalse(list(self.home.iterdir()))
        extension = self.home / icons.EXTENSION
        backups.write(extension, b"other")
        with self.assertRaises(RuntimeError):
            icons.apply({}, files, False)
        extension.unlink()
        icons.apply({}, files, False)
        self.assertEqual(icons.installed(), files)
        backups.write(extension, b"edited")
        with self.assertRaises(RuntimeError):
            icons.installed()
        self.assertEqual(extension.read_bytes(), b"edited")
        backups.write(extension, files[icons.EXTENSION])
        other = extension.with_name("another.py")
        backups.write(other, b"keep")
        icons.apply(icons.installed(), {}, False)
        self.assertEqual(icons.installed(), {})
        self.assertEqual(other.read_bytes(), b"keep")
        self.assertFalse(any((self.home / name).exists() for name in files))

    def test_bad_manifest_and_symlink_are_rejected(self):
        files = icons.payload(None)
        backups.save_json(self.home / icons.MANIFEST, {".local/share/other": "", **icons.digests(files)})
        with self.assertRaises(ValueError):
            icons.installed()
        link = self.home / icons.INDEX
        link.parent.mkdir(parents=True)
        link.symlink_to(self.home / "missing")
        with self.assertRaises(RuntimeError):
            icons.apply({}, files, False)

    def test_failed_update_rolls_back(self):
        files = icons.payload(None)
        icons.apply({}, files, False)
        with patch.object(icons, "save_json", side_effect=OSError):
            with self.assertRaises(OSError):
                icons.apply(files, {icons.INDEX: b"new", icons.EXTENSION: b"new"}, False)
        self.assertEqual(icons.installed(), files)

    def test_drive_numeric_version_and_office_fallback(self):
        root = self.home / "Program Files"
        for version in ["9.1", "10.0", "backup"]:
            path = root / "Google/Drive File Stream" / version / "GoogleDriveFS.exe"
            backups.write(path, b"")
        backups.write(root / "Microsoft Office/root/Office16/WORDICON.EXE", b"")
        calls = []

        def fake(path, groups):
            calls.append(path)
            return {f"explorer/16/{name}.png": b"local" for names in groups.values() for name in names}

        with patch.object(icons, "extract", fake):
            files = icons.payload(self.home)
        self.assertIn(root / "Google/Drive File Stream/10.0/GoogleDriveFS.exe", calls)
        self.assertEqual(len(calls), 4)
        self.assertIn(b"explorer/16,explorer/scalable,places,apps", files[icons.INDEX])
        self.assertIn(icons.ROOT + "PlasmaW11/explorer/16/application-msword.png", files)
        self.assertIn(icons.ROOT + "PlasmaW11/explorer/scalable/application-vnd.ms-excel.svg", files)

    def test_native_ico_sizes_and_palette(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("python-pillow")
        group = struct.pack("<HHH", 0, 1, 3)
        images = {}
        for key, (size, depth, color) in enumerate([(16, 4, "red"), (16, 32, "blue"), (256, 32, "green")]):
            data = BytesIO()
            Image.new("RGBA", (size, size), color).save(data, "PNG")
            images[key] = data.getvalue()
            group += struct.pack("<BBBBHHIH", size % 256, size % 256, 0, 0, 1, depth, len(images[key]), key)
        output = icons.frames(group, images)
        self.assertEqual(output.keys(), {16, 256})
        self.assertEqual(Image.open(BytesIO(output[16])).getpixel((0, 0)), (0, 0, 255, 255))
        with self.assertRaises(ValueError):
            icons.frames(group[:-1], images)


if __name__ == "__main__":
    unittest.main()
