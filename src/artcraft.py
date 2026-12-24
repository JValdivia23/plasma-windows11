"""Install only the ArtCraft manager. The apps and their desktop files belong to ArtCraft."""
import hashlib
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import tempfile
from urllib.request import urlopen

import artcraft_search as search

PACKAGE = search.LAUNCHER
APP = PACKAGE + ".desktop"
RUNNER = ".local/share/krunner/dbusplugins/plasma-w11-artcraft.desktop"
SERVICE = f".local/share/dbus-1/services/{search.SERVICE}.service"
SCRIPT = ".local/share/plasma-windows11/artcraft_search.py"
SEARCH_FILES = {RUNNER, SERVICE, SCRIPT}
VERSION = "0.21.1"
RELEASE = f"https://github.com/storytold/craft-launcher/releases/download/v{VERSION}/"
# Official Arch packages from the release's SHA256SUMS.txt, pinned per architecture.
PACKAGES = {
    "x86_64": (17886123, "36efb7823ae6c45c9dfc897369de69bb204a3b120124e2036b431fa2509ec25e"),
    "aarch64": (17161682, "d4b6cc901431b9a11b8da9c30c50966a0ab0176e8cda5eb0c8edd5d3630bcc11"),
}


def installed():
    return search.desktop(PACKAGE, strict=True) is not None


def search_files(home):
    script = shlex.quote(str(home / SCRIPT))
    service = f"[D-BUS Service]\nName={search.SERVICE}\nExec=/usr/bin/python3 -IB {script}\n"
    return {RUNNER: (Path(__file__).resolve().parents[1] / "desktop" / Path(RUNNER).name).read_bytes(),
            SERVICE: service.encode(), SCRIPT: Path(search.__file__).read_bytes()}


def verify_search():
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    for alias in search.APPS:
        try:
            result = bus.call_sync(search.SERVICE, "/runner", search.INTERFACE, "Match",
                                   GLib.Variant("(s)", (alias,)), GLib.VariantType("(a(sssida{sv}))"),
                                   Gio.DBusCallFlags.NONE, 5000, None)
        except GLib.Error as error:
            raise RuntimeError(f"No responde la búsqueda de ArtCraft: {error}") from error
        expected = [alias] if search.offer(alias) else []
        if [row[0] for row in result.unpack()[0]] != expected:
            raise RuntimeError(f"Revisa el resultado de ArtCraft para {alias}.")


def select(missing):
    """Prefer existing packages and repositories. Return the release arch only as a fallback."""
    if installed():
        return None
    if shutil.which("artcraft-launcher"):
        raise RuntimeError(f"Ya existe artcraft-launcher sin {APP}. Revisa la instalación "
                           "o usa --no-artcraft-launcher.")
    for package in (PACKAGE, "artcraft-launcher", "artcraft-launcher-bin"):
        if subprocess.run(["pacman", "-Si", package], capture_output=True).returncode == 0:
            missing.append(package)
            return None
    arch = platform.machine()
    if arch not in PACKAGES:
        raise RuntimeError(f"ArtCraft Launcher no está disponible para {arch}. Usa --no-artcraft-launcher.")
    return arch


def install_release(arch):
    """Verify the pinned download before asking pacman to install a local package."""
    size, digest = PACKAGES[arch]
    name = f"artcraft-launcher-{VERSION}-linux-{arch}.pkg.tar.zst"
    with urlopen(RELEASE + name, timeout=60) as response:
        data = response.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError(f"Tamaño o SHA-256 incorrecto para {name}. Descarga descartada.")
    with tempfile.TemporaryDirectory(prefix="plasma-w11-artcraft-") as folder:
        package = Path(folder) / name
        package.write_bytes(data)
        subprocess.run(["sudo", "pacman", "-U", "--needed", str(package)], check=True)
