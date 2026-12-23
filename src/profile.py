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

from backups import (ACTIVE, AGENT, CONFIGS, HOME, STATE, capture, favorites,
                     read_json, restore, safe_path, save_json, write)

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
DESKTOP = ROOT / "desktop"
VENDOR = ROOT / "vendor"
APPS = Path("/usr/share/applications")
SHARE = HOME / ".local/share"
PLASMA = "org.kde.plasma."
MODERN = "org.kde.windowsmodern."
KWIN = "org.kde.KWin"
SCRIPTS = ["plasma-w11-close-or-power", MODERN + "snapkeys", MODERN + "snaplayouts"]
THEME = "windows-modern-light-aurorae"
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
                "plasma-apply-desktoptheme", "plasma-apply-colorscheme", "gdbus", "gio",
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


def payload():
    data = {}

    def add(name, content):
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
    tree(ASSETS / "aurorae", "aurorae/themes")
    tree(ASSETS / "icons", "icons")
    tree(DESKTOP / "close-or-power", "kwin/scripts/" + SCRIPTS[0])
    for name in ("kwin/scripts", "plasma/plasmoids", "locale/es/LC_MESSAGES"):
        tree(VENDOR / name, name)
    for name in ("power", "snip"):
        add(f"applications/plasma-w11-{name}.desktop", DESKTOP / f"{name}.desktop")
    for app, terms in KEYWORDS.items():
        source = APPS / (app + ".desktop")
        if source.exists():
            icon = SHARE / "plasma-windows11/files.svg" if app == "org.gnome.Nautilus" else None
            add("applications/" + source.name, desktop_entry(source, terms, icon))
    service = Path("/usr/share/dbus-1/services/org.freedesktop.FileManager1.service")
    require(service.exists() and re.search(r"^Exec=(/usr/bin/)?nautilus ", service.read_text(), re.M),
            "El servicio de Nautilus no coincide con el de Arch.")
    add("dbus-1/services/" + service.name, service)
    return data


def refresh_apps():
    run("kbuildsycoca6", "--noincremental", timeout=60)
    dbus("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.ReloadConfig")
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


def appearance():
    kset("kdeglobals", "KDE", "SingleClick", "false")
    kset("kdeglobals", "Icons", "Theme", "PlasmaW11")
    if (kget("kdeglobals", "General", "ColorScheme") == "WindowsModernLight" and
            kget("kdeglobals", "Colors:Complementary", "ForegroundNormal") != "252,252,252"):
        run("plasma-apply-colorscheme", "BreezeLight")
    run("plasma-apply-colorscheme", "WindowsModernLight")
    run("plasma-apply-desktoptheme", "default")
    run("gdbus", "emit", "--session", "--object-path", "/KGlobalSettings",
        "--signal", "org.kde.KGlobalSettings.notifyChange", "4", "0")
    for key, val in {
        "library": "org.kde.kwin.aurorae", "theme": "__aurorae__svg__" + THEME,
        "ButtonsOnLeft": "M", "ButtonsOnRight": "IAX",
    }.items():
        kset("kwinrc", "org.kde.kdecoration2", key, val)


def loaded(name):
    return dbus(KWIN, "/Scripting", "isScriptLoaded", name) == "true"


def configure_kwin(keys):
    from shortcuts import CLOSE, LAYOUTS, ZOOM, RESTORE
    for script in SCRIPTS:
        kset("kwinrc", "Plugins", script + "Enabled", "true")
    dbus(KWIN, "/KWin", "reconfigure")
    dbus(KWIN, "/Scripting", "start")
    for _ in range(30):
        time.sleep(0.25)
        keys.refresh()
        if all(action in keys.actions for action in (CLOSE, LAYOUTS, ZOOM, RESTORE)):
            break
    for script in SCRIPTS:
        require(loaded(script), f"KWin no cargó {script}")
    keys.apply()


def pin_apps(cfg):
    # Change only global application favorites, through KActivities' public interface.
    pins = [app for app in cfg["pins"] if app.startswith("preferred://") or
            (APPS / app).exists() or (SHARE / "applications" / app).exists()][:12]
    resources = [app if app.startswith("preferred://") else "applications:" + app for app in pins]
    old = favorites()
    for item in old:
        name = item.removeprefix("applications:")
        if name in ("org.kde.dolphin.desktop", "org.kde.kontact.desktop", "org.kde.discover.desktop",
                    "preferred://filemanager") and item not in resources:
            if name in ("org.kde.kontact.desktop", "org.kde.discover.desktop") and (APPS / name).exists():
                continue
            dbus("org.kde.ActivityManager", "/ActivityManager/Resources/Linking",
                 "UnlinkResourceFromActivity", AGENT, item, ":global")
    for item in resources:
        if item not in old:
            dbus("org.kde.ActivityManager", "/ActivityManager/Resources/Linking",
                 "LinkResourceToActivity", AGENT, item, ":global")
    return pins


