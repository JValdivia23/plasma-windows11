"""Manage the KDE file chooser service, standalone or as part of a profile."""
import argparse
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from typing import NamedTuple

from backups import ACTIVE, STATE, read_json, safe_path, write


SOURCE = Path(__file__).resolve().parents[1] / "desktop/file-dialogs"
SCRIPT = "plasma-w11-file-dialogs"
SERVICE = SCRIPT + ".service"
TARGET = "plasma-workspace-wayland.target"
UNIT = ".local/share/systemd/user/" + SERVICE
WANTS = f".local/share/systemd/user/{TARGET}.d/{SCRIPT}.conf"
FOLDER = ".local/share/plasma-windows11/file-dialogs"
JS = FOLDER + "/focus.js"
PY = FOLDER + "/focus.py"
FILES = {JS, PY, UNIT, WANTS}


def files():
    return {
        JS: (SOURCE / "focus.js").read_bytes(),
        PY: (SOURCE / "focus.py").read_bytes(),
        UNIT: (SOURCE / SERVICE).read_bytes(),
        WANTS: f"[Unit]\nWants={SERVICE}\n".encode(),
    }


def hashes(data):
    return {name: sha256(data[name]).hexdigest() for name in sorted(FILES)}


def installed():
    return {name: path.read_bytes() for name in FILES if (path := safe_path(name)).exists()}


def run(*args):
    return subprocess.check_output(args, text=True, timeout=20).strip()


def ctl(*args):
    return run("systemctl", "--user", *args)


def loaded():
    return run("qdbus6", "org.kde.KWin", "/Scripting", "isScriptLoaded", SCRIPT) == "true"


def state():
    output = ctl("show", "--all", "-p", "FragmentPath,DropInPaths,ActiveState", SERVICE)
    props = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
    if (props["FragmentPath"] not in ("", str(safe_path(UNIT))) or
            f"/{SERVICE}.d/" in props["DropInPaths"]):
        raise RuntimeError("Ya existe otra unidad o una personalización de " + SERVICE)
    return props


def verify():
    props = state()
    if (props["FragmentPath"] != str(safe_path(UNIT)) or props["ActiveState"] != "active" or
            SERVICE not in ctl("show", "-p", "Wants", "--value", TARGET).split() or not loaded()):
        raise RuntimeError("Comprueba el servicio de usuario y el script de KWin: " + SERVICE)
    print("OK · Selector de archivos de KDE · KWin e inicio automático activos.")


class Plan(NamedTuple):
    previous: dict
    desired: dict
    running: bool
    ready: bool

    def apply(self):
        if not self.ready:
            apply(self.previous, self.desired, self.running)


def plan(enable, managed_hashes=None):
    """Check ownership before staging a profile or stopping a running service."""
    expected = files()
    previous = installed()
    for name, raw in previous.items():
        if raw != expected[name] and sha256(raw).hexdigest() != (managed_hashes or {}).get(name):
            raise RuntimeError("Se conserva una personalización local: " + name)
    props = state()
    running = props["ActiveState"] not in ("inactive", "failed")
    if running and (UNIT not in previous or not props["FragmentPath"]):
        raise RuntimeError("Servicio ajeno: " + SERVICE)
    if not enable:
        return Plan(previous, {}, running, not previous)
    if ctl("show", "-p", "ActiveState", "--value", TARGET) != "active":
        raise RuntimeError("Se requiere una sesión de Plasma en Wayland.")
    script = loaded()
    if script and not running:
        raise RuntimeError("Ya existe otro script de KWin: " + SCRIPT)
    ready = (previous == expected and props["ActiveState"] == "active" and script and
             SERVICE in ctl("show", "-p", "Wants", "--value", TARGET).split())
    return Plan(previous, expected, running, ready)


def replace(name, expected, contents):
    path = safe_path(name)
    if (path.read_bytes() if path.exists() else None) != expected:
        raise RuntimeError("Se conservan las modificaciones locales de " + name)
    if contents is None:
        path.unlink()
    else:
        write(path, contents)


def apply(previous, desired, running):
    changed = []
    starting = False
    try:
        if running:
            ctl("stop", SERVICE)
        for name in sorted(previous.keys() | desired.keys()):
            if previous.get(name) != desired.get(name):
                replace(name, previous.get(name), desired.get(name))
                changed.append(name)
        ctl("daemon-reload")
        if desired:
            if state()["FragmentPath"] != str(safe_path(UNIT)):
                raise RuntimeError("systemd no detecta " + UNIT)
            starting = True
            ctl("start", SERVICE)
            verify()
        else:
            folder = safe_path(JS).parent
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
            print("Integración del selector retirada.")
    except (Exception, KeyboardInterrupt):
        if starting and state()["FragmentPath"] == str(safe_path(UNIT)):
            ctl("stop", SERVICE)
        for name in reversed(changed):
            replace(name, desired.get(name), previous.get(name))
        ctl("daemon-reload")
        if running and state()["FragmentPath"] == str(safe_path(UNIT)):
            ctl("start", SERVICE)
        raise


def configure(args):
    active = read_json(ACTIVE) if ACTIVE.is_file() else {}
    if active.get("file_dialogs") and args.stock:
        raise RuntimeError("El perfil gestiona el selector. --stock solo retira instalaciones independientes.")
    change = plan(not args.stock)
    if args.check:
        if change.previous != change.desired:
            raise RuntimeError("Instalación incompleta.")
        verify()
        return
    if change.ready:
        print("El módulo ya está retirado." if args.stock else "El selector ya está activo.")
        return
    if args.dry_run:
        print("Retirar:" if args.stock else "Instalar:", SERVICE)
        return
    change.apply()


def main():
    parser = argparse.ArgumentParser(prog="./dialogs.sh", description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Comprobar el módulo instalado")
    mode.add_argument("--stock", action="store_true", help="Retirar solo este módulo")
    parser.add_argument("--dry-run", action="store_true", help="Mostrar la operación sin escribir")
    args = parser.parse_args()
    if os.getuid() == 0:
        parser.error("Ejecuta sin sudo.")
    if Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") != Path.home() / ".local/share":
        parser.error("Se requiere XDG_DATA_HOME estándar.")
    if args.dry_run or args.check:
        configure(args)
        return
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE / "operation.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        configure(args)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Error: {error}")
