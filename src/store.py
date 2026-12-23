"""Use Shelly's own application ID for the store, including its Wayland window."""
import os
from pathlib import Path
import re
import subprocess

APP = "com.shellyorg.shelly.desktop"
DISCOVER = "org.kde.discover.desktop"
UI = Path("/usr/bin/shelly-ui")
LAUNCHER = ".local/share/applications/" + APP
ICON = ".local/share/icons/PlasmaW11/apps/shelly.svg"
SETTINGS = ".config/shelly/settings.json"
# First launch only. Leave existing settings, sources and prompts up to Shelly.
DEFAULTS = b'{"DefaultPageDropDown":"recommend","PackageInstallView":"grid","ThemeVariant":"follow_system"}\n'
# Plasma matches every query word against a keyword prefix, including "Store"
# in "Microsoft Store". Avoid repeating the localized Name as a keyword.
TERMS = ["Shelly", "Microsoft Store", "Store apps", "Tienda de aplicaciones",
         "Software Center", "Centro de software"]


def installed(apps):
    # A compatible preinstalled build can also be used on plain Arch.
    return (apps / APP).is_file() and UI.is_file() and os.access(UI, os.X_OK)


def select(requested, apps, missing):
    if requested is False:
        return False
    if installed(apps):
        return True
    # Look only in pacman's existing sync databases. Never invoke an AUR helper.
    if subprocess.run(["pacman", "-Si", "shelly"], capture_output=True).returncode == 0:
        missing.append("shelly")
        return True
    if requested:
        raise RuntimeError("Falta Shelly y no figura en los repositorios de pacman configurados.")
    return False


def launcher(source):
    from gi.repository import GLib

    # Keep the packaged Exec, %u, MIME types and every desktop action intact.
    entry = GLib.KeyFile.new()
    group = "Desktop Entry"
    try:
        entry.load_from_file(str(source), GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS)
        command = entry.get_string(group, "Exec").split(" ", 1)[0]
    except GLib.Error as error:
        raise RuntimeError(f"No se pudo leer {source}: {error}") from error
    if command not in ("shelly-ui", "/usr/bin/shelly-ui"):
        raise RuntimeError(f"Lanzador de Shelly incompatible: {source}")
    keys = entry.get_keys(group)[0]
    fields = {
        "Name": "Store", "Name[es]": "Tienda",
        "Comment": "Browse, install and update Linux applications with Shelly",
        "Comment[es]": "Buscar, instalar y actualizar aplicaciones de Linux con Shelly",
        "Icon": "shelly", "TryExec": str(UI), "Categories": "System;",
    }
    if "StartupWMClass" not in keys:
        fields["StartupWMClass"] = "shelly-ui"
    # Let regional variants inherit the new English and Spanish labels.
    for key in keys:
        if key not in fields and re.fullmatch(r"(Name|Comment|Icon)\[(en|es)([_@].*)?\]", key):
            entry.remove_key(group, key)
    for key, value in fields.items():
        entry.set_string(group, key, value)
    original = entry.get_string_list(group, "Keywords") if "Keywords" in keys else []
    for key in dict.fromkeys(["Keywords", "Keywords[es]", *keys]):
        if not re.fullmatch(r"Keywords(\[(en|es)([_@].*)?\])?", key):
            continue
        words = entry.get_string_list(group, key) if key in keys else original
        name = fields["Name[es]" if key.startswith("Keywords[es") else "Name"]
        words = [word for word in dict.fromkeys(words + TERMS) if word.casefold() != name.casefold()]
        entry.set_string_list(group, key, words)
    return entry.to_data()[0].encode()
