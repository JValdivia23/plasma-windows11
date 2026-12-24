// SPDX-License-Identifier: GPL-3.0-or-later
const panel = ["org.kde.plasma.networkmanagement", "org.kde.plasma.volume",
               "org.plasmaw11.battery", "org.kde.plasma.battery"];
const top = ["org.kde.plasma.notifications", "org.kde.plasma.manage-inputmethod",
             "org.kde.plasma.weather", "org.kde.plasma.devicenotifier",
             "org.kde.kscreen", "org.kde.kdeconnect"];
const bottom = ["org.kde.plasma.bluetooth", "org.kde.plasma.brightness", "org.kde.plasma.clipboard"];

function privacy(row) {
    if (row.itemType === "Plasmoid") return row.itemId === "org.kde.plasma.cameraindicator";
    if (row.itemType !== "StatusNotifier") return false;
    // Plasma PA and the KDE portal use StatusNotifierItems while capturing.
    return /(?:^|[-._])microphone$/i.test(row.itemId)
        || /^(?:microphone-sensitivity|media-record|krfb|screen-sharing|camera-on)(?:-|$)/.test(row.IconName);
}

function rank(row, order) {
    const n = row.itemType === "Plasmoid" ? order.indexOf(row.itemId) : -1;
    return n < 0 ? order.length : n;
}

function partition(rows, passive) {
    const icons = [], controls = [], more = [];
    for (const row of rows) {
        if (row.itemId === "org.plasmaw11.tray") continue;
        if (rank(row, panel) < panel.length || (row.status !== passive && privacy(row))) {
            icons.push(row);
        } else if (rank(row, top) < top.length) {
            controls.push(row);
        } else {
            more.push(row);
        }
    }
    // Break ties by Plasma's source index. QML's sort may reorder equal
    // entries, e.g. several instances of the same application.
    const priority = row => privacy(row) ? -1 : rank(row, panel);
    icons.sort((a, b) => priority(a) - priority(b) || a.index - b.index);
    controls.sort((a, b) => rank(a, top) - rank(b, top) || a.index - b.index);
    more.sort((a, b) => rank(a, bottom) - rank(b, bottom) || a.index - b.index);
    // Plasma hides the arrow when its main grid is empty.
    return controls.length ? {icons, controls, more} : {icons, controls: more, more: []};
}

// Match by live object, not by app ID: two instances can share an ID.
// Keep unchanged rows in place when icons, playback or battery values change.
function update(list, rows, effectiveStatus, footer) {
    for (let i = 0; i < rows.length; ++i) {
        let from = i;
        while (from < list.count && list.get(from).model !== rows[i]) ++from;
        if (from === list.count) {
            const entry = {model: rows[i], effectiveStatus};
            // Plasma's delegate highlights the primary grid on hover. A footer
            // item clears that highlight and uses its own grid instead.
            if (footer) entry.index = -1;
            list.insert(i, entry);
        } else if (from !== i) {
            list.move(from, i, 1);
        }
        // BackgroundAppItem maps this index back to the portal model when
        // opening an app or its context menu. It needs its actual grid row.
        if (footer && rows[i].itemType === "BackgroundApp" && list.get(i).index !== i)
            list.setProperty(i, "index", i);
    }
    if (list.count > rows.length) list.remove(rows.length, list.count - rows.length);
}
