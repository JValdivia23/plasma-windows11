"""Optional, per-user Nautilus icon layer. Never mount a drive or run a Windows program."""
import argparse
import fcntl
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import struct
import sys

from backups import read_json, safe_path, save_json, write

REPO = Path(__file__).resolve().parents[1]
THEME = REPO / "assets/icons/PlasmaW11"
ROOT = ".local/share/plasma-w11-icons/"
INDEX = ROOT + "PlasmaW11/index.theme"
MANIFEST = ROOT + "manifest.json"
EXTENSION = ".local/share/nautilus-python/extensions/plasma-w11-icons.py"

# RT_GROUP_ICON resource IDs (not zero-based Explorer icon indices).
SYSTEM = {
    "imageres.dll.mun": {
        3: ("inode-directory", "folder"), 25: ("network-workgroup",), 32: ("drive-harddisk",),
        54: ("user-trash-full",), 55: ("user-trash",), 108: ("folder-music",),
        112: ("folder-documents",), 113: ("folder-pictures",), 183: ("user-desktop",),
        184: ("folder-download", "folder-downloads"), 189: ("folder-videos",), 1024: ("starred",),
    },
    "shell32.dll.mun": {259: ("user-home",), 16752: ("document-open-recent",)},
}
OFFICE = {
    "WORDICON.EXE": ("wordcraft", {
        201: "application-msword",
        215: "application-vnd.openxmlformats-officedocument.wordprocessingml.document",
        217: "application-vnd.ms-word.document.macroEnabled.12",
    }),
    "XLICONS.EXE": ("gridcraft", {
        288: "application-vnd.ms-excel",
        258: "application-vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        290: "application-vnd.ms-excel.sheet.macroEnabled.12",
    }),
    "PPTICO.EXE": ("deckcraft", {
        1317: "application-vnd.ms-powerpoint",
        1318: "application-vnd.openxmlformats-officedocument.presentationml.presentation",
        1319: "application-vnd.ms-powerpoint.presentation.macroEnabled.12",
    }),
}


def frames(group, icons):
    """Decode individual ICO frames, preferring true color at each native size."""
    from PIL import Image

    reserved, kind, count = struct.unpack_from("<HHH", group)
    if reserved or kind != 1 or not 0 < count <= (len(group) - 6) // 14:
        raise ValueError("Grupo de iconos inválido")
    best = {}
    for i in range(count):
        entry = group[6 + i * 14:20 + i * 14]
        width, height, _, _, _, depth, length, resource = struct.unpack("<BBBBHHIH", entry)
        size = width or 256
        if width != height or size < 16 or resource not in icons or depth <= best.get(size, (-1,))[0]:
            continue
        raw = icons[resource]
        if length != len(raw):
            raise ValueError("Recurso de icono incompleto")
        ico = struct.pack("<HHH", 0, 1, 1) + entry[:12] + struct.pack("<I", 22) + raw
        with Image.open(BytesIO(ico), formats=("ICO",)) as image:
            if image.size != (size, size):
                continue
            png = BytesIO()
            image.convert("RGBA").save(png, "PNG")
            best[size] = depth, png.getvalue()
    if not best:
        raise ValueError("Icono sin imágenes utilizables")
    return {size: data for size, (_, data) in best.items()}


def extract(path, groups):
    import pefile

    # ntfs3 can serve a file read-only even when mmap on that file fails.
    try:
        resource_file = pefile.PE(data=path.read_bytes(), fast_load=True)
    except pefile.PEFormatError as error:
        raise ValueError("Formato de recursos incompatible: " + path.name) from error
    with resource_file as pe:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        if not hasattr(pe, "DIRECTORY_ENTRY_RESOURCE"):
            raise ValueError("Faltan recursos: " + path.name)
        types = {item.id: item for item in pe.DIRECTORY_ENTRY_RESOURCE.entries}

        def records(kind):
            return {item.id: item.directory.entries[0].data.struct for item in types[kind].directory.entries}

        def raw(item):
            return pe.get_data(item.OffsetToData, item.Size)

        images = {key: raw(item) for key, item in records(3).items()}
        entries = records(14)
        if not groups.keys() <= entries.keys():
            raise ValueError("Versión de recursos incompatible: " + path.name)
        for key, names in groups.items():
            for size, data in frames(raw(entries[key]), images).items():
                for name in names:
                    yield f"explorer/{size}/{name}.png", data


def programs(windows):
    roots = [windows / folder for folder in ("Program Files", "Program Files (x86)")]
    office = [root / "Microsoft Office" / subdir for root in roots for subdir in ("root/Office16", "Office16")]
    drive = [path for root in roots for path in (root / "Google/Drive File Stream").glob("*/GoogleDriveFS.exe")
             if re.fullmatch(r"\d+(?:\.\d+)*", path.parent.name)]
    newest = max(drive, default=None, key=lambda path: tuple(map(int, path.parent.name.split("."))))
    return office, newest