def configure_panel(cfg, native, pins):
    options = {"height": cfg["panelHeight"], "native": native,
               "logo": str(SHARE / "plasma-windows11/start.svg"),
               "peekIcon": str(SHARE / "plasma-windows11/show-desktop.svg"),
               "wallpaper": (SHARE / "plasma-windows11/sky.png").as_uri()}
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
    require(tasks["launchers"] == "applications:org.gnome.Nautilus.desktop,preferred://browser",
            f"Anclajes inesperados: {tasks['launchers']}")
    require(run("xdg-mime", "query", "default", "inode/directory") == "org.gnome.Nautilus.desktop",
            "Nautilus no es el explorador predeterminado.")
    manager = Gio.AppInfo.get_default_for_type("inode/directory", False)
    require(manager and manager.get_id() == "org.gnome.Nautilus.desktop",
            "La asociación GIO de carpetas no apunta a Nautilus.")
    require(kget("kdeglobals", "KDE", "SingleClick") == "false", "Falta la apertura con doble clic.")
    require((SHARE / "plasma-windows11/sky.png").as_uri() in
            shell("wallpaper", panel["screen"]), "El fondo de pantalla es diferente.")
    require(kget("kdeglobals", "General", "ColorScheme") == "WindowsModernLight",
            "No está activo el esquema de color claro.")
    require(kget("kdeglobals", "Colors:Complementary", "ForegroundNormal") == "252,252,252",
            "El diálogo de sesión tiene poco contraste.")
    require(kget("kdeglobals", "Icons", "Theme") == "PlasmaW11", "Falta el tema de iconos.")
    require("Theme: __aurorae__svg__" + THEME in dbus(KWIN, "/KWin", "supportInformation"),
            "KWin no ha activado la decoración de ventana.")
    require(all(loaded(script) and kget("kwinrc", "Plugins", script + "Enabled") == "true"
                for script in SCRIPTS), "Faltan scripts activos o persistentes de KWin.")
    if cfg["touch"]:
        require(dbus(KWIN, "/VirtualKeyboard", "org.kde.kwin.VirtualKeyboard.available") == "true",
                "El teclado virtual no está disponible. Comprueba la configuración de entrada.")
    for name, raw in payload().items():
        require(safe_path(name).read_bytes() == raw, f"Ha cambiado {name}. Revisa el archivo antes de reaplicar.")
    Shortcuts().verify()
    print(f"OK · {active['profile']} · panel {panel['height']} px · Nautilus · KWin · atajos")


def install(args):
    from shortcuts import Shortcuts
    cfg = settings(args.profile)
    check_session()
    keys = Shortcuts()
    keys.conflicts()
    previous = read_json(ACTIVE) if ACTIVE.exists() else {}
    missing = [pkg for pkg in ("nautilus", "gvfs-smb") if
               subprocess.run(["pacman", "-Qq", pkg], capture_output=True).returncode != 0]
    print(f"Perfil {args.profile}: {cfg['panelHeight']} px; Inicio:",
          "Kickoff" if args.native else "Windows Modern", flush=True)
    if missing:
        print("Paquetes necesarios:", ", ".join(missing))
        if args.dry_run:
            return
        require(args.install_deps, "Usa --install-deps para instalar los paquetes necesarios.")
        subprocess.run(["sudo", "pacman", "-S", "--needed", *missing], check=True)
    data = payload()
    names = set(data) | CONFIGS
    for name in names:
        path = safe_path(name)
        if name in data and name not in previous.get("managed", []):
            require(not path.exists(), f"Ya existe una personalización ajena: {path}")
    for dest in ("kwin/scripts", "plasma/plasmoids"):
        for item in (VENDOR / dest).iterdir():
            require(not (Path("/usr/share") / dest / item.name).exists(),
                    f"Ya se instaló otro paquete de sistema: {item.name}")
    digest = hashlib.sha256()
    for name, contents in sorted(data.items()):
        digest.update(name.encode() + b"\0" + contents)
    for folder in ("profiles", "desktop", "src"):
        for path in sorted((ROOT / folder).glob("*")):
            if path.is_file():
                digest.update(path.read_bytes())
    options = {"profile": args.profile, "native": args.native, "revision": digest.hexdigest()}
    print(f"{len(data)} archivos de usuario · copia en {STATE}/snapshots")
    if args.dry_run:
        return
    if (all(previous.get(k) == v for k, v in options.items()) and previous.get("complete")
            and not args.reapply):
        verify(previous)
        print("Perfil ya aplicado. Sin cambios.")
        return
    snapshot = capture(names, layout=shell("dumpCurrentLayoutJS"))
    active = dict(options, original=previous.get("original", snapshot), latest=snapshot,
                  managed=sorted(data), complete=False)
    save_json(ACTIVE, active)
    for name, raw in data.items():
        path = safe_path(name)
        if not path.exists() or path.read_bytes() != raw:
            write(path, raw, 0o644)
    print("Configurando archivos y apariencia…", flush=True)
    refresh_apps()
    appearance()
    print("Configurando KWin y atajos…", flush=True)
    configure_kwin(keys)
    print("Configurando favoritos y panel…", flush=True)
    pins = pin_apps(cfg)
    configure_panel(cfg, args.native, pins)
    verify(active)
    active["complete"] = True
    save_json(ACTIVE, active)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("install")
    add.add_argument("--profile", choices=("base", "surface-go3", "huawei-d14"), default="base")
    add.add_argument("--native", action="store_true", help="Usar Inicio de KDE (Kickoff)")
    add.add_argument("--install-deps", action="store_true")
    add.add_argument("--dry-run", action="store_true")
    add.add_argument("--reapply", action="store_true", help="Reaplicar opciones y anclajes")
    undo = commands.add_parser("restore")
    undo.add_argument("--original", action="store_true")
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
        restore(args.original, args.dry_run)
    elif args.command == "install":
        install(args)
    else:
        verify(read_json(ACTIVE))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit("Error: " + str(error))
