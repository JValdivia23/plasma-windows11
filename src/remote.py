"""Opt-in SSH/SFTP over Tailscale and shared KDE desktop over that SSH connection."""
import argparse
import base64
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import subprocess
import sys

from backups import read_json, safe_path, save_json, write
import xremap

SOURCE = Path(__file__).resolve().parents[1] / "desktop/remote"
STATE = ".local/state/plasma-windows11/remote.json"
KDE = "app-org.kde.krdpserver.service"
APP_DEFAULTS = Path("/usr/lib/systemd/user/app-.service.d/10-defaults.conf")
DROP = f".local/share/systemd/user/{KDE}.d/plasma-w11-loopback.conf"
SOCKET = "plasma-w11-support.socket"
SERVICE = "plasma-w11-support@.service"
SYSTEM = Path("/etc/systemd/system")
CONFIG = Path("/etc/plasma-w11-support.conf")
KEY = Path("/etc/plasma-w11-support.pub")
HOST = Path("/etc/ssh/ssh_host_ed25519_key.pub")
DEVICE = "sys-subsystem-net-devices-tailscale0.device"
RANGE = ipaddress.ip_network("100.64.0.0/10")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def output(*args):
    return subprocess.check_output(args, text=True, timeout=12).strip()


def run(*args):
    subprocess.run(args, check=True)


def service(name, action, user=False):
    return subprocess.run(["systemctl", *(["--user"] if user else []), action, "--quiet", name],
                          timeout=10).returncode == 0


def public_key(text):
    fields = text.strip().split(maxsplit=2)
    require("\n" not in text.strip() and len(fields) >= 2 and fields[0] == "ssh-ed25519",
            "Usa una sola llave pública Ed25519 (.pub).")
    blob = base64.b64decode(fields[1], validate=True)
    require(len(blob) == 51 and blob.startswith(b"\0\0\0\x0bssh-ed25519\0\0\0\x20"),
            "Llave pública Ed25519 inválida.")
    return "ssh-ed25519 " + base64.b64encode(blob).decode()


def address(value):
    ip = ipaddress.IPv4Address(value)
    require(ip in RANGE, "Se requiere una dirección IPv4 de Tailscale.")
    return str(ip)


def pair(status, peer, user, key):
    local = status.get("Self") or {}
    require(status.get("BackendState") == "Running" and local.get("Online") and local.get("UserID"),
            "Inicia sesión en Tailscale en este equipo.")
    matches = [p for p in (status.get("Peer") or {}).values() if p.get("HostName") == peer]
    require(len(matches) == 1 and matches[0].get("Online") and matches[0].get("UserID") == local["UserID"],
            "Se requiere un único equipo de soporte en línea de la misma cuenta de Tailscale.")

    def ipv4(node):
        ips = [ip for ip in node["TailscaleIPs"] if ":" not in ip]
        require(len(ips) == 1, "Falta IPv4 de Tailscale.")
        return address(ips[0])

    return {"user": user, "server": ipv4(local), "peer": ipv4(matches[0]), "key": public_key(key)}


def files(settings):
    user, key = settings["user"], public_key(settings["key"])
    server, peer = address(settings["server"]), address(settings["peer"])
    require(re.fullmatch("[a-z_][a-z0-9_.-]*", user) and user != "root" and server != peer,
            "Revisa el usuario y el equipo de soporte.")
    config = (SOURCE / "sshd.conf").read_text().replace("@USER@", user).replace("@PEER@", peer)
    listener = (SOURCE / SOCKET).read_text().replace("@ADDRESS@", server)
    return {
        CONFIG: config.encode(), KEY: f'from="{peer}",restrict,pty,port-forwarding {key}\n'.encode(),
        SYSTEM / SERVICE: (SOURCE / SERVICE).read_bytes(), SYSTEM / SOCKET: listener.encode(),
    }


def check_files(data, existing):
    for path, content in data.items():
        xremap.check_path(path)
        require((path.is_file() and path.read_bytes() == content) if existing else not path.exists(),
                "Se conserva el archivo existente o modificado: " + str(path))
    path = safe_path(DROP)
    require((path.is_file() and path.read_bytes() == (SOURCE / "loopback.conf").read_bytes())
            if existing else not path.exists(), "Revisa el ajuste local de KRDP.")


def check_krdp_unit(props, existing):
    """Keep systemd's packaged app lifecycle settings; reject other overrides."""
    fields = dict(line.split("=", 1) for line in props.splitlines() if "=" in line)
    require(fields.get("FragmentPath") == f"/usr/lib/systemd/user/{KDE}" and "DropInPaths" in fields,
            "Revisa la unidad de KRDP.")
    paths = fields["DropInPaths"].split()
    if str(APP_DEFAULTS) in paths:
        xremap.check_path(APP_DEFAULTS)
        directives = [line.strip() for line in APP_DEFAULTS.read_text().splitlines()
                      if line.strip() and not line.lstrip().startswith(("#", ";"))]
        require(directives == ["[Unit]", "PartOf=graphical-session.target", "[Service]", "TimeoutStopSec=10s"],
                "Revisa los ajustes de systemd para aplicaciones gráficas.")
        paths.remove(str(APP_DEFAULTS))
    require(paths == ([str(safe_path(DROP))] if existing else []), "Revisa los ajustes locales de KRDP.")


