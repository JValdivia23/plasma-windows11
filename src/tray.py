"""Group Plasma 6.8's native tray delegates. Preserve its per-item settings."""
import time

import battery

ID = "org.plasmaw11.tray"
FOLDER = "plasma/plasmoids/" + ID
CATALOG = "locale/es/LC_MESSAGES/plasma_applet_" + ID + ".mo"


def owns(name):
    return name.startswith(".local/share/" + FOLDER + "/") or name == ".local/share/" + CATALOG


def ready(state, compact):
    if not compact:
        return ID not in state["extraItems"] and ID not in state["entries"]
    return state["extraItems"].count(ID) == 1 and state["entries"].get(ID, {}).get("ready", False)


def check(state, compact):
    if not ready(state, compact):
        raise RuntimeError("Comprueba la bandeja con ./tray.sh o recupera la vista de KDE con ./tray.sh --stock.")


def switch(shell, compact, *, updating=False):
    current = battery.tray(shell)
    if ready(current, compact) and not (compact and updating):
        return
    # Disabling the helper drops its QML bindings. No changes to the tray's
    # shown/hidden lists, battery, other applets or their stored settings.
    if ID in current["extraItems"]:
        battery.write_lists(shell, current, extraItems=[n for n in current["extraItems"] if n != ID])
        current = wait(shell, False)
    if not compact:
        check(current, False)
        return
    battery.notify_install(plugin=ID, updating=updating)
    current = battery.tray(shell)
    try:
        if ID not in current["extraItems"]:
            battery.write_lists(shell, current, extraItems=current["extraItems"] + [ID])
        wait(shell, True)
    except Exception:
        current = battery.tray(shell)
        if ID in current["extraItems"]:
            battery.write_lists(shell, current, extraItems=[n for n in current["extraItems"] if n != ID])
        raise


def wait(shell, compact):
    for _ in range(35):
        time.sleep(.2)
        state = battery.tray(shell)
        if ready(state, compact):
            return state
    raise RuntimeError("Plasma no pudo cambiar la vista de la bandeja. Revisa la versión de Plasma y el panel.")
