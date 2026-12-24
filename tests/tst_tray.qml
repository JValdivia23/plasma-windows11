// Exercise the same role contract as Plasma 6.8 ItemLoader in an isolated view.
import QtQuick
import QtQuick.Layouts
import QtTest
import org.kde.ki18n
import org.kde.plasma.core as PlasmaCore
import "../desktop/tray/contents/ui" as Tray

Item {
    id: host
    width: 460
    height: 500
    readonly property int itemSize: 22
    readonly property bool reverseLayout: false
    readonly property alias visibleLayout: bar
    readonly property alias hiddenLayout: popup
    readonly property QtObject plasmoid: QtObject { readonly property alias systemTrayModel: items }
    ListModel { id: items }
    ListModel { id: initial }
    KLocalizedQmlContext {
        id: catalog
        translationDomain: "plasma_applet_org.plasmaw11.tray"
    }

    Component {
        id: loader
        Item {
            required property var model
            required property int index
            required property int effectiveStatus
            readonly property string itemId: model?.itemId ?? ""
            readonly property int status: model?.status ?? -1
            width: GridView.view.cellWidth
            height: GridView.view.cellHeight
        }
    }
    GridLayout {
        id: group
        height: 48
        columnSpacing: 0
        rowSpacing: 0
        GridView {
            id: bar
            Layout.preferredWidth: count * cellWidth
            Layout.preferredHeight: group.height
            Layout.column: 0
            cellWidth: 30
            cellHeight: group.height
            flow: GridView.TopToBottom
            model: initial
            delegate: loader
        }
        MouseArea {
            id: expander
            Layout.column: 1
            implicitWidth: 22
            implicitHeight: 22
            onClicked: dialog.visible = !dialog.visible
        }
    }
    // Use Plasma's native window and the same pin binding as its system tray.
    PlasmaCore.AppletPopup {
        id: dialog
        property bool pinned: false
        visible: false
        visualParent: expander
        hideOnWindowDeactivate: !pinned
        onVisibleChanged: if (visible) {
            requestActivate();
            popup.forceActiveFocus();
        }
        mainItem: Item {
            implicitWidth: host.width
            implicitHeight: host.height
            Keys.onEscapePressed: dialog.hide()
        }
    }
    Window {
        id: outside
        transientParent: null
        width: 100
        height: 100
        MouseArea {
            id: surface
            anchors.fill: parent
            // The offscreen platform has no window manager to transfer focus.
            onClicked: outside.requestActivate()
        }
    }
    GridView {
        id: popup
        keyNavigationEnabled: true
        readonly property int delegateHeight: 43
        readonly property int columns: 2
        y: 50
        width: 420
        height: 380
        cellWidth: width / columns
        cellHeight: delegateHeight
        model: initial
        delegate: loader
    }
    Component {
        id: compact
        Tray.CompactTray { tray: host; arrow: expander; sectionTitle: catalog.i18n("More controls and apps") }
    }
    TestCase {
        name: "CompactTray"
        when: windowShown
        readonly property int shown: PlasmaCore.Types.ActiveStatus
        readonly property int hidden: PlasmaCore.Types.PassiveStatus
        readonly property int disabled: PlasmaCore.Types.HiddenStatus
        function add(id, type = "Plasmoid", status = shown, icon = "") {
            items.append({itemId: id, itemType: type, status, effectiveStatus: status, IconName: icon});
        }
        function init() {
            group.height = 48;
            items.clear();
            add("org.plasmaw11.battery");
            add("org.kde.plasma.volume");
            add("org.kde.plasma.networkmanagement");
            add("org.kde.plasma.bluetooth");
            add("org.kde.plasma.notifications", "Plasmoid", hidden);
            add("org.kde.plasma.cameraindicator", "Plasmoid", disabled);
            add("org.plasmaw11.tray", "Plasmoid", disabled);
        }
        function test_popup_dismissal() {
            const controller = createTemporaryObject(compact, host);
            tryCompare(popup, "count", 1);
            popup.parent = dialog.mainItem;
            outside.show();
            try {
                tryCompare(outside, "active", true);
                mouseClick(expander);
                tryCompare(popup, "activeFocus", true);
                mouseClick(popup.itemAtIndex(0));
                verify(dialog.visible);
                mouseClick(surface);
                tryCompare(dialog, "visible", false);

                mouseClick(expander);
                tryCompare(popup, "activeFocus", true);
                const lower = popup.footerItem.children.find(item => item instanceof GridView);
                lower.forceActiveFocus();
                tryCompare(lower, "activeFocus", true);
                keyClick(Qt.Key_Escape);
                tryCompare(dialog, "visible", false);

                dialog.pinned = true;
                mouseClick(expander);
                tryCompare(popup, "activeFocus", true);
                mouseClick(surface);
                tryCompare(outside, "active", true);
                verify(dialog.visible);
                mouseClick(expander);
                tryCompare(dialog, "visible", false);
            } finally {
                dialog.hide();
                dialog.pinned = false;
                outside.hide();
                popup.parent = host;
                host.Window.window.requestActivate();
            }
        }
        function test_panel_heights() {
            const controller = createTemporaryObject(compact, host);
            tryCompare(bar, "count", 3);
            for (const height of [44, 46, 48]) {
                group.height = height;
                tryCompare(bar, "height", height);
                tryCompare(bar, "width", 120);
                tryVerify(() => bar.itemAtIndex(2)?.x === 80);
                compare(bar.itemAtIndex(2).height, height);
                compare(expander.x, 0);
                compare(bar.x, 40);
            }
        }
        function test_layout_and_restore() {
            const controller = compact.createObject(host);
            try {
                tryCompare(bar, "count", 3);
                tryVerify(() => expander.x < bar.x);
                compare(expander.width, 40);
                compare(bar.cellWidth, 40);
                tryCompare(popup, "count", 1);
                tryVerify(() => popup.footerItem && popup.footerItem.height > 0);
                const lower = popup.footerItem.children.find(item => item instanceof GridView);
                tryCompare(lower, "count", 1);
                compare(lower.Accessible.name, Qt.locale().name.startsWith("es")
                        ? "Más controles y aplicaciones" : "More controls and apps");
                tryVerify(() => lower.itemAtIndex(0) && bar.itemAtIndex(2) && popup.itemAtIndex(0));
                compare(bar.itemAtIndex(0).itemId, "org.kde.plasma.networkmanagement");
                compare(bar.itemAtIndex(1).itemId, "org.kde.plasma.volume");
                compare(bar.itemAtIndex(2).itemId, "org.plasmaw11.battery");
                compare(popup.itemAtIndex(0).itemId, "org.kde.plasma.notifications");
                compare(lower.itemAtIndex(0).itemId, "org.kde.plasma.bluetooth");
                compare(lower.itemAtIndex(0).index, -1);
                compare(lower.itemAtIndex(0).effectiveStatus, hidden);
                compare(lower.itemAtIndex(0).status, shown);
                const original = lower.itemAtIndex(0);
                items.setProperty(3, "status", hidden);
                tryCompare(original, "status", hidden);
                add("app", "StatusNotifier");
                add("app", "StatusNotifier");
                add("background", "BackgroundApp");
                tryCompare(lower, "count", 4);
                compare(lower.itemAtIndex(0), original);
                function checkBackground(row, expected) {
                    const index = lower.model.index(lower.itemAtIndex(row).index, 0);
                    verify(index.valid);
                    verify(index.model.hasOwnProperty("mapToSource"));
                    const source = index.model.mapToSource(index);
                    compare(source.model, items);
                    compare(source.row, expected);
                }
                tryVerify(() => lower.itemAtIndex(3));
                checkBackground(3, 9);
                items.remove(7);
                tryCompare(lower, "count", 3);
                tryVerify(() => lower.itemAtIndex(2)?.itemId === "background");
                checkBackground(2, 8);
                items.remove(4);
                tryCompare(popup, "count", 3);
                tryCompare(popup.footerItem, "height", 0);
            } finally {
                controller.destroy();
            }
            tryCompare(bar, "model", initial);
            compare(popup.model, initial);
            compare(popup.footer, null);
            compare(bar.cellWidth, 30);
            compare(expander.implicitWidth, 22);
            compare(group.layoutDirection, Qt.LeftToRight);
        }
        function test_privacy() {
            const controller = createTemporaryObject(compact, host);
            tryCompare(bar, "count", 3);
            add("plasmashell_microphone", "StatusNotifier");
            add("xdg-desktop-portal-kde", "StatusNotifier", shown, "media-record");
            items.set(5, {status: shown, effectiveStatus: shown});
            tryCompare(bar, "count", 6);
            items.remove(7, 2);
            items.set(5, {status: disabled, effectiveStatus: disabled});
            tryCompare(bar, "count", 3);
            items.remove(0);
            tryCompare(bar, "count", 2);
            add("org.kde.plasma.battery");
            tryCompare(bar, "count", 3);
            tryVerify(() => bar.itemAtIndex(2)?.itemId === "org.kde.plasma.battery");
        }
        function test_groups_when_status_changes() {
            const controller = createTemporaryObject(compact, host);
            for (const plugin of ["kdeconnect", "kscreen", "plasma.devicenotifier", "plasma.weather",
                                  "plasma.manage-inputmethod", "plasma.clipboard", "plasma.brightness"]) {
                add("org.kde." + plugin);
            }
            add("ArtCraft", "StatusNotifier");
            add("Cachy-Update", "StatusNotifier");
            tryCompare(bar, "count", 3);
            tryCompare(popup, "count", 6);
            const lower = popup.footerItem.children.find(item => item instanceof GridView);
            tryCompare(lower, "count", 5);
            function ids(grid) {
                return Array.from({length: grid.count}, (_, n) => grid.model.get(n).model.itemId);
            }
            compare(ids(popup), ["org.kde.plasma.notifications", "org.kde.plasma.manage-inputmethod",
                                "org.kde.plasma.weather", "org.kde.plasma.devicenotifier",
                                "org.kde.kscreen", "org.kde.kdeconnect"]);
            compare(ids(lower), ["org.kde.plasma.bluetooth", "org.kde.plasma.brightness",
                                "org.kde.plasma.clipboard", "ArtCraft", "Cachy-Update"]);
            items.set(4, {status: shown, effectiveStatus: shown});
            items.set(1, {status: hidden, effectiveStatus: hidden});
            items.set(3, {effectiveStatus: disabled});
            tryCompare(lower, "count", 4);
            compare(popup.count, 6);
            compare(bar.count, 3);
        }
        function test_navigation_and_scroll() {
            const controller = createTemporaryObject(compact, host);
            add("org.kde.plasma.manage-inputmethod");
            add("org.kde.kscreen");
            add("org.kde.kdeconnect");
            for (let i = 0; i < 20; ++i) add("new" + i, "StatusNotifier");
            tryCompare(popup, "count", 4);
            tryVerify(() => popup.footerItem && popup.footerItem.height > popup.height);
            const lower = popup.footerItem.children.find(item => item instanceof GridView);
            tryCompare(lower, "count", 21);
            popup.forceActiveFocus();
            popup.currentIndex = 3;
            keyClick(Qt.Key_Down);
            tryVerify(() => lower.activeFocus);
            compare(lower.currentIndex, 1);
            compare(popup.currentIndex, -1);
            keyClick(Qt.Key_Up);
            tryVerify(() => !lower.activeFocus && popup.activeFocus);
            compare(popup.currentIndex, 3);
            compare(lower.currentIndex, -1);
            keyClick(Qt.Key_Left);
            keyClick(Qt.Key_Down);
            tryVerify(() => lower.activeFocus);
            compare(lower.currentIndex, 0);
            for (let i = 0; i < 10; ++i) keyClick(Qt.Key_Down);
            tryCompare(lower, "currentIndex", 20);
            tryVerify(() => popup.contentY > 0);
            verify(popup.contentY + popup.height >= popup.footerItem.y + popup.footerItem.height);
        }
    }
}
