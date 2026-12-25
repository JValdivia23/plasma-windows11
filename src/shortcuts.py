"""Transfer only the requested shortcuts. Keep other key sequences intact."""
from gi.repository import Gio, GLib

META, SHIFT, CTRL, ALT = 0x10000000, 0x02000000, 0x04000000, 0x08000000
ESC, TAB, INSERT, F4 = 0x01000000, 0x01000001, 0x01000006, 0x01000033
HOME, END, LEFT, UP, RIGHT, DOWN = range(0x01000010, 0x01000016)
FILES = "org.gnome.Nautilus.desktop"
SNIP = "plasma-w11-snip.desktop"
SPECTACLE = "org.kde.spectacle.desktop"
RUN = ("org.kde.krunner.desktop", "_launch")
CLOSE = ("kwin", "Plasma W11: Close or power")
ZOOM = ("kwin", "Windows Modern: Maximize or Snap Up")
RESTORE = ("kwin", "Windows Modern: Restore, Minimize or Snap Down")
LAYOUTS = ("kwin", "Windows Modern: Show Snap Layouts")
TERMINAL = ("kwin", "Plasma W11: Terminal paste")
PASTE = CTRL | SHIFT | ALT | INSERT
WIN_V = META | ord("V")
KLIPPER = {(app, "show-on-mouse-pos") for app in ("plasmashell", "klipper", "org.kde.klipper")}

# (sequence, previous owner if any, new owner). Refuse unrelated user bindings.
MOVES = [
    (META | ord("E"), ("org.kde.dolphin.desktop", "_launch"), (FILES, "_launch")),
    (META | ord("R"), (SPECTACLE, "RecordRegion"), RUN),
    (META | ord("S"), None, RUN),
    (META | SHIFT | ord("R"), None, (SPECTACLE, "RecordRegion")),
    (META | SHIFT | ord("S"), (SPECTACLE, "_launch"), (SNIP, "_launch")),
    (CTRL | SHIFT | ESC, None, ("org.kde.plasma-systemmonitor.desktop", "processes")),
    (META | TAB, ("kwin", "Walk Through Windows"), ("kwin", "Overview")),
    (META | UP, ("kwin", "Window Quick Tile Top"), ZOOM),
    (META | DOWN, ("kwin", "Window Quick Tile Bottom"), RESTORE),
    (META | SHIFT | DOWN, None, ("kwin", "Window Restore")),
    (META | ord("Z"), None, LAYOUTS),
    (ALT | F4, ("kwin", "Window Close"), CLOSE),
]

# Local GTK bindings: only query KGlobalAccel. Never grab them system-wide.
FILE_KEYS = {
    "Espacio": ord(" "), "Ctrl+Espacio": CTRL | ord(" "), "Ctrl+A": CTRL | ord("A"),
    "Ctrl+Mayús+A": CTRL | SHIFT | ord("A"), "Ctrl+Mayús+I": CTRL | SHIFT | ord("I"),
    "Mayús+Inicio": SHIFT | HOME, "Mayús+Fin": SHIFT | END,
    **{f"{label}+{arrow}": mod | key
       for label, mod in (("Ctrl", CTRL), ("Mayús", SHIFT), ("Ctrl+Mayús", CTRL | SHIFT))
       for arrow, key in (("←", LEFT), ("↑", UP), ("→", RIGHT), ("↓", DOWN))},
}


