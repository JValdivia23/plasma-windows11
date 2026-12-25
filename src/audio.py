"""Optional per-user PipeWire client, independent of desktop profile snapshots."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import NamedTuple

from backups import safe_path, write


TEMPLATES = Path(__file__).resolve().parents[1] / "desktop/audio"
VOICE = "plasma_w11_voice"
CAPTURE = VOICE + ".capture"
SERVICE = "plasma-w11-voice.service"
TARGET = "graphical-session.target"
UNIT = ".local/share/systemd/user/" + SERVICE
WANTS = f".local/share/systemd/user/{TARGET}.d/plasma-w11-voice.conf"
CONFIG = ".local/share/plasma-windows11/voice.conf"
PLUGINS = {"noise-suppression-for-voice": "librnnoise_ladspa.so", "swh-plugins": "fast_lookahead_limiter_1913.so"}
LABELS = {"es": "Voz clara (RNNoise)", "en": "Clear Voice (RNNoise)"}
GAINS = (0, 3, 6, 9, 12)
LOCALE = os.getenv("LC_ALL") or os.getenv("LC_MESSAGES") or os.getenv("LANG", "")
LANG = "es" if LOCALE.startswith("es") else "en"


def tr(es, en):
    return es if LANG == "es" else en


class Settings(NamedTuple):
    source: str
    gain: int
    lang: str


def valid_name(name):
    return bool(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_.:+-]*", name or "") and
                name not in (VOICE, CAPTURE) and not name.endswith(".monitor"))


def files(settings):
    source, gain, lang = settings
    if not valid_name(source) or gain not in GAINS or lang not in LABELS:
        raise ValueError(tr("Ajustes de audio inválidos.", "Invalid audio settings."))
    header = f"# plasma-w11-voice v1 {source} {gain} {lang}\n"
    template = (TEMPLATES / "voice.conf").read_text()
    graph = template.replace("@SOURCE@", source).replace("@GAIN@", str(gain)).replace("@LABEL@", LABELS[lang])
    return {CONFIG: (header + graph).encode(), UNIT: (TEMPLATES / SERVICE).read_bytes(),
            WANTS: f"[Unit]\nWants={SERVICE}\n".encode()}


def installed():
    previous = {}
    for name in (CONFIG, UNIT, WANTS):
        path = safe_path(name)
        if path.exists():
            previous[name] = path.read_bytes()
    if not previous:
        return None, previous
    # Only manage byte-for-byte copies, including after an interrupted install.
    settings = None
    if CONFIG in previous:
        match = re.match(rb"# plasma-w11-voice v1 ([\w.:+-]+) (\d{1,2}) (es|en)\n", previous[CONFIG])
        if not match:
            raise RuntimeError(tr("Configuración ajena: ", "Unrecognized configuration: ") + CONFIG)
        settings = Settings(match[1].decode(), int(match[2]), match[3].decode())
    expected = files(settings or Settings("unused", 6, LANG))
    for name, raw in previous.items():
        if expected[name] != raw:
            raise RuntimeError(tr("Se conservan los cambios locales: ", "Keeping local changes: ") + name)
    return settings, previous


def systemctl(*args):
    return subprocess.check_output(["systemctl", "--user", *args], text=True, timeout=15).strip()


def unit_state():
    output = systemctl("show", "--all", "-p", "FragmentPath,DropInPaths,ActiveState,MainPID", SERVICE)
    props = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
    if (props["FragmentPath"] not in ("", str(safe_path(UNIT))) or
            f"/{SERVICE}.d/" in props.get("DropInPaths", "")):
        raise RuntimeError(tr("Otra unidad o ajustes locales: ", "Conflicting unit or overrides: ") + SERVICE)
    return props


def graph():
    return json.loads(subprocess.check_output(["pw-dump"], timeout=5))


def nodes(objects):
    return {o["id"]: o["info"]["props"] for o in objects if o["type"] == "PipeWire:Interface:Node"}


def default_source(objects):
    for obj in objects:
        if obj.get("props", {}).get("metadata.name") == "default":
            for entry in obj.get("metadata") or []:
                if entry["key"] == "default.audio.source" and entry["subject"] == 0:
                    return (entry.get("value") or {}).get("name")
    return None


def microphones(objects):
    devices = {o["id"] for o in objects if o["type"] == "PipeWire:Interface:Device"
               and o["info"]["props"].get("device.api") in ("alsa", "bluez5")}
    result = {}
    sources = nodes(objects).values()
    names = [p.get("node.name") for p in sources]
    for props in sources:
        name = props.get("node.name")
        if (props.get("media.class") == "Audio/Source" and props.get("device.id") in devices
                and not props.get("node.virtual") and not props.get("node.link-group")
                and valid_name(name) and names.count(name) == 1):
            result[name] = props.get("node.description", "")
    return result


def linked(objects, source, pid):
    """Match the service's own two nodes and the actual incoming links, even at idle."""
    clients = {o["id"] for o in objects if o["type"] == "PipeWire:Interface:Client"
               and o["info"]["props"].get("pipewire.sec.pid") == pid}
    props = nodes(objects)
    ids = {}
    for name in (source, CAPTURE, VOICE):
        matches = [key for key, p in props.items() if p.get("node.name") == name]
        if len(matches) != 1:
            return False
        ids[name] = matches[0]
    capture, voice = props[ids[CAPTURE]], props[ids[VOICE]]
    links = [o["info"] for o in objects if o["type"] == "PipeWire:Interface:Link"
             and o["info"]["input-node-id"] == ids[CAPTURE]]
    return (capture.get("client.id") in clients and voice.get("client.id") in clients
            and capture.get("target.object") == source and capture.get("node.passive") is True
            and voice.get("media.class") == "Audio/Source" and voice.get("node.virtual") is True
            and bool(links) and all(link["output-node-id"] == ids[source] and
                                    link["state"] in ("paused", "active") for link in links))


