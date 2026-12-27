#!/usr/bin/env python3
"""Install only in the caller's KDE Plasma 6.8 session."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import artcraft
import battery
import dialogs
import meet
import store
import themes
import touchpad
import tray
import xremap
from backups import (ACTIVE, AGENT, CONFIGS, HOME, OFFICE_PREVIEW, SEARCH_UI, START_UI, STATE, capture, favorites,
                     read_json, restore, safe_path, save_json, write)

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
DESKTOP = ROOT / "desktop"
VENDOR = ROOT / "vendor"
APPS = Path("/usr/share/applications")
FILE_MANAGER_SERVICE = Path("/usr/share/dbus-1/services/org.freedesktop.FileManager1.service")
SHARE = HOME / ".local/share"
PLASMA = "org.kde.plasma."
MODERN = "org.kde.windowsmodern."
KWIN = "org.kde.KWin"
SCRIPTS = ["plasma-w11-close-or-power", MODERN + "snapkeys", MODERN + "snaplayouts"]
SHUTDOWN_MENU = START_UI + "/components/ShutdownMenu.qml"
KEYWORDS = {
    "org.gnome.Nautilus": "File Explorer;Explorer;Explorador de archivos;Explorador;Archivos;Carpetas;This PC;Este equipo;",
    "systemsettings": "Settings;Configuración;Configuracion;Ajustes;Panel de control;Control Panel;",
    "org.kde.kwrite": "Notepad;Bloc de notas;Editor de texto;",
    "org.kde.plasma-systemmonitor": "Task Manager;Administrador de tareas;Procesos;",
    "org.kde.spectacle": "Snipping Tool;Recortes;Captura de pantalla;Herramienta Recortes;",
}


def run(*cmd, timeout=30):
    return subprocess.check_output([str(arg) for arg in cmd], text=True, timeout=timeout).strip()


def require(test, message):
    if not test:
        raise RuntimeError(message)


def dbus(service, path, method, *args):
    return run("qdbus6", service, path, method, *args)


def shell(method, *args):
    return dbus("org.kde.plasmashell", "/PlasmaShell", method, *args)


def panels():
    return json.loads(shell("evaluateScript", (DESKTOP / "inspect.js").read_text()))


def kset(file, group, key, value):
    run("kwriteconfig6", "--notify", "--file", file, "--group", group, "--key", key, value)


def kget(file, group, key):
    return run("kreadconfig6", "--file", file, "--group", group, "--key", key)


def check_session():
    require("KDE" in os.getenv("XDG_CURRENT_DESKTOP", "").split(":") and
            os.getenv("XDG_SESSION_TYPE") == "wayland", "Se requiere KDE Plasma en Wayland.")
    for cmd in ("qdbus6", "kreadconfig6", "kwriteconfig6", "kbuildsycoca6", "xdg-mime",
                "plasma-apply-lookandfeel", "gdbus", "gio",
                "spectacle", "plasma-systemmonitor", "xdg-user-dir", "pacman"):
        require(shutil.which(cmd), f"Falta {cmd}. Consulta README.md.")
    for pkg in ("plasma-desktop", "plasma-workspace", "kwin", "aurorae"):
        version = run("pacman", "-Q", pkg).split()[1]
        require(re.match(r"^(?:\d+:)?6\.8\.", version), f"Versión sin validar: {pkg} {version}")
    require(dbus("org.freedesktop.ScreenSaver", "/ScreenSaver", "GetActive") == "false",
            "La sesión está bloqueada.")
    current = panels()
    require(len(current) == 1, "Solo se admite un panel. No se sustituirán otros paneles.")
    types = [w["type"] for w in current[0]["widgets"]]
    for t in ("icontasks", "systemtray", "digitalclock"):
        require(types.count(PLASMA + t) == 1, f"Se requiere un único widget nativo {t}.")
    require(types.count(PLASMA + "kickoff") + types.count(MODERN + "startmenu") in (1, 2)
            and types.count(PLASMA + "panelspacer") <= 2,
            "La distribución de este panel requiere revisión manual.")
    require(run("xdg-mime", "query", "default", "x-scheme-handler/https") or
            run("xdg-settings", "get", "default-web-browser"), "Falta navegador predeterminado.")
    require((Path("/usr/share/dbus-1/services/org.kde.LogoutPrompt.service")).exists(),
            "Falta el diálogo de sesión de KDE.")
    return current[0]


def settings(profile):
    cfg = read_json(ROOT / "profiles/base.json")
    if profile != "base":
        cfg.update(read_json(ROOT / "profiles" / f"{profile}.json"))
    if cfg.get("camera"):
        cfg["pins"].insert(3, cfg["camera"])
    return cfg


def desktop_entry(source, terms, icon=None):
    # Generate fresh overrides on every update; keep translated names and desktop actions.
    main, *rest = re.split(r"(?=^\[Desktop Action )", source.read_text(), flags=re.M)
    for key in ("Keywords", "Keywords[es]"):
        prefix = "^" + re.escape(key) + "="
        old = re.search(prefix + "(.*)$", main, re.M)
        if old:
            current = old.group(1).rstrip(";")
            main = main[:old.start()] + f"{key}={current};{terms}" + main[old.end():]
        else:
            main = main.rstrip() + f"\n{key}={terms}\n\n"
    if icon:
        main = re.sub("^Icon=.*$", lambda _: "Icon=" + str(icon), main, count=1, flags=re.M)
    return (main + "".join(rest)).encode()


def payload(options, *, download=False, dry_run=False, bloom_dir=None):
    data = {}

    def add(name, content):
        if not options.get("battery") and battery.owns(".local/share/" + str(name)):
            return
        data[".local/share/" + str(name)] = content if isinstance(content, bytes) else content.read_bytes()

    def tree(source, destination):
        for path in sorted(source.rglob("*")):
            require(not path.is_symlink(), f"Enlace inesperado: {path}")
            if path.is_file():
                add(Path(destination) / path.relative_to(source), path)

    for name in ("sky.png", "sky-dark.png", "files.svg", "start.svg", "show-desktop.svg"):
        add("plasma-windows11/" + name, ASSETS / name)
    for name in ("WindowsModernLight.colors", "WindowsModernDark.colors"):
        add("color-schemes/" + name, ASSETS / name)
    for name, raw in themes.resources(options["wallpaper"], splash=options["splash"], download=download,
                                      keep_bloom=options["bloom"], dry_run=dry_run,
                                      bloom_dir=bloom_dir, shelly=options.get("shelly", False)).items():
        add(name, raw)
    tree(ASSETS / "aurorae", "aurorae/themes")
    tree(ASSETS / "icons", "icons")
    if options["guard_splash"]:
        tree(DESKTOP / "systemd", "systemd/user")
    tree(DESKTOP / "close-or-power", "kwin/scripts/" + SCRIPTS[0])
    if options.get("meet_window"):
        data.update(meet.user_files(HOME))
    if options.get("file_dialogs"):
        data.update(dialogs.files())
    for name in ("kwin/scripts", "plasma/plasmoids", "locale/es/LC_MESSAGES"):
        tree(VENDOR / name, name)
    if options.get("local_shutdown_menu"):
        menu = safe_path(SHUTDOWN_MENU).read_bytes()
        require(menu == data[SHUTDOWN_MENU] or hashlib.sha256(menu).hexdigest() == options["local_shutdown_menu"],
                "Ha cambiado la confirmación de reinicio local. Revisa " + SHUTDOWN_MENU)
        data[SHUTDOWN_MENU] = menu
    if "compact_tray" in options:
        tree(DESKTOP / "tray", tray.FOLDER)
        add(tray.CATALOG, DESKTOP / "tray-es.mo")
    for name in ("power", "snip"):
        add(f"applications/plasma-w11-{name}.desktop", DESKTOP / f"{name}.desktop")
    for app, terms in KEYWORDS.items():
        source = APPS / (app + ".desktop")
        if source.exists():
            icon = SHARE / "plasma-windows11/files.svg" if app == "org.gnome.Nautilus" else None
            add("applications/" + source.name, desktop_entry(source, terms, icon))
    if options.get("shelly"):
        require(store.installed(APPS), "Falta Shelly. Revisa el paquete shelly y su lanzador.")
        data[store.LAUNCHER] = store.launcher(APPS / store.APP)
        data[store.ICON] = (ASSETS / "store.svg").read_bytes()
    if options.get("artcraft_search"):
        data.update(artcraft.search_files(HOME))
    if options.get("office_preview"):
        data[OFFICE_PREVIEW] = (DESKTOP / "office.js").read_bytes()
    if options.get("xremap"):
        data.update(xremap.user_files(options["xremap"]))
    service = FILE_MANAGER_SERVICE
    require(service.exists() and re.search(r"^Exec=(/usr/bin/)?nautilus ", service.read_text(), re.M),
            "El servicio de Nautilus no coincide con el de Arch.")
    add("dbus-1/services/" + service.name, service)
    return data


def refresh_search():
    dbus("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.ReloadConfig")
    # Make already-open Milou and KRunner models discover the new plugin without
    # restarting Plasma or changing the user's list of enabled/favorite runners.
    run("gdbus", "emit", "--session", "--object-path", "/krunnerrc", "--signal",
        "org.kde.kconfig.notify.ConfigChanged", "{'Plugins': [b'plasma-w11-artcraftEnabled']}")


def refresh_apps():
    run("kbuildsycoca6", "--noincremental", timeout=60)
    refresh_search()
    # xdg-mime default in some Arch builds still calls the Qt 5 `qtpaths` binary.
    kset("mimeapps.list", "Default Applications", "inode/directory", "org.gnome.Nautilus.desktop;")
    require(run("xdg-mime", "query", "default", "inode/directory") == "org.gnome.Nautilus.desktop",
            "No se pudo asociar inode/directory con Nautilus.")
    bookmarks = safe_path(".config/gtk-3.0/bookmarks")
    text = bookmarks.read_text() if bookmarks.exists() else ""
    present = {line.split()[0].rstrip("/") for line in text.splitlines() if line.strip()}
    extra = []
    for folder in ("DESKTOP", "DOWNLOAD", "DOCUMENTS", "PICTURES", "MUSIC", "VIDEOS"):
        path = Path(run("xdg-user-dir", folder))
        if path.is_absolute() and path.is_dir() and path != HOME and path.as_uri() not in present:
            extra.append(path.as_uri())
            present.add(path.as_uri())
    if extra:
        if text and not text.endswith("\n"):
            text += "\n"
        write(bookmarks, (text + "\n".join(extra) + "\n").encode())


def theme_mode():
    return themes.current_mode(kget("kdeglobals", "KDE", "LookAndFeelPackage"),
                               kget("kdeglobals", "General", "ColorScheme"))


def available_themes():
    packages = run("plasma-apply-lookandfeel", "-l").splitlines()
    for mode in themes.MODES:
        require(themes.package(mode) in packages, f"KDE no detecta el tema {themes.package(mode)}")


def appearance(mode):
    available_themes()
    for variant in themes.MODES:
        kset("kdeglobals", "KDE", f"Default{variant.title()}LookAndFeel", themes.package(variant))
    # Keep the native day/night preference and the existing Plasma layout.
    run("plasma-apply-lookandfeel", "-k", "-a", themes.package(mode))
    kset("kdeglobals", "KDE", "SingleClick", "false")
    for key, val in {"ButtonsOnLeft": "M", "ButtonsOnRight": "IAX"}.items():
        kset("kwinrc", "org.kde.kdecoration2", key, val)


def splash_settings(previous):
    # KLookAndFeelManager always resets Engine to KSplashQML when the fallback
    # contains Splash.qml. Retain the user's theme, including "None".
    disabled = kget("ksplashrc", "KSplash", "Engine") == "none"
    splash = "None" if disabled else kget("ksplashrc", "KSplash", "Theme") or "org.kde.breeze.desktop"
    guard = disabled or previous.get("guard_splash", False)
    if guard:
        require(shutil.which("systemctl") and run("systemctl", "--user", "is-active",
                "graphical-session.target") == "active", "Se necesita systemd de usuario para conservar KSplash.")
    return {"splash": splash, "guard_splash": guard}


def loaded(name):
    return dbus(KWIN, "/Scripting", "isScriptLoaded", name) == "true"


def kwin_scripts(active):
    return [*SCRIPTS, meet.SCRIPT] if active.get("meet_window") else SCRIPTS


def configure_kwin(keys, active):
    from shortcuts import CLOSE, LAYOUTS, ZOOM, RESTORE
    for script in kwin_scripts(active):
        kset("kwinrc", "Plugins", script + "Enabled", "true")
    dbus(KWIN, "/KWin", "reconfigure")
    dbus(KWIN, "/Scripting", "start")
    for _ in range(30):
        time.sleep(0.25)
        keys.refresh()
        if all(action in keys.actions for action in (CLOSE, LAYOUTS, ZOOM, RESTORE)):
            break
    for script in kwin_scripts(active):
        require(loaded(script), f"KWin no cargó {script}")
    keys.apply()


def unload_meet():
    if loaded(meet.SCRIPT):
        dbus(KWIN, "/Scripting", "unloadScript", meet.SCRIPT)


def update_meet(*, changed):
    # Leave a running standalone script in place when adopting the same build.
    if changed:
        unload_meet()
    elif loaded(meet.SCRIPT) and kget("kwinrc", "Plugins", meet.KEY) == "true":
        return
    kset("kwinrc", "Plugins", meet.KEY, "true")
    dbus("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.ReloadConfig")
    dbus(KWIN, "/KWin", "reconfigure")
    dbus(KWIN, "/Scripting", "start")


def verify_meet():
    from gi.repository import Gio, GLib
    require(os.access("/usr/bin/pw-dump", os.X_OK), "Falta pw-dump del paquete pipewire.")
    # Only KWin can obtain a source. This probes D-Bus activation without a call or a capture.
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        reply = bus.call_sync(meet.BUS, "/Meet", meet.BUS, "Source", None, GLib.VariantType("(s)"),
                              Gio.DBusCallFlags.NONE, 5000, None)
    except GLib.Error as error:
        raise RuntimeError("No responde el servicio de Meet en D-Bus.") from error
    require(reply.unpack() == ("",), "Respuesta inesperada del servicio de Meet.")
    print("Google Meet: ventana flotante y foco al compartir una ventana en Chrome")


def pin_apps(cfg, *, shelly, launcher, previous):
    # Change only global application favorites, through KActivities' public interface.
    candidates = [store.DISCOVER if app == store.APP and not shelly else app for app in cfg["pins"]]

    def available(app):
        if app == artcraft.APP:
            return launcher  # Already checked across all XDG application directories.
        return (app.startswith("preferred://") or (APPS / app).exists()
                or (SHARE / "applications" / app).exists())

    pins = [app for app in candidates if available(app)][:12]
    resources = [app if app.startswith("preferred://") else "applications:" + app for app in pins]
    old = favorites()
    remove = {"org.kde.dolphin.desktop", "preferred://filemanager"}
    for name in ("org.kde.kontact.desktop", store.DISCOVER):
        if not (APPS / name).exists():
            remove.add(name)
    if shelly:
        remove.add(store.DISCOVER)
    elif previous.get("shelly"):
        remove.add(store.APP)
    if not launcher and previous.get("added_artcraft_pin"):
        remove.add(artcraft.APP)
    for item in old:
        name = item.removeprefix("applications:")
        if name in remove and item not in resources:
            dbus("org.kde.ActivityManager", "/ActivityManager/Resources/Linking",
                 "UnlinkResourceFromActivity", AGENT, item, ":global")
    for item in resources:
        if item not in old and item.removeprefix("applications:") not in old:
            dbus("org.kde.ActivityManager", "/ActivityManager/Resources/Linking",
                 "LinkResourceToActivity", AGENT, item, ":global")
    return pins


def task_launchers(shelly, current=""):
    launchers = ["applications:org.gnome.Nautilus.desktop", "preferred://browser"]
    for entry in current.split(","):
        if (re.fullmatch(r"applications:google-chrome-Profile_[0-9]+\.desktop", entry)
                and entry not in launchers and (SHARE / "applications" / entry.removeprefix("applications:")).is_file()):
            launchers.append(entry)
    if shelly:
        launchers.append("applications:" + store.APP)
    return launchers


def configure_panel(cfg, native, pins, wallpaper):
    shelly = store.APP in pins
    current = ""
    if cfg.get("keepChromeProfiles"):
        current = next(w["launchers"] for w in panels()[0]["widgets"] if w["type"] == PLASMA + "icontasks")
    options = {"height": cfg["panelHeight"], "native": native,
               "shelly": shelly, "launchers": task_launchers(shelly, current),
               "logo": str(SHARE / "plasma-windows11/start.svg"),
               "peekIcon": str(SHARE / "plasma-windows11/show-desktop.svg"),
               "wallpaper": themes.wallpaper_uri(wallpaper)}
    code = (DESKTOP / "panel.js").read_text()

    def stage(name):
        options["stage"] = name
        result = shell("evaluateScript", "var options=" + json.dumps(options) + ";\n" + code)
        time.sleep(0.45)
        return result

    button = int(stage("add"))
    client = "kickoff" if native else "kicker"
    activity = dbus("org.kde.ActivityManager", "/ActivityManager/Activities", "CurrentActivity")
    for suffix in (activity, "global"):
        group = f"Favorites-org.kde.plasma.{client}.favorites.instance-{button}-{suffix}"
        kset("kactivitymanagerd-statsrc", group, "ordering", ",".join(pins))
    require(stage("configure") == "OK", "No se pudo configurar el panel")
    require(stage("order") == "OK", "No se pudo ordenar el panel")


def verify_theme(active, screen):
    available_themes()
    for variant in themes.MODES:
        key = f"Default{variant.title()}LookAndFeel"
        require(kget("kdeglobals", "KDE", key) == themes.package(variant),
                f"Comprueba la variante {variant} de Ajustes rápidos.")
    mode = theme_mode()
    require(kget("kdeglobals", "KDE", "LookAndFeelPackage") == themes.package(mode),
            "Selecciona Windows 11 claro u oscuro en Tema global.")
    require(kget("kdeglobals", "General", "ColorScheme") == themes.scheme(mode),
            "El esquema de color no coincide con el tema global.")
    foreground = "252,252,252" if mode == "light" else "255,255,255"
    require(kget("kdeglobals", "Colors:Complementary", "ForegroundNormal") == foreground,
            "El diálogo de sesión tiene poco contraste.")
    require(kget("kdeglobals", "Icons", "Theme") == "PlasmaW11", "Falta el tema de iconos.")
    require("Theme: " + themes.decoration(mode) in dbus(KWIN, "/KWin", "supportInformation"),
            "KWin no ha activado la decoración de ventana.")
    if active.get("guard_splash") and active.get("splash") == "None":
        require(run("systemctl", "--user", "is-active", "plasma-w11-ksplash.path") == "active" and
                kget("ksplashrc", "KSplash", "Engine") == "none", "Se reactivó la bienvenida de Plasma.")
    properties = dict(line.split(": ", 1) for line in shell("wallpaper", screen).splitlines()
                      if ": " in line)
    wallpaper = themes.adaptive_wallpaper(properties, themes.WALLPAPERS if active["bloom"] else ("sky",))
    return mode, wallpaper


def verify_preview():
    """Check the session service used by Nautilus without opening a file or closing an existing preview."""
    from gi.repository import Gio, GLib
    service = "org.gnome.NautilusPreviewer"
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        xml, = bus.call_sync(service, "/org/gnome/NautilusPreviewer",
                             "org.freedesktop.DBus.Introspectable", "Introspect",
                             None, GLib.VariantType("(s)"), Gio.DBusCallFlags.NONE, 8000, None).unpack()
        node = Gio.DBusNodeInfo.new_for_xml(xml)
    except GLib.Error as error:
        raise RuntimeError(f"No responde la vista previa de Nautilus. Revisa el paquete sushi: {error}") from error
    interface = node.lookup_interface(service + "2")
    show = interface and interface.lookup_method("ShowFile")
    require(show and [arg.signature for arg in show.in_args] == ["s", "s", "b", "s"]
            and interface.lookup_method("Close") and interface.lookup_signal("SelectionEvent"),
            "La interfaz de vista previa de Sushi no es compatible con Nautilus 51.")


def verify(active):
    from gi.repository import Gio
    from shortcuts import Shortcuts
    panel = check_session()
    cfg = settings(active["profile"])
    require(panel["height"] == cfg["panelHeight"] and panel["location"] == "bottom"
            and not panel["floating"], "Posición o altura del panel incorrecta")
    widgets = panel["widgets"]
    types = [w["type"] for w in widgets]
    expected = [PLASMA + "panelspacer"]
    if active["native"]:
        expected.append(PLASMA + "kickoff")
    else:
        expected.extend([MODERN + "startmenu", MODERN + "taskview"])
    expected.extend([PLASMA + "icontasks", PLASMA + "panelspacer"])
    require(types[:len(expected)] == expected and types.count(PLASMA + "panelspacer") == 2,
            "Orden de widgets inesperado: " + str(types))
    tasks = widgets[types.index(PLASMA + "icontasks")]
    current = tasks["launchers"] if cfg.get("keepChromeProfiles") else ""
    require(tasks["launchers"] == ",".join(task_launchers(active.get("shelly"), current)),
            f"Anclajes inesperados: {tasks['launchers']}")
    pins = [item.removeprefix("applications:") for item in favorites()] if (
        active.get("shelly") or active.get("artcraft_launcher")) else []
    if active.get("artcraft_launcher"):
        require(artcraft.installed() and pins.count(artcraft.APP) == 1,
                "Revisa ArtCraft Launcher y su anclaje en Inicio.")
        print("ArtCraft Launcher · Inicio · iconos de WordCraft, GridCraft y DeckCraft en PlasmaW11")
    if active.get("shelly"):
        require(pins.count(store.APP) == 1 and store.DISCOVER not in pins,
                "Revisa el anclaje de Shelly en Inicio.")
        print("Tienda: Shelly · Inicio y barra de tareas")
    require(run("xdg-mime", "query", "default", "inode/directory") == "org.gnome.Nautilus.desktop",
            "Nautilus no es el explorador predeterminado.")
    manager = Gio.AppInfo.get_default_for_type("inode/directory", False)
    require(manager and manager.get_id() == "org.gnome.Nautilus.desktop",
            "La asociación GIO de carpetas no apunta a Nautilus.")
    if active.get("file_preview"):
        verify_preview()
        print("Nautilus: Espacio · vista previa con Sushi; Ctrl+Espacio · alternar selección")
    if active.get("office_preview"):
        for name in artcraft.OFFICE:
            missing = artcraft.preview_requirements(name)
            print(f"Vista previa · {name}:", "requiere " + ", ".join(missing) if missing else "disponible")
    require(kget("kdeglobals", "KDE", "SingleClick") == "false", "Falta la apertura con doble clic.")
    require(all(k in active for k in ("wallpaper", "bloom", "splash", "guard_splash")),
            "Perfil anterior a los temas globales. Actualízalo con ./install.sh --profile " + active["profile"])
    mode, wallpaper = verify_theme(active, panel["screen"])
    require(all(loaded(script) and kget("kwinrc", "Plugins", script + "Enabled") == "true"
                for script in kwin_scripts(active)), "Faltan scripts activos o persistentes de KWin.")
    if cfg["touch"]:
        require(dbus(KWIN, "/VirtualKeyboard", "org.kde.kwin.VirtualKeyboard.available") == "true",
                "El teclado virtual no está disponible. Comprueba la configuración de entrada.")
    if active.get("natural_scroll"):
        require(not touchpad.pending(safe_path(touchpad.FILE)),
                "Repite la instalación del perfil para recuperar el desplazamiento natural del panel táctil.")
        print("Panel táctil: desplazamiento natural")
    for name, raw in payload(active).items():
        require(safe_path(name).read_bytes() == raw, f"Ha cambiado {name}. Revisa el archivo antes de reaplicar.")
    if active.get("meet_window"):
        verify_meet()
    if active.get("file_dialogs"):
        dialogs.verify()
    if active.get("artcraft_search"):
        artcraft.verify_search()
        print("Búsqueda de ArtCraft: Word → WordCraft · Excel → GridCraft · PowerPoint → DeckCraft")
    keys = Shortcuts()
    keys.verify()
    if active.get("xremap"):
        keys.check_clipboard(installed=True)
        xremap.verify(active["xremap"])
        require(loaded("xremap"), "KWin no cargó el script de xremap.")
        require(loaded(xremap.PASTE_SCRIPT), "KWin no cargó el pegado en terminales.")
    if active.get("file_preview"):
        keys.check_file_keys()
    if active.get("battery") or "compact_tray" in active:
        current = battery.tray(shell)
    if active.get("battery"):
        battery.check(current, active["battery"])
        print("Batería:", "detalles de energía" if active["battery"] == "extended" else "KDE original")
    if "compact_tray" in active:
        tray.check(current, active["compact_tray"])
        if active["compact_tray"]:
            print("Bandeja: compacta · red, volumen y batería ·",
                  "Mantener abierto" if current["pin"] else "cierre al hacer clic fuera")
        else:
            print("Bandeja: KDE original")
    print(f"OK · {active['profile']} · Windows 11 {mode.title()} · {wallpaper.title()} adaptable"
          f" · panel {panel['height']} px · Nautilus · KWin · atajos")


def revision(data):
    digest = hashlib.sha256()
    for name, contents in sorted(data.items()):
        digest.update(name.encode() + b"\0" + contents)
    for folder in ("profiles", "desktop", "src"):
        for path in sorted((ROOT / folder).glob("*")):
            if path.is_file():
                digest.update(path.read_bytes())
    return digest.hexdigest()


def validate_files(data, previous):
    names = set(data) | CONFIGS
    managed = set(previous.get("managed", []))
    if dialogs.FILES <= data.keys() and not managed.intersection(dialogs.FILES):
        if dialogs.installed() == {n: data[n] for n in dialogs.FILES}:
            managed.update(dialogs.FILES)
            print("Selector de archivos: se conservará la instalación local idéntica.")
    if meet.FILES <= data.keys():
        require(not (Path("/usr/share/dbus-1/services") / Path(meet.SERVICE).name).exists(),
                "Ya existe un servicio de sistema para Meet.")
        if not managed.intersection(meet.FILES):
            if meet.matches_installation(HOME, data, safe_path):
                managed.update(meet.FILES)
                print("Meet: se conservará la instalación local idéntica.")
            else:
                require(not loaded(meet.SCRIPT), "Ya existe otro script de Meet en KWin.")
    for name in names:
        path = safe_path(name)
        if name in data and name not in managed:
            require(not path.exists(), f"Ya existe una personalización ajena: {path}")
    for dest in ("kwin/scripts", "plasma/plasmoids", "plasma/look-and-feel", "wallpapers"):
        prefix = ".local/share/" + dest + "/"
        for item in {name[len(prefix):].split("/")[0] for name in data if name.startswith(prefix)}:
            require(not (Path("/usr/share") / dest / item).exists(),
                    f"Ya se instaló otro paquete de sistema: {item}")
            if not any(name.startswith(prefix + item + "/") for name in managed):
                require(not (SHARE / dest / item).exists(), f"Ya existe otro paquete de usuario: {item}")
    return names


def store_changes(shelly, previous):
    """Only seed fresh settings. Once Shelly saves them they belong to the user."""
    if shelly:
        if not previous.get("shelly") and not safe_path(store.SETTINGS).exists():
            return {store.SETTINGS: store.DEFAULTS}
        return {}
    managed = set(previous.get("managed", []))
    changes = {name: None for name in (store.LAUNCHER, store.ICON) if name in managed}
    if store.SETTINGS in managed:
        path = safe_path(store.SETTINGS)
        if path.is_file() and path.read_bytes() == store.DEFAULTS:
            changes[store.SETTINGS] = None
    return changes


def update_battery(args):
    """Update just the tray, leaving launchers, favorites, wallpaper and shortcuts alone."""
    check_session()
    require(ACTIVE.is_file(), "Instala antes el perfil del escritorio.")
    previous = read_json(ACTIVE)
    require(previous.get("complete") and "wallpaper" in previous, "Completa primero la instalación del perfil.")
    mode = "stock" if args.stock else "extended"
    require(battery.available() or args.stock, "Se necesita una batería interna y PowerDevil 6.8.")
    if args.stock and not previous.get("battery"):
        print("El perfil ya usa la batería original.")
        return
    active = dict(previous, battery=mode)
    data = payload(active, dry_run=args.dry_run)
    additions = {name: raw for name, raw in data.items() if battery.owns(name)}
    validate_files(additions, previous)
    print("Batería:", mode, "· Solo se actualizará el widget de la bandeja.")
    if args.dry_run:
        return
    active["revision"] = revision(data)
    active["managed"] = sorted(set(previous["managed"]) | set(additions))
    changed = any(not safe_path(name).is_file() or safe_path(name).read_bytes() != raw
                  for name, raw in additions.items())
    if mode == previous.get("battery") and not changed:
        battery.check(battery.tray(shell), mode)
        print("Sin cambios.")
        return
    snapshot = capture(set(additions) | {battery.LAYOUT}, layout=shell("dumpCurrentLayoutJS"))
    active.update(latest=snapshot, complete=False)
    save_json(ACTIVE, active)
    for name, raw in additions.items():
        path = safe_path(name)
        if not path.exists() or path.read_bytes() != raw:
            write(path, raw, 0o644)
    battery.configure(shell, mode, updating=changed)
    active["complete"] = True
    save_json(ACTIVE, active)
    print("OK · Batería", mode)


def describe_tray(previous, compact):
    print("Bandeja:", "compacta" if compact else "KDE original")
    if compact and previous.get("stock_tray_pin") is None:
        print("Al hacer clic fuera se cerrará la bandeja. Puedes fijarla con «Mantener abierto».")


def switch_tray(previous, active, *, updating):
    active["stock_tray_pin"] = tray.switch(
        shell, active["compact_tray"], updating=updating, stock_pin=previous.get("stock_tray_pin"))


def apply_tray(previous, compact, data, *, dry_run=False):
    additions = {name: raw for name, raw in data.items() if tray.owns(name)}
    validate_files(additions, previous)
    updates = {n: raw for n, raw in additions.items()
               if not safe_path(n).is_file() or safe_path(n).read_bytes() != raw}
    print("Solo se modificará la bandeja.")
    if dry_run:
        return
    if not updates and previous.get("compact_tray") == compact:
        current = battery.tray(shell)
        migrate_pin = compact and previous.get("stock_tray_pin") is None
        if tray.ready(current, compact) and (not migrate_pin or not current["pin"]):
            if migrate_pin:
                # Already unpinned: record the preference without replacing the restore point.
                active = dict(previous, stock_tray_pin=False, revision=revision(data))
                verify(active)
                save_json(ACTIVE, active)
            print("Sin cambios en la bandeja.")
            return
    snapshot = capture(updates.keys() | {battery.LAYOUT}, layout=shell("dumpCurrentLayoutJS"))
    active = dict(previous, compact_tray=compact, latest=snapshot, revision=revision(data),
                  managed=sorted(set(previous["managed"]) | set(additions)), complete=False)
    save_json(ACTIVE, active)
    for name, raw in updates.items():
        write(safe_path(name), raw, 0o644)
    try:
        switch_tray(previous, active, updating=bool(updates) and "compact_tray" in previous)
    except RuntimeError:
        # An unsupported tray must not strand an otherwise healthy profile
        # in an incomplete state. Keep the snapshot and allow a later retry.
        if compact and tray.ready(battery.tray(shell), False):
            active["compact_tray"] = False
            active["stock_tray_pin"] = None
            verify(active)
            save_json(ACTIVE, dict(active, complete=True))
        raise
    verify(active)
    active["complete"] = True
    save_json(ACTIVE, active)


def update_tray(args):
    check_session()
    require(ACTIVE.is_file(), "Instala antes el perfil del escritorio.")
    previous = read_json(ACTIVE)
    require(previous.get("complete") and "wallpaper" in previous, "Completa primero la instalación del perfil.")
    if args.stock and "compact_tray" not in previous:
        print("El perfil ya usa la bandeja original.")
        return
    active = dict(previous, compact_tray=not args.stock)
    data = payload(active, dry_run=args.dry_run)
    describe_tray(previous, not args.stock)
    apply_tray(previous, not args.stock, data, dry_run=args.dry_run)


def unload_xremap():
    if loaded("xremap"):
        dbus(KWIN, "/Scripting", "unloadScript", "xremap")


def stage_install(previous, active, keys):
    """Resolve the privileged change before modifying a working desktop."""
    old, new = previous.get("xremap"), active.get("xremap")
    if old and not new:
        xremap.disable(old)
        unload_xremap()
        if not xremap.legacy(previous):
            keys.remove_terminal()
        keys.set_klipper(previous.get("klipper"), restore=True)
    if not new or (old and not xremap.legacy(previous)):
        if new:
            keys.set_klipper(active["klipper"], restore=False)
        save_json(ACTIVE, active)
        return False
    # Fresh activation or upgrade from the original text-only bridge.
    # Keep the previous profile usable if sudo or KWin refuses the change.
    before = {}
    started = configured = False
    try:
        for name, raw in xremap.user_files(new).items():
            path = safe_path(name)
            if old and name in xremap.LEGACY_FILES and path.exists():
                original = path.read_bytes()
                if original != raw:
                    before[path] = (original, path.stat().st_mode & 0o777)
                    write(path, raw, 0o644)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as file:
                before[path] = None
                file.write(raw)
        configured = True
        xremap.configure(old, new)
        started = True
        require(loaded("xremap"), "KWin no cargó el script de xremap.")
        require(loaded(xremap.PASTE_SCRIPT), "KWin no cargó el pegado en terminales.")
        keys.set_klipper(active["klipper"], restore=False)
        keys.check_clipboard(installed=True)
        save_json(ACTIVE, active)
        return True
    except (Exception, KeyboardInterrupt):
        if started and not old:
            xremap.disable(new)
        for path, saved in before.items():
            if saved:
                write(path, *saved)
            else:
                path.unlink(missing_ok=True)
        if configured:
            if old:
                subprocess.run(["systemctl", "--user", "stop", xremap.BRIDGE])
            subprocess.run(["systemctl", "--user", "daemon-reload"])
            unload_xremap()
            keys.remove_terminal()
            keys.set_klipper(active["klipper"], restore=True)
            if old:
                xremap.enable_system(old, legacy=True)
                subprocess.run(["systemctl", "--user", "restart", xremap.BRIDGE], check=True)
        raise


def install(args):
    from shortcuts import Shortcuts
    cfg = settings(args.profile)
    check_session()
    keys = Shortcuts()
    keys.conflicts()
    previous = read_json(ACTIVE) if ACTIVE.exists() else {}
    require(args.artcraft_launcher or not args.artcraft_apps,
            "No combines --artcraft-apps con --no-artcraft-launcher.")
    apps = args.artcraft_apps
    if apps is None:
        apps = previous.get("artcraft_apps", True) if previous.get("artcraft_launcher") else True
    apps = args.artcraft_launcher and apps
    old_remap = previous.get("xremap")
    enabled = previous.get("xremap_enabled", True) if args.xremap is None else args.xremap
    remap = xremap.select(enabled, old_remap, keys)
    owner = keys.klipper_owner() if remap else None
    klipper = (owner or previous.get("klipper")) if remap else None
    if remap:
        validate_files(xremap.user_files(remap), previous)
        if not old_remap:
            require(not loaded("xremap"), "Ya existe un script de xremap en KWin. Se conserva intacto.")
        if not old_remap or xremap.legacy(previous):
            require(not loaded(xremap.PASTE_SCRIPT), "Ya existe un script de pegado en KWin. Se conserva intacto.")
    need_remap = remap and not Path(remap).exists()
    wallpaper = args.wallpaper or previous.get("wallpaper", "bloom")
    require(not args.bloom_dir or wallpaper == "bloom", "Usa --bloom-dir con --wallpaper bloom.")
    # Start in dark mode once. After that KDE owns the choice, including day/night switches.
    mode = theme_mode() if previous else "dark"
    download_bloom = (wallpaper == "bloom" and not args.bloom_dir
                      and (not previous.get("bloom") or args.wallpaper == "bloom"))
    options = {"profile": args.profile, "native": args.native, "wallpaper": wallpaper, "xremap": remap,
               "xremap_enabled": enabled, "klipper": klipper,
               "artcraft_launcher": args.artcraft_launcher, "artcraft_search": args.artcraft_launcher,
               "artcraft_apps": apps, "natural_scroll": True, "file_preview": True, "office_preview": True,
               "compact_tray": previous.get("compact_tray", True),
               "battery": previous.get("battery") or battery.initial_mode(shell),
               "bloom": wallpaper == "bloom" or previous.get("bloom", False),
               **splash_settings(previous)}
    packages = ("nautilus", "gvfs-smb", "sushi") + (xremap.PACKAGES if remap else ())
    if cfg.get("meetWindow"):
        options["meet_window"] = True
        packages += ("pipewire",)
    if cfg.get("fileDialogs"):
        options["file_dialogs"] = True
        packages += ("xdg-desktop-portal", "xdg-desktop-portal-kde")
        # A D14 upgraded from the standalone build can also have a local
        # restart confirmation. Pin its digest locally on that first migration.
        if previous.get("local_shutdown_menu"):
            options["local_shutdown_menu"] = previous["local_shutdown_menu"]
        elif (previous.get("profile") == args.profile and not previous.get("file_dialogs")
              and SHUTDOWN_MENU in previous.get("managed", [])):
            path = safe_path(SHUTDOWN_MENU)
            if path.is_file() and b"restartDialog.connectSource(" in (menu := path.read_bytes()):
                options["local_shutdown_menu"] = hashlib.sha256(menu).hexdigest()
    missing = [pkg for pkg in packages if
               subprocess.run(["pacman", "-Qq", pkg], capture_output=True).returncode != 0]
    if remap and not shutil.which("setfacl"):
        missing.append("acl")
    options["shelly"] = store.select(args.shelly, APPS, missing)
    downloads = artcraft.select(missing, apps=apps) if args.artcraft_launcher else []
    if apps:
        missing.extend(pkg for tool, pkg in artcraft.SANDBOX.items() if not artcraft.executable(tool))
    print(f"Perfil {args.profile}: {cfg['panelHeight']} px; Inicio:",
          "Kickoff" if args.native else "Windows Modern", flush=True)
    print(f"Tema: Windows 11 {mode.title()} · fondo: {wallpaper.title()} adaptable")
    if download_bloom:
        print("Bloom: descarga verificada de las dos variantes si faltan (unos 3 MB).")
    print("Archivos: Nautilus · vista previa con Sushi · selección múltiple con Ctrl y Mayús")
    print("Vista previa de Word, Excel y PowerPoint con los conversores de ArtCraft disponibles")
    print("Tienda:", "Shelly · Inicio y barra de tareas" if options["shelly"] else
          "sin integración de Shelly · Discover en Inicio si está disponible")
    if args.artcraft_launcher:
        print("ArtCraft Launcher · Inicio y sugerencias al buscar Word, Excel o PowerPoint")
        print("Aplicaciones:", ", ".join(artcraft.OFFICE) if apps else "solo el gestor")
    for item in downloads:
        print(f"Descarga oficial · {item.filename} · {item.size / 1e6:.1f} MB · verificación SHA-256")
    if options["battery"]:
        print("Batería:", options["battery"])
    if options.get("meet_window"):
        print("Google Meet: ventana flotante y foco en la ventana compartida con Chrome")
    if options.get("file_dialogs"):
        print("Selector de archivos: recuperar las ventanas de Abrir y Guardar del portal de KDE")
    if options.get("local_shutdown_menu"):
        print("Inicio: se conserva la confirmación de reinicio local.")
    describe_tray(previous, options["compact_tray"])
    if missing:
        print("Paquetes necesarios:", ", ".join(missing))
    if missing or downloads or need_remap:
        if args.dry_run:
            return
        require(args.install_deps, "Usa --install-deps para instalar los paquetes necesarios.")
        if missing:
            subprocess.run(["sudo", "pacman", "-S", "--needed", *missing], check=True)
            if "sushi" in missing:
                dbus("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.ReloadConfig")
                print("Si Nautilus ya estaba abierto, vuelve a abrirlo al terminar las transferencias.")
        if downloads:
            artcraft.install_releases(downloads)
        if need_remap:
            xremap.install_dependency(remap)
    if args.artcraft_launcher:
        require(artcraft.installed(), "Falta el acceso de ArtCraft Launcher tras instalarlo.")
    if not args.dry_run and not previous.get("file_preview"):
        # Check the session bus before making any changes to a working desktop.
        verify_preview()
    data = payload(options, download=download_bloom, dry_run=args.dry_run, bloom_dir=args.bloom_dir)
    changes = store_changes(options["shelly"], previous)
    if old_remap and not remap:
        changes.update({name: None for name in xremap.FILES.intersection(previous["managed"])})
    if not options["artcraft_search"]:
        changes.update({name: None for name in artcraft.SEARCH_FILES.intersection(previous.get("managed", []))})
    remove_meet = previous.get("meet_window") and not options.get("meet_window")
    if remove_meet:
        changes.update({name: None for name in meet.FILES.intersection(previous["managed"])})
    add_meet = options.get("meet_window") and not previous.get("meet_window")
    names = validate_files(data, previous) | changes.keys()
    dialog_plan = None
    if options.get("file_dialogs") or previous.get("file_dialogs"):
        if options.get("file_dialogs"):
            options["dialog_hashes"] = dialogs.hashes(data)
        dialog_plan = dialogs.plan(bool(options.get("file_dialogs")), previous.get("dialog_hashes"))
        names.update(dialogs.FILES)
    update_dialogs = dialog_plan is not None and (not dialog_plan.ready or not previous.get("file_dialogs"))
    input_file = safe_path(touchpad.FILE)
    groups = touchpad.pending(input_file)
    print("Panel táctil: desplazamiento natural ·", "se activará" if groups else "ya activo")
    options["revision"] = revision(data)
    print(f"{len(data)} archivos de usuario · copia en {STATE}/snapshots")
    if args.dry_run:
        return
    unchanged = (not args.reapply and previous.get("complete") and not update_dialogs
                 and all(previous.get(k) == v for k, v in options.items()))
    # Older compact installations inherited Plasma's "Keep Open" preference,
    # even when there are no new plasmoid files to deploy.
    migrate_pin = previous.get("compact_tray") and previous.get("stock_tray_pin") is None
    if unchanged and not migrate_pin and not owner:
        if groups:
            snapshot = capture([], touchpad_groups=groups)
            previous = dict(previous, latest=snapshot)
            save_json(ACTIVE, previous)
            touchpad.configure(input_file, groups)
        verify(previous)
        print("Panel táctil actualizado." if groups else "Perfil ya aplicado. Sin cambios.")
        return
    # Update individual features without reapplying the panel or favorites.
    updates = {}
    pending_services = owner or add_meet or update_dialogs
    partial = (not args.reapply and previous.get("complete") and changes.keys() <= xremap.FILES and not groups
               and not (previous.get("file_dialogs") and not options.get("file_dialogs"))
               and all(previous.get(k) == v for k, v in options.items()
                       if k not in ("revision", "artcraft_search", "artcraft_apps", "compact_tray", "meet_window",
                                    "file_dialogs", "dialog_hashes", "local_shutdown_menu",
                                    "file_preview", "office_preview", "xremap", "xremap_enabled", "klipper")))
    if partial:
        updates.update(changes)
        for name, raw in data.items():
            path = safe_path(name)
            if not path.is_file() or path.read_bytes() != raw:
                updates[name] = raw
        if (not pending_services and (updates or migrate_pin) and all(tray.owns(n) for n in updates)
                and previous.get("artcraft_search") == options["artcraft_search"]):
            apply_tray(dict(previous, file_preview=True, office_preview=True, artcraft_apps=apps,
                            xremap_enabled=enabled),
                       options["compact_tray"], data)
            return
        # A change to installer defaults also changes the revision. If the installed
        # files and desktop still verify, keep the user's layout and restore point.
        if (not updates and not pending_services and data.keys() <= set(previous["managed"])
                and all(previous.get(k) == options[k] for k in ("compact_tray", "artcraft_search", "xremap"))):
            active = dict(previous, **options)
            verify(active)
            save_json(ACTIVE, active)
            print("Perfil verificado. Se conserva la configuración del escritorio.")
            return
    if (partial and (updates or pending_services)
            and updates.keys() <= (artcraft.SEARCH_FILES | SEARCH_UI | {OFFICE_PREVIEW}
                                   | xremap.FILES | meet.FILES | dialogs.FILES)
            and previous.get("compact_tray") == options["compact_tray"]):
        changed = updates.keys() | ({battery.LAYOUT} if migrate_pin else set())
        if add_meet:
            # Include the pre-existing standalone files in the rollback point even if no bytes change.
            changed.update(meet.FILES | {meet.KWINRC})
        if update_dialogs:
            changed.update(dialogs.FILES)
        if owner or old_remap != remap or xremap.legacy(previous):
            changed.update(xremap.SHORTCUT_FILES)
        if xremap.legacy(previous) and remap:
            changed.update(xremap.FILES)
        snapshot = capture(changed)
        active = dict(previous, **options, latest=snapshot, complete=False,
                      managed=sorted((set(previous["managed"]) | data.keys()) - changes.keys()))
        active.pop("word_preview", None)
        started = stage_install(previous, active, keys)
        if update_dialogs:
            dialog_plan.apply()
        for name, raw in updates.items():
            if name in dialogs.FILES or (name in xremap.FILES and started):
                continue  # staged together with the corresponding service
            if raw is None:
                safe_path(name).unlink(missing_ok=True)
            else:
                write(safe_path(name), raw, 0o644)
        if not started and updates.keys() & xremap.FILES:
            xremap.configure(old_remap, remap)
        if add_meet or updates.keys() & meet.FILES:
            update_meet(changed=bool(updates.keys() & meet.FILES))
        if migrate_pin:
            switch_tray(previous, active, updating=False)
        if OFFICE_PREVIEW in updates:
            print("Sushi cargará el visor de ArtCraft al volver a iniciarse.")
        if artcraft.SEARCH_FILES.intersection(updates):
            refresh_search()
        if artcraft.RUNNER in updates or (SEARCH_UI.intersection(updates) and not args.native):
            print("Vuelve a entrar en Plasma para cargar los cambios de búsqueda en Inicio y KRunner.")
        verify(active)
        active["complete"] = True
        save_json(ACTIVE, active)
        return
    snapshot = capture(names, layout=shell("dumpCurrentLayoutJS"), touchpad_groups=groups)
    managed = set(data)
    if options["shelly"] and (store.SETTINGS in changes or store.SETTINGS in previous.get("managed", [])):
        managed.add(store.SETTINGS)
    active = dict(options, original=previous.get("original", snapshot), latest=snapshot,
                  managed=sorted(managed), complete=False)
    if args.artcraft_launcher:
        active["added_artcraft_pin"] = previous.get("added_artcraft_pin", False) or not any(
            item.removeprefix("applications:") == artcraft.APP for item in favorites())
    started = stage_install(previous, active, keys)
    if dialog_plan:
        dialog_plan.apply()
    for name, raw in changes.items():
        path = safe_path(name)
        if raw is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as target:
                target.write(raw)
    battery_updated = tray_updated = meet_updated = False
    for name, raw in data.items():
        if name in dialogs.FILES:
            continue
        path = safe_path(name)
        if not path.exists() or path.read_bytes() != raw:
            write(path, raw, 0o644)
            battery_updated |= battery.owns(name)
            tray_updated |= tray.owns(name)
            meet_updated |= name in meet.FILES
    if remove_meet or meet_updated:
        unload_meet()
    if remove_meet:
        kset("kwinrc", "Plugins", meet.KEY, "--delete")
        meet.remove_empty_dirs(HOME)
    print("Configurando archivos y apariencia…", flush=True)
    if options["guard_splash"]:
        run("systemctl", "--user", "daemon-reload")
        run("systemctl", "--user", "start", "plasma-w11-ksplash.path")
    refresh_apps()
    appearance(mode)
    print("Configurando KWin y atajos…", flush=True)
    configure_kwin(keys, active)
    if old_remap and not started:
        xremap.configure(old_remap, remap)
    touchpad.configure(input_file, groups)
    print("Configurando favoritos y panel…", flush=True)
    pins = pin_apps(cfg, shelly=options["shelly"], launcher=args.artcraft_launcher, previous=previous)
    configure_panel(cfg, args.native, pins, wallpaper)
    if options["battery"]:
        battery.configure(shell, options["battery"], updating=battery_updated)
    switch_tray(previous, active, updating=tray_updated and "compact_tray" in previous)
    verify(active)
    active["complete"] = True
    save_json(ACTIVE, active)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("install")
    add.add_argument("--profile", choices=("base", "surface-go3", "huawei-d14"), default="base")
    add.add_argument("--native", action="store_true", help="Usar Inicio de KDE (Kickoff)")
    add.add_argument("--xremap", action=argparse.BooleanOptionalAction,
                     help="Win+C/V y capturas en terminales (predeterminado, servicio de teclado con sudo). "
                          "Usa --no-xremap para desactivar y recuperar Win+V de KDE. Conserva la elección.")
    add.add_argument("--shelly", action=argparse.BooleanOptionalAction,
                     help="Integrar Shelly como tienda (por defecto, si está instalado o en pacman)")
    add.add_argument("--artcraft-launcher", action=argparse.BooleanOptionalAction, default=True,
                     help="Instalar y anclar ArtCraft Launcher (predeterminado). "
                          "Usa --no-artcraft-launcher para omitir también sus aplicaciones.")
    add.add_argument("--artcraft-apps", action=argparse.BooleanOptionalAction,
                     help="Instalar WordCraft, GridCraft y DeckCraft (predeterminado). "
                          "Usa --no-artcraft-apps para instalar solo el gestor. Conserva la elección.")
    add.add_argument("--wallpaper", choices=themes.WALLPAPERS,
                     help="Primera instalación: Windows 11 Dark con bloom (descarga verificada). "
                          "Usa sky para el fondo incluido. Al actualizar se conserva la elección previa.")
    add.add_argument("--bloom-dir", type=Path, help="Leer light.jpg y dark.jpg verificados de una carpeta local")
    add.add_argument("--install-deps", action="store_true")
    add.add_argument("--dry-run", action="store_true")
    add.add_argument("--reapply", action="store_true", help="Reaplicar opciones y anclajes")
    power = commands.add_parser("battery", help="Actualizar solo el widget de batería")
    power.add_argument("--stock", action="store_true", help="Usar el indicador original de KDE")
    power.add_argument("--dry-run", action="store_true")
    area = commands.add_parser("tray", help="Actualizar solo la bandeja del sistema")
    area.add_argument("--stock", action="store_true", help="Usar la distribución original de KDE")
    area.add_argument("--dry-run", action="store_true")
    undo = commands.add_parser("restore")
    target = undo.add_mutually_exclusive_group()
    target.add_argument("--original", action="store_true")
    target.add_argument("--snapshot", metavar="ID", help="Volver a una copia de la instalación activa")
    undo.add_argument("--dry-run", action="store_true")
    commands.add_parser("verify")
    args = parser.parse_args()
    require(os.getuid() != 0, "Ejecuta como usuario, sin sudo.")
    for env, subdir in (("XDG_CONFIG_HOME", ".config"), ("XDG_DATA_HOME", ".local/share"),
                        ("XDG_STATE_HOME", ".local/state")):
        require(Path(os.getenv(env) or HOME / subdir) == HOME / subdir, "Se requieren rutas XDG estándar.")
    if not getattr(args, "dry_run", False) and args.command != "verify":
        STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
        lock = (STATE / "operation.lock").open("a")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if args.command == "restore":
        restore(args.original, args.dry_run, args.snapshot)
    elif args.command == "install":
        install(args)
    elif args.command == "battery":
        update_battery(args)
    elif args.command == "tray":
        update_tray(args)
    else:
        verify(read_json(ACTIVE))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit("Error: " + str(error))
