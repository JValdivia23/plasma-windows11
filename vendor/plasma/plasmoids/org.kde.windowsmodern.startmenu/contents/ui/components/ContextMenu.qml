// SPDX-License-Identifier: GPL-3.0-or-later
// One scene-local popup for all Start context menus.
import QtQuick
import QtQuick.Window
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../code/startMenuMetrics.js" as Metrics
import "../code/tools.js" as Tools

Item {
    id: contextMenu
    signal actionTriggered(string actionId, var argument, var context)
    signal closed
    readonly property bool opened: menuOpen
    property bool menuOpen: false
    property var context: ({})
    property var actions: []
    property var menuStack: []
    property Item returnFocus: null
    property bool acrylicEnabled: false
    readonly property rect materialRect: Qt.rect(popup.x, popup.y + popup.revealOffsetY,
                                                popup.width, popup.height)
    readonly property Item materialSurface: popup.background
    z: 100
    readonly property int rowHeight: Metrics.menuRowExtent(metrics.height)
    readonly property int separatorHeight: Metrics.menuSeparatorHeight
    readonly property int gap: Metrics.popupEdgeInset

    FontMetrics { id: metrics; font: Kirigami.Theme.defaultFont }

    // Every source model can change while a menu is open (not just All
    // Apps). Discard captured row indexes before an action can use them.
    component ModelGuard: Connections {
        ignoreUnknownSignals: true
        function onModelReset() { contextMenu.close(); }
        function onRowsInserted() { contextMenu.close(); }
        function onRowsRemoved() { contextMenu.close(); }
        function onRowsMoved() { contextMenu.close(); }
        function onLayoutChanged() { contextMenu.close(); }
        function onDataChanged() { contextMenu.close(); }
    }
    ModelGuard {
        target: contextMenu.opened && typeof contextMenu.context.model === "object"
            ? contextMenu.context.model : null
    }
    ModelGuard {
        target: contextMenu.opened && contextMenu.context.resolvedModel !== contextMenu.context.model
            && typeof contextMenu.context.resolvedModel === "object" ? contextMenu.context.resolvedModel : null
    }

    function selectable(index) {
        const action = actions[index];
        return !!action && action.type !== "separator"
            && action.enabled !== false
            && (typeof action.actionId === "string"
                || (Array.isArray(action.subActions) && action.subActions.length > 0));
    }

    function measureAndPlace(actionList, localX, localY) {
        actions = actionList;
        let widest = 0;
        let wantedHeight = 2 * Metrics.menuInset;
        for (const action of actions) {
            wantedHeight += action.type === "separator" ? separatorHeight : rowHeight;
            widest = Math.max(widest, metrics.advanceWidth(action.text || "") + (action.shortcut ? metrics.advanceWidth(action.shortcut) + Metrics.contextMenuShortcutGap : 0));
        }
        popup.width = Math.min(width - 2 * gap, Math.max(Metrics.contextMenuMinimumWidth, Math.min(Metrics.contextMenuMaximumWidth, widest + Metrics.contextMenuWidthPadding)));
        popup.height = Math.min(height - 2 * gap, wantedHeight);
        popup.x = Math.max(gap, Math.min(localX, width - popup.width - gap));
        const below = localY + Metrics.popupAnchorGap;
        const above = localY - popup.height - Metrics.popupAnchorGap;
        popup.y = Math.max(gap, Math.min(below + popup.height <= height - gap ? below : above,
                                        height - popup.height - gap));
    }

    function step(direction) {
        let index = list.currentIndex;
        if (index < 0 && direction < 0) index = 0;
        for (let n = 0; n < actions.length; ++n) {
            index = (index + direction + actions.length) % actions.length;
            if (selectable(index)) {
                list.currentIndex = index;
                list.positionViewAtIndex(index, ListView.Contain);
                return;
            }
        }
    }

    function activate(index) {
        if (!opened || !selectable(index)) return;
        const chosen = actions[index];
        if (chosen.menuBack) {
            back();
            return;
        }
        if (Array.isArray(chosen.subActions) && chosen.subActions.length > 0) {
            menuStack = menuStack.concat([{actions, index, x: popup.x, y: popup.y,
                                          width: popup.width, height: popup.height}]);
            const backIcon = Qt.application.layoutDirection === Qt.RightToLeft
                ? "go-next-symbolic" : "go-previous-symbolic";
            const backRow = {text: i18n("Back"), icon: backIcon,
                             actionId: "", menuBack: true};
            measureAndPlace([backRow, ...chosen.subActions], popup.x, popup.y - Metrics.popupAnchorGap);
            list.currentIndex = -1;
            list.forceActiveFocus();
            return;
        }
        const details = context;
        close();
        actionTriggered(chosen.actionId, chosen.actionArgument ?? null, details);
    }

    function back() {
        if (!opened || menuStack.length === 0)
            return false;
        const parentMenu = menuStack[menuStack.length - 1];
        menuStack = menuStack.slice(0, -1);
        actions = parentMenu.actions;
        popup.x = parentMenu.x;
        popup.y = parentMenu.y;
        popup.width = parentMenu.width;
        popup.height = parentMenu.height;
        list.currentIndex = parentMenu.index;
        list.forceLayout();
        list.positionViewAtIndex(parentMenu.index, ListView.Contain);
        list.forceActiveFocus(Qt.PopupFocusReason);
        return true;
    }

    function open(actionList, localX, localY, details) {
        if (!actionList || !actionList.length || width <= 2 * gap || height <= 2 * gap)
            return;
        if (!opened)
            returnFocus = contextMenu.Window.window?.activeFocusItem ?? null;
        menuStack = [];
        context = details || ({});
        measureAndPlace(actionList, localX, localY);
        menuOpen = true;
        list.currentIndex = -1;
        list.forceActiveFocus(Qt.PopupFocusReason);
    }

    function handleEscape(autoRepeat) {
        if (!autoRepeat && !back())
            close();
    }

    function close() {
        if (!opened) return;
        const previous = returnFocus;
        returnFocus = null;
        menuOpen = false;
        actions = [];
        menuStack = [];
        context = ({});
        if (contextMenu.Window.window?.visible && previous && previous.visible && previous.enabled)
            previous.forceActiveFocus(Qt.PopupFocusReason);
        closed();
    }
    onWidthChanged: if (opened) close()
    onHeightChanged: if (opened) close()

    // Keep the complete outside-click gesture in the Start scene. A modal
    // QQuickOverlay inside the applet dialog can lose pointer releases.
    MouseArea {
        anchors.fill: parent
        visible: contextMenu.opened
        acceptedButtons: Qt.AllButtons
        onClicked: contextMenu.close()
        onWheel: wheel => { wheel.accepted = true; }
    }

    QQC2.Control {
        id: popup
        objectName: "wmStartContextPopup"
        parent: contextMenu
        readonly property bool opened: contextMenu.opened
        visible: opened
        property real revealOffsetY: 0
        transform: Translate { y: popup.revealOffsetY }
        onOpenedChanged: {
            if (opened && Kirigami.Units.shortDuration > 0) {
                popupEnterAnim.restart();
            } else {
                popupEnterAnim.stop();
                opacity = 1;
                revealOffsetY = 0;
            }
        }
        ParallelAnimation {
            id: popupEnterAnim
            NumberAnimation {
                target: popup
                property: "opacity"
                from: 0.0
                to: 1.0
                duration: 110
                easing.type: Easing.OutCubic
            }
            NumberAnimation {
                target: popup
                property: "revealOffsetY"
                from: -5
                to: 0
                duration: 140
                easing.type: Easing.OutCubic
            }
        }
        padding: Metrics.menuInset
        topPadding: Metrics.menuInset
        bottomPadding: Metrics.menuInset
        leftPadding: Metrics.menuInset
        rightPadding: Metrics.menuInset
        background: StartMenuBackground {
            acrylicEnabled: contextMenu.acrylicEnabled
            // The menu's padding is not an outside-click dismissal target.
            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.AllButtons
                onWheel: wheel => { wheel.accepted = true; }
            }
        }
        contentItem: ListView {
            id: list
            model: contextMenu.actions
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            keyNavigationEnabled: false
            HoverHandler { id: menuHover }
            QQC2.ScrollBar.vertical: StartScrollBar {
                viewportHovered: menuHover.hovered
                scrolling: list.moving
            }
            Keys.onPressed: event => {
                switch (event.key) {
                case Qt.Key_Up: contextMenu.step(-1); break;
                case Qt.Key_Down: contextMenu.step(1); break;
                case Qt.Key_Return:
                case Qt.Key_Enter:
                case Qt.Key_Space:
                    if (!event.isAutoRepeat) contextMenu.activate(currentIndex);
                    break;
                case Qt.Key_Left:
                case Qt.Key_Right: {
                    const forward = Qt.application.layoutDirection === Qt.RightToLeft
                        ? Qt.Key_Left : Qt.Key_Right;
                    if (event.key === forward) {
                        const action = contextMenu.actions[currentIndex];
                        if (!event.isAutoRepeat && action?.subActions?.length)
                            contextMenu.activate(currentIndex);
                    } else if (!event.isAutoRepeat) {
                        contextMenu.back();
                    }
                    break;
                }
                case Qt.Key_Escape:
                    contextMenu.handleEscape(event.isAutoRepeat);
                    break;
                default: return;
                }
                event.accepted = true;
            }
            delegate: QQC2.ItemDelegate {
                id: row
                required property int index
                required property var modelData
                readonly property bool separator: modelData.type === "separator"
                width: list.width
                height: separator ? contextMenu.separatorHeight : contextMenu.rowHeight
                topPadding: 0
                bottomPadding: 0
                topInset: 0
                bottomInset: 0
                leftPadding: Metrics.menuTextInset
                rightPadding: Metrics.menuTextInset
                enabled: contextMenu.selectable(index)
                focusPolicy: Qt.NoFocus
                text: modelData.text || ""
                background: Rectangle {
                    radius: Metrics.menuRowRadius
                    color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g,
                        Kirigami.Theme.textColor.b, row.separator ? 0
                            : row.down ? 0.12 : row.hovered || (row.ListView.isCurrentItem && list.activeFocus) ? 0.08 : 0)
                }
                Rectangle {
                    visible: row.separator
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: Metrics.contextMenuSeparatorInset
                    anchors.rightMargin: Metrics.contextMenuSeparatorInset
                    anchors.verticalCenter: parent.verticalCenter
                    height: Metrics.contextMenuSeparatorThickness
                    color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.10)
                }
                contentItem: RowLayout {
                    visible: !row.separator
                    spacing: Metrics.menuIconGap
                    Item {
                        Layout.preferredWidth: Metrics.menuGlyphSize
                        Layout.preferredHeight: Metrics.menuGlyphSize
                        Layout.alignment: Qt.AlignVCenter
                        readonly property bool recentDocumentRow: row.modelData.actionId === "_kicker_recentDocument"
                        readonly property bool sectionTitleRow: row.modelData.type === "title"
                        readonly property string resolvedRole: Tools.actionIconRole(row.modelData)
                        readonly property string fallbackRole: Tools.actionFallbackIconRole(row.modelData)
                        NativeGlyph {
                            id: actionGlyph
                            objectName: "wmStartActionGlyph"
                            anchors.fill: parent
                            // Same 12-DIP optical Close/Exit glyph in the
                            // 16-DIP slot as the taskbar's nativeMenuIcon().
                            readonly property bool compactClose: /(?:^|\/)(?:window-close|application-exit)(?:-symbolic)?\.svg$/.test(nativeSource)
                            anchors.margins: compactClose ? Metrics.menuGlyphSize / 8 : 0
                            visible: nativeSource.length > 0
                            roleName: parent.recentDocumentRow
                                ? (!row.modelData.icon ? "document-open-symbolic" : "")
                                : parent.resolvedRole
                            fallbackRoleName: parent.recentDocumentRow ? "" : parent.fallbackRole
                        }
                        Kirigami.Icon {
                            objectName: "wmStartRecentDocumentIcon"
                            anchors.fill: parent
                            visible: parent.recentDocumentRow && !!row.modelData.icon
                            source: visible ? row.modelData.icon : ""
                            fallback: parent.recentDocumentRow ? "application-octet-stream" : ""
                            isMask: false
                            color: Kirigami.Theme.textColor
                            roundToIconSize: false
                            active: false
                        }
                    }
                    QQC2.Label {
                        Layout.fillWidth: true
                        text: row.text
                        font: metrics.font
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                    }
                    QQC2.Label {
                        visible: !!row.modelData.shortcut
                        text: row.modelData.shortcut || ""
                        elide: Text.ElideRight
                        opacity: 0.65
                        font: metrics.font
                        textFormat: Text.PlainText
                    }
                    Item {
                        visible: Array.isArray(row.modelData.subActions) && row.modelData.subActions.length > 0
                        Layout.preferredWidth: 12
                        Layout.preferredHeight: 12
                        Layout.alignment: Qt.AlignVCenter
                        NativeGlyph {
                            anchors.fill: parent
                            roleName: row.LayoutMirroring.enabled ? "go-previous-symbolic" : "go-next-symbolic"
                            opacity: 0.7
                        }
                    }
                }
                onClicked: contextMenu.activate(index)
            }
        }
    }
}
