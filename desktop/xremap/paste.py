"""User-session side of terminal paste. Never send clipboard bytes to the keyboard service."""
import os
from pathlib import Path
import re
import secrets
import select
import subprocess
import sys
import tempfile
import time
import tomllib
from xml.etree import ElementTree

from gi.repository import Gio, GLib


SERVICE = "org.plasmaw11.TerminalPaste"
SCRIPT = "plasma-w11-terminal-paste"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "plasma-w11-paste"
DBUS = "org.freedesktop.DBus"
INTERFACE = f"""<node><interface name="{SERVICE}">
  <method name="Prepare">
    <arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="out"/>
  </method>
  <method name="Send"><arg type="s" direction="in"/></method>
</interface></node>"""
IMAGES = {"image/png": ("png", b"\x89PNG\r\n\x1a\n"), "image/jpeg": ("jpg", b"\xff\xd8\xff"),
          "image/webp": ("webp", b"RIFF"), "image/gif": ("gif", b"GIF8")}
MAX_BYTES = 64 * 1024 * 1024
CHATS = {"codex", "codex-tui", "claude", "opencode"}
SHELLS = {"bash", "dash", "fish", "ksh", "nu", "sh", "zsh"}


def image_type(types):
    # Keep the terminal's own safeguards and URL handling for text and files.
    if any(t.startswith(("text/plain", "text/uri-list")) for t in types):
        return None
    return next((mime for mime in IMAGES if mime in types), None)


def save_image(mime, stream, directory):
    suffix, signature = IMAGES[mime]
    deadline = time.monotonic() + 3
    with tempfile.NamedTemporaryFile(prefix="clip-", suffix="." + suffix, dir=directory,
                                     delete=False) as image:
        path = Path(image.name)
        try:
            while True:
                if not select.select([stream], [], [], max(0, deadline - time.monotonic()))[0]:
                    raise TimeoutError("Clipboard transfer timed out")
                data = os.read(stream.fileno(), 65536)
                if not data:
                    break
                if image.tell() + len(data) > MAX_BYTES or time.monotonic() > deadline:
                    raise ValueError("Clipboard image too large or slow")
                image.write(data)
            image.seek(0)
            if image.read(len(signature)) != signature:
                raise ValueError("Invalid clipboard image")
            return path
        except Exception:
            path.unlink(missing_ok=True)
            raise


def clipboard_file(mime):
    with subprocess.Popen(["wl-paste", "-n", "-t", mime], stdout=subprocess.PIPE) as proc:
        path = None
        try:
            path = save_image(mime, proc.stdout, RUNTIME)
            if proc.wait(timeout=1) != 0:
                raise RuntimeError("Clipboard changed during paste")
            return path
        except Exception:
            if path:
                path.unlink(missing_ok=True)
            raise
        finally:
            if proc.poll() is None:
                proc.kill()


def call(bus, name, path, interface, method, signature=None, *args):
    params = GLib.Variant(signature, args) if signature else None
    reply = bus.call_sync(name, path, interface, method, params, None,
                          Gio.DBusCallFlags.NO_AUTO_START, 1000, None).unpack()
    return reply[0] if reply else None


def foreground(bus, app, pid):
    """Use Konsole's selected tab, never a title controlled by a remote program."""
    if app.lower() in ("org.kde.konsole", "konsole"):
        name = "org.kde.konsole-" + str(pid)
        listing = call(bus, name, "/Windows", DBUS + ".Introspectable", "Introspect")
        windows = [node.get("name") for node in ElementTree.fromstring(listing).findall("node")]
        if len(windows) > 1:
            windows = [wid for wid in windows if call(
                bus, name, "/konsole/MainWindow_" + wid, DBUS + ".Properties", "Get",
                "(ss)", "org.qtproject.Qt.QWidget", "isActiveWindow")]
        if len(windows) != 1:
            return None
        window = "/Windows/" + windows[0]
        tab = call(bus, name, window, "org.kde.konsole.Window", "currentSession")
        return call(bus, name, f"/Sessions/{tab}", "org.kde.konsole.Session", "foregroundProcessId")

    # Other terminals: only use an unambiguous foreground process group.
    groups = set()
    for children in Path(f"/proc/{pid}/task").glob("*/children"):
        for child in children.read_text().split():
            fields = Path(f"/proc/{child}/stat").read_text().rsplit(")", 1)[1].split()
            if int(fields[5]) > 0:  # tpgid, the tty's foreground process group
                groups.add(int(fields[5]))
    return groups.pop() if len(groups) == 1 else None


def program(pid):
    if not pid or pid < 1:
        return None
    process = Path(f"/proc/{pid}")
    name = (process / "comm").read_text().strip()
    if name in ("node", "bun"):
        # npm launchers run the CLI as their first script argument.
        with (process / "cmdline").open("rb") as cmdline:
            argv = cmdline.read(4096).split(b"\0")
        if len(argv) > 1:
            script = Path(os.fsdecode(argv[1]))
            if script.name == "cli.js" and script.parent.name == "claude-code":
                return "claude"
            if script.stem in CHATS:
                return script.stem
    return name


