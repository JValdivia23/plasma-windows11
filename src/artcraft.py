"""Select missing ArtCraft packages without replacing existing user installations."""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import tempfile
from urllib.request import urlopen

from gi.repository import GLib

import artcraft_search as search

PACKAGE = search.LAUNCHER
APP = PACKAGE + ".desktop"
RUNNER = ".local/share/krunner/dbusplugins/plasma-w11-artcraft.desktop"
SERVICE = f".local/share/dbus-1/services/{search.SERVICE}.service"
SCRIPT = ".local/share/plasma-windows11/artcraft_search.py"
SEARCH_FILES = {RUNNER, SERVICE, SCRIPT}
OFFICE = tuple(search.APPS.values())
SANDBOX = {"bwrap": "bubblewrap", "prlimit": "util-linux"}
# Size and SHA-256 from the official Arch builds and each release's SHA256SUMS.txt.
RELEASES = {
    "artcraft-launcher": ("0.21.2", {
        "x86_64": (18113700, "df2ba49b9af4c0f8be4dc946936c027bf1d0405dbfd2749416a273cdca0caf0e"),
        "aarch64": (17388749, "02119dd44a956f21d570d4b787e8d42791970f392348f4be6584242246b8a7a0"),
    }),
    "wordcraft": ("0.22.0", {
        "x86_64": (124214409, "2c7434ec6899ba0e0606add1ffa529bbdf0338a23e1ee6efb15add414762c78f"),
        "aarch64": (120272143, "8384a4f833eac153c469ee86920778ad05efc148f0830f44129760e78350a0f8"),
    }),
    "gridcraft": ("0.20.0", {
        "x86_64": (46498287, "08622ad815deaa6559b8d0db7b8dc5d014544daf944fb1a9d03af79aa73d597d"),
        "aarch64": (44880263, "7f1878423f2b246f3de04a24b329b3643b800eca3b88499a27873c4f5286495b"),
    }),
    "deckcraft": ("0.20.0", {
        "x86_64": (82523071, "7ea716982332429fb721644b8ecc724b111569c5ea6de54c193941b100250178"),
        "aarch64": (80736896, "6f8e28b5abcf561fa4f6ea2c33b28a9e06c7df8575dcaa1366a92f6705c85c7f"),
    }),
}


@dataclass(frozen=True)
class Release:
    slug: str
    version: str
    arch: str
    size: int
    digest: str

    @property
    def filename(self):
        return f"{self.slug}-{self.version}-linux-{self.arch}.pkg.tar.zst"

    def download(self, folder):
        repo = "craft-launcher" if self.slug == "artcraft-launcher" else self.slug
        url = f"https://github.com/storytold/{repo}/releases/download/v{self.version}/{self.filename}"
        target = Path(folder) / self.filename
        digest = hashlib.sha256()
        remaining = self.size
        print(f"Descargando {self.filename}…", flush=True)
        with urlopen(url, timeout=90) as response, target.open("xb") as out:
            while remaining:
                chunk = response.read(min(1024 * 1024, remaining))
                if not chunk:
                    break
                out.write(chunk)
                digest.update(chunk)
                remaining -= len(chunk)
            if remaining or response.read(1) or digest.hexdigest() != self.digest:
                raise RuntimeError(f"Tamaño o SHA-256 incorrecto para {self.filename}. Descarga descartada.")
        return target


def release(slug):
    version, builds = RELEASES[slug]
    arch = platform.machine()
    if arch not in builds:
        opt = "--no-artcraft-launcher" if slug == "artcraft-launcher" else "--no-artcraft-apps"
        raise RuntimeError(f"{slug} no está disponible para {arch}. Usa {opt}.")
    return Release(slug, version, arch, *builds[arch])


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


def select_launcher(missing):
    """Prefer an existing launcher or a configured repository."""
    if installed():
        return None
    if shutil.which("artcraft-launcher"):
        raise RuntimeError(f"Ya existe artcraft-launcher sin {APP}. Revisa la instalación "
                           "o usa --no-artcraft-launcher.")
    for package in (PACKAGE, "artcraft-launcher", "artcraft-launcher-bin"):
        if subprocess.run(["pacman", "-Si", package], capture_output=True).returncode == 0:
            missing.append(package)
            return None
    return release("artcraft-launcher")


def executable(tool):
    return os.access(f"/usr/bin/{tool}", os.X_OK)


def preview_requirements(name):
    return [tool for tool in (name.lower() + "-cli", *SANDBOX) if not executable(tool)]


def select(missing, *, apps=True):
    launcher = select_launcher(missing)
    downloads = [launcher] if launcher else []
    if apps:
        for name in OFFICE:
            slug = name.lower()
            app_id = "ai.storyteller." + slug
            if search.desktop(app_id):
                continue
            if (shutil.which(slug) or shutil.which(slug + "-cli") or
                    any((Path(d) / "applications" / (app_id + ".desktop")).is_file()
                        for d in (GLib.get_user_data_dir(), *GLib.get_system_data_dirs()))):
                raise RuntimeError(f"Ya hay archivos de {name} sin un acceso válido. "
                                   "Revisa la instalación o usa --no-artcraft-apps.")
            downloads.append(release(slug))
    return downloads


def install_releases(downloads):
    """Verify every file before starting a single pacman transaction."""
    with tempfile.TemporaryDirectory(prefix="plasma-w11-artcraft-") as folder:
        packages = [str(item.download(folder)) for item in downloads]
        subprocess.run(["sudo", "pacman", "-U", "--needed", *packages], check=True)
    for item in downloads:
        if item.slug != "artcraft-launcher" and (
                not search.desktop("ai.storyteller." + item.slug) or not executable(item.slug + "-cli")):
            raise RuntimeError(f"Falta el acceso o el conversor de {item.slug} tras la instalación.")
