"""Physical keyboard remapping. Clipboard access stays in the user's Plasma session."""
import hashlib
import io
import os
from pathlib import Path
import platform
import pwd
import re
import subprocess
import tempfile
import time
from urllib.request import urlopen
import zipfile


SOURCE = Path(__file__).resolve().parents[1] / "desktop/xremap"
RULES = SOURCE / "clipboard.toml"
SERVICE = "plasma-w11-xremap.service"
BRIDGE = "plasma-w11-xremap-bridge.service"
PASTE = "plasma-w11-terminal-paste.service"
PASTE_SCRIPT = "plasma-w11-terminal-paste"
TARGET = "plasma-workspace-wayland.target"
USER_UNIT = ".local/share/systemd/user/" + BRIDGE
PASTE_UNIT = ".local/share/systemd/user/" + PASTE
HELPER = ".local/share/plasma-windows11/paste"
WANTS = f".local/share/systemd/user/{TARGET}.d/plasma-w11-xremap.conf"
LEGACY_FILES = {USER_UNIT, WANTS}
FILES = LEGACY_FILES | {PASTE_UNIT, HELPER + ".py", HELPER + ".js"}
SHORTCUT_FILES = {".config/kglobalshortcutsrc", ".local/state/kglobalshortcutsstaterc"}
PACKAGES = ("python-pywayland", "plasma-wayland-protocols", "pkgconf", "wl-clipboard")
SYSTEM_UNIT = Path("/etc/systemd/system") / SERVICE
SYSTEM_RULES = Path("/etc/plasma-w11-xremap.toml")
SOCKET = Path("/run/xremap") / str(os.getuid()) / "xremap.sock"
VERSION = "0.15.21"
PACKAGED = Path("/usr/bin/xremap")
STANDALONE = Path("/usr/local/lib") / f"plasma-w11-xremap-{VERSION}"
RELEASE = f"https://github.com/xremap/xremap/releases/download/v{VERSION}/"
# Upstream full variant: archive size, SHA-256 of the ZIP and of the executable.
DOWNLOADS = {
    "x86_64": (3242154, "7b583c3fa9293aff5175dc7e25bd066fe49820e5164aef57d334114dcc3137f6",
               "1a9ada9b8ea9c4e1e6c147574ca717228317c7fa8aa05211d6d33ee6ecee023d"),
    "aarch64": (3046294, "467560178d53635c68240a19710cf9058466881b36ae15d48d230ff5faba3758",
                "4887d69efe3baf250240a2aa4c56952a49cb7b87e4ccceeb45a5d9fc5e73541c"),
}


def unit(template, binary):
    # Never interpolate arbitrary paths from active.json or a snapshot in a unit.
    if binary not in (str(PACKAGED), str(STANDALONE)):
        raise ValueError("Ruta de xremap no admitida.")
    text = (SOURCE / template).read_text()
    return text.replace("@BINARY@", binary).replace("@UID@", str(os.getuid())).encode()


def user_files(binary):
    return {USER_UNIT: unit("bridge.service", binary), WANTS: f"[Unit]\nWants={BRIDGE}\n".encode(),
            PASTE_UNIT: (SOURCE / "paste.service").read_bytes(),
            HELPER + ".py": (SOURCE / "paste.py").read_bytes(),
            HELPER + ".js": (SOURCE / "paste.js").read_bytes()}


def legacy(profile):
    return bool(profile.get("xremap")) and PASTE_UNIT not in profile["managed"]


def system_files(binary, *, legacy=False):
    rules = RULES.read_bytes()
    if legacy:
        # Reproduce the exact v1 file for pre-image-paste snapshots.
        rules = rules.replace(b"Ctrl-Alt-Shift-Insert", b"Ctrl-Shift-v")
        if hashlib.sha256(rules).hexdigest() != "9b1c086067f34c70f77343ec60b00855c6a01f47b497ac779792f0260866c4da":
            raise RuntimeError("No se pudieron reconstruir las reglas anteriores de xremap.")
    return {SYSTEM_RULES: rules, SYSTEM_UNIT: unit("keyboard.service", binary)}


def check_path(path):
    if path.resolve() != path or path.is_symlink():
        raise RuntimeError(f"Ruta de sistema ajena o insegura: {path}")
    for directory in path.parents:
        if directory.exists():
            info = directory.stat()
            if info.st_uid != 0 or info.st_mode & 0o022:
                raise RuntimeError(f"Carpeta de sistema insegura: {directory}")
    if path.exists():
        info = path.stat()
        if not path.is_file() or info.st_uid != 0 or info.st_mode & 0o022:
            raise RuntimeError(f"Ruta de sistema ajena o insegura: {path}")


