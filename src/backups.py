"""Per-user snapshots; never copy the activity database or unrelated documents."""
from contextlib import closing, contextmanager, ExitStack
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile

import artcraft
import battery
import meet
import store
import touchpad
import tray
import xremap

HOME = Path.home()
STATE = HOME / ".local/state/plasma-windows11"
ACTIVE = STATE / "active.json"
DATABASE = HOME / ".local/share/kactivitymanagerd/resources/database"
AGENT = "org.kde.plasma.favorites.applications"
START_UI = ".local/share/plasma/plasmoids/org.kde.windowsmodern.startmenu/contents/ui"
SEARCH_PAGE = START_UI + "/pages/SearchPage.qml"
SEARCH_UI = {SEARCH_PAGE, START_UI + "/code/tools.js"}
# Keep the original plugin path so upgrades and rollback replace only one renderer.
OFFICE_PREVIEW = ".local/share/sushi/plugins-1/plasma-w11-wordcraft.js"
CONFIGS = {
    ".config/" + name for name in (
        "kdeglobals", "kwinrc", "plasmarc", "plasmashellrc",
        "kdedefaults/kdeglobals", "kdedefaults/kwinrc", "kdedefaults/plasmarc",
        "kdedefaults/package", "kdedefaults/ksplashrc", "ksplashrc",
        "plasma-org.kde.plasma.desktop-appletsrc", "mimeapps.list",
        "kactivitymanagerd-statsrc", "gtk-3.0/bookmarks", "gtk-3.0/settings.ini", "gtk-4.0/settings.ini",
        "gtk-3.0/colors.css", "gtk-4.0/colors.css", "gtk-3.0/window_decorations.css",
        "gtk-4.0/window_decorations.css", "gtk-3.0/gtk.css", "gtk-4.0/gtk.css",
    )
} | xremap.SHORTCUT_FILES | {".local/state/plasmashellstaterc"}


def read_json(path):
    return json.loads(path.read_text())