def verify(settings, *, wait=False):
    state = unit_state()
    if (state["FragmentPath"] != str(safe_path(UNIT)) or state["ActiveState"] != "active" or
            SERVICE not in systemctl("show", "-p", "Wants", "--value", TARGET).split()):
        raise RuntimeError(tr("Servicio o inicio automático inactivo: ", "Service or autostart inactive: ") + SERVICE)
    until = time.monotonic() + (5 if wait else 0)
    while True:
        objects = graph()
        if settings.source in microphones(objects) and linked(objects, settings.source, int(state["MainPID"])):
            status = next(o["info"]["state"] for o in objects if o["type"] == "PipeWire:Interface:Node"
                          and o["info"]["props"].get("node.name") == VOICE)
            print(f"OK · {SERVICE} · {VOICE}: {status}")
            return
        if time.monotonic() >= until:
            raise RuntimeError(tr("Revisa el micrófono y los enlaces: ", "Check the microphone and links: ") +
                               f"{settings.source} → {VOICE}. journalctl --user -u {SERVICE} -n 20")
        time.sleep(0.1)


def apply(previous, settings, active):
    desired = files(settings) if settings else {}
    if desired == previous and active:
        try:
            verify(settings)
            return
        except RuntimeError:
            # A client can outlive a lost PipeWire connection. Rebuild its links.
            pass
    changed = []
    starting = False
    try:
        if active:
            systemctl("stop", SERVICE)
        for name in (CONFIG, UNIT, WANTS):
            if desired.get(name) == previous.get(name):
                continue
            path = safe_path(name)
            if (path.read_bytes() if path.exists() else None) != previous.get(name):
                raise RuntimeError(tr("El archivo cambió: ", "File changed: ") + name)
            if name in desired:
                write(path, desired[name])
            else:
                path.unlink()
            changed.append(name)
        systemctl("daemon-reload")
        if settings:
            if unit_state()["FragmentPath"] != str(safe_path(UNIT)):
                raise RuntimeError(tr("systemd no detecta ", "systemd cannot find ") + UNIT)
            starting = True
            systemctl("start", SERVICE)
            verify(settings, wait=True)
    except (Exception, KeyboardInterrupt):
        try:
            if starting and unit_state()["FragmentPath"] == str(safe_path(UNIT)):
                systemctl("stop", SERVICE)
        finally:
            for name in reversed(changed):
                path = safe_path(name)
                if (path.read_bytes() if path.exists() else None) != desired.get(name):
                    raise RuntimeError(tr("El archivo cambió: ", "File changed: ") + name)
                if name in previous:
                    write(path, previous[name])
                else:
                    path.unlink()
            systemctl("daemon-reload")
            if active and unit_state()["FragmentPath"] == str(safe_path(UNIT)):
                systemctl("start", SERVICE)
        raise


