"""Install only the ArtCraft manager. The apps and their desktop files belong to ArtCraft."""
import hashlib
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
from urllib.request import urlopen

PACKAGE = "ai.storyteller.artcraft-launcher"
APP = PACKAGE + ".desktop"
VERSION = "0.21.1"
RELEASE = f"https://github.com/storytold/craft-launcher/releases/download/v{VERSION}/"
# Official Arch packages from the release's SHA256SUMS.txt, pinned per architecture.
PACKAGES = {
    "x86_64": (17886123, "36efb7823ae6c45c9dfc897369de69bb204a3b120124e2036b431fa2509ec25e"),
    "aarch64": (17161682, "d4b6cc901431b9a11b8da9c30c50966a0ab0176e8cda5eb0c8edd5d3630bcc11"),
}


def installed():
    from gi.repository import GioUnix, GLib

    # Respect XDG precedence, including user installations and exported Flatpaks.
    # Re-read the actual file after pacman; GIO's app index may still be cached.
    for folder in (GLib.get_user_data_dir(), *GLib.get_system_data_dirs()):
        path = Path(folder) / "applications" / APP
        if not path.exists():
            continue
        try:
            entry = GioUnix.DesktopAppInfo.new_from_filename(str(path))
        except TypeError:  # Invalid desktop file or missing Exec/TryExec.
            entry = None
        if entry and not entry.get_is_hidden() and entry.should_show():
            return True
        raise RuntimeError(f"Revisa el acceso oculto o incompleto de ArtCraft: {path}. "
                           "Para conservarlo sin anclarlo, usa --no-artcraft-launcher.")
    return False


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
