// SPDX-License-Identifier: GPL-3.0-or-later
// Some applications wait for a modal portal window without setting a parent.
// Restore only that window, and only when the user returns to its caller.
const backend = "org.freedesktop.impl.portal.desktop.kde";
const service = "org.plasmaw11.FileDialogs";
const links = new Map();
const pending = new Set();
const timers = new Set();
let last = workspace.activeWindow;

function later(ms, callback) {
    const timer = new QTimer();
    timers.add(timer);
    timer.singleShot = true;
    timer.interval = ms;
    timer.timeout.connect(() => {
        timers.delete(timer);
        callback();
    });
    timer.start();
}

function live(w) {
    return w && workspace.windowList().includes(w) && !w.deleted;
}

function detached(w) {
    return w && w.resourceClass === backend && w.modal && !w.transient && !w.transientFor;
}

function restore(owner) {
    const dialog = links.get(owner);
    if (!dialog || workspace.activeWindow !== owner) return;
    // Wait for the activation that raised the application to finish.
    later(40, () => {
        if (workspace.activeWindow !== owner || links.get(owner) !== dialog ||
            !live(owner) || owner.minimized || !live(dialog) || !detached(dialog)) return;
        const windows = workspace.windowList();
        const chain = [dialog];
        // Keep overwrite warnings, folder creation and their descendants usable.
        for (;;) {
            const parent = chain[chain.length - 1];
            const next = windows.filter(w => !w.deleted && w.modal && w.transientFor === parent);
            if (!next.length) break;
            if (next.length !== 1 || next[0].pid !== dialog.pid || chain.includes(next[0])) return;
            chain.push(next[0]);
        }
        if (chain.some(w => (w.desktops.length && !w.desktops.includes(workspace.currentDesktop)) ||
                            (w.activities.length && !w.activities.includes(workspace.currentActivity)))) return;
        for (const w of chain) if (w.minimized) w.minimized = false;
        workspace.activeWindow = chain[chain.length - 1];
    });
}

function consider(dialog, owner) {
    if (!detached(dialog) || pending.has(dialog) || !live(owner) || !owner.normalWindow ||
        owner.transient || owner.resourceClass === backend || owner.pid <= 0 || links.has(owner)) return;
    pending.add(dialog);
    // A modal KDE portal window could be a permission prompt. Have the
    // session helper confirm both processes and the exact file request.
    later(100, () => {
        if (!live(dialog) || !live(owner) || !detached(dialog)) return;
        callDBus(service, "/FileDialogs", service, "Pair", pair => {
            if (!live(dialog) || !live(owner) || !detached(dialog) || links.has(owner) ||
                pair !== owner.pid + ":" + dialog.pid) return;
            const windows = workspace.windowList();
            if (windows.filter(detached).length !== 1 ||
                windows.filter(w => !w.deleted && w.normalWindow && w.pid === owner.pid &&
                                    !w.transient && !w.minimized).length !== 1) return;
            links.set(owner, dialog);
            restore(owner);
        });
    });
}

workspace.windowAdded.connect(w => consider(w, last));
workspace.windowActivated.connect(w => {
    if (!w) return;
    consider(w, last);
    last = w;
    if (links.has(w)) restore(w);
});
workspace.windowRemoved.connect(w => {
    pending.delete(w);
    if (last === w) last = null;
    for (const [owner, dialog] of links) {
        if (owner === w || dialog === w) links.delete(owner);
    }
});
