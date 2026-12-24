"""KDE 6.8 global themes and adaptive wallpaper packages, installed per user."""
import hashlib
import json
from pathlib import Path
import re
from urllib.request import urlopen

from backups import HOME, safe_path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
MODES = ("light", "dark")
WALLPAPERS = {"sky": "PlasmaW11Sky", "bloom": "PlasmaW11Bloom"}
BLOOM_URL = ("https://raw.githubusercontent.com/YohakuSama/Windows-11-KDE-Theme/"
             "7346ccb71523d27f2166623589d8a82e250d5c6b/native-assets/core/wallpapers/Windows-modern/")
BLOOM_SHA256 = {
    "light": "a37491a5e479e191cfe547b484426037455ce8aacff7ab15f91925330c24864f",
    "dark": "d54262032574b15ccf541e40fa13475ffb39d8682c19383e917f3ed5e8bbca71",
}


def package(mode):
    return f"org.plasmaw11.{mode}.desktop"


def scheme(mode):
    return "WindowsModern" + mode.title()


def decoration(mode):
    return f"__aurorae__svg__windows-modern-{mode}-aurorae"


def current_mode(look_and_feel, colors):
    # KDE owns the choice, including automatic switches between day and night.
    for mode in MODES:
        if look_and_feel == package(mode):
            return mode
    return "dark" if colors == scheme("dark") else "light"


def adaptive_wallpaper(settings, names):
    image = settings.get("Image", "").rstrip("/")
    if settings.get("DynamicMode") == "0":
        for name in names:
            if image == wallpaper_uri(name).rstrip("/"):
                return name
    raise RuntimeError("Selecciona un fondo del perfil y el modo de color del sistema.")


def wallpaper_uri(name):
    return (HOME / ".local/share/wallpapers" / WALLPAPERS[name]).as_uri() + "/"


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def bloom_image(mode, relative, download, bloom_dir):
    # Never bundle Microsoft artwork in the repository. Verify the local copy
    # before reuse; verification and dry runs do not use the network.
    local = safe_path(f".local/share/wallpapers/{WALLPAPERS['bloom']}/{relative}")
    if local.is_file() and local.stat().st_size <= 2_000_000:
        data = local.read_bytes()
        if hashlib.sha256(data).hexdigest() == BLOOM_SHA256[mode]:
            return data
    if bloom_dir:
        with (bloom_dir / (mode + ".jpg")).open("rb") as image:
            data = image.read(2_000_001)
    elif download:
        try:
            with urlopen(BLOOM_URL + relative, timeout=30) as response:
                data = response.read(2_000_001)
        except OSError as error:
            raise RuntimeError(f"No se pudo descargar Bloom {mode}: {error}. "
                               "Usa --bloom-dir con las imágenes locales o --wallpaper sky.") from error
    else:
        raise RuntimeError(f"Falta Bloom {mode} o se ha modificado: {local}")
    if hashlib.sha256(data).hexdigest() != BLOOM_SHA256[mode]:
        raise RuntimeError(f"Bloom {mode} no coincide con la versión verificada.")
    return data