def payload(windows):
    icons = {}
    folders, drive = ([], None)
    if windows:
        folders, drive = programs(windows)
        for filename, groups in SYSTEM.items():
            icons.update(extract(windows / "Windows/SystemResources" / filename, groups))
        if drive:
            icons.update(extract(drive, {1: ("plasma-w11-google-drive",)}))
    for filename, (app, names) in OFFICE.items():
        source = next((folder / filename for folder in folders if (folder / filename).is_file()), None)
        if source:
            icons.update(extract(source, {key: (name,) for key, name in names.items()}))
        else:
            svg = (THEME / "apps" / f"ai.storyteller.{app}.svg").read_bytes()
            for name in names.values():
                icons[f"explorer/scalable/{name}.svg"] = svg

    # GTK uses the first index.theme on its search path, then merges the
    # directories with the regular PlasmaW11 theme (including apps and places).
    directories = sorted({name.rsplit("/", 1)[0] for name in icons})
    index = (THEME / "index.theme").read_text().replace("Directories=", "Directories=" + ",".join(directories) + ",")
    for directory in directories:
        size = directory.split("/")[-1]
        props = ("Size=48\nType=Scalable\nMinSize=16\nMaxSize=256" if size == "scalable"
                 else f"Size={size}\nType=Fixed")
        index += f"\n[{directory}]\n{props}\n"
    files = {ROOT + "PlasmaW11/" + name: raw for name, raw in icons.items()}
    files[INDEX] = index.encode()
    files[EXTENSION] = (REPO / "desktop/icons/extension.py").read_bytes()
    return files


def digests(files):
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def installed():
    manifest = safe_path(MANIFEST)
    if not manifest.exists():
        return {}
    expected = read_json(manifest)
    if not isinstance(expected, dict) or not {INDEX, EXTENSION} <= expected.keys():
        raise ValueError("Inventario de iconos inválido")
    previous = {}
    for name, digest in expected.items():
        if name not in (INDEX, EXTENSION) and not name.startswith(ROOT + "PlasmaW11/explorer/"):
            raise ValueError("Ruta de icono ajena al módulo")
        raw = safe_path(name).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise RuntimeError("Se conserva la edición local: " + name)
        previous[name] = raw
    return previous


def apply(previous, desired, dry_run):
    changes = sorted(name for name in previous.keys() | desired.keys() if previous.get(name) != desired.get(name))
    for name in changes:
        if name not in previous and safe_path(name).exists():
            raise RuntimeError("Ya existe un archivo ajeno: " + name)
    if not changes or dry_run:
        print("Cambios:", len(changes))
        return
    done = []
    try:
        for name in changes:
            path = safe_path(name)
            if (path.read_bytes() if path.exists() else None) != previous.get(name):
                raise RuntimeError("El archivo cambió: " + name)
            if name in desired:
                write(path, desired[name])
            else:
                path.unlink()
            done.append(name)
        if desired:
            save_json(safe_path(MANIFEST), digests(desired))
        else:
            safe_path(MANIFEST).unlink()
    except (Exception, KeyboardInterrupt):
        for name in reversed(done):
            path = safe_path(name)
            if name in previous:
                write(path, previous[name])
            else:
                path.unlink(missing_ok=True)
        raise
    print("Vuelve a abrir Nautilus al terminar las transferencias.")


def main():
    parser = argparse.ArgumentParser(prog="./icons.sh", description="Iconos de documentos y lugares para Nautilus")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--windows", type=Path, help="raíz de Windows ya montada en solo lectura")
    mode.add_argument("--check", action="store_true", help="verificar la instalación local")
    mode.add_argument("--stock", action="store_true", help="retirar solo este módulo")
    parser.add_argument("--dry-run", action="store_true", help="simular sin escribir")
    args = parser.parse_args()
    if os.getuid() == 0:
        parser.error("Ejecuta sin sudo.")
    with open(__file__, "rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = installed()
        if args.stock:
            apply(previous, {}, args.dry_run)
            return
        if not safe_path(".local/share/icons/PlasmaW11/index.theme").is_file():
            parser.error("Instala primero el tema PlasmaW11.")
        if not Path("/usr/lib/nautilus/extensions-4/libnautilus-python.so").is_file():
            parser.error("Instala nautilus-python.")
        import gi
        gi.require_version("Nautilus", "4.1")
        gi.require_version("Gtk", "4.0")
        if args.check:
            if not previous:
                parser.error("Iconos sin instalar.")
            if previous[EXTENSION] != (REPO / "desktop/icons/extension.py").read_bytes():
                parser.error("Actualiza la extensión con ./icons.sh")
            print("OK ·", len(previous) - 2, "archivos de iconos verificados")
            return
        if previous and not args.windows:
            # Updating the extension must not discard a local import.
            desired = dict(previous)
            desired[EXTENSION] = (REPO / "desktop/icons/extension.py").read_bytes()
        else:
            desired = payload(args.windows)
        print("Nautilus ·", len(desired) - 2, "archivos de iconos")
        apply(previous, desired, args.dry_run)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, ImportError, struct.error, KeyError) as error:
        sys.exit(f"Error: {error}")
