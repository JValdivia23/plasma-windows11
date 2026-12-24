// SPDX-License-Identifier: GPL-3.0-or-later
pragma ComponentBehavior: Bound
import QtQuick
import org.kde.kitemmodels as KItemModels
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    Plasmoid.status: PlasmaCore.Types.HiddenStatus
    compactRepresentation: Item {}
    fullRepresentation: Item {}

    // Plasma 6.8 embeds the native tray's UI in its plugin. Locate that
    // containment through one of its live applets, without assuming IDs or
    // child positions. Wait for the panel to finish creating its delegates.
    function findTray() {
        const host = Plasmoid.containment;
        const source = host?.systemTrayModel;
        if (!source) return null;
        const role = source.KItemModels.KRoleNames.role("applet");
        for (let i = 0; i < source.rowCount(); ++i) {
            const applet = source.data(source.index(i, 0), role);
            if (!applet || applet === root) continue;
            for (let item = applet; item; item = item.parent) {
                if (item.plasmoid === host) return item;
            }
            const parent = applet.Window.window?.visualParent;
            if (parent?.plasmoid === host) return parent;
        }
        return null;
    }

    Component.onCompleted: {
        Plasmoid.configuration.layoutReady = false;
        attach.start();
    }

    Timer {
        id: attach
        property int attempts: 0
        interval: 120
        repeat: true
        onTriggered: {
            const tray = root.findTray();
            if (!tray && ++attempts < 50) return;
            stop();
            const panel = tray?.visibleLayout;
            const popup = tray?.hiddenLayout;
            const arrow = panel?.parent?.children.find(child => child !== panel && child.iconSize !== undefined);
            if (!(panel instanceof GridView) || !(popup instanceof GridView)
                || !panel.delegate || !popup.delegate || popup.footer || !arrow || tray.vertical
                || !(tray.itemSize > 0) || !(popup.delegateHeight > 0) || popup.columns !== 2) {
                console.warn("Compact system tray: unsupported layout; keeping Plasma's original views.");
                return;
            }
            layout.createObject(root, {tray, arrow});
        }
    }

    Component {
        id: layout
        CompactTray {
            sectionTitle: i18n("More controls and apps")
            onReadyChanged: if (ready) Plasmoid.configuration.layoutReady = true
        }
    }
}
