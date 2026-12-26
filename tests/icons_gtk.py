"""Exercise GTK's real icon lookup and dynamic sidebar rows without starting Files."""
import importlib.util
from pathlib import Path
import sys
import tempfile

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import icons

spec = importlib.util.spec_from_file_location("icons_test", icons.REPO / "desktop/icons/extension.py")
extension = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extension)


class Sidebar(Gtk.Box):
    __gtype_name__ = "NautilusSidebar"


class Row(Gtk.ListBoxRow):
    __gtype_name__ = "NautilusSidebarRow"
    uri = GObject.Property(type=str)
    start_icon = GObject.Property(type=Gio.Icon)


def check(root):
    extension.ROOT = root
    files = icons.payload(None)
    for name, data in files.items():
        if name.startswith(icons.ROOT):
            path = root / name.removeprefix(icons.ROOT)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    (root / "PlasmaW11/explorer/scalable/plasma-w11-google-drive.svg").write_bytes(
        (icons.THEME / "places/folder.svg").read_bytes())
    app = Gtk.Application(flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.register()
    Gtk.Settings.get_default().props.gtk_icon_theme_name = "PlasmaW11"
    theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
    theme.set_search_path([str(icons.THEME.parent), *theme.get_search_path()])
    provider = extension.PlasmaW11Icons()
    window = Gtk.ApplicationWindow(application=app)
    sidebar = Sidebar()
    window.set_child(sidebar)
    box = Gtk.ListBox()
    sidebar.append(box)
    row = Row(uri=(extension.HOME / "Google Drive").as_uri(), start_icon=Gio.ThemedIcon.new("folder-symbolic"))
    box.append(row)
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)
    assert row.props.start_icon.get_names()[0] == "plasma-w11-google-drive"
    box.remove(row)
    row = Row(uri="file:///mnt/test")
    box.append(row)
    row.props.start_icon = Gio.ThemedIcon.new("folder-symbolic")
    assert row.props.start_icon.get_names()[0] == "folder"
    row.props.start_icon = Gio.ThemedIcon.new("dialog-warning-symbolic")
    assert row.props.start_icon.get_names()[0] == "dialog-warning-symbolic"
    for size in (16, 32, 96):
        for ext in ("docx", "xlsx", "pptx"):
            icon = Gio.content_type_get_icon(Gio.content_type_guess("file." + ext, None)[0])
            found = theme.lookup_by_gicon(icon, size, 1, Gtk.TextDirection.NONE, Gtk.IconLookupFlags(0))
            assert Path(found.get_file().get_path()).is_relative_to(root)
    assert provider.get_file_items([]) == []
    window.destroy()
    print("OK · GTK: sidebar, bookmarks, warnings, Office icons")


with tempfile.TemporaryDirectory() as folder:
    check(Path(folder))
