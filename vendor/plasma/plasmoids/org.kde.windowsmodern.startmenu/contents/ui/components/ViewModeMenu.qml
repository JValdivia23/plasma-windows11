// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../code/startMenuMetrics.js" as Metrics

QQC2.Popup {
    id: menu
    property var modes: []
    property int currentMode: 0
    property int pendingMode: -1
    property Item anchorItem: null
    property bool acrylicEnabled: false
    readonly property rect materialRect: Qt.rect(x, y, width, height)
    readonly property Item materialSurface: background
    signal modeChosen(int mode)
    readonly property int rowExtent: Metrics.menuRowExtent(metrics.height)
    FontMetrics { id: metrics; font: Kirigami.Theme.defaultFont }

    // Keep the popup in the Plasma dialog's scene. Native popup windows can
    // lose their transient parent or be positioned in the wrong output space.
    popupType: QQC2.Popup.Item
    modal: true
    dim: false
    focus: true
    padding: Metrics.menuInset
    readonly property real preferredMenuWidth: Math.max(Metrics.viewModeMenuMinimumWidth, ...modes.map(label =>
        metrics.advanceWidth(label) + Metrics.menuGlyphSize + Metrics.viewModeMenuIconGap
            + 2 * Metrics.menuInset + Metrics.viewModeMenuRightReserve))
    width: Math.max(1, Math.min(
        parent ? parent.width - 2 * Metrics.popupEdgeInset : preferredMenuWidth,
        preferredMenuWidth))
    height: Math.max(1, Math.min(
        parent ? parent.height - 2 * Metrics.popupEdgeInset : Metrics.viewModeMenuFallbackHeight,
        modes.length * rowExtent + 2 * Metrics.menuInset))
    // Close on press outside while modal blockInput consumes the press,
    // preventing Qt 6.11 QQuickOverlay release-drop hangs when dim is false.
    closePolicy: QQC2.Popup.CloseOnEscape | QQC2.Popup.CloseOnPressOutside

    function openAt(button) {
        if (!parent || !button || !button.visible) return;
        if (visible) {
            close();
            return;
        }
        pendingMode = -1;
        anchorItem = button;
        const gap = Metrics.popupAnchorGap;
        const p = button.mapToItem(parent, 0, 0);
        const alignedX = button.LayoutMirroring.enabled ? p.x : p.x + button.width - width;
        x = Math.max(Metrics.popupEdgeInset,
            Math.min(alignedX, parent.width - width - Metrics.popupEdgeInset));
        const below = p.y + button.height + gap;
        const above = p.y - height - gap;
        y = below + height <= parent.height - Metrics.popupEdgeInset
            ? below : Math.max(Metrics.popupEdgeInset, above);
        open();
    }
    function choose(mode) {
        if (!opened || pendingMode >= 0 || mode < 0 || mode >= modes.length)
            return;
        pendingMode = mode;
        close();
    }
    onOpened: if (list.count > 0) {
        list.keyboardNavigation = !!menu.anchorItem && !!menu.anchorItem.visualFocus;
        list.currentIndex = Math.max(0, list.count - 1 - currentMode);
        list.positionViewAtIndex(list.currentIndex, ListView.Contain);
        list.forceActiveFocus();
    }
    onClosed: {
        const mode = pendingMode;
        pendingMode = -1;
        anchorItem = null;
        // A mode change can destroy the originating header. Dispatch only
        // after the stable popup has fully closed.
        if (mode >= 0) modeChosen(mode);
    }
    onCurrentModeChanged: if (opened && pendingMode < 0) close()
    onAnchorItemChanged: if (!anchorItem && visible) close()
    onWidthChanged: if (opened) close()
    onHeightChanged: if (opened) close()
    Connections {
        target: menu.anchorItem
        function onVisibleChanged() { if (!menu.anchorItem?.visible) menu.close(); }
    }

    // The three-row selector must not leave a partially transparent menu
    // over a replacement header during repeated open/choose/close cycles.
    // Keep its geometry and opacity stable, including the disabled-animation path.
    enter: Transition {}
    exit: Transition {}

    background: StartMenuBackground { acrylicEnabled: menu.acrylicEnabled }

    contentItem: ListView {
        id: list
        clip: true
        model: menu.modes.length
        interactive: contentHeight > height
        keyNavigationEnabled: false
        boundsBehavior: Flickable.StopAtBounds
        property bool keyboardNavigation: false
        Keys.onPressed: event => {
            switch (event.key) {
            case Qt.Key_Up:
            case Qt.Key_Down:
            case Qt.Key_Home:
            case Qt.Key_End:
                if (count > 0) {
                    keyboardNavigation = true;
                    const delta = event.key === Qt.Key_Up ? -1 : 1;
                    currentIndex = event.key === Qt.Key_Home ? 0
                        : event.key === Qt.Key_End ? count - 1
                        : Math.max(0, Math.min(count - 1, currentIndex + delta));
                    positionViewAtIndex(currentIndex, ListView.Contain);
                }
                break;
            case Qt.Key_Return:
            case Qt.Key_Enter:
            case Qt.Key_Space:
                if (!event.isAutoRepeat && currentIndex >= 0)
                    menu.choose(count - 1 - currentIndex);
                break;
            default:
                return;
            }
            event.accepted = true;
        }
        delegate: QQC2.ItemDelegate {
            id: entry
            required property int index
            readonly property int mode: menu.modes.length - 1 - index
            objectName: "wmViewMode_" + mode
            width: ListView.view.width
            height: menu.rowExtent
            text: menu.modes[mode]
            focusPolicy: Qt.NoFocus
            hoverEnabled: true
            leftPadding: Metrics.menuInset + 2
            rightPadding: Metrics.menuInset + 2
            topPadding: 0
            bottomPadding: 0
            readonly property bool rowHighlighted: list.keyboardNavigation
                ? (entry.ListView.isCurrentItem && list.activeFocus)
                : entry.hovered
            onHoveredChanged: if (hovered) list.keyboardNavigation = false
            contentItem: RowLayout {
                spacing: Metrics.viewModeMenuIconGap
                Item {
                    Layout.preferredWidth: Metrics.menuGlyphSize
                    Layout.preferredHeight: Metrics.menuGlyphSize
                    Layout.alignment: Qt.AlignVCenter
                    NativeGlyph {
                        anchors.fill: parent
                        roleName: "emblem-ok-symbolic"
                        opacity: menu.currentMode === entry.mode ? 1 : 0
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    text: entry.text
                    textFormat: Text.PlainText
                    font: metrics.font
                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }
            }
            background: Rectangle {
                radius: Metrics.menuRowRadius
                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g,
                    Kirigami.Theme.textColor.b, entry.down ? 0.12
                        : entry.rowHighlighted ? 0.08 : 0)
            }
            onClicked: menu.choose(mode)
        }
    }
}
