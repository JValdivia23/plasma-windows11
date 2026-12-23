// SPDX-License-Identifier: GPL-3.0-or-later
// Caption-button Snap Layouts: the same six layouts as the drag-to-top
// picker, in a compact interactive grid anchored to the maximize button.
import QtQuick
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

import "layouts.js" as Layouts

PlasmaCore.Window {
    id: picker

    signal cellChosen(int layout, int cell)
    signal dismissed()
    property bool keyboardMode: false
    property int selectedLayout: -1
    property int selectedCell: -1
    property rect screenGeometry: Qt.rect(0, 0, 1920, 1080)
    property rect workArea: Qt.rect(0, 0, 1, 1)
    property rect anchorRect: Qt.rect(0, 0, 1, 1)
    property size minimumWindowSize: Qt.size(0, 0)
    property size maximumWindowSize: Qt.size(0, 0)
    readonly property int gap: Layouts.diagramGap
    readonly property int cellGap: Layouts.captionCellGap
    readonly property int diagramColumns: Math.max(1, Math.min(2,
        Math.floor((screenGeometry.width - leftPadding - rightPadding + gap) / (Layouts.captionDiagramMaxWidth + gap))))
    readonly property int diagramWidth: Math.max(1, Math.min(Layouts.captionDiagramMaxWidth,
        Math.floor((screenGeometry.width - leftPadding - rightPadding - (diagramColumns - 1) * gap) / diagramColumns)))
    readonly property int diagramHeight: Math.max(1, Math.round(diagramWidth * Layouts.captionDiagramAspectRatio))
    readonly property int diagramRows: Math.ceil(Layouts.layouts.length / diagramColumns)

    visible: false
    property real revealOffsetY: 0
    // KWin's in-process InternalWindow delivers keyboard events and outside-click
    // popupDone() dismissal via PopupInputFilter only when Qt.Popup is set without
    // Qt.X11BypassWindowManagerHint. Keep hover mode passive so title-bar hover never
    // steals client focus.
    flags: (keyboardMode ? Qt.Popup : (Qt.X11BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus))
        | Qt.FramelessWindowHint
    onActiveChanged: if (visible && keyboardMode && !active) dismissed()
    onVisibleChanged: {
        if (visible && Kirigami.Units.shortDuration > 0) {
            pickerTranslateAnim.from = picker.y < picker.anchorRect.y ? 6 : -6;
            pickerEnterAnim.restart();
        } else {
            pickerEnterAnim.stop();
            grid.opacity = 1.0;
            picker.revealOffsetY = 0;
            if (!visible && keyboardMode)
                dismissed();
        }
    }
    width: diagramColumns * diagramWidth + (diagramColumns - 1) * gap + leftPadding + rightPadding
    height: diagramRows * diagramHeight + (diagramRows - 1) * gap + topPadding + bottomPadding

    function showFor(screen, area, anchor, minimum, maximum, keyboard = false) {
        screenGeometry = screen;
        workArea = area;
        anchorRect = anchor;
        minimumWindowSize = minimum;
        maximumWindowSize = maximum;
        if (!Layouts.hasFittingCell(area, minimum, maximum))
            return false;
        if (diagramWidth < 48 || width > screen.width || height > screen.height
            || area.width <= 0 || area.height <= 0)
            return false;
        const below = anchor.y + anchor.height + 6;
        const above = anchor.y - height - 6;
        const fitsBelow = below + height <= screen.y + screen.height;
        if (!keyboard && !fitsBelow && above < screen.y)
            return false; // Do not overlap the actual maximize button.
        const desiredY = fitsBelow ? below : above;
        x = Math.max(screen.x, Math.min(anchor.x + anchor.width - width, screen.x + screen.width - width));
        y = Math.max(screen.y, Math.min(desiredY, screen.y + screen.height - height));
        keyboardMode = keyboard;
        selectedLayout = -1;
        selectedCell = -1;
        if (keyboardMode)
            moveSelection(1);
        visible = true;
        if (keyboardMode) {
            requestActivate();
            grid.forceActiveFocus();
        }
        return true;
    }

    function fitsCell(cell) {
        return Layouts.fitsSize(Layouts.cellRect(workArea, cell), minimumWindowSize, maximumWindowSize);
    }

    function moveSelection(direction) {
        const cells = [];
        Layouts.layouts.forEach((layout, l) => layout.forEach((cell, c) => {
            if (fitsCell(cell))
                cells.push({ layout: l, cell: c });
        }));
        if (!cells.length)
            return;
        const index = cells.findIndex(c => c.layout === selectedLayout && c.cell === selectedCell);
        const next = cells[index < 0 ? (direction > 0 ? 0 : cells.length - 1)
            : (index + direction + cells.length) % cells.length];
        selectedLayout = next.layout;
        selectedCell = next.cell;
    }

    function inside(point, rect, padding) {
        return point.x >= rect.x - padding && point.x <= rect.x + rect.width + padding
            && point.y >= rect.y - padding && point.y <= rect.y + rect.height + padding;
    }

    function containsPointer(point) {
        const popup = Qt.rect(x, y, width, height);
        // Include the small gap between the anchor and popup, without
        // retaining the picker over unrelated title-bar controls.
        if (inside(point, anchorRect, 4) || inside(point, popup, 4))
            return true;
        const corridor = Qt.rect(anchorRect.x, Math.min(anchorRect.y, y),
            anchorRect.width, Math.max(anchorRect.y + anchorRect.height, y + height) - Math.min(anchorRect.y, y));
        return inside(point, corridor, 2);
    }

    mainItem: Grid {
        id: grid
        focus: picker.keyboardMode
        Keys.onPressed: event => {
            if (!picker.keyboardMode)
                return;
            switch (event.key) {
            case Qt.Key_Escape:
                picker.dismissed();
                break;
            case Qt.Key_Left:
            case Qt.Key_Up:
            case Qt.Key_Backtab:
                picker.moveSelection(-1);
                break;
            case Qt.Key_Right:
            case Qt.Key_Down:
            case Qt.Key_Tab:
                picker.moveSelection(event.modifiers & Qt.ShiftModifier ? -1 : 1);
                break;
            case Qt.Key_Return:
            case Qt.Key_Enter:
            case Qt.Key_Space:
                if (!event.isAutoRepeat && picker.selectedLayout >= 0 && picker.selectedCell >= 0)
                    picker.cellChosen(picker.selectedLayout, picker.selectedCell);
                break;
            default:
                return;
            }
            event.accepted = true;
        }
        Kirigami.Theme.colorSet: Kirigami.Theme.Window
        Kirigami.Theme.inherit: false
        readonly property bool isDark: Kirigami.Theme.backgroundColor.hslLightness < 0.5
        readonly property real zoneStrokeAlpha: isDark ? 0.32 : 0.18
        readonly property real disabledStrokeAlpha: isDark ? 0.14 : 0.09
        columns: picker.diagramColumns
        spacing: picker.gap
        transform: Translate { y: picker.revealOffsetY }

        ParallelAnimation {
            id: pickerEnterAnim
            NumberAnimation {
                target: grid
                property: "opacity"
                from: 0.0
                to: 1.0
                duration: 140
                easing.type: Easing.BezierSpline
                easing.bezierCurve: [0, 0, 0, 1, 1, 1]
            }
            NumberAnimation {
                id: pickerTranslateAnim
                target: picker
                property: "revealOffsetY"
                from: -6
                to: 0
                duration: 140
                easing.type: Easing.BezierSpline
                easing.bezierCurve: [0, 0, 0, 1, 1, 1]
            }
        }

        Repeater {
            model: Layouts.layouts.length
            Item {
                id: diagram
                required property int index
                width: picker.diagramWidth
                height: picker.diagramHeight

                Repeater {
                    model: Layouts.layouts[diagram.index]
                    Rectangle {
                        id: cell
                        required property var modelData
                        required property int index
                        x: modelData[0] * diagram.width + picker.cellGap / 2
                        y: modelData[1] * diagram.height + picker.cellGap / 2
                        width: Math.max(0, modelData[2] * diagram.width - picker.cellGap)
                        height: Math.max(0, modelData[3] * diagram.height - picker.cellGap)
                        radius: Layouts.captionCellRadius
                        enabled: picker.fitsCell(modelData)
                        readonly property bool highlighted: hit.containsMouse || (picker.keyboardMode
                            && picker.selectedLayout === diagram.index && picker.selectedCell === index)
                        color: enabled && highlighted ? Kirigami.Theme.highlightColor : Qt.alpha(Kirigami.Theme.textColor, enabled ? 0.10 : 0.04)
                        border.width: Layouts.cellBorderWidth
                        border.color: enabled && highlighted
                            ? Kirigami.Theme.highlightColor
                            : Qt.alpha(Kirigami.Theme.textColor, enabled ? grid.zoneStrokeAlpha : grid.disabledStrokeAlpha)
                        Behavior on color {
                            ColorAnimation { duration: Kirigami.Units.shortDuration > 0 ? 90 : 0 }
                        }
                        Behavior on border.color {
                            ColorAnimation { duration: Kirigami.Units.shortDuration > 0 ? 90 : 0 }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: (typeof i18nd === "function"
                            ? i18nd("plasma_applet_org.kde.windowsmodern.startmenu", "Layout %1, position %2", diagram.index + 1, index + 1)
                            : qsTr("Layout %1, position %2").arg(diagram.index + 1).arg(index + 1))
                        Accessible.onPressAction: if (enabled) picker.cellChosen(diagram.index, index)

                        MouseArea {
                            id: hit
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: picker.cellChosen(diagram.index, cell.index)
                        }
                    }
                }
            }
        }
    }
}