def check_unit(path, *, user=False):
    """Do not start or stop another unit that shadows the profile's file."""
    cmd = ["systemctl", *(["--user"] if user else []), "show", "-p", "FragmentPath,DropInPaths", path.name]
    output = subprocess.check_output(cmd, text=True, timeout=10)
    props = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
    if props.get("FragmentPath") not in ("", str(path)) or f"/{path.name}.d/" in props.get("DropInPaths", ""):
        raise RuntimeError(f"Hay otra unidad o ajustes locales para {path.name}. Se conservan intactos.")


def installed_files(binary):
    paths = set()
    check_unit(SYSTEM_UNIT)
    for path, content in system_files(binary).items():
        check_path(path)
        if path.exists():
            raw = path.read_bytes()
            if raw != content and not (path == SYSTEM_RULES and raw == system_files(binary, legacy=True)[path]):
                raise RuntimeError(f"Otro perfil o cambios locales en {path}. Se conserva intacto.")
            paths.add(path)
    return paths


def download(arch):
    size, checksum, executable = DOWNLOADS[arch]
    name = f"xremap-linux-{arch}-full.zip"
    with urlopen(RELEASE + name, timeout=60) as response:
        data = response.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != checksum:
        raise RuntimeError(f"Tamaño o SHA-256 incorrecto para {name}. Descarga descartada.")
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        raw = package.read("xremap")
    if hashlib.sha256(raw).hexdigest() != executable:
        raise RuntimeError("SHA-256 incorrecto para el ejecutable xremap.")
    return raw


def install_file(path, content, mode="0644", *, replacing=None):
    check_path(path)
    if path.exists() and (replacing is None or path.read_bytes() != replacing):
        raise RuntimeError(f"Ya existe {path}. No se sustituirá.")
    with tempfile.TemporaryDirectory(prefix="plasma-w11-xremap-") as folder:
        source = Path(folder) / path.name
        source.write_bytes(content)
        subprocess.run(["sudo", "install", "-D", "-o", "root", "-g", "root", "-m", mode,
                        str(source), str(path)], check=True)
    check_path(path)
    if path.read_bytes() != content:
        raise RuntimeError(f"No se pudo verificar {path}.")


def validate(binary):
    path = Path(binary)
    check_path(path)
    if path == STANDALONE:
        expected = DOWNLOADS.get(platform.machine())
        if not expected or hashlib.sha256(path.read_bytes()).hexdigest() != expected[2]:
            raise RuntimeError(f"El ejecutable {path} ha cambiado.")
    elif path != PACKAGED:
        raise ValueError("Ruta de xremap no admitida.")
    desktops = subprocess.check_output([binary, "--list-desktops"], text=True, timeout=5)
    if not {"kde", "socket"} <= set(re.findall("[a-z]+", desktops.lower())):
        raise RuntimeError("Se necesita xremap full con KDE y Socket. Revisa /usr/bin/xremap.")
    subprocess.run([binary, "--validate-config", str(RULES)], check=True, timeout=5,
                   stdout=subprocess.DEVNULL)


def active(service, *, user=False):
    return subprocess.run(["systemctl", *(["--user"] if user else []), "is-active", "--quiet", service],
                          timeout=10).returncode == 0


def check_available():
    if (active("xremap.service") or active("xremap.service", user=True)
            or active(SERVICE) or active(BRIDGE, user=True) or active(PASTE, user=True) or SOCKET.parent.exists()
            or subprocess.run(["pgrep", "-x", "xremap"], capture_output=True).returncode == 0):
        raise RuntimeError("Ya hay otra instancia de xremap. Se conserva intacta.")
    # DynamicUser would silently reuse a pre-existing static account.
    try:
        pwd.getpwnam("pw11-xremap")
    except KeyError:
        return
    raise RuntimeError("La cuenta pw11-xremap ya existe. No se le darán permisos de teclado.")


def select(choice, previous, keys):
    """Read-only preflight. Enable by default unless the user opted out."""
    if choice is False and not previous:
        return None
    check_unit(Path.home() / USER_UNIT, user=True)
    check_unit(Path.home() / PASTE_UNIT, user=True)
    if choice is False:
        installed_files(previous)
        print("xremap: quitar los atajos Win+C y Win+V y el servicio del perfil (sudo).")
        return None
    keys.check_clipboard()
    if not active(TARGET, user=True):
        raise RuntimeError(f"xremap requiere {TARGET} activo.")
    if not previous:
        check_available()
    binary = previous or str(PACKAGED if PACKAGED.exists() else STANDALONE)
    if installed_files(binary) and not previous:
        raise RuntimeError("Ya existe una configuración de sistema de xremap ajena al perfil.")
    check_path(Path(binary))
    print("xremap: Win+C · copiar, Win+V · pegar, incluidas capturas en la terminal.")
    print("Se libera Win+V de Klipper. Servicio de teclado aislado (sudo) y puente KDE. Omitir: --no-xremap.")
    if Path(binary).exists():
        validate(binary)
    elif binary == str(STANDALONE) and platform.machine() in DOWNLOADS:
        print(f"xremap full {VERSION} · se descargará y verificará (SHA-256) antes de instalarlo en {binary}")
    else:
        raise RuntimeError("Falta xremap full para esta arquitectura. Instálalo o usa --no-xremap.")
    return binary


