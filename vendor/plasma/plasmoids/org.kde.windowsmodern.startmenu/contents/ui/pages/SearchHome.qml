// SPDX-License-Identifier: GPL-3.0-or-later
// Empty-query search landing page. The existing Kicker models own the
// recommendations, application launch and privacy policy. No online ads.
import QtQuick
import QtCore
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../components"
import "../code/controlMetrics.js" as ControlMetrics
import "../code/tools.js" as Tools
import "../code/theme.js" as Theme
import "../code/startMenuMetrics.js" as StartMetrics

Item {
    id: home
    objectName: "wmSearchHome"
    property var suggestedModel: null
    property var topAppsModel: null
    property bool showQuickSearches: true
    signal searchRequested(string query)
    signal applicationActivated()
    signal contextRequested(var entry, var sourceModel, int row, real x, real y)
    readonly property color ink: Kirigami.Theme.textColor
    readonly property bool twoColumns: width >= 480 && suggestions.count > 0
        && (showQuickSearches || topApps.count > 0)
    readonly property var quickSearches: [
        { label: i18n("Notification settings"), query: i18n("Notifications") },
        { label: i18n("Sound settings"), query: i18n("Sound") },
        { label: i18n("Bluetooth settings"), query: i18n("Bluetooth") },
        { label: i18n("Display settings"), query: i18n("Display") },
        { label: i18n("Color settings"), query: i18n("Colors") },
        { label: i18n("Search settings"), query: i18n("Search") }
    ]

    function focusFirst() {
        const first = suggestions.itemAtIndex(0) || (showQuickSearches ? quickRepeater.itemAt(0) : null)
            || topApps.itemAtIndex(0)?.children[0];
        if (first) first.forceActiveFocus();
    }

    function launch(modelObject, row) {
        if (modelObject && typeof modelObject.trigger === "function"
                && modelObject.trigger(row, "", null)) {
            applicationActivated();
        }
    }

    component EntryButton: QQC2.Button {
        id: entry
        property var iconEntry: null
        property var actionModel: null
        property int actionRow: -1
        property bool tile: false
        padding: 0
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        Accessible.name: text

        function requestContext(localX, localY) {
            if (!enabled || !iconEntry || !actionModel || actionRow < 0)
                return;
            const pos = entry.mapToItem(home, localX, localY);
            home.contextRequested(iconEntry, actionModel, actionRow, pos.x, pos.y);
        }

        TapHandler {
            acceptedButtons: Qt.RightButton
            onTapped: (eventPoint, button) => entry.requestContext(eventPoint.position.x, eventPoint.position.y)
        }
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Menu || (event.key === Qt.Key_F10 && (event.modifiers & Qt.ShiftModifier))) {
                event.accepted = true;
                if (!event.isAutoRepeat)
                    entry.requestContext(entry.width / 2, entry.height / 2);
            }
        }

        background: Rectangle {
            radius: ControlMetrics.controlCornerRadius
            color: Qt.rgba(home.ink.r, home.ink.g, home.ink.b,
                entry.down ? 0.12 : entry.hovered || entry.activeFocus ? 0.09 : entry.tile ? 0.045 : 0)
            border.width: entry.activeFocus ? 1 : 0
            border.color: Kirigami.Theme.focusColor.a > 0 ? Kirigami.Theme.focusColor : Kirigami.Theme.highlightColor
            Behavior on color { ColorAnimation { duration: ControlMetrics.microInteractionDuration } }
        }
        contentItem: Item {
            readonly property bool mirroredRow: !entry.tile && entry.LayoutMirroring.enabled
            ApplicationIcon {
                id: entryIcon
                width: entry.tile ? StartMetrics.gridAppIconSize : StartMetrics.listAppIconSize
                height: width
                x: entry.tile
                    ? (parent.width - width) / 2
                    : parent.mirroredRow ? parent.width - width - 10 : 10
                y: entry.tile ? 15 : (parent.height - height) / 2
                source: Tools.applicationIconSource(entry.iconEntry,
                    relative => StandardPaths.locate(StandardPaths.GenericDataLocation,
                        relative, StandardPaths.LocateFile),
                    Theme.isDark(Kirigami.Theme.backgroundColor))
                fallback: Tools.entryFallbackIcon(entry.iconEntry)
                roundToIconSize: false
                animated: false
            }
            Text {
                x: entry.tile
                    ? 6
                    : parent.mirroredRow ? 6 : entryIcon.x + entryIcon.width + 10
                y: entry.tile ? entryIcon.y + entryIcon.height + 8 : (parent.height - height) / 2
                width: entry.tile
                    ? Math.max(0, parent.width - 12)
                    : Math.max(0, parent.width - entryIcon.width - 26)
                text: entry.text
                color: home.ink
                textFormat: Text.PlainText
                font.family: Kirigami.Theme.defaultFont.family
                font.pixelSize: Math.max(12, Kirigami.Theme.smallFont.pixelSize)
                elide: Text.ElideRight
                horizontalAlignment: entry.tile ? Text.AlignHCenter : (parent.mirroredRow ? Text.AlignRight : Text.AlignLeft)
            }
        }
    }

    Flickable {
        id: viewport
        anchors.fill: parent
        clip: true
        contentWidth: width
        contentHeight: contentGrid.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        HoverHandler { id: homeHover }
        QQC2.ScrollBar.vertical: StartScrollBar {
            viewportHovered: homeHover.hovered
            scrolling: viewport.moving || viewport.flicking
        }

        GridLayout {
            id: contentGrid
            width: viewport.width
            columns: home.twoColumns ? 2 : 1
            columnSpacing: 16
            rowSpacing: 18

            Text {
                visible: suggestions.count === 0 && topApps.count === 0 && !home.showQuickSearches
                Layout.fillWidth: true
                text: i18n("Type here to search")
                textFormat: Text.PlainText
                color: home.ink
                opacity: 0.7
                font.family: Kirigami.Theme.defaultFont.family
                font.pixelSize: Math.max(13, Kirigami.Theme.defaultFont.pixelSize)
                wrapMode: Text.Wrap
            }

            ColumnLayout {
                visible: suggestions.count > 0
                Layout.alignment: Qt.AlignTop
                Layout.preferredWidth: home.twoColumns ? Math.floor((viewport.width - 16) * 0.4) : viewport.width
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 8
                Text {
                    text: i18n("Suggested")
                    textFormat: Text.PlainText
                    Accessible.role: Accessible.StaticText
                    Accessible.name: text
                    color: home.ink
                    font.family: Kirigami.Theme.defaultFont.family
                    font.pixelSize: Math.max(14, Kirigami.Theme.defaultFont.pixelSize)
                    font.weight: Font.DemiBold
                }
                ListView {
                    id: suggestions
                    objectName: "wmSearchSuggestions"
                    readonly property int rowExtent: Math.max(46, Math.ceil(Kirigami.Theme.smallFont.pixelSize) + 28)
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(10, count) * rowExtent
                    model: home.suggestedModel
                    interactive: false
                    clip: true
                    currentIndex: -1
                    delegate: EntryButton {
                        required property int index
                        required property var model
                        objectName: "wmSuggested_" + index
                        width: ListView.view.width
                        height: suggestions.rowExtent
                        visible: index < 10
                        enabled: visible && !model.disabled
                        text: model.display || ""
                        iconEntry: model
                        actionModel: home.suggestedModel
                        actionRow: index
                        onClicked: home.launch(home.suggestedModel, index)
                    }
                }
            }

            ColumnLayout {
                visible: home.showQuickSearches || topApps.count > 0
                Layout.alignment: Qt.AlignTop
                Layout.fillWidth: true
                Layout.preferredWidth: home.twoColumns ? Math.floor((viewport.width - 16) * 0.6) : viewport.width
                Layout.minimumWidth: 0
                spacing: 12
                Text {
                    visible: home.showQuickSearches
                    text: i18n("Quick searches")
                    textFormat: Text.PlainText
                    Accessible.role: Accessible.StaticText
                    Accessible.name: text
                    color: home.ink
                    font.family: Kirigami.Theme.defaultFont.family
                    font.pixelSize: Math.max(14, Kirigami.Theme.defaultFont.pixelSize)
                    font.weight: Font.DemiBold
                }
                Rectangle {
                    Layout.fillWidth: true
                    visible: home.showQuickSearches
                    implicitHeight: chips.implicitHeight + 24
                    objectName: "wmSearchQuickSearchSurface"
                    radius: ControlMetrics.cardSurfaceRadius
                    color: Qt.rgba(home.ink.r, home.ink.g, home.ink.b, 0.045)
                    Flow {
                        id: chips
                        x: 12
                        y: 12
                        width: Math.max(1, parent.width - 24)
                        spacing: 8
                        layoutDirection: home.LayoutMirroring.enabled ? Qt.RightToLeft : Qt.LeftToRight
                        Repeater {
                            id: quickRepeater
                            model: home.showQuickSearches ? home.quickSearches : []
                            delegate: QQC2.Button {
                                id: chip
                                required property int index
                                required property var modelData
                                objectName: "wmQuickSearch_" + index
                                width: Math.max(1, Math.min(chips.width, implicitWidth))
                                implicitWidth: chipLabel.implicitWidth + 24
                                implicitHeight: Math.max(32, Math.ceil(chipLabel.implicitHeight) + 12)
                                height: implicitHeight
                                padding: 0
                                text: modelData.label
                                hoverEnabled: true
                                focusPolicy: Qt.StrongFocus
                                Accessible.name: text
                                background: Rectangle {
                                    radius: height / 2
                                    color: Qt.rgba(home.ink.r, home.ink.g, home.ink.b,
                                        chip.down ? 0.16 : chip.hovered || chip.activeFocus ? 0.12 : 0.06)
                                    border.width: chip.activeFocus ? 1 : 0
                                    border.color: Kirigami.Theme.focusColor.a > 0 ? Kirigami.Theme.focusColor : Kirigami.Theme.highlightColor
                                    Behavior on color { ColorAnimation { duration: ControlMetrics.microInteractionDuration } }
                                }
                                contentItem: Text {
                                    id: chipLabel
                                    text: chip.text
                                    textFormat: Text.PlainText
                                    color: home.ink
                                    font.family: Kirigami.Theme.defaultFont.family
                                    font.pixelSize: Math.max(13, Kirigami.Theme.smallFont.pixelSize)
                                    elide: Text.ElideRight
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                                onClicked: home.searchRequested(modelData.query)
                            }
                        }
                    }
                }
                Text {
                    visible: topApps.count > 0
                    Layout.topMargin: 8
                    text: i18n("Top apps")
                    textFormat: Text.PlainText
                    Accessible.role: Accessible.StaticText
                    Accessible.name: text
                    color: home.ink
                    font.family: Kirigami.Theme.defaultFont.family
                    font.pixelSize: Math.max(14, Kirigami.Theme.defaultFont.pixelSize)
                    font.weight: Font.DemiBold
                }
                GridView {
                    id: topApps
                    objectName: "wmSearchTopApps"
                    readonly property int columns: width >= 240 ? 3 : width >= 140 ? 2 : 1
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.ceil(Math.min(count, 6) / columns) * cellHeight
                    visible: count > 0
                    cellWidth: Math.max(1, Math.floor(width / columns))
                    cellHeight: 100
                    interactive: false
                    clip: true
                    currentIndex: -1
                    model: home.topAppsModel
                    delegate: Item {
                        required property int index
                        required property var model
                        width: GridView.view.cellWidth
                        height: GridView.view.cellHeight
                        visible: index < 6
                        id: tileDelegate
                        EntryButton {
                            anchors.fill: parent
                            anchors.margins: 3
                            objectName: "wmTopApp_" + tileDelegate.index
                            enabled: tileDelegate.visible && !tileDelegate.model.disabled
                            tile: true
                            text: tileDelegate.model.display || ""
                            iconEntry: tileDelegate.model
                            actionModel: home.topAppsModel
                            actionRow: tileDelegate.index
                            onClicked: home.launch(home.topAppsModel, tileDelegate.index)
                        }
                    }
                }
            }
        }
    }
}
