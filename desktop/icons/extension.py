"""Nautilus 51: limit the extra GTK icon search path to the Files process."""
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Nautilus", "4.1")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk, Nautilus

HOME = Path.home()
ROOT = HOME / ".local/share/plasma-w11-icons"
SPECIAL = {
    HOME: "user-home",
    HOME / "Google Drive": "plasma-w11-google-drive",
}
for directory, name in (
    ("DESKTOP", "user-desktop"), ("DOCUMENTS", "folder-documents"),
    ("DOWNLOAD", "folder-download"), ("PICTURES", "folder-pictures"),
    ("MUSIC", "folder-music"), ("VIDEOS", "folder-videos"),
):
    path = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + directory))
    if path:
        SPECIAL.setdefault(Path(path), name)


def place(uri, name, mount=None):
    # Never stat a bookmark or follow a symlink on the UI thread. Preserve
    # missing-bookmark warnings, external devices and other providers' icons.
    if name.startswith(("dialog-", "emblem-")):
        return None
    if uri == "trash:///":
        return "user-trash-full" if "full" in name else "user-trash"
    if uri in ("x-network-view:///", "network:///"):
        return "network-workgroup"
    if uri == "starred:///":
        return "starred"
    if uri == "recent:///":
        return "document-open-recent"
    if uri and uri.startswith("file:///"):
        path = Gio.File.new_for_uri(uri).get_path()
        if path and Path(path) in SPECIAL:
            return SPECIAL[Path(path)]
        if name == "folder-symbolic":
            return "folder"
    # GVfs can report a fixed NVMe partition from fstab as removable media.
    if name == "drive-removable-media-symbolic" and mount:
        volume = mount.get_volume()
        device = volume and volume.get_identifier("unix-device")
        if device and device.startswith("/dev/nvme"):
            return "drive-harddisk"
    if name.startswith("drive-harddisk"):
        return "drive-harddisk"
    return None


def decorate(row, _property=None):
    current = row.get_property("start-icon")
    if not isinstance(current, Gio.ThemedIcon):
        return
    theme = Gtk.IconTheme.get_for_display(row.get_display())
    if theme.get_theme_name() != "PlasmaW11":
        return
    name = current.get_names()[0]
    target = place(row.get_property("uri"), name, getattr(row.props, "mount", None))
    if target == "plasma-w11-google-drive" and not theme.has_icon(target):
        target = "folder-remote"
    if target and target != name and theme.has_icon(target):
        row.set_property("start-icon", Gio.ThemedIcon.new(target))


def rows_changed(model, position, removed, added):
    for i in range(position, position + added):
        row = model.get_item(i)
        if (GObject.type_name(row) != "NautilusSidebarRow" or
                not row.find_property("start-icon") or not row.find_property("uri")):
            continue
        # Bookmarks get their icon from a binding *after* insertion. Trash
        # changes in place, and a mount change can rebuild the entire list.
        if not hasattr(row, "_w11_handler"):
            row._w11_handler = row.connect("notify::start-icon", decorate)
        decorate(row)


def descendants(widget):
    child = widget.get_first_child()
    while child:
        yield child
        yield from descendants(child)
        child = child.get_next_sibling()


def watch(window):
    # Sidebar rows are internal GTK widgets. On other layouts keep the stock
    # sidebar; never replace labels, selection, drag targets or eject buttons.
    for widget in descendants(window):
        if GObject.type_name(widget) != "NautilusSidebar":
            continue
        for box in descendants(widget):
            if isinstance(box, Gtk.ListBox) and not hasattr(box, "_w11_rows"):
                model = box.observe_children()
                box._w11_rows = model
                model.connect("items-changed", rows_changed)
                rows_changed(model, 0, 0, model.get_n_items())
        break
    return GLib.SOURCE_REMOVE


class PlasmaW11Icons(GObject.GObject, Nautilus.MenuProvider):
    """Use provider startup once, without a callback on each file."""
    def __init__(self):
        super().__init__()
        app = Gio.Application.get_default()
        if not isinstance(app, Gtk.Application) or getattr(app, "_w11_icons", False):
            return
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        theme.set_search_path([str(ROOT), *theme.get_search_path()])
        app._w11_icons = app.connect("window-added", lambda _, window: GLib.idle_add(watch, window))
        for window in app.get_windows():
            GLib.idle_add(watch, window)

    def get_file_items(self, files):
        return []