def install_dependency(binary):
    if binary != str(STANDALONE):
        raise ValueError("Destino de xremap no admitido.")
    install_file(STANDALONE, download(platform.machine()), "0755")
    validate(binary)


def remove_system(binary):
    paths = installed_files(binary)
    if SYSTEM_UNIT in paths:
        subprocess.run(["sudo", "systemctl", "disable", "--now", SERVICE], check=True)
    if paths:
        subprocess.run(["sudo", "rm", "--", *map(str, sorted(paths))], check=True)
        subprocess.run(["sudo", "systemctl", "daemon-reload"], check=True)


def enable_system(binary, *, legacy=False):
    files = system_files(binary, legacy=legacy)
    validate(binary)
    existing = installed_files(binary)
    old_rules = SYSTEM_RULES.read_bytes() if SYSTEM_RULES in existing else None
    migrate = old_rules is not None and old_rules != files[SYSTEM_RULES]
    if not migrate and existing == files.keys() and active(SERVICE) and enabled():
        return
    try:
        for path, content in files.items():
            if path not in existing:
                install_file(path, content)
        if migrate:
            expected = system_files(binary, legacy=not legacy)[SYSTEM_RULES]
            install_file(SYSTEM_RULES, files[SYSTEM_RULES], replacing=expected)
        subprocess.run(["sudo", "systemctl", "daemon-reload"], check=True)
        subprocess.run(["sudo", "systemctl", "enable", "--now", SERVICE], check=True)
        if migrate:
            subprocess.run(["sudo", "systemctl", "restart", SERVICE], check=True)
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt):
        if not existing:
            remove_system(binary)
        elif migrate and SYSTEM_RULES.read_bytes() == files[SYSTEM_RULES]:
            install_file(SYSTEM_RULES, old_rules, replacing=files[SYSTEM_RULES])
            subprocess.run(["sudo", "systemctl", "restart", SERVICE], check=True)
        raise


def enabled():
    return subprocess.run(["systemctl", "is-enabled", "--quiet", SERVICE], timeout=10).returncode == 0


def ready():
    if (SOCKET.is_symlink() or not SOCKET.is_socket() or SOCKET.stat().st_uid != os.getuid()
            or not active(BRIDGE, user=True) or not active(PASTE, user=True) or not active(SERVICE)):
        return False
    # The bridge owns the socket; a live process alone does not prove that
    # the separate service account can connect to it.
    try:
        uid = pwd.getpwnam("pw11-xremap").pw_uid
    except KeyError:
        return False
    acl = subprocess.check_output(["getfacl", "-cpn", "--", str(SOCKET)], text=True, timeout=5)
    return set(acl.split()) == {"user::rw-", f"user:{uid}:rw-", "mask::rw-", "group::---", "other::---"}


def verify(binary):
    validate(binary)
    check_unit(Path.home() / USER_UNIT, user=True)
    check_unit(Path.home() / PASTE_UNIT, user=True)
    if (installed_files(binary) != system_files(binary).keys() or SYSTEM_RULES.read_bytes() != RULES.read_bytes()
            or not enabled() or not ready()):
        raise RuntimeError(f"Comprueba {SERVICE} y systemctl --user status {BRIDGE}.")
    print("xremap · Win+C y Win+V · servicio de teclado, puente KDE y pegado de capturas activos")


def disable(binary):
    # Obtain authorization before removing the user's unit or changing active.json.
    remove_system(binary)
    if (Path.home() / USER_UNIT).exists() or active(BRIDGE, user=True):
        subprocess.run(["systemctl", "--user", "stop", BRIDGE], check=True)


def configure(previous, binary):
    if not binary:
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        return
    enable_system(binary)
    try:
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "--user", "restart", BRIDGE], check=True)
        for _ in range(40):
            if ready():
                return
            time.sleep(0.1)
        raise RuntimeError(f"Revisa el teclado y los permisos del puente: journalctl -u {SERVICE} "
                           f"y journalctl --user -u {BRIDGE}.")
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt):
        if not previous:
            subprocess.run(["systemctl", "--user", "stop", BRIDGE])
            remove_system(binary)
        raise
