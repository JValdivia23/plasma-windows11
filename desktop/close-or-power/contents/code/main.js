// SPDX-License-Identifier: GPL-3.0-or-later
// Keep native application close requests (including unsaved-document dialogs).
// Never infer "desktop" from the absence of a window, a panel or a popup.
registerShortcut("Plasma W11: Close or power", "Alt+F4: close window / power menu", "", () => {
    const w = workspace.activeWindow;
    if (!w || w.deleted || w.dock) return;
    if (w.desktopWindow) {
        // KDE's all-options menu has no shutdown timer.
        callDBus("org.kde.LogoutPrompt", "/LogoutPrompt", "org.kde.LogoutPrompt", "promptAll");
    } else {
        workspace.slotWindowClose();
    }
});
