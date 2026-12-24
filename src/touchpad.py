"""Natural scrolling for KWin touchpads. Never infer a touchpad from a device name."""
import subprocess
import time


FILE = ".config/kcminputrc"
DEFAULT = ("Defaults", "Touchpad")


def devices():
    from gi.repository import Gio, GLib

    root = "/org/kde/KWin/InputDevice"
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

        def call(path, interface, method, args=None):
            result = bus.call_sync("org.kde.KWin", path, interface, method, args, None,
                                   Gio.DBusCallFlags.NONE, 5000, None)
            return result.unpack()[0]

        names = call(root, "org.kde.KWin.InputDeviceManager", "ListPointers")
        args = GLib.Variant("(s)", ("org.kde.KWin.InputDevice",))
        return [call(f"{root}/{name}", "org.freedesktop.DBus.Properties", "GetAll", args)
                for name in names]
    except GLib.Error as error:
        raise RuntimeError(f"No se pudieron consultar los dispositivos de KWin: {error}") from error


def validate_group(group):
    if group != DEFAULT and not (len(group) == 3 and all(isinstance(part, str) for part in group)
                                 and group[0].isdecimal() and group[1].isdecimal()
                                 and group[2] and group[2] != "<default>"):
        raise ValueError("Grupo de panel táctil inválido.")


def arguments(path, group):
    validate_group(group)
    args = ["--file", str(path), "--group", "Libinput"]
    for part in group:
        args.append("--group=" + part)
    return [*args, "--key", "NaturalScroll"]


def read(path, group):
    # Absolute paths read just the user's file, including when inspecting a snapshot.
    if path is None or not path.exists():
        return None
    value = subprocess.check_output(["kreadconfig6", *arguments(path, group)], text=True).strip()
    return value or None


def identity(device):
    return (str(device["vendor"]), str(device["product"]), device["name"])


def pending(path):
    """KWin reads Defaults/Touchpad first, then the vendor/product/name override."""
    groups = set()
    if read(path, DEFAULT) != "true":
        groups.add(DEFAULT)
    pointers = devices()
    other = {identity(d) for d in pointers if not d["touchpad"]}
    for device in pointers:
        if not device["touchpad"] or not device["supportsNaturalScroll"]:
            continue
        group = identity(device)
        if not device["naturalScrollEnabledByDefault"]:
            groups.add(DEFAULT)
        saved = read(path, group)
        if group in other:
            # A shared device override would also invert the mouse.
            if saved not in (None, "true"):
                raise RuntimeError(f"El panel táctil comparte un ajuste de ratón: {group[-1]}")
            if not device["naturalScroll"]:
                groups.add(DEFAULT)
        elif not device["naturalScroll"] or saved not in (None, "true"):
            groups.add(group)
    return sorted(groups)


def configure(path, groups):
    if not groups:
        return
    for group in groups:
        subprocess.run(["kwriteconfig6", "--notify", *arguments(path, group),
                        "--type", "bool", "true"], check=True)
    # KWin 6.8 reloads libinput on KDE's SettingsChanged / SETTINGS_MOUSE signal.
    subprocess.run(["gdbus", "emit", "--session", "--object-path", "/KGlobalSettings",
                    "--signal", "org.kde.KGlobalSettings.notifyChange", "3", "0"], check=True)
    for _ in range(20):
        if not pending(path):
            return
        time.sleep(0.05)
    raise RuntimeError("KWin no activó el desplazamiento natural del panel táctil.")


def restore(path, copies):
    # Mouse, keyboard and touchpad preferences can all change after installation.
    for group, saved in copies.items():
        value = read(saved, group)
        if read(path, group) != value:
            action = ["--delete"] if value is None else ["--", value]
            subprocess.run(["kwriteconfig6", *arguments(path, group), *action], check=True)
            if read(path, group) != value:
                raise RuntimeError(f"No se pudo restaurar NaturalScroll en {group[-1]}.")
    if not any(copies.values()) and path.is_file() and not path.read_bytes().strip():
        path.unlink()