class Shortcuts:
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.actions = {}
        self.refresh()

    def call(self, method, signature=None, *params):
        args = GLib.Variant(signature, params) if signature else None
        out = self.bus.call_sync("org.kde.kglobalaccel", "/kglobalaccel",
                                 "org.kde.KGlobalAccel", method, args, None,
                                 Gio.DBusCallFlags.NONE, 5000, None).unpack()
        return out[0] if out else None

    def refresh(self):
        components = {a[0] for _, old, new in MOVES for a in (old, new) if a}
        components.update(app for app, _ in KLIPPER)
        self.actions.clear()
        for comp in self.call("allMainComponents"):
            if comp[0] in components:
                for a in self.call("allActionsForComponent", "(as)", comp):
                    self.actions[tuple(a[:2])] = a

    def owners(self, key):
        return {(row[2], row[0]) for row in self.call("getGlobalShortcutsByKey", "(i)", key)}

    def conflicts(self):
        for key, old, new in MOVES:
            unexpected = self.owners(key) - {old, new}
            if unexpected:
                raise RuntimeError(f"Conflicto: {new} ocuparía un atajo de {unexpected}")

    def check_clipboard(self, *, installed=False):
        for label, key in (("Win+C", META | ord("C")), ("Win+V", WIN_V),
                           ("Ctrl+Alt+Mayús+Insert", PASTE),
                           ("Ctrl+Insert", CTRL | INSERT), ("Ctrl+V", CTRL | ord("V")),
                           ("Ctrl+Mayús+C", CTRL | SHIFT | ord("C")), ("Ctrl+Mayús+V", CTRL | SHIFT | ord("V"))):
            owners = self.owners(key)
            if key == WIN_V and not installed:
                owners -= KLIPPER
            if key == PASTE:
                if installed and not owners:
                    raise RuntimeError("KWin no registró el pegado en terminales.")
                owners.discard(TERMINAL)
            if owners:
                raise RuntimeError(f"Conflicto con xremap: {label} pertenece a {sorted(owners)}")

    def klipper_owner(self):
        owners = self.owners(WIN_V) & KLIPPER
        return next(iter(owners))[0] if owners else None

    def set_klipper(self, component, *, restore):
        if not component:
            return
        action = (component, "show-on-mouse-pos")
        self.refresh()
        if action not in KLIPPER or action not in self.actions:
            if restore:
                print("Aviso: no se encontró la acción anterior de Klipper para recuperar Win+V.")
                return
            raise RuntimeError("KDE no registró el atajo del historial del portapapeles.")
        owners = self.owners(WIN_V)
        if owners - {action}:
            if restore:
                print(f"Aviso: Win+V ya pertenece a {sorted(owners)}. Se conserva intacto.")
                return
            raise RuntimeError(f"Win+V pertenece a {sorted(owners)}. Se conserva intacto.")
        seq = {(WIN_V, 0, 0, 0)}
        keys = self.keys(action)
        self.write(action, keys | seq if restore else keys - seq)

    def remove_terminal(self):
        # Unloading a script only marks its action inactive in KGlobalAccel.
        self.refresh()
        if TERMINAL in self.actions:
            self.call("unregister", "(ss)", *TERMINAL)
        if TERMINAL in self.owners(PASTE):
            raise RuntimeError("No se pudo quitar el atajo de pegado en terminales.")

    def check_file_keys(self):
        for label, key in FILE_KEYS.items():
            owners = self.owners(key)
            if owners:
                actions = ", ".join(f"{app}: {action}" for app, action in sorted(owners))
                print(f"Aviso: {label} puede no llegar a Nautilus. Revisa el atajo global de {actions}.")

    def keys(self, action):
        rows = self.call("shortcutKeys", "(as)", self.actions[action])
        return {tuple(row[0]) for row in rows if any(row[0])}

    def write(self, action, keys):
        if self.keys(action) == keys:
            return
        args = self.actions[action], [(list(seq),) for seq in sorted(keys)]
        if action[0] in (FILES, SNIP):
            # Service launchers are owned by KGlobalAccel itself (SetPresent | NoAutoloading).
            self.call("setShortcutKeys", "(asa(ai)u)", *args, 6)
        else:
            self.call("setForeignShortcutKeys", "(asa(ai))", *args)
        if self.keys(action) != keys:
            raise RuntimeError(f"KDE rechazó los atajos de {action}")

    def apply(self):
        self.refresh()
        for name, label in [(FILES, "Files"), (SNIP, "Snip to clipboard")]:
            if (name, "_launch") not in self.actions:
                aid = [name, "_launch", label, label]
                self.call("doRegister", "(as)", aid)
                # Fresh actions are hidden until setShortcutKeys completes registration.
                self.call("setShortcutKeys", "(asa(ai)u)", aid, [], 6)
        self.refresh()
        self.conflicts()
        before = {}
        for key, old, new in MOVES:
            if new not in self.actions:
                raise RuntimeError(f"Acción sin registrar: {new}")
            for action in (old, new):
                if action in self.actions and action not in before:
                    before[action] = self.keys(action)
        after = {a: keys.copy() for a, keys in before.items()}
        for key, old, new in MOVES:
            sequence = (key, 0, 0, 0)
            if old in after:
                after[old].discard(sequence)
            after[new].add(sequence)
        try:
            for a in before:
                self.write(a, before[a] & after[a])
            for a in after:
                self.write(a, after[a])
            self.verify()
        except Exception:
            for a in before:
                self.write(a, self.keys(a) & before[a])
            for a in before:
                self.write(a, before[a])
            raise

    def verify(self):
        for key, _, new in MOVES:
            owners = self.owners(key)
            if owners != {new}:
                raise RuntimeError(f"Atajo {key:#x}: {owners}; se esperaba {new}")