def configure(args):
    if args.list:
        objects = graph()
        selected = default_source(objects)
        available = microphones(objects)
        if not available:
            raise RuntimeError(tr("No se detectó un micrófono físico.", "No physical microphone detected."))
        for name, desc in available.items():
            print("*" if name == selected else "-", name, "·", desc)
        return
    old, previous = installed()
    if args.stock and not previous:
        print(tr("Audio sin cambios.", "Audio unchanged."))
        return
    state = unit_state()
    active = state["ActiveState"] not in ("inactive", "failed")
    if active and (UNIT not in previous or not state["FragmentPath"]):
        raise RuntimeError(tr("Servicio ajeno: ", "Unmanaged service: ") + SERVICE)
    if args.stock:
        print(tr("Retirar solo ", "Remove only ") + SERVICE)
        if not args.dry_run:
            apply(previous, None, active)
        return
    if args.check and not old:
        raise RuntimeError(tr("Filtro sin instalar.", "Filter not installed."))
    missing = [pkg for pkg, so in PLUGINS.items() if not (Path("/usr/lib/ladspa") / so).is_file()]
    if missing:
        raise RuntimeError(tr("Faltan paquetes: ", "Missing packages: ") + "sudo pacman -S --needed " + " ".join(missing))
    for unit in (TARGET, "pipewire.service", "wireplumber.service"):
        if systemctl("show", "-p", "ActiveState", "--value", unit) != "active":
            raise RuntimeError(tr("Se requiere una sesión activa: ", "Active session required: ") + unit)
    objects = graph()
    if not active and any(p.get("node.name") in (VOICE, CAPTURE) for p in nodes(objects).values()):
        raise RuntimeError(tr("Ya existe otro filtro: ", "Another filter already exists: ") + VOICE)
    source = args.source if args.source is not None else (old.source if old else default_source(objects))
    if source not in microphones(objects):
        raise RuntimeError(tr("Elige un micrófono físico", "Choose a physical microphone") +
                           ": ./audio.sh --list; ./audio.sh --source NAME")
    gain = args.gain_db if args.gain_db is not None else (old.gain if old else 6)
    settings = Settings(source, gain, args.lang or (old.lang if old else LANG))
    print(f"{source} → {LABELS[settings.lang]} · +{gain} dB · {tr('límite', 'limit')} −2 dBFS")
    if args.check:
        if previous != files(settings):
            raise RuntimeError(tr("Instalación incompleta.", "Incomplete installation."))
        verify(settings)
    elif not args.dry_run:
        apply(previous, settings, active)
        print(tr("Selecciona este micrófono en la aplicación de llamadas.",
                 "Select this microphone in your calling app."))


def main():
    parser = argparse.ArgumentParser(prog="./audio.sh", description=tr(
        "Micrófono opcional de PipeWire para videollamadas.", "Optional PipeWire microphone for video calls."))
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--list", action="store_true", help=tr("micrófonos físicos (* predeterminado)",
                                                              "physical microphones (* default)"))
    modes.add_argument("--check", action="store_true", help=tr("verificar el filtro", "verify the filter"))
    modes.add_argument("--stock", action="store_true", help=tr("retirar el filtro", "remove the filter"))
    parser.add_argument("--dry-run", action="store_true", help=tr("simular sin escribir", "preview without writing"))
    parser.add_argument("--source", metavar="NAME", help=tr("nombre de --list", "name from --list"))
    parser.add_argument("--gain-db", type=int, choices=GAINS, help=tr("ganancia inicial: 6", "initial gain: 6"))
    parser.add_argument("--lang", choices=LABELS, help=tr("idioma del micrófono", "microphone label language"))
    args = parser.parse_args()
    if (args.check or args.list or args.stock) and any(v is not None for v in (args.source, args.gain_db, args.lang)):
        parser.error(tr("Separa consulta o retirada de los ajustes.", "Use settings separately from list/check/remove."))
    if os.getuid() == 0:
        parser.error(tr("Ejecuta sin sudo.", "Run without sudo."))
    with open(__file__, "rb") as script:
        fcntl.flock(script, fcntl.LOCK_EX | fcntl.LOCK_NB)
        configure(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Error: {error}")