def write(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    try:
        os.chmod(tmp.name, mode)
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def save_json(path, obj):
    write(path, (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode())


def safe_path(name):
    if not name.startswith((".config/", ".local/share/", ".local/state/")) or ".." in Path(name).parts:
        raise ValueError(f"Ruta inesperada: {name}")
    path = HOME / name
    if path.resolve() != path or path.is_symlink() or (path.exists() and not path.is_file()):
        raise RuntimeError(f"Ruta especial o enlace: {path}. Se conserva intacta.")
    return path


def favorites():
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as db:
        return [row[0] for row in db.execute(
            "SELECT targettedResource FROM ResourceLink WHERE usedActivity=':global' "
            "AND initiatingAgent=? ORDER BY targettedResource", (AGENT,))]


def capture(names, *, layout=None, touchpad_groups=()):
    if touchpad_groups:
        names = set(names) | {touchpad.FILE}
    root = STATE / "snapshots" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    root.mkdir(parents=True, mode=0o700)
    files = {}
    for name in sorted(names):
        path = safe_path(name)
        if not path.exists():
            files[name] = None
            continue
        dst = root / "home" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dst)
        files[name] = sha256(dst.read_bytes()).hexdigest()
    if layout:
        write(root / "layout.js", layout.encode())
    if shutil.which("pacman"):
        write(root / "packages.txt", subprocess.check_output(["pacman", "-Q"]))
    manifest = {"files": files, "favorites": favorites(),
                "previous": read_json(ACTIVE) if ACTIVE.exists() else None}
    if touchpad_groups:
        manifest["touchpad_groups"] = list(touchpad_groups)
    save_json(root / "manifest.json", manifest)
    print("Respaldo:", root, flush=True)
    return root.name


def restore_plan(original, snapshot=None):
    if not ACTIVE.is_file():
        raise RuntimeError("No hay una instalación activa en esta cuenta.")
    active = read_json(ACTIVE)
    # Only follow links from the active installation. A supplied ID is never a path.
    target = snapshot if snapshot is not None else active["original" if original else "latest"]
    files = {}
    seen = set()
    # Additional files may have been introduced after the first release. Resolve
    # each path against the first snapshot that managed it, without rewriting backups.
    while active:
        current = active["latest"]
        if not current or not current.replace("-", "").isdigit() or current in seen:
            raise ValueError("Identificador de copia inválido")
        seen.add(current)
        root = STATE / "snapshots" / current
        manifest = read_json(root / "manifest.json")
        for name, digest in manifest["files"].items():
            if name == store.SETTINGS:
                # Never replace preferences saved by Shelly after first launch.
                path = safe_path(name)
                if path.exists() and path.read_bytes() != store.DEFAULTS:
                    continue
            elif name not in CONFIGS and name != touchpad.FILE and not name.startswith(".local/share/"):
                continue
            safe_path(name)
            saved = root / "home" / name
            if digest and sha256(saved.read_bytes()).hexdigest() != digest:
                raise RuntimeError(f"Copia incompleta: {name}")
            if name == touchpad.FILE:
                # Each group may have been introduced by a different update.
                copies = files.setdefault(name, {})
                if not manifest.get("touchpad_groups"):
                    raise RuntimeError("Faltan los grupos del panel táctil en la copia.")
                for group in manifest["touchpad_groups"]:
                    touchpad.validate_group(tuple(group))
                    copies[tuple(group)] = saved if digest else None
            else:
                files[name] = saved if digest else None
        if current == target:
            return root, files, manifest
        active = manifest["previous"]
    raise ValueError("La copia solicitada no pertenece a la instalación activa.")


def restore_keys(path, saved, keys):
    """Restore only the individual settings owned by a partial update."""
    if not saved and not path.exists():
        return
    for group, key in keys:
        args = ["--group", group, "--key", key]
        value = subprocess.check_output(["kreadconfig6", "--file", str(saved), *args],
                                        text=True).rstrip("\n") if saved else ""
        subprocess.run(["kwriteconfig6", "--file", str(path), *args, value or "--delete"], check=True)


def restore_shortcuts(path, saved):
    from shortcuts import KLIPPER, TERMINAL
    restore_keys(path, saved, KLIPPER | {TERMINAL})


@contextmanager
def restore_keyboard(current, target, recovery, files):
    """Restore the service and the user's bridge together while Plasma is closed."""
    def enable(profile):
        xremap.enable_system(profile["xremap"], legacy=xremap.legacy(profile))

    if current.get("xremap"):
        xremap.remove_system(current["xremap"])
    started = False
    try:
        if target.get("xremap"):
            enable(target)
            started = True
        yield
    except (Exception, KeyboardInterrupt):
        if started:
            xremap.remove_system(target["xremap"])
        if current.get("xremap"):
            enable(current)
        for name in (xremap.FILES | xremap.SHORTCUT_FILES) & files.keys():
            saved = recovery / "home" / name
            if saved.exists():
                write(safe_path(name), saved.read_bytes(), saved.stat().st_mode & 0o777)
            else:
                safe_path(name).unlink(missing_ok=True)
        raise


def restore(original, dry_run, snapshot=None):
    import dialogs
    root, files, manifest = restore_plan(original, snapshot)
    # These updates leave the user's application favorites alone.
    meet_settings = meet.FILES <= files.keys()
    partial = all(n in (battery.LAYOUT, touchpad.FILE, OFFICE_PREVIEW) or battery.owns(n) or tray.owns(n)
                  or n in SEARCH_UI or n in artcraft.SEARCH_FILES or n in xremap.FILES or n in xremap.SHORTCUT_FILES
                  or n in dialogs.FILES or n in meet.FILES or (meet_settings and n == meet.KWINRC)
                  for n in files)
    count = "1 ruta" if len(files) == 1 else f"{len(files)} rutas"
    print(f"Restauración: {root} · {count}" + ("" if partial else " y favoritos globales"))
    current = read_json(ACTIVE)
    target = manifest["previous"] or {}
    old, new = current.get("xremap"), target.get("xremap")
    keyboard = old != new or xremap.legacy(current) != xremap.legacy(target)
    if keyboard:
        required = xremap.LEGACY_FILES if xremap.legacy(current) or xremap.legacy(target) else xremap.FILES
        if old and new:
            required = xremap.FILES
        if not required <= files.keys():
            raise RuntimeError("Faltan las unidades de xremap en la copia.")
        paths = xremap.installed_files(old or new)
        if not old:
            if paths or any(safe_path(name).exists() for name in required):
                raise RuntimeError("Ya existe una configuración de xremap ajena al perfil.")
            xremap.check_available()
        if new:
            xremap.validate(new)
        print("xremap:", "reactivar" if new else "retirar", "el servicio de teclado (sudo).")
    if dry_run:
        return
    for proc in ("plasmashell", "kwin_wayland", "kwin_x11", "kactivitymanage", "kglobalacceld"):
        if subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", proc],
                          stdout=subprocess.DEVNULL).returncode == 0:
            raise RuntimeError("Cierra la sesión gráfica y ejecuta la restauración desde una TTY.")
    # Keep a separate recovery copy of everything about to be overwritten.
    recovery = capture(files, touchpad_groups=files.get(touchpad.FILE, ()))
    with ExitStack() as stack:
        if keyboard:
            stack.enter_context(restore_keyboard(current, target, STATE / "snapshots" / recovery, files))
        if not partial:
            db = stack.enter_context(closing(sqlite3.connect(DATABASE.as_uri() + "?mode=rw", uri=True)))
            stack.enter_context(db)
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM ResourceLink WHERE usedActivity=':global' AND initiatingAgent=?", (AGENT,))
            db.executemany("INSERT INTO ResourceLink (usedActivity, initiatingAgent, targettedResource) "
                           "VALUES (':global', ?, ?)", [(AGENT, item) for item in manifest["favorites"]])
        for name, saved in files.items():
            path = safe_path(name)
            if name == touchpad.FILE:
                touchpad.restore(path, saved)
            elif partial and name in xremap.SHORTCUT_FILES:
                restore_shortcuts(path, saved)
            elif partial and name == meet.KWINRC:
                restore_keys(path, saved, [("Plugins", meet.KEY)])
            elif saved:
                write(path, saved.read_bytes(), saved.stat().st_mode & 0o777)
            else:
                removed = path.exists()
                path.unlink(missing_ok=True)
                if removed and name.startswith(".local/share/"):
                    parent = path.parent
                    while parent != HOME / ".local/share":
                        try:
                            parent.rmdir()
                        except OSError:
                            break
                        parent = parent.parent
        if not partial:
            db.commit()
        if manifest["previous"]:
            save_json(ACTIVE, manifest["previous"])
        else:
            ACTIVE.unlink()
    units = {".local/share/systemd/user/plasma-w11-ksplash.path", dialogs.UNIT, dialogs.WANTS} | xremap.FILES
    if files.keys() & units and shutil.which("systemctl"):
        if subprocess.run(["systemctl", "--user", "daemon-reload"]).returncode:
            print("Recarga las unidades de usuario al iniciar sesión: systemctl --user daemon-reload")
    print("Configuración restaurada. Se conservan los paquetes y las copias de seguridad.")
