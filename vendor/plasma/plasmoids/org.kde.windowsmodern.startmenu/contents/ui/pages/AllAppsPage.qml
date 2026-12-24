/***************************************************************************
 *   License: GPL-3.0-or-later
 *   Author: Jeysef
 *
 *   Scrollable All list with an inline Pinned/Recent header. Keep the
 *   existing sorted Kicker model and ListItemDelegate.
 ***************************************************************************/

import QtQuick
import QtCore
import QtQuick.Layouts

import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami

import "../components"
import "../code/tools.js" as Tools
import "../code/theme.js" as Theme
import "../code/controlMetrics.js" as ControlMetrics
import "../code/startMenuMetrics.js" as Metrics

Item {
    id: allAppsPage

    readonly property var allAppsList: categoryMode ? allAppsListView : alphabeticalView

    function searchQuery(text) {
        return Tools.officeQuery(text, alphabeticalView.sourceEntries,
            StandardPaths.writableLocation(StandardPaths.GenericDataLocation));
    }

    function lookupAppByUrls(urls) {
        const item = Tools.findAppByUrls(alphabeticalView.sourceEntries, urls);
        return item ? { row: item.index, favoriteId: item.favoriteId || "",
            url: item.url || "", decoration: item.decoration,
            actionList: item.actionList || null } : null;
    }
    property Component homeHeader: null
    property var flatModel: null
    property var categoryModel: null
    property var categoryUsageModel: null
    property bool showAllSection: true
    property bool categoryMode: false
    property bool gridMode: false
    property bool alphabeticalGrouping: true
    property bool descending: false
    property int scrollbarEdgeOffset: 0
    signal appContextMenuRequested(var entry, real x, real y)
    signal applicationActivated
    HoverHandler { id: homeViewportHover; enabled: !allAppsPage.inCategory }
    readonly property bool showCategoryCards: categoryMode
    readonly property var activeView: inCategory ? categoryGrid : allAppsList
    property var categoryChild: null
    property string categoryTitle: ""
    property var closingCategoryItems: []
    property string closingCategoryTitle: ""
    readonly property var displayedCategoryItems: categoryChild || closingCategoryItems
    readonly property string displayedCategoryTitle: inCategory ? categoryTitle : closingCategoryTitle
    property string categoryKey: ""
    property int categoryRow: 0
    property real categoryScrollY: 0
    readonly property bool inCategory: categoryMode && categoryChild !== null
    readonly property var categoryRows: categoryCatalogLoader.item ? categoryCatalogLoader.item.rows : []
    readonly property bool letterIndexOpen: !categoryMode && alphabeticalView.letterIndexOpen
    function closeLetterIndex(restoreFocus) { alphabeticalView.closeLetterIndex(restoreFocus); }
    onVisibleChanged: {
        if (!visible) {
            closeLetterIndex(false);
            closingCategoryItems = [];
            closingCategoryTitle = "";
        }
    }

    function resetCategory() {
        if (!visible || Kirigami.Units.shortDuration <= 0) {
            closingCategoryItems = [];
            closingCategoryTitle = "";
        }
        categoryChild = null;
        categoryTitle = "";
        categoryKey = "";
        categoryRow = 0;
    }

    onCategoryModeChanged: resetCategory()
    onShowAllSectionChanged: if (!showAllSection) resetCategory()

    readonly property var activeScroller: categoryMode ? allAppsListView : alphabeticalView.scrollView

    // All view modes share the same home header. Preserve its on-screen
    // location instead of scrolling to the first app on mode changes.
    function captureViewAnchor() {
        const scroller = activeScroller;
        scroller.cancelFlick();
        scroller.forceLayout();
        const header = scroller.headerItem;
        const anchor = {
            headerBottom: header ? header.mapToItem(allAppsPage, 0, header.height).y : null,
            offset: scroller.contentY - scroller.originY
        };
        resetCategory();
        closeLetterIndex(false);
        alphabeticalView.currentIndex = -1;
        allAppsListView.currentIndex = -1;
        return anchor;
    }

    function restoreViewAnchor(anchor, restoreFocus) {
        if (!anchor || !visible) return;
        const scroller = activeScroller;
        scroller.forceLayout();
        scroller.positionViewAtBeginning();
        scroller.forceLayout();
        // GridView selects row zero when its formerly empty model becomes
        // populated. Clear that automatic selection after layout, not before.
        scroller.currentIndex = -1;
        alphabeticalView.currentIndex = -1;
        const beginning = scroller.contentY;
        const header = scroller.headerItem;
        const desired = header && anchor.headerBottom !== null
            ? header.mapToItem(allAppsPage, 0, header.height).y - anchor.headerBottom
            : anchor.offset;
        if (restoreFocus && header && header.viewSelectorItem)
            header.viewSelectorItem.forceActiveFocus(Qt.OtherFocusReason);
        scroller.contentY = beginning + Math.max(0, Math.min(desired,
            Math.max(0, scroller.contentHeight - scroller.height)));
        scroller.forceLayout();
    }

    function focusFirstApp() {
        scrollToAll();
        tryActivate(0);
    }

    function backToCategories() {
        if (!inCategory) return;
        const scrollY = categoryScrollY;
        resetCategory();
        allAppsListView.forceActiveFocus(Qt.OtherFocusReason);
        allAppsListView.forceLayout();
        allAppsListView.contentY = scrollY;
    }

    function activateRow(row) {
        const bucket = categoryRows[row];
        if (!categoryMode || !bucket || inCategory) return;
        allAppsListView.cancelFlick();
        categoryScrollY = allAppsListView.contentY;
        categoryRow = row;
        categoryKey = bucket.key;
        categoryTitle = bucket.label;
        categoryChild = bucket.entries;
        closingCategoryTitle = bucket.label;
        closingCategoryItems = bucket.entries;
        categoryGrid.currentIndex = -1;
        categoryGrid.forceActiveFocus();
        Qt.callLater(function() {
            if (!allAppsPage.inCategory || !allAppsPage.visible) return;
            categoryGrid.currentIndex = -1;
            categoryGrid.positionViewAtBeginning();
            categoryGrid.forceActiveFocus();
        });
    }

    function scrollToAll() {
        if (allAppsList.count > 0)
            allAppsList.positionViewAtIndex(0, GridView.Beginning);
        else
            allAppsList.positionViewAtBeginning();
    }

    function activateFlatRow(row) {
        if (flatModel && row >= 0 && row < alphabeticalView.sourceEntries.length
                && typeof flatModel.trigger === "function"
                && flatModel.trigger(row, "", null))
            allAppsPage.applicationActivated();
    }

    signal backRequested
    signal keyNavUpFromList

    function tryActivate(row) {
        if (letterIndexOpen) {
            alphabeticalView.closeLetterIndex(true);
        }
        if (activeView.count > 0) {
            activeView.currentIndex = Math.min(row, activeView.count - 1);
            activeView.forceActiveFocus();
        }
    }

    function navigateUp() {
        if (letterIndexOpen) return;
        if (activeView === alphabeticalView)
            alphabeticalView.moveVertical(-1);
        else if (activeView.count > 0)
            activeView.currentIndex = Math.max(0, activeView.currentIndex - activeView.columns);
    }

    function navigateDown() {
        if (letterIndexOpen) return;
        if (activeView === alphabeticalView)
            alphabeticalView.moveVertical(1);
        else if (activeView.count > 0)
            activeView.currentIndex = Math.min(activeView.count - 1, activeView.currentIndex < 0 ? 0 : activeView.currentIndex + activeView.columns);
    }

    function activateCurrent() {
        if (letterIndexOpen) return;
        activeView.activateRow(Math.max(0, activeView.currentIndex));
    }

    // Only the active view owns the Pinned/Recommended/All header. Each
    // mode has a single vertical scroller; no nested scrolling sections.
    AlphabeticalAppsView {
        id: alphabeticalView
        anchors.fill: parent
        visible: !allAppsPage.categoryMode
        sourceModel: allAppsPage.flatModel
        showApps: !allAppsPage.categoryMode && allAppsPage.showAllSection
        gridMode: allAppsPage.gridMode
        alphabeticalGrouping: allAppsPage.alphabeticalGrouping
        descending: allAppsPage.descending
        scrollbarEdgeOffset: allAppsPage.scrollbarEdgeOffset
        header: !allAppsPage.categoryMode ? allAppsPage.homeHeader : null
        onApplicationActivated: row => allAppsPage.activateFlatRow(row)
        onAppContextMenuRequested: (entry, x, y) => {
            const pos = alphabeticalView.mapToItem(allAppsPage, x, y);
            allAppsPage.appContextMenuRequested(entry, pos.x, pos.y);
        }
        onNavigateToHeader: allAppsPage.keyNavUpFromList()
    }

    Loader {
        id: categoryCatalogLoader
        active: allAppsPage.categoryMode
        sourceComponent: WindowsCategories {
            entries: alphabeticalView.sourceEntries
            nativeModel: allAppsPage.categoryModel
            usageModel: allAppsPage.categoryUsageModel
            onRowsChanged: {
                if (!allAppsPage.inCategory) return;
                const row = rows.findIndex(bucket => bucket.key === allAppsPage.categoryKey);
                if (row < 0) {
                    allAppsPage.resetCategory();
                    return;
                }
                const previous = allAppsPage.categoryChild[categoryGrid.currentIndex];
                const key = previous ? String(previous.favoriteId || previous.url || "") : "";
                allAppsPage.categoryRow = row;
                allAppsPage.categoryTitle = rows[row].label;
                allAppsPage.categoryChild = rows[row].entries;
                allAppsPage.closingCategoryTitle = rows[row].label;
                allAppsPage.closingCategoryItems = rows[row].entries;
                categoryGrid.currentIndex = key ? rows[row].entries.findIndex(entry =>
                    String(entry.favoriteId || entry.url || "") === key) : -1;
            }
        }
    }

    GridView {
        id: allAppsListView
        anchors.fill: parent
        clip: true
        visible: allAppsPage.categoryMode
        interactive: !allAppsPage.inCategory
        readonly property int scrollGutter: allAppsPage.scrollbarEdgeOffset > 0 ? 0 : Metrics.contentScrollGutter
        readonly property real contentColumnWidth: Math.max(1, width - scrollGutter)
        readonly property int columns: contentColumnWidth >= 690 ? 4 : contentColumnWidth >= 360 ? 3 : 2
        layoutDirection: allAppsListView.LayoutMirroring.enabled ? Qt.RightToLeft : Qt.LeftToRight
        keyNavigationEnabled: true
        cellWidth: Math.max(1, Math.floor(contentColumnWidth / columns))
        cellHeight: Math.min(Metrics.categoryCardExtent, Math.max(1, cellWidth - 16)) + 36
        boundsBehavior: Flickable.StopAtBounds
        currentIndex: -1
        model: allAppsPage.categoryMode && allAppsPage.showAllSection ? allAppsPage.categoryRows : []
        function activateRow(row) { allAppsPage.activateRow(row); }
        header: allAppsPage.categoryMode ? allAppsPage.homeHeader : null

        PlasmaComponents3.ScrollBar.vertical: StartScrollBar {
            objectName: "wmStartCategoryScrollBar"
            parent: allAppsPage
            anchors.top: allAppsListView.top
            anchors.bottom: allAppsListView.bottom
            anchors.right: allAppsListView.right
            anchors.rightMargin: -allAppsPage.scrollbarEdgeOffset
            visible: allAppsListView.visible && !allAppsPage.inCategory && size < 0.995
            viewportHovered: homeViewportHover.hovered
            scrolling: allAppsListView.moving
            z: 5
        }
        StartWheelHandler {
            view: allAppsListView
            rowHeight: Math.min(40, allAppsListView.cellHeight)
        }

        delegate: categoryCard

        Component {
            id: categoryCard
            Item {
                id: card
                width: allAppsListView.cellWidth
                height: allAppsListView.cellHeight
                required property int index
                required property var modelData
                readonly property int categoryIndex: index
                readonly property string categoryName: modelData.label
                readonly property var childModel: modelData.entries
                readonly property int appCount: childModel.length

                function appIcon(row) {
                    if (row < 0 || row >= appCount) return "";
                    return Tools.applicationIconSource(childModel[row],
                        relative => StandardPaths.locate(StandardPaths.GenericDataLocation,
                            relative, StandardPaths.LocateFile),
                        Theme.isDark(Kirigami.Theme.backgroundColor));
                }

                function appIconFallback(row) {
                    return row >= 0 && row < appCount ? Tools.entryFallbackIcon(childModel[row]) : "application-x-executable";
                }

                function openCategory() {
                    allAppsPage.activateRow(categoryIndex);
                }

                Accessible.role: Accessible.Button
                Accessible.name: categoryName
                Accessible.onPressAction: openCategory()

                Rectangle {
                    id: surface
                    objectName: "wmStartCategoryCardSurface"
                    anchors.top: parent.top
                    anchors.topMargin: 8
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.max(1, Math.min(Metrics.categoryCardExtent, parent.width - 16))
                    height: width
                    radius: ControlMetrics.cardSurfaceRadius
                    color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g,
                        Kirigami.Theme.textColor.b, (!allAppsPage.inCategory && cardHover.hovered)
                            || (card.GridView.isCurrentItem && allAppsListView.activeFocus && !allAppsPage.inCategory) ? 0.09 : 0.04)

                    HoverHandler { id: cardHover; enabled: !allAppsPage.inCategory }

                    MouseArea {
                        anchors.fill: parent
                        onClicked: card.openCategory()
                    }

                    Grid {
                        anchors.centerIn: parent
                        layoutDirection: Qt.application.layoutDirection
                        width: parent.width * 0.84
                        height: width
                        columns: 2
                        spacing: 4
                        Repeater {
                            model: 4
                            delegate: Item {
                                id: slot
                                required property int index
                                width: (surface.width * 0.84 - 4) / 2
                                height: width
                                readonly property bool cluster: index === 3 && card.appCount > 4
                                readonly property bool hasApp: index < card.appCount
                                readonly property var entry: hasApp ? card.childModel[index] : null
                                readonly property string appName: cluster ? card.categoryName
                                    : entry ? String(entry.name || entry.display || "") : ""
                                readonly property bool hovered: slotMouse.containsMouse
                                objectName: "wmStartCategorySlot_" + card.categoryIndex + "_" + index
                                Accessible.role: Accessible.Button
                                Accessible.name: appName
                                Accessible.ignored: !hasApp
                                Accessible.onPressAction: activate()

                                function activate() {
                                    if (!hasApp) return;
                                    if (cluster)
                                        card.openCategory();
                                    else
                                        allAppsPage.activateFlatRow(entry.index);
                                }

                                Rectangle {
                                    objectName: "wmStartCategorySlotHover"
                                    anchors.fill: parent
                                    anchors.margins: 2
                                    radius: 6
                                    color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g,
                                        Kirigami.Theme.textColor.b, slotMouse.containsPress ? 0.12
                                            : slot.hovered ? 0.07 : 0)
                                }

                                ApplicationIcon {
                                    anchors.centerIn: parent
                                    width: Math.min(Metrics.gridAppIconSize, parent.width * 0.7)
                                    height: width
                                    roundToIconSize: false
                                    visible: slot.hasApp && !slot.cluster
                                    source: card.appIcon(slot.index)
                                    fallback: card.appIconFallback(slot.index)
                                }

                                Grid {
                                    visible: slot.cluster
                                    anchors.centerIn: parent
                                    layoutDirection: Qt.application.layoutDirection
                                    columns: 2
                                    spacing: 2
                                    Repeater {
                                        model: Math.min(4, Math.max(0, card.appCount - 3))
                                        delegate: ApplicationIcon {
                                            required property int index
                                            width: Math.min(15, slot.width * 0.34)
                                            height: width
                                            roundToIconSize: false
                                            source: card.appIcon(index + 3)
                                            fallback: card.appIconFallback(index + 3)
                                        }
                                    }
                                }

                                MouseArea {
                                    id: slotMouse
                                    anchors.fill: parent
                                    enabled: slot.hasApp
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                                    onClicked: mouse => {
                                        if (mouse.button === Qt.RightButton) {
                                            if (!slot.cluster) {
                                                const pos = slot.mapToItem(allAppsPage, mouse.x, mouse.y);
                                                allAppsPage.appContextMenuRequested(slot.entry, pos.x, pos.y);
                                            }
                                        } else {
                                            slot.activate();
                                        }
                                    }
                                }
                            }
                        }
                    }


                }

                PlasmaComponents3.Label {
                    anchors.top: surface.bottom
                    anchors.topMargin: 6
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 4
                    anchors.rightMargin: 4
                    horizontalAlignment: Text.AlignHCenter
                    text: card.categoryName
                    font.pixelSize: 12
                    maximumLineCount: 1
                    elide: Text.ElideRight
                    textFormat: Text.PlainText

                    id: categoryLabel
                    objectName: "wmStartCategoryLabel_" + card.categoryIndex
                    readonly property bool hovered: categoryLabelMouse.containsMouse
                    height: 24
                    verticalAlignment: Text.AlignVCenter
                    background: Rectangle {
                        radius: ControlMetrics.controlCornerRadius
                        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g,
                            Kirigami.Theme.textColor.b, categoryLabelMouse.containsPress ? 0.12
                                : categoryLabel.hovered ? 0.07 : 0)
                        Behavior on color { ColorAnimation { duration: Kirigami.Units.shortDuration > 0 ? ControlMetrics.microInteractionDuration : 0 } }
                    }
                    MouseArea {
                        id: categoryLabelMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: card.openCategory()
                    }
                }
            }
        }

        highlightMoveDuration: 0

        Keys.onReturnPressed: allAppsPage.activateCurrent()
        Keys.onEnterPressed: allAppsPage.activateCurrent()
        // Qt Quick Keys has no Home/End-specific signals. Use its generic
        // pressed handler so the entire applet can load on Plasma 6.
        Keys.onPressed: event => {
            if (count <= 0) return;
            if (event.key === Qt.Key_Home || event.key === Qt.Key_End) {
                currentIndex = event.key === Qt.Key_Home ? 0 : count - 1;
                positionViewAtIndex(currentIndex, event.key === Qt.Key_Home ? GridView.Beginning : GridView.End);
                event.accepted = true;
                return;
            }
            if (event.key === Qt.Key_PageUp || event.key === Qt.Key_PageDown) {
                const step = Math.max(1, Math.floor(height / cellHeight)) * columns;
                currentIndex = Math.max(0, Math.min(count - 1,
                    Math.max(0, currentIndex) + (event.key === Qt.Key_PageUp ? -step : step)));
                positionViewAtIndex(currentIndex, GridView.Contain);
                event.accepted = true;
            }
        }

        Keys.onEscapePressed: event => {
            if (allAppsPage.inCategory) {
                event.accepted = true;
                allAppsPage.backToCategories();
            }
        }
        Keys.onLeftPressed: event => {
            if (allAppsPage.inCategory) {
                event.accepted = true;
                allAppsPage.backToCategories();
            }
        }
        Keys.onUpPressed: event => {
            if (currentIndex < columns) {
                event.accepted = true;
                allAppsListView.positionViewAtBeginning();
                allAppsPage.keyNavUpFromList();
            }
        }
    }
    // Keep the category cards and their scroll position behind this overlay.
    // Explicit parent avoids adding an extra row to ColumnLayout or placing
    // the overlay inside the Flickable's scrolling contentItem.
    Item {
        id: categoryOverlay
        parent: allAppsPage
        anchors.fill: parent
        z: 100
        visible: allAppsPage.inCategory || categorySurface.opacity > 0.001
        enabled: allAppsPage.inCategory
        objectName: "wmStartCategoryOverlay"

        MouseArea {
            objectName: "wmStartCategoryBackdrop"
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            onClicked: allAppsPage.backToCategories()
            onWheel: wheel => { wheel.accepted = true; }
        }

        StartMenuBackground {
            id: categorySurface
            objectName: "wmStartCategorySurface"
            anchors.centerIn: parent
            width: Math.max(1, Math.min(parent.width - 24, 512))
            // Size from the model and available width, not a child layout
            // whose height feeds back into the surface's implicit height.
            readonly property int appColumns: width - 32 >= 340 ? 4 : width - 32 >= 240 ? 3 : 2
            readonly property int appCount: allAppsPage.displayedCategoryItems ? allAppsPage.displayedCategoryItems.length : 0
            readonly property int appCellHeight: Metrics.gridCellHeight
            height: Math.max(1, Math.min(parent.height - 24,
                84 + Math.max(1, Math.ceil(appCount / appColumns)) * appCellHeight))
            radius: ControlMetrics.cardSurfaceRadius
            shadow.size: 20
            shadow.yOffset: 6
            opacity: allAppsPage.inCategory ? 1 : 0
            scale: allAppsPage.inCategory ? 1 : 0.94
            onOpacityChanged: {
                if (!allAppsPage.inCategory && opacity <= 0.001) {
                    allAppsPage.closingCategoryItems = [];
                    allAppsPage.closingCategoryTitle = "";
                }
            }
            Behavior on opacity {
                enabled: allAppsPage.visible && Kirigami.Units.shortDuration > 0
                NumberAnimation {
                    duration: allAppsPage.inCategory ? 167 : 125
                    easing.type: Easing.BezierSpline
                    easing.bezierCurve: allAppsPage.inCategory ? Metrics.openSpline : Metrics.closeSpline
                }
            }
            Behavior on scale {
                enabled: allAppsPage.visible && Kirigami.Units.shortDuration > 0
                NumberAnimation {
                    duration: allAppsPage.inCategory ? 167 : 125
                    easing.type: Easing.BezierSpline
                    easing.bezierCurve: allAppsPage.inCategory ? Metrics.openSpline : Metrics.closeSpline
                }
            }

            MouseArea { anchors.fill: parent }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12
                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 40
                    PlasmaComponents3.Label {
                        Layout.fillWidth: true
                        text: allAppsPage.displayedCategoryTitle
                        textFormat: Text.PlainText
                        font.pixelSize: 20
                        font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                    }
                }
                GridView {
                    id: categoryGrid
                    objectName: "wmStartCategoryGrid"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: allAppsPage.displayedCategoryItems || []
                    readonly property int columns: categorySurface.appColumns
                    layoutDirection: categoryGrid.LayoutMirroring.enabled ? Qt.RightToLeft : Qt.LeftToRight
                    keyNavigationEnabled: true
                    highlightMoveDuration: 0
                    cellWidth: Math.max(1, Math.floor((width - 12) / columns))
                    cellHeight: categorySurface.appCellHeight
                    boundsBehavior: Flickable.StopAtBounds
                    currentIndex: -1
                    function activateRow(row) {
                        if (row >= 0 && row < count)
                            allAppsPage.activateFlatRow(model[row].index);
                    }
                    // The visual grid has reordered rows, but context
                    // actions must still target the original Kicker proxy.
                    QtObject {
                        id: categoryActions
                        readonly property var model: allAppsPage.flatModel
                        readonly property bool activeFocus: categoryGrid.activeFocus
                        readonly property int currentIndex: categoryGrid.currentIndex >= 0
                            && categoryGrid.currentIndex < categoryGrid.count
                            ? categoryGrid.model[categoryGrid.currentIndex].index : -1
                        function forceActiveFocus() { categoryGrid.forceActiveFocus(); }
                        function activateRow(sourceRow) {
                            const index = categoryGrid.model.findIndex(entry => entry.index === sourceRow);
                            if (index < 0) return;
                            categoryGrid.currentIndex = index;
                            categoryGrid.activateRow(index);
                        }
                    }
                    delegate: ListItemDelegate {
                        id: categoryEntry
                        required property var modelData
                        suppliedView: categoryActions
                        appData: modelData
                        itemIndex: modelData.index
                        width: categoryGrid.cellWidth
                        height: categoryGrid.cellHeight
                        gridMode: true
                        iconSize: Metrics.gridAppIconSize
                        showInstallBadge: true
                        contextHandler: (data, row, x, y) => {
                            const pos = categoryEntry.mapToItem(allAppsPage, x, y);
                            allAppsPage.appContextMenuRequested(data, pos.x, pos.y);
                        }
                    }
                    PlasmaComponents3.ScrollBar.vertical: StartScrollBar { scrolling: categoryGrid.moving }
                    StartWheelHandler {
                        view: categoryGrid
                        rowHeight: categoryGrid.cellHeight
                    }
                    Keys.onReturnPressed: activateRow(currentIndex)
                    Keys.onEnterPressed: activateRow(currentIndex)
                    Keys.onEscapePressed: allAppsPage.backToCategories()
                    Keys.onUpPressed: event => {
                        if (currentIndex < columns)
                            event.accepted = true;
                    }
                }
            }
        }
    }

    Keys.onEscapePressed: event => {
        if (allAppsPage.inCategory) {
            event.accepted = true;
            allAppsPage.backToCategories();
        }
    }
}