def preflight(existing, *, allow_blocked=False):
    for name in (SOCKET, SERVICE):
        # systemctl show needs an instance, even when inspecting a template.
        unit = name.replace("@.", "@check.")
        props = output("systemctl", "show", "-p", "FragmentPath,DropInPaths", unit).splitlines()
        expected = str(SYSTEM / name) if existing else ""
        require("FragmentPath=" + expected in props and "DropInPaths=" in props,
                "Otra unidad o configuración local: " + name)
    props = output("systemctl", "--user", "show", "-p", "FragmentPath,DropInPaths", KDE)
    check_krdp_unit(props, existing)
    if not existing:
        for name, user in ((KDE, True), (SOCKET, False)):
            require(not service(name, "is-active", user) and not service(name, "is-enabled", user),
                    "Ya hay un servidor configurado: " + name)
        require(not listening(3389) and not listening(2222), "Los puertos 2222 y 3389 deben estar libres.")
        help_text = output("krdpserver", "--help")
        require("--address" in help_text and "--mode" in help_text and "SharedAccess" in help_text,
                "Se requiere KRDP con --address y --mode SharedAccess.")
    require(service(DEVICE, "is-active") and service("tailscaled", "is-enabled"),
            "Activa tailscaled al arrancar y conecta tailscale0.")
    prefs = json.loads(output("tailscale", "debug", "prefs"))
    require(prefs.get("RunSSH") is False, "Desactiva el servidor SSH integrado de Tailscale.")
    if prefs.get("ShieldsUp") is not False:
        require(allow_blocked and prefs.get("ShieldsUp") is True, "Tailscale bloquea las conexiones entrantes.")
        print("Tailscale bloquea las conexiones entrantes. Revisa la política de acceso antes de permitirlas.")
    require(not any(service(n, "is-active") or service(n, "is-enabled") for n in ("sshd.service", "sshd.socket")),
            "Hay otro servidor SSH. Revísalo por separado.")


def listening(port):
    return [line.split()[3] for line in output("ss", "-H", "-ltn", "sport", "=", f":{port}").splitlines()]


def verify(settings, *, desktop):
    preflight(True, allow_blocked=not desktop)
    require(service(SOCKET, "is-enabled") and service(SOCKET, "is-active"), "Socket SSH inactivo.")
    require(listening(2222) == [settings["server"] + "%tailscale0:2222"],
            "Comprueba la dirección y la interfaz del socket SSH.")
    require(not listening(22), "Se detectó otro servidor en el puerto 22.")
    command = output("systemctl", "--user", "show", "--value", "-p", "ExecStart", KDE)
    expected = (SOURCE / "loopback.conf").read_text().split("ExecStart=")[-1].strip()
    require("argv[]=" + expected + " ;" in command, "KRDP no está limitado a la interfaz local.")
    print("OK · SSH y SFTP privados · KRDP limitado a 127.0.0.1")
    if desktop:
        require(service(KDE, "is-enabled", True) and service(KDE, "is-active", True) and
                listening(3389) == ["127.0.0.1:3389"], "Activa KRDP y su inicio automático en Preferencias del sistema.")
        require(output("kreadconfig6", "--file", "krdpserverrc", "--group", "General", "--key",
                       "SystemUserEnabled", "--default", "false").lower() == "false" and
                output("kreadconfig6", "--file", "krdpserverrc", "--group", "General", "--key", "Users"),
                "Configura un usuario exclusivo para KRDP y desactiva la contraseña del sistema.")
        print("OK · Escritorio compartido · inicio al entrar en Plasma")


def install(settings, data):
    run("sudo", "-v")
    if not HOST.exists():
        run("sudo", "systemctl", "start", "sshdgenkeys.service")
    require(HOST.is_file(), "Falta la llave de host Ed25519.")
    added = []
    drop_installed = False
    try:
        for path, raw in data.items():
            xremap.install_file(path, raw)
            added.append(path)
        run("sudo", "/usr/bin/sshd", "-t", "-f", str(CONFIG))
        write(safe_path(DROP), (SOURCE / "loopback.conf").read_bytes())
        drop_installed = True
        run("systemctl", "--user", "daemon-reload")
        run("sudo", "systemctl", "daemon-reload")
        run("sudo", "systemctl", "enable", "--now", SOCKET)
        verify(settings, desktop=False)
        save_json(safe_path(STATE), settings)
    except (Exception, KeyboardInterrupt):
        if SYSTEM / SOCKET in added:
            run("sudo", "systemctl", "disable", "--now", SOCKET)
        for path in reversed(added):
            if path.read_bytes() == data[path]:
                run("sudo", "rm", "--", str(path))
        if drop_installed and safe_path(DROP).is_file() and safe_path(DROP).read_bytes() == (SOURCE / "loopback.conf").read_bytes():
            safe_path(DROP).unlink()
        run("sudo", "systemctl", "daemon-reload")
        run("systemctl", "--user", "daemon-reload")
        raise


