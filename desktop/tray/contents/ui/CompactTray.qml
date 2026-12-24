// SPDX-License-Identifier: GPL-3.0-or-later
pragma ComponentBehavior: Bound
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.extras as PlasmaExtras
import "order.js" as Order

Item {
    id: root
    required property var tray
    required property Item arrow
    required property string sectionTitle
    readonly property GridView panel: tray.visibleLayout
    readonly property var popup: tray.hiddenLayout
    readonly property int targetSize: Math.max(40, tray.itemSize + Kirigami.Units.largeSpacing)
    property bool ready: false
    visible: false

    // Keep the original model objects live. Plasma's ItemLoader expects
    // model, effectiveStatus and index; its delegates handle taps, wheel,
    // context menus, badges and the full views of the original applets.
    component Record: QtObject { required property var model }
    Instantiator {
        id: records
        model: root.tray.plasmoid.systemTrayModel
        delegate: Record {}
        onObjectAdded: root.schedule()
        onObjectRemoved: root.schedule()
    }
    Connections {
        target: records.model
        function onDataChanged() { root.schedule(); }
        function onLayoutChanged() { root.schedule(); }
        function onModelReset() { root.schedule(); }
        function onRowsMoved() { root.schedule(); }
    }
    ListModel { id: icons }
    // BackgroundAppItem follows the chain of proxy models to call the
    // native portal actions. Never identify a process by label or row order.
    component PopupModel: ListModel {
        function mapToSource(index) {
            const row = get(index.row)?.model;
            return records.model.index(row?.index ?? -1, 0);
        }
    }
    PopupModel { id: controls }
    PopupModel { id: more }

    function schedule() { Qt.callLater(sync); }
    function sync() {
        const rows = [];
        for (let i = 0; i < records.count; ++i) {
            const row = (records.objectAt(i) as Record)?.model;
            if (row && (row.effectiveStatus === PlasmaCore.Types.ActiveStatus
                        || row.effectiveStatus === PlasmaCore.Types.PassiveStatus)) {
                rows.push(row);
            }
        }
        const groups = Order.partition(rows, PlasmaCore.Types.PassiveStatus);
        Order.update(icons, groups.icons, PlasmaCore.Types.ActiveStatus, false);
        Order.update(controls, groups.controls, PlasmaCore.Types.PassiveStatus, false);
        Order.update(more, groups.more, PlasmaCore.Types.PassiveStatus, true);
        ready = true;
    }
    Component.onCompleted: schedule()
    // Drop bindings before the models they reference are destroyed.
    Component.onDestruction: ready = false

    // The bindings restore the original views and geometry when disabled.
    Binding { target: root.panel; property: "model"; value: icons; when: root.ready }
    Binding { target: root.popup; property: "model"; value: controls; when: root.ready }
    Binding { target: root.popup; property: "footer"; value: bottom; when: root.ready }
    Binding { target: root.panel; property: "cellWidth"; value: root.targetSize; when: root.ready }
    Binding { target: root.popup; property: "cellHeight"; value: Math.max(48, root.popup.delegateHeight); when: root.ready }
    Binding {
        target: root.panel.parent
        property: "layoutDirection"
        value: root.tray.reverseLayout ? Qt.LeftToRight : Qt.RightToLeft
        when: root.ready
    }
    Binding {
        target: root.panel
        property: "layoutDirection"
        value: root.tray.reverseLayout ? Qt.RightToLeft : Qt.LeftToRight
        when: root.ready
    }
    Binding { target: root.arrow; property: "implicitWidth"; value: root.targetSize; when: root.ready }
    Instantiator {
        model: root.arrow.children
        delegate: Binding {
            required property Item modelData
            target: modelData
            property: "scale"
            value: Math.min(1, root.tray.itemSize / root.targetSize)
            when: root.ready && modelData instanceof Kirigami.Icon
        }
    }

    // Both groups share the native ScrollView. A footer keeps the divider
    // out of keyboard navigation, including when the first group has odd size.
    Component {
        id: bottom
        Item {
            id: section
            width: root.popup.width
            height: more.count ? lower.y + lower.height : 0
            visible: more.count > 0

            Kirigami.Separator {
                id: line
                y: Kirigami.Units.largeSpacing
                width: parent.width
            }
            PlasmaComponents.Label {
                id: title
                anchors.top: line.bottom
                anchors.topMargin: Kirigami.Units.largeSpacing
                x: Kirigami.Units.smallSpacing
                width: parent.width - 2 * x
                text: root.sectionTitle
                font.bold: true
                opacity: 0.8
                elide: Text.ElideRight
                Accessible.role: Accessible.Heading
            }
            GridView {
                id: lower
                property bool usingPointer: false
                y: title.y + title.height + Kirigami.Units.smallSpacing
                width: parent.width
                height: Math.ceil(count / root.popup.columns) * cellHeight
                cellWidth: root.popup.cellWidth
                cellHeight: root.popup.cellHeight
                interactive: false
                model: more
                delegate: root.popup.delegate
                Accessible.name: root.sectionTitle
                highlight: PlasmaExtras.Highlight {}
                highlightMoveDuration: 0
                currentIndex: -1
                keyNavigationEnabled: true
                activeFocusOnTab: true
                KeyNavigation.up: root.popup
                // The footer is inside the first grid's focus scope. Entering
                // it does not trigger Plasma's normal focus-out handler.
                onActiveFocusChanged: {
                    if (!activeFocus) {
                        currentIndex = -1;
                        return;
                    }
                    const view = root.popup;
                    const column = Math.max(0, view.currentIndex) % view.columns;
                    view.currentIndex = -1;
                    if (currentIndex < 0) currentIndex = Math.min(column, count - 1);
                }
                Keys.onUpPressed: event => {
                    usingPointer = false;
                    const view = root.popup;
                    event.accepted = currentIndex < view.columns;
                    if (!event.accepted) return;
                    const lastRow = Math.floor((view.count - 1) / view.columns) * view.columns;
                    view.currentIndex = Math.min(lastRow + Math.max(0, currentIndex), view.count - 1);
                    view.currentItem?.forceActiveFocus(Qt.BacktabFocusReason);
                }
                Keys.onDownPressed: event => {
                    usingPointer = false;
                    event.accepted = Math.floor(currentIndex / root.popup.columns) === Math.ceil(count / root.popup.columns) - 1;
                }
                onCurrentIndexChanged: {
                    if (!activeFocus || currentIndex < 0 || usingPointer) return;
                    const view = root.popup;
                    const top = section.y + y + Math.floor(currentIndex / view.columns) * cellHeight;
                    view.contentY = Math.min(top, Math.max(view.contentY, top + cellHeight - view.height));
                }
                HoverHandler {
                    id: pointer
                    onPointChanged: {
                        if (!hovered) return;
                        lower.usingPointer = true;
                        if (root.popup.activeFocus && !lower.activeFocus) lower.forceActiveFocus(Qt.MouseFocusReason);
                        lower.currentIndex = lower.indexAt(point.position.x, point.position.y);
                    }
                    onHoveredChanged: if (!hovered) {
                        lower.usingPointer = false;
                        if (!lower.activeFocus) lower.currentIndex = -1;
                    }
                }
                Connections {
                    target: root.popup
                    function onCurrentIndexChanged() {
                        const view = root.popup;
                        if (!lower.activeFocus || view.currentIndex < 0) return;
                        if (lower.usingPointer) view.currentIndex = -1;
                        else view.currentItem?.forceActiveFocus(Qt.MouseFocusReason);
                    }
                }
            }
        }
    }
}
