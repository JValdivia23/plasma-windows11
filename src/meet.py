"""Files shared by the Huawei installer, verifier and snapshot restore."""
from pathlib import Path
import shlex

SCRIPT = "meet-window"
KEY = SCRIPT + "Enabled"
KWINRC = ".config/kwinrc"
BUS = "org.local.MeetWindow"
SERVICE = f".local/share/dbus-1/services/{BUS}.service"
PACKAGE = ".local/share/kwin/scripts/" + SCRIPT
SOURCE = Path(__file__).resolve().parents[1] / "desktop" / SCRIPT
PARTS = ("metadata.json", "contents/code/main.js", "source.py")
FILES = {f"{PACKAGE}/{part}" for part in PARTS} | {SERVICE}


def user_files(home):
    helper = str(home / PACKAGE / "source.py")
    if any(c in helper for c in "\r\n\\"):
        raise ValueError("Ruta de usuario incompatible con el servicio D-Bus de Meet.")
    service = f"[D-BUS Service]\nName={BUS}\nExec=/usr/bin/python -IB {shlex.quote(helper)}\n"
    return {SERVICE: service.encode(), **{f"{PACKAGE}/{part}": (SOURCE / part).read_bytes() for part in PARTS}}


def matches_installation(home, data, safe_path):
    """Adopt the standalone build only as a complete, byte-identical package."""
    for name in FILES:
        path = safe_path(name)
        if not path.is_file() or path.read_bytes() != data[name]:
            return False
    root = home / PACKAGE
    allowed = {root / part for part in PARTS} | {root / "contents", root / "contents/code"}
    return set(root.rglob("*")) == allowed


def remove_empty_dirs(home):
    root = home / PACKAGE
    for directory in (root / "contents/code", root / "contents", root):
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