def previews(data, dark, shelly=False):
    """Render the user's chosen background and a small, anonymous desktop preview."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf as G

    loader = G.PixbufLoader.new()
    loader.write(data)
    loader.close()
    source = loader.get_pixbuf()
    if not source:
        raise ValueError("No se pudo leer la imagen de fondo.")
    # Center-crop a copy, preserving the wallpaper itself at full resolution.
    h = source.get_height()
    w = round(h * 1.6)
    screen = source.new_subpixbuf((source.get_width() - w) // 2, 0, w, h).scale_simple(
        1280, 800, G.InterpType.BILINEAR)

    def rectangle(x, y, width, height, color):
        screen.new_subpixbuf(x, y, width, height).fill(color)

    def icon(file, x, y, size):
        image = G.Pixbuf.new_from_file_at_scale(str(ASSETS / file), size, size, False)
        image.composite(screen, x, y, size, size, x, y, 1, 1, G.InterpType.BILINEAR, 255)

    panel = 0x202331FF if dark else 0xE6EFFBFF
    surface = 0x232329FF if dark else 0xFAFAFDFF
    side = 0x303139FF if dark else 0xE8EBF1FF
    dim = 0x999FAAFF if dark else 0x69717EFF
    accent = 0x52BCFFFF if dark else 0x0067C0FF
    rectangle(0, 750, 1280, 50, panel)
    icon("start.svg", 544, 759, 32)
    rectangle(601, 771, 22, 15, dim)
    rectangle(608, 765, 22, 15, surface)
    icon("files.svg", 650, 757, 36)
    icon("store.svg" if shelly else "icons/PlasmaW11/apps/preferences-system.svg", 704, 758, 34)
    rectangle(659, 793, 18, 4, accent)
    for i in range(3):
        rectangle(1098 + i * 23, 770, 12, 10, dim)
    for y in (765, 779):
        rectangle(1184, y, 63, 6, dim)
    # A lightweight file window: enough detail to distinguish the two palettes
    # at Quick Settings thumbnail size, without capturing any user information.
    rectangle(144, 180, 492, 316, side)
    rectangle(140, 184, 500, 308, side)
    rectangle(273, 184, 363, 308, surface)
    rectangle(281, 192, 248, 24, side)
    for i in range(3):
        rectangle(561 + i * 26, 201, 11, 4, dim)
    for i in range(6):
        rectangle(158, 245 + 37 * i, 14, 12, accent if not i else dim)
        rectangle(181, 248 + 37 * i, 65 if i % 2 else 48, 6, dim)
    for i, folder in enumerate(("user-desktop", "folder-documents", "folder-download",
                                "folder-music", "folder-pictures", "folder-videos")):
        x, y = 304 + 116 * (i % 3), 253 + 112 * (i // 3)
        icon(f"icons/PlasmaW11/places/{folder}.svg", x, y, 69)
        rectangle(x + 9, y + 77, 51, 5, dim)
    thumb = screen.scale_simple(640, 400, G.InterpType.HYPER)
    return {"preview.png": thumb.save_to_bufferv("png", [], [])[1],
            "fullscreenpreview.jpg": screen.save_to_bufferv("jpeg", ["quality"], ["90"])[1]}


def resources(wallpaper, *, splash, download=False, keep_bloom=False, dry_run=False, bloom_dir=None, shelly=False):
    if wallpaper not in WALLPAPERS:
        raise ValueError("Fondo desconocido: " + str(wallpaper))
    if not re.fullmatch(r"[\w .+-]+", splash):
        raise ValueError("Identificador de pantalla de bienvenida desconocido.")
    result = {}
    for name, folder in WALLPAPERS.items():
        if name == "bloom" and wallpaper != name and not keep_bloom:
            continue
        base = f"wallpapers/{folder}/"
        bloom = name == "bloom"
        result[base + "metadata.json"] = json_bytes({
            "KPackageStructure": "Wallpaper/Images",
            "KPlugin": {"Id": folder, "Name": "Windows 11 Bloom" if bloom else "Windows Modern Sky",
                        "Authors": [{"Name": "Microsoft" if bloom else "Ace Visuals Co / Mahmoud Ramadan"}]},
            "X-KDE-PlasmaImageWallpaper-AccentColor": {"Light": "#0067C0", "Dark": "#4CC2FF"},
        })
        for mode in MODES:
            dark = mode == "dark"
            relative = "contents/" + ("images_dark/" if dark else "images/")
            relative += "3840x2400.jpg" if bloom else "2560x1440.png"
            if bloom:
                image = b"" if dry_run else bloom_image(mode, relative, download, bloom_dir)
            else:
                image = (ASSETS / ("sky-dark.png" if dark else "sky.png")).read_bytes()
            result[base + relative] = image
            if name != wallpaper:
                continue
            prefix = f"plasma/look-and-feel/{package(mode)}/"
            result[prefix + "metadata.json"] = json_bytes({
                "KPackageStructure": "Plasma/LookAndFeel",
                "KPlugin": {
                    "Id": package(mode), "Name": "Windows 11 " + mode.title(),
                    "Name[es]": "Windows 11 " + ("oscuro" if dark else "claro"),
                    "Description": "Windows 11 style for Plasma. Keeps the current panel and shortcuts.",
                    "Description[es]": "Estilo Windows 11 para Plasma. Conserva el panel y los atajos.",
                    "License": "GPL-3.0-only", "Version": "1.0",
                },
                "X-Plasma-API-Minimum-Version": "6.0",
            })
            result[prefix + "contents/defaults"] = (
                f"[kdeglobals][General]\nColorScheme={scheme(mode)}\n\n"
                "[kdeglobals][Icons]\nTheme=PlasmaW11\n\n"
                "[plasmarc][Theme]\nname=default\n\n"
                # Plasma 6.8 inherits Breeze's splash even for packages without QML.
                f"[ksplashrc][KSplash]\nTheme={splash}\n\n"
                f"[Wallpaper]\nImage={folder}\n\n"
                "[kwinrc][org.kde.kdecoration2]\nlibrary=org.kde.kwin.aurorae\n"
                f"theme={decoration(mode)}\n"
            ).encode()
            files = ({"preview.png": b"", "fullscreenpreview.jpg": b""}
                     if dry_run else previews(image, dark, shelly))
            for filename, contents in files.items():
                result[prefix + "contents/previews/" + filename] = contents
    return result