def remove(data):
    run("sudo", "systemctl", "disable", "--now", SOCKET)
    run("systemctl", "--user", "disable", "--now", KDE)
    require(not listening(3389) and not listening(2222), "Hay un servidor en uso. Se conserva el límite local.")
    check_files(data, True)
    run("sudo", "rm", "--", *map(str, data))
    safe_path(DROP).unlink()
    run("systemctl", "--user", "daemon-reload")
    run("sudo", "systemctl", "daemon-reload")
    safe_path(STATE).unlink()
    print("Soporte retirado. Se conservan Tailscale, las credenciales de KDE y los paquetes.")


def desktop(alias, user):
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", alias) and
            re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", user), "Alias o usuario no válido.")
    require(shutil.which("xfreerdp3"), "Instala freerdp en este equipo.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    # Read the public certificate fingerprint over the pinned SSH channel.
    # The remote cat exits on EOF when the viewer closes. No detached tunnel.
    command = ('openssl x509 -in "$HOME/.local/share/krdpserver/krdp.crt" '
               '-noout -fingerprint -sha256 && cat >/dev/null')
    ssh = ["ssh", "-T", "-S", "none", "-oStrictHostKeyChecking=yes", "-oExitOnForwardFailure=yes",
           "-L", f"127.0.0.1:{port}:127.0.0.1:3389", alias, command]
    with subprocess.Popen(ssh, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as tunnel:
        try:
            line = tunnel.stdout.readline().strip()
            match = re.fullmatch(r"sha256 fingerprint=((?:[A-F0-9]{2}:){31}[A-F0-9]{2})", line, re.I)
            require(match and tunnel.poll() is None, "No se pudo verificar el certificado de KRDP por SSH.")
            fingerprint = match[1].replace(":", "").lower()
            # Never offer to trust an unrecognized self-signed certificate.
            run("xfreerdp3", f"/v:127.0.0.1:{port}", f"/u:{user}", f"/cert:deny,fingerprint:sha256:{fingerprint}",
                "/from-stdin:force", "/size:85%", "+smart-sizing", "-clipboard", "/audio-mode:2",
                "/t:Soporte · Plasma", "/log-level:ERROR")
        finally:
            tunnel.stdin.close()
            try:
                tunnel.wait(timeout=3)
            except subprocess.TimeoutExpired:
                tunnel.terminate()


def configure(args):
    state = safe_path(STATE)
    user = pwd.getpwuid(os.getuid()).pw_name
    previous = read_json(state) if state.exists() else None
    if args.stock or args.check:
        if not previous and args.stock:
            print("Sin instalación que retirar.")
            return
        require(previous and previous["user"] == user, "Falta la instalación en esta cuenta.")
        data = files(previous)
        check_files(data, True)
        if args.check:
            verify(previous, desktop=True)
        elif not args.dry_run:
            require(not os.getenv("SSH_CONNECTION"), "Retira el soporte desde la sesión local de Plasma.")
            remove(data)
        else:
            print("Retirar el socket privado y desactivar KRDP.")
        return
    require(args.key.stat().st_size < 4096, "Usa el archivo .pub.")
    settings = pair(json.loads(output("tailscale", "status", "--json")), args.peer, user, args.key.read_text())
    require(previous is None or previous == settings, "El emparejamiento cambió. Revisa el anterior antes de retirarlo.")
    data = files(settings)
    check_files(data, previous is not None)
    if previous:
        verify(settings, desktop=False)
        return
    preflight(False, allow_blocked=True)
    print("Un equipo de Tailscale · SSH/SFTP por llave · escritorio por túnel · sin SSH local ni público")
    if not args.dry_run:
        install(settings, data)
        print("Activa el escritorio compartido y su inicio automático en Preferencias del sistema.")


def main():
    parser = argparse.ArgumentParser(prog="./remote.sh", description="Soporte privado para Plasma")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--peer", help="nombre del equipo de soporte en Tailscale")
    mode.add_argument("--check", action="store_true", help="verificar SSH y KRDP")
    mode.add_argument("--stock", action="store_true", help="desactivar y retirar el soporte")
    mode.add_argument("--desktop", help="abrir el escritorio desde el cliente usando el alias SSH")
    parser.add_argument("--key", type=Path, help="llave pública Ed25519 del cliente")
    parser.add_argument("--rdp-user", help="usuario de KRDP (predeterminado: soporte)")
    parser.add_argument("--dry-run", action="store_true", help="simular sin escribir")
    args = parser.parse_args()
    if os.getuid() == 0 or bool(args.peer) != bool(args.key) or (not args.desktop and args.rdp_user):
        parser.error("Ejecuta sin sudo. Combina --peer con --key y --rdp-user con --desktop.")
    if args.desktop:
        if args.dry_run:
            parser.error("No combines --desktop y --dry-run.")
        return desktop(args.desktop, args.rdp_user or "soporte")
    with open(__file__, "rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        configure(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Error: {error}")
