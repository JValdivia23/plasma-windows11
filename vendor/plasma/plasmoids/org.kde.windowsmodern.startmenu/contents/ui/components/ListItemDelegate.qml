/***************************************************************************
 *   License: GPL-3.0-or-later
 *   Author: Jeysef
 *
 *   Compact vertical-list row delegate for the pinned / all-apps left
 *   column.  Icon + name, hover highlight, keyboard activation.
 *   Right-click uses the shared in-dialog ContextMenu (declared at
 *   rootItem level) via Tools.buildAppActions so the menu is identical
 *   to what search results show.
 *
 *   When dragEnabled is true (PinnedPage), the delegate supports
 *   press-and-drag reordering via view.model.moveRow(from, to).
 ***************************************************************************/

import QtQuick
import QtCore

import org.kde.plasma.components as PlasmaComponents3
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

import "../code/theme.js" as Theme
import "../code/tools.js" as Tools
import "../code/controlMetrics.js" as ControlMetrics

Item {
    id: item

    signal activated

    readonly property bool inGrid: !!item.GridView.view
    // Grouped rows provide the original source-model context explicitly.
    // Native GridView/ListView delegates retain their existing behavior.
    property var suppliedView: null
    property var appData: typeof model === "undefined" ? ({}) : model
    readonly property var hostView: suppliedView || (inGrid ? item.GridView.view : item.ListView.view)
    readonly property bool currentApp: suppliedView
        ? suppliedView.currentIndex === itemIndex
        : (inGrid ? item.GridView.isCurrentItem : item.ListView.isCurrentItem)
    property bool gridMode: false
    width: hostView ? (inGrid ? hostView.cellWidth
        : (hostView.contentColumnWidth !== undefined ? hostView.contentColumnWidth : hostView.width))
        : (parent ? parent.width : 0)
    height: inGrid && hostView ? hostView.cellHeight
        : (showDescription ? Kirigami.Units.gridUnit * 2 : Math.floor(Kirigami.Units.gridUnit * 1.8))

    clip: !_dragging
    z: _dragging ? 10 : 0

    enabled: !item.appData.disabled

    property int itemIndex: item.appData.index ?? -1
    property int iconSize: Kirigami.Units.iconSizes.smallMedium
    property bool showDescription: false
    property string descriptionText: String(appData.description || "")
    property string trailingText: ""
    property var contextHandler: null
    property bool showInstallBadge: false
    readonly property bool newApplication: showInstallBadge && !!appData.isNewlyInstalled

    // Opt-in drag-to-reorder.  Only the pinned (favorites) list sets this;
    // the all-apps list is alphabetical and not reorderable.
    property bool dragEnabled: false

    Accessible.role: Accessible.MenuItem
    Accessible.name: appTitle.text
    Accessible.onPressAction: launchApp()

    // ── Drag state ─────────────────────────────────────────────────────
    // These properties are only mutated when dragEnabled is true.  They
    // track an in-progress drag initiated from pressAndHold or
    // press-then-move beyond a threshold.
    property bool _dragging: false
    property real _dragStartX: 0
    property real _dragOffsetX: 0
    property real _dragStartY: 0
    property real _dragOffsetY: 0

    // ── Hover background ───────────────────────────────────────────────
    Rectangle {
        id: hoverBackground
        objectName: "wmStartListItemHoverBackground"
        anchors.fill: parent
        radius: ControlMetrics.controlCornerRadius
        color: Kirigami.Theme.textColor
        opacity: {
            if (item._dragging) return 0;
            if (mouseArea.containsPress) return 0.12;
            if (mouseArea.containsMouse) return 0.07;
            if (item.hostView && item.hostView.activeFocus && item.currentApp) return 0.08;
            return 0;
        }
        Behavior on opacity { NumberAnimation { duration: ControlMetrics.microInteractionDuration } }
    }

    // ── Drop indicator line ────────────────────────────────────────────
    // A thin highlight bar marking the insertion point during a sibling's
    // drag.  Position depends on drag direction:
    //   - dragging UP (target < from): insert BEFORE this delegate → top edge
    //   - dragging DOWN (target > from): insert AFTER this delegate → bottom edge
    //   - target == from: no move, hide.
    Rectangle {
        id: dropIndicator
        visible: {
            var view = item.hostView
            if (!view || item.inGrid || item._dragging) return false
            if (view.dropTargetIndex !== item.itemIndex) return false
            return view.dropTargetIndex !== view.draggingIndex
        }
        anchors.left: parent.left
        anchors.right: parent.right
        height: 2
        radius: 1
        color: Kirigami.Theme.focusColor.a > 0 ? Kirigami.Theme.focusColor : Kirigami.Theme.highlightColor
        // Anchor to the top when dragging up, bottom when dragging down.
        anchors.top: {
            var view = item.hostView
            return (view && view.dropTargetIndex < view.draggingIndex) ? parent.top : undefined
        }
        anchors.bottom: {
            var view = item.hostView
            return (view && view.dropTargetIndex > view.draggingIndex) ? parent.bottom : undefined
        }
    }

    Rectangle {
        objectName: "wmStartListItemFocusBackground"
        anchors.fill: parent
        anchors.margins: 2
        radius: ControlMetrics.controlCornerRadius
        color: "transparent"
        border.color: Kirigami.Theme.focusColor.a > 0 ? Kirigami.Theme.focusColor : Kirigami.Theme.highlightColor
        border.width: 2
        visible: item.inGrid && item.dragEnabled && item.hostView && !item._dragging
            && item.hostView.dropTargetIndex === item.itemIndex
            && item.hostView.draggingIndex !== item.itemIndex
    }

    // ── Content row ────────────────────────────────────────────────────
    Item {
        id: contentWrapper
        anchors.fill: parent

        // Lift the content during a drag: follow the cursor vertically,
        // scale up slightly, and raise opacity for a "grabbed" feel.
        transform: [
            Translate {
                x: item._dragging ? item._dragOffsetX : 0
                y: item._dragging ? item._dragOffsetY : 0
            },
            Scale {
                xScale: item._dragging ? 1.02 : 1.0
                yScale: item._dragging ? 1.02 : 1.0
                origin.x: contentWrapper.width / 2
                origin.y: contentWrapper.height / 2
            }
        ]
        opacity: item._dragging ? Theme.draggingOpacity : Theme.opacityFull

        Behavior on opacity { NumberAnimation { duration: ControlMetrics.microInteractionDuration } }

        readonly property bool mirroredRow: !item.gridMode && item.LayoutMirroring.enabled
        readonly property real trailingReserve: trailingLabel.visible ? trailingLabel.width + 16 : 0
        readonly property real textSpanWidth: item.gridMode
            ? Math.max(0, contentWrapper.width - 2 * Kirigami.Units.smallSpacing)
            : Math.max(0, contentWrapper.width - (icon.width + 2 * Kirigami.Units.largeSpacing) - Kirigami.Units.smallSpacing - trailingReserve)

        ApplicationIcon {
            id: icon
            x: item.gridMode
                ? (parent.width - width) / 2
                : contentWrapper.mirroredRow
                ? parent.width - width - Kirigami.Units.largeSpacing
                : Kirigami.Units.largeSpacing
            y: item.gridMode ? 9 : (parent.height - height) / 2
            width: item.iconSize
            height: width
            animated: false
            roundToIconSize: false
            source: Tools.applicationIconSource(item.appData,
                    relative => StandardPaths.locate(StandardPaths.GenericDataLocation,
                        relative, StandardPaths.LocateFile),
                    Theme.isDark(Kirigami.Theme.backgroundColor))
            fallback: Tools.entryFallbackIcon(item.appData)
        }

        Column {
            id: textBlock
            x: item.gridMode
                ? Kirigami.Units.smallSpacing
                : contentWrapper.mirroredRow
                ? Kirigami.Units.smallSpacing + contentWrapper.trailingReserve
                : icon.x + icon.width + Kirigami.Units.largeSpacing
            y: item.gridMode ? icon.y + icon.height + 6 : (parent.height - height) / 2
            width: contentWrapper.textSpanWidth
            spacing: Kirigami.Units.smallSpacing / 2

            PlasmaComponents3.Label {
                id: appTitle
                width: parent.width
                horizontalAlignment: item.gridMode ? Text.AlignHCenter : (contentWrapper.mirroredRow ? Text.AlignRight : Text.AlignLeft)
                maximumLineCount: item.gridMode && !item.newApplication ? 2 : 1
                wrapMode: item.gridMode && !item.newApplication ? Text.WordWrap : Text.NoWrap
                elide: Text.ElideRight
                color: Kirigami.Theme.textColor
                font.pixelSize: item.gridMode ? Math.max(12, Kirigami.Theme.smallFont.pixelSize) : Math.max(12, Kirigami.Theme.defaultFont.pixelSize)
                text: item.appData.name || item.appData.display || ""
                textFormat: Text.PlainText
            }

            PlasmaComponents3.Label {
                objectName: "wmNewAppBadge"
                visible: item.newApplication
                width: parent.width
                horizontalAlignment: item.gridMode ? Text.AlignHCenter : (contentWrapper.mirroredRow ? Text.AlignRight : Text.AlignLeft)
                maximumLineCount: 1
                elide: Text.ElideRight
                color: Kirigami.Theme.focusColor.a > 0 ? Kirigami.Theme.focusColor : Kirigami.Theme.highlightColor
                font.pixelSize: Math.max(11, Kirigami.Theme.smallFont.pixelSize)
                text: i18n("New")
                textFormat: Text.PlainText
            }

            PlasmaComponents3.Label {
                visible: item.showDescription && !item.newApplication && text.length > 0
                width: parent.width
                horizontalAlignment: item.gridMode ? Text.AlignHCenter : (contentWrapper.mirroredRow ? Text.AlignRight : Text.AlignLeft)
                maximumLineCount: 1
                elide: Text.ElideRight
                color: Kirigami.Theme.disabledTextColor
                font: Kirigami.Theme.smallFont
                text: item.descriptionText
                textFormat: Text.PlainText
            }
        }
        PlasmaComponents3.Label {
            id: trailingLabel
            visible: !item.gridMode && item.trailingText.length > 0
            x: contentWrapper.mirroredRow ? 8 : Math.max(0, parent.width - width - 8)
            anchors.verticalCenter: parent.verticalCenter
            width: visible ? Math.min(implicitWidth, parent.width * 0.35) : 0
            text: item.trailingText
            textFormat: Text.PlainText
            elide: Text.ElideRight
            horizontalAlignment: contentWrapper.mirroredRow ? Text.AlignLeft : Text.AlignRight
            color: Kirigami.Theme.disabledTextColor
            font: Kirigami.Theme.smallFont
        }
    }

    // ── Mouse handling ─────────────────────────────────────────────────
    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true

        // Native tooltip surface, only when the app name is truncated.
        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            active: item.visible && appTitle.truncated && !mouseArea.pressed && !item._dragging
            mainText: appTitle.text
            textFormat: Text.PlainText
        }
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        preventStealing: item.dragEnabled && (pressedButtons & Qt.LeftButton) !== 0
        cursorShape: item._dragging ? Qt.DragMoveCursor : Qt.PointingHandCursor
        // Keep drag above sibling delegates so the lifted content paints
        // on top while being dragged.
        z: item._dragging ? 20 : 10

        // Drag threshold — distance the cursor must travel from the press
        // point before we treat it as a drag rather than a click.
        readonly property real dragThreshold: Kirigami.Units.gridUnit * 0.4

        property real _pressX: -1
        property real _pressY: -1
        property bool _mightDrag: false

        onPressed: mouse => {
            _pressX = mouse.x;
            _pressY = mouse.y;
            _mightDrag = item.dragEnabled && mouse.button === Qt.LeftButton;
        }

        onPositionChanged: mouse => {
            if (!_mightDrag || item._dragging) {
                if (item._dragging) updateDrag(mouse.x, mouse.y);
                return;
            }

            // Start a drag once the cursor moves past the threshold.
            if (_mightDrag) {
                var dx = mouse.x - _pressX;
                var dy = mouse.y - _pressY;
                if (Math.abs(dy) > mouseArea.dragThreshold || Math.abs(dx) > mouseArea.dragThreshold) {
                    beginDrag(mouse.x, mouse.y);
                }
            }
        }

        onReleased: mouse => {
            if (item._dragging) {
                updateDrag(mouse.x, mouse.y);
                endDrag();
                _mightDrag = false;
                _pressX = -1;
                _pressY = -1;
                return;
            }
            _mightDrag = false;
            _pressX = -1;
            _pressY = -1;

            // Releasing outside the tile is a cancel, not an application launch.
            if (mouse.x < 0 || mouse.y < 0 || mouse.x >= width || mouse.y >= height) return;
            var view = item.hostView;
            if (view) view.forceActiveFocus();
            if (mouse.button === Qt.RightButton) {
                openContextMenu(mouse.x, mouse.y);
                return;
            }
            launchApp();
        }

        onCanceled: {
            item._dragging = false;
            item._dragOffsetX = 0;
            item._dragOffsetY = 0;
            _mightDrag = false;
            if (item.dragEnabled && item.hostView) {
                item.hostView.draggingIndex = -1;
                item.hostView.dropTargetIndex = -1;
            }
        }

        onClicked: {
            // Suppress the implicit clicked on drag release — handled in onReleased.
            if (item._dragging) {
                // already ended in onReleased
            }
        }

        // ── Drag helpers ──────────────────────────────────────────────
        function beginDrag(localX, localY) {
            var view = item.hostView;
            if (!view || !view.model || typeof view.model.moveRow !== "function") return;

            item._dragging = true;
            item._dragStartX = localX;
            item._dragOffsetX = 0;
            item._dragStartY = localY;
            item._dragOffsetY = 0;
            view.draggingIndex = item.itemIndex;
            view.dropTargetIndex = item.itemIndex;
        }

        function updateDrag(localX, localY) {
            var view = item.hostView;
            if (!view) return;

            // Offset relative to the press point, mapped into view coords.
            var delta = localY - item._dragStartY;
            item._dragOffsetY = delta;
            if (item.inGrid) {
                item._dragOffsetX = localX - item._dragStartX;
                const visiblePoint = item.mapToItem(view, localX, localY);
                const inside = visiblePoint.x >= 0 && visiblePoint.x < view.width
                    && visiblePoint.y >= 0 && visiblePoint.y < view.height;
                const point = item.mapToItem(view.contentItem, localX, localY);
                view.dropTargetIndex = inside ? view.indexAt(point.x, point.y) : -1;
                return;
            }

            // Compute the drop target by counting how many siblings have
            // their centre ABOVE the dragged item's current centre.  That
            // count is the target index — it only changes when the dragged
            // item actually crosses a sibling's midpoint, so:
            //   - first item dragged up → 0 above → target 0 → no-op
            //   - last item dragged down → all above → target N-1 → no-op
            //   - slight drag without crossing a centre → no-op
            var myCenter = item.mapToItem(view, 0, item.height / 2).y + delta;
            var target = 0;
            for (var i = 0; i < view.count; i++) {
                if (i === item.itemIndex) continue;
                var other = view.itemAtIndex(i);
                if (!other) continue;
                var otherCenter = other.mapToItem(view, 0, other.height / 2).y;
                if (otherCenter < myCenter) {
                    target++;
                }
            }

            view.dropTargetIndex = target;
        }

        function endDrag() {
            var view = item.hostView;
            var from = item.itemIndex;
            var to = view ? view.dropTargetIndex : -1;

            item._dragging = false;
            item._dragOffsetX = 0;
            item._dragOffsetY = 0;

            if (view) {
                view.draggingIndex = -1;
                view.dropTargetIndex = -1;
            }

            // Perform the move.  moveRow(from, to) moves the row at
            // 'from' to position 'to' in the favorites model.  The model
            // emits the appropriate moveRows signals so the ListView
            // repositions delegates without a full reset.
            if (view && view.model && typeof view.model.moveRow === "function"
                    && to >= 0 && to !== from) {
                view.model.moveRow(from, to);
            }
        }
    }

    function launchApp() {
        var view = item.hostView
        if (view && typeof view.activateRow === "function") {
            view.activateRow(item.itemIndex);
            return;
        }
        if (view && view.model && typeof view.model.trigger === "function") {
            if (view.model.trigger(item.itemIndex, "", null))
                item.activated();
        }
    }

    function openContextMenu(localX, localY) {
        // A category is a navigation row, not a pinnable application.
        if (item.appData.isParent) return;
        if (item.contextHandler) {
            item.contextHandler(item.appData, item.itemIndex, localX, localY);
        }
    }

    Keys.onPressed: event => {
        if (event.key === Qt.Key_Enter || event.key === Qt.Key_Return) {
            event.accepted = true;
            launchApp();
        }
    }
}