class Keyboard:
    def __init__(self, display):
        from fake_input import OrgKdeKwinFakeInput as Input
        from keystate import OrgKdeKwinKeystate as State
        self.display = display
        self.modifiers = {}
        registry = display.get_registry()

        def bind(registry, name, interface, version):
            if interface == Input.name and version >= 6:
                self.device = registry.bind(name, Input, 6)
            if interface == State.name and version >= 5:
                self.state = registry.bind(name, State, 5)

        registry.dispatcher["global"] = bind
        display.roundtrip()
        if not hasattr(self, "device") or not hasattr(self, "state"):
            raise RuntimeError("KWin 6.8 keyboard protocols are unavailable")
        self.device.authenticate("Plasma W11", "Paste in the focused terminal")
        self.state.dispatcher["stateChanged"] = lambda _, key, state: self.modifiers.update({key: state})
        self.state.fetchStates()
        display.roundtrip()

    def dispatch(self, fd, condition):
        # Drain modifier notifications even during long gaps between pastes.
        if condition & (GLib.IO_HUP | GLib.IO_ERR):
            sys.exit(1)
        self.display.dispatch(block=True)
        return True

    def released(self):
        # xremap restores the physical Super modifier after its synthetic chord.
        self.display.roundtrip()
        return all(self.modifiers.get(k) == 0 for k in range(3, 8))

    def send(self, action):
        if isinstance(action, Path):
            # Only ever type our own path. Never type untrusted clipboard text or Enter.
            if action.parent != RUNTIME or not re.fullmatch(r"/[a-zA-Z0-9_./-]+", str(action)):
                raise ValueError("Unsafe runtime path")
            text = str(action).swapcase() if self.modifiers.get(0) else str(action)
            for char in text:
                self.device.keyboard_keysym(ord(char), 1)
                self.device.keyboard_keysym(ord(char), 0)
        else:
            # Linux input codes: Ctrl, [Shift], V. Native paste handles ordinary text.
            keys = [29, 47] if action == "attach" else [29, 42, 47]
            for key in keys:
                self.device.keyboard_key(key, 1)
            for key in reversed(keys):
                self.device.keyboard_key(key, 0)
        self.display.flush()


class Paste:
    def __init__(self, bus, keyboard, terminals):
        self.bus = bus
        self.keyboard = keyboard
        self.terminals = terminals
        self.pending = None
        self.kwin = call(bus, DBUS, "/org/freedesktop/DBus", DBUS, "GetNameOwner", "(s)", "org.kde.KWin")

    def cancel(self, token):
        if self.pending and self.pending[0] == token:
            action = self.pending[2]
            if isinstance(action, Path):
                action.unlink(missing_ok=True)
            self.pending = None
        return False

    def prepare(self, app, pid):
        if self.pending:
            self.cancel(self.pending[0])
        if not any(pattern.fullmatch(app) for pattern in self.terminals):
            return ""
        types = subprocess.run(["wl-paste", "--list-types"], capture_output=True, text=True, timeout=1)
        if types.returncode:
            return ""
        mime = image_type(types.stdout.splitlines())
        action = "paste"
        target = None
        if mime:
            target = foreground(self.bus, app, pid)
            name = program(target)
            if name in CHATS:
                action = "attach"
            elif name in SHELLS:
                action = "file"
            else:
                return ""  # no literal keystrokes in editors, SSH, multiplexers, etc.
        deadline = time.monotonic() + 2
        while not self.keyboard.released():
            if time.monotonic() >= deadline:
                return ""
            time.sleep(0.01)
        if action == "file":
            action = clipboard_file(mime)
        token = secrets.token_hex(8)
        self.pending = token, time.monotonic(), action, app, pid, target
        GLib.timeout_add(500, self.cancel, token)
        return token

    def send(self, token):
        if not self.pending or self.pending[0] != token:
            return
        _, start, action, app, pid, target = self.pending
        if target:
            expected = SHELLS if isinstance(action, Path) else CHATS
            if target != foreground(self.bus, app, pid) or program(target) not in expected:
                return
        if time.monotonic() - start < 0.3 and self.keyboard.released():
            self.keyboard.send(action)
            self.pending = None

    def dispatch(self, bus, sender, path, interface, method, params, reply):
        if sender != self.kwin:
            reply.return_dbus_error(DBUS + ".Error.AccessDenied", "Only KWin can request paste")
            return
        try:
            if method == "Prepare":
                app, pid = params.unpack()
                reply.return_value(GLib.Variant("(s)", (self.prepare(app, int(pid)),)))
            else:
                self.send(*params.unpack())
                reply.return_value(None)
        except (GLib.Error, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print("Terminal paste failed:", type(error).__name__, file=sys.stderr)
            reply.return_dbus_error(SERVICE + ".Error", "Terminal paste failed")


def terminal_patterns(path):
    rules = tomllib.loads(path.read_text())
    return [re.compile(pattern[1:-1]) for item in rules["keymap"]
            if item["remap"]["Super-v"] == "Ctrl-Alt-Shift-Insert"
            for pattern in item["application"]["only"]]


def main():
    from pywayland.client import Display
    sys.path.insert(0, str(RUNTIME))
    terminals = terminal_patterns(Path("/etc/plasma-w11-xremap.toml"))
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    with Display() as display:
        paste = Paste(bus, Keyboard(display), terminals)
        GLib.io_add_watch(display.get_fd(), GLib.PRIORITY_DEFAULT,
                          GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, paste.keyboard.dispatch)
        interface = Gio.DBusNodeInfo.new_for_xml(INTERFACE).interfaces[0]
        bus.register_object("/Paste", interface, paste.dispatch)
        script = call(bus, "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "loadScript",
                      "(ss)", str(Path(__file__).with_suffix(".js")), SCRIPT)
        if script < 0:
            raise RuntimeError("Failed to load the terminal paste shortcut")
        call(bus, "org.kde.KWin", f"/Scripting/Script{script}", "org.kde.kwin.Script", "run")
        if call(bus, DBUS, "/org/freedesktop/DBus", DBUS, "RequestName", "(su)", SERVICE, 4) != 1:
            raise RuntimeError("Terminal paste already running")
        GLib.MainLoop().run()


if __name__ == "__main__":
    main()
