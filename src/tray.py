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


def set_pin(shell, current, pinned):
    # Plasma binds the popup's hideOnWindowDeactivate to !configuration.pin.
    # Leave that binding in charge of focus changes, including child menus.
    if current["pin"] != pinned:
        battery.tray(shell, {"pin": {"before": current["pin"], "after": pinned}})
        if battery.tray(shell)["pin"] != pinned:
            raise RuntimeError("Plasma no aplicó «Mantener abierto» en la bandeja.")


def switch(shell, compact, *, updating=False, stock_pin=None):
    """Return the original pin setting while compact mode is in use."""
    current = battery.tray(shell)
    reuse = compact and not updating and ready(current, True)
    # Disabling the helper drops its QML bindings. No changes to the tray's
    # shown/hidden lists, battery, other applets or their stored settings.
    if not reuse and ID in current["extraItems"]:
        battery.write_lists(shell, current, extraItems=[n for n in current["extraItems"] if n != ID])
        current = wait(shell, False)
    if not compact:
        check(current, False)
        if stock_pin is not None:
            set_pin(shell, current, stock_pin)
        return None
    try:
        if not reuse:
            battery.notify_install(plugin=ID, updating=updating)
            current = battery.tray(shell)
            if ID not in current["extraItems"]:
                battery.write_lists(shell, current, extraItems=current["extraItems"] + [ID])
            current = wait(shell, True)
        # Only initialize once, even when the original preference was False.
        if stock_pin is None:
            stock_pin = current["pin"]
            set_pin(shell, current, False)
        return stock_pin
    except Exception:
        if reuse:
            raise
        current = battery.tray(shell)
        if ID in current["extraItems"]:
            battery.write_lists(shell, current, extraItems=[n for n in current["extraItems"] if n != ID])
        if stock_pin is not None:
            set_pin(shell, battery.tray(shell), stock_pin)
        raise


def wait(shell, compact):
    for _ in range(35):
        time.sleep(.2)
        state = battery.tray(shell)
        if ready(state, compact):
            return state
    raise RuntimeError("Plasma no pudo cambiar la vista de la bandeja. Revisa la versión de Plasma y el panel.")
