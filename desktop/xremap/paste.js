// xremap emits this chord only for terminal windows. Confirm focus again
// after the clipboard transfer and after the physical Super key is up.
const service = "org.plasmaw11.TerminalPaste";
registerShortcut("Plasma W11: Terminal paste", "Plasma W11: Terminal paste", "Ctrl+Alt+Shift+Ins", () => {
    const w = workspace.activeWindow;
    if (!w || w.deleted || !w.normalWindow) return;
    callDBus(service, "/Paste", service, "Prepare", String(w.resourceClass), String(w.pid), token => {
        if (token && workspace.activeWindow === w && !w.deleted)
            callDBus(service, "/Paste", service, "Send", token);
    });
});
