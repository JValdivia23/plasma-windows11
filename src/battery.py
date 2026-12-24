"""Enable one battery applet in the existing Plasma 6.8 system tray."""
import json
from pathlib import Path
import time

STOCK = "org.kde.plasma.battery"
DETAILS = "org.plasmaw11.battery"
TRAY = Path(__file__).resolve().parents[1] / "desktop/battery.js"
LAYOUT = ".config/plasma-org.kde.plasma.desktop-appletsrc"


def owns(name):
    return (name.startswith(f".local/share/plasma/plasmoids/{DETAILS}/") or
            name == f".local/share/locale/es/LC_MESSAGES/plasma_applet_{DETAILS}.mo")


def available():
    # These private QML imports belong to Plasma Workspace and PowerDevil.
    root = Path("/usr/lib/qt6/qml/org/kde/plasma")
    if not all((root / name / "qmldir").is_file() for name in (
            "private/battery", "private/batterymonitor", "workspace/dbus")):
        return False
    for supply in Path("/sys/class/power_supply").glob("*"):
        try:
            if ((supply / "type").read_text().strip() == "Battery" and
                    (not (supply / "scope").exists() or (supply / "scope").read_text().strip() != "Device")):
                return True
        except OSError:
            continue  # Hotplugged power supplies may disappear between reads.
    return False


def tray(shell, changes=None, percentage="", *, reset_ready=False):
    code = (f"var changes={json.dumps(changes or {})};var percentageTarget={json.dumps(percentage)};"
            f"var resetReady={json.dumps(reset_ready)};\n"
            + TRAY.read_text())
    return json.loads(shell("evaluateScript", code))


def initial_mode(shell):
    if available():
        state = tray(shell)
        if STOCK in state["extraItems"] and STOCK in state["entries"]:
            return "extended"
    return None


def check(state, mode):
    wanted, other = (DETAILS, STOCK) if mode == "extended" else (STOCK, DETAILS)
    enabled = state["extraItems"]
    if (enabled.count(wanted) != 1 or other in enabled or wanted not in state["entries"]
            or (wanted == DETAILS and not state["entries"][wanted]["ready"])):
        raise RuntimeError("La batería de la bandeja no coincide con el perfil. Revisa ./battery.sh.")


def notify_install(*, updating=False, plugin=DETAILS):
    # Like KPackage::PackageJob, notify the running tray about the user package.
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    bus.emit_signal(None, "/KPackage/Plasma/Applet", "org.kde.plasma.kpackage",
                    "packageUpdated" if updating else "packageInstalled", GLib.Variant("(s)", (plugin,)))
    bus.flush_sync(None)


def write_lists(shell, state, **values):
    changes = {k: {"before": state[k], "after": value} for k, value in values.items() if state[k] != value}
    if changes:
        tray(shell, changes)


def wait_ready(shell, plugin):
    for _ in range(35):
        time.sleep(.2)
        current = tray(shell)
        entry = current["entries"].get(plugin)
        if entry and (plugin == STOCK or entry["ready"]):
            return current
    raise RuntimeError(f"Plasma no pudo iniciar {plugin}. Comprueba la bandeja y la copia de seguridad.")


def configure(shell, mode, *, updating=False):
    wanted, old = (DETAILS, STOCK) if mode == "extended" else (STOCK, DETAILS)
    original = tray(shell)
    if wanted in original["extraItems"] and old not in original["extraItems"]:
        if wanted == DETAILS and updating:
            tray(shell, reset_ready=True)
            notify_install(updating=True)
            original = wait_ready(shell, wanted)
        check(original, mode)
        return
    if old not in original["extraItems"] or old not in original["entries"]:
        raise RuntimeError("Activa primero Energía y batería en la bandeja de Plasma.")
    if wanted == DETAILS:
        notify_install()
    # Stage both briefly. Keep the old icon until the new one has initialized.
    try:
        if wanted not in original["extraItems"]:
            write_lists(shell, original, extraItems=original["extraItems"] + [wanted])
        current = wait_ready(shell, wanted)
        if original["entries"][old]["showPercentage"]:
            tray(shell, percentage=wanted)
        values = {}
        for key in ("shownItems", "hiddenItems", "extraItems"):
            values[key] = [wanted if item == old else item for item in current[key] if item != wanted]
        values["knownItems"] = list(dict.fromkeys(current["knownItems"] + [old, wanted]))
        write_lists(shell, current, **values)
        check(tray(shell), mode)
    except Exception:
        write_lists(shell, tray(shell), **{k: original[k] for k in (
            "extraItems", "knownItems", "shownItems", "hiddenItems")})
        raise
