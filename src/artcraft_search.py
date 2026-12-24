"""On-demand KRunner results. The only installation UI is ArtCraft Launcher."""
from pathlib import Path

from gi.repository import Gio, GioUnix, GLib

SERVICE = "org.plasmaw11.ArtCraftSearch"
LAUNCHER = "ai.storyteller.artcraft-launcher"
APPS = {"word": "WordCraft", "excel": "GridCraft", "powerpoint": "DeckCraft"}
INTERFACE = "org.kde.krunner1"
XML = f"""<node><interface name="{INTERFACE}">
  <method name="Actions"><arg type="a(sss)" direction="out"/></method>
  <method name="Match">
    <arg type="s" direction="in"/><arg type="a(sssida{{sv}})" direction="out"/>
  </method>
  <method name="SetActivationToken"><arg type="s" direction="in"/></method>
  <method name="Run"><arg type="s" direction="in"/><arg type="s" direction="in"/></method>
  <method name="Teardown"/>
</interface></node>"""


def desktop(app_id, *, strict=False):
    # Re-read the first XDG entry, including AppImages created after this process
    # started. Never fall through a local override to a different system entry.
    for folder in (GLib.get_user_data_dir(), *GLib.get_system_data_dirs()):
        path = Path(folder) / "applications" / (app_id + ".desktop")
        if not path.is_file():
            continue
        try:
            entry = GioUnix.DesktopAppInfo.new_from_filename(str(path))
        except TypeError:  # Invalid desktop file or missing Exec/TryExec.
            entry = None
        if app_id != LAUNCHER or (entry and not entry.get_is_hidden() and entry.should_show()):
            return entry
        if strict:
            raise RuntimeError(f"Revisa el acceso oculto o incompleto de ArtCraft: {path}. "
                               "Para conservarlo sin anclarlo, usa --no-artcraft-launcher.")
        return None
    return None


def offer(alias):
    app = APPS.get(alias)
    if app and not desktop("ai.storyteller." + app.lower()):
        return desktop(LAUNCHER)
    return None


def matches(query):
    text = " ".join(query.lower().split())
    prefix = text.removeprefix("microsoft ").replace("power p", "powerp", 1)
    if len(prefix) < 3:
        return []
    # KRunner can bypass the metadata filter in single-runner mode. Match
    # only a prefix of one name and keep the full ID all the way to Run.
    alias = next((name for name in APPS if name.startswith(prefix)), None)
    if not alias or not offer(alias):
        return []
    # Keep power controls ahead of presentations until the second P.
    priority = 100 if prefix == alias else 70
    if "power".startswith(text):
        priority = 30
    app = APPS[alias]
    spanish = GLib.get_language_names()[0].split("_")[0].split(".")[0] == "es"
    title = f"Instalar {app}" if spanish else f"Install {app}"
    hint = f"Busca {app} con Ctrl+K" if spanish else f"Search for {app} with Ctrl+K"
    return [(alias, title, "ai.storyteller." + app.lower(), priority, 1.0, {"subtext": GLib.Variant("s", hint)})]


def serve():
    loop = GLib.MainLoop()
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    tokens = {}
    idle = GLib.timeout_add_seconds(20, loop.quit)

    def call(connection, sender, path, interface, method, args, reply):
        nonlocal idle
        GLib.source_remove(idle)
        idle = GLib.timeout_add_seconds(20, loop.quit)
        try:
            if method == "Actions":
                return reply.return_value(GLib.Variant("(a(sss))", ([],)))
            if method == "Match":
                results = matches(args[0]) if Path(__file__).is_file() else []
                return reply.return_value(GLib.Variant("(a(sssida{sv}))", (results,)))
            if method == "SetActivationToken":
                tokens[sender] = args[0]
            elif method == "Teardown":
                tokens.pop(sender, None)
            elif method == "Run":
                # The entry may have been installed while the result was visible.
                token = tokens.pop(sender, None)
                launcher = offer(args[0]) if not args[1] and Path(__file__).is_file() else None
                if launcher:
                    context = Gio.AppLaunchContext()
                    if token:
                        context.setenv("XDG_ACTIVATION_TOKEN", token)
                    launcher.launch([], context)
            reply.return_value(None)
        except GLib.Error as error:
            reply.return_gerror(error)

    info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
    bus.register_object("/runner", info, call, None, None)
    Gio.bus_own_name_on_connection(bus, SERVICE, Gio.BusNameOwnerFlags.DO_NOT_QUEUE,
                                   None, lambda *_: loop.quit())
    loop.run()


if __name__ == "__main__":
    serve()
