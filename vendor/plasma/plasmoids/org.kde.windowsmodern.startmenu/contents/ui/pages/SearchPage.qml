/***************************************************************************
 *   License: GPL-3.0-or-later
 *   Author: Jeysef
 *
 *   Search results shown in the left column when the search field has text.
 *   Uses Milou.ResultsView (the same component the default Plasma Kickoff
 *   uses) for the model/scrolling/keyboard logic, with a custom delegate
 *   and full-row collapsible category headers.
 ***************************************************************************/

import QtQuick
import QtCore
import QtQuick.Layouts

import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kitemmodels as KItemModels
import org.kde.milou as Milou

import "../components"
import "../code/tools.js" as Tools
import "../code/theme.js" as Theme
import "../code/colorType.js" as ColorType
import "../code/controlMetrics.js" as ControlMetrics
import "../code/startMenuMetrics.js" as StartMetrics

Item {
    id: searchPage

    width: parent.width
    height: parent.height

    property alias resultsView: resultsView
    property int scrollbarEdgeOffset: 0
    property bool searching: false
    property var appLookup: null
    property var favoritesModel: null
    property var appsModel: null
    HoverHandler { id: searchViewportHover }

    readonly property bool isDark: ColorType.isDark(Kirigami.Theme.backgroundColor)
    readonly property color surfaceBase: ColorType.cardFill(isDark, false)
    readonly property color accentSource: ColorType.shellAccentSource(
        Kirigami.Theme.focusColor, Kirigami.Theme.highlightColor)
    readonly property color accentColor: ColorType.accentForSurface(
        accentSource, surfaceBase, isDark ? 4.5 : 3)
    readonly property color cardSurfaceFill: isDark
        ? Qt.rgba(1, 1, 1, 0.045)
        : Qt.rgba(1, 1, 1, 0.72)
    readonly property color cardSurfaceBorder: isDark
        ? Qt.rgba(1, 1, 1, 0.08)
        : Qt.rgba(0, 0, 0, 0.07)
    readonly property color dividerColor: ColorType.divider(isDark)

    property int previewRevision: 0
    property bool layoutFlushPending: false

    Timer {
        id: previewRefreshTimer
        interval: 0
        repeat: false
        onTriggered: {
            if (searchPage.layoutFlushPending) {
                searchPage.layoutFlushPending = false;
                resultsView.forceLayout();
            }
            ++searchPage.previewRevision;
        }
    }

    function schedulePreviewRefresh(flushLayout = false) {
        if (flushLayout)
            searchPage.layoutFlushPending = true;
        previewRefreshTimer.restart();
    }

    Connections {
        target: resultsView.model
        ignoreUnknownSignals: true
        function onModelReset() { searchPage.schedulePreviewRefresh(true); }
        function onRowsInserted() { searchPage.schedulePreviewRefresh(false); }
        function onRowsRemoved() { searchPage.schedulePreviewRefresh(true); }
        function onRowsMoved() { searchPage.schedulePreviewRefresh(true); }
        function onLayoutChanged() { searchPage.schedulePreviewRefresh(true); }
        function onDataChanged() { searchPage.schedulePreviewRefresh(false); }
    }

    Connections {
        target: searchPage.favoritesModel
        ignoreUnknownSignals: true
        function onFavoritesChanged() { searchPage.schedulePreviewRefresh(false); }
        function onCountChanged() { searchPage.schedulePreviewRefresh(false); }
    }

    function readResultRole(row, roleName, fallbackRole) {
        const model = resultsView.model;
        if (!model || row < 0 || row >= resultsView.count)
            return undefined;
        const idx = model.index(row, 0);
        if (!idx.valid)
            return undefined;
        const dynamicRole = model.KItemModels.KRoleNames.role(roleName);
        if (dynamicRole !== undefined && dynamicRole >= 0) {
            const val = model.data(idx, dynamicRole);
            if (val !== undefined)
                return val;
        }
        if (fallbackRole !== undefined)
            return model.data(idx, fallbackRole);
        return undefined;
    }

    function buildResultContextActions(row, urls, rawActions) {
        let acts = [];
        const runnerActions = rawActions || [];
        for (let i = 0; i < runnerActions.length; i++) {
            const a = runnerActions[i];
            if (!a || !a.text)
                continue;
            acts.push({
                text: a.text || "",
                icon: a.iconName || a.iconSource || "",
                actionId: "_milou_runner_action",
                actionArgument: { actionIndex: i, matchIndex: row },
                matchIndex: row
            });
        }

        const entry = typeof searchPage.appLookup === "function"
            ? searchPage.appLookup(urls) : null;
        if (entry) {
            const appActs = Tools.buildAppActions(
                i18n,
                searchPage.favoritesModel,
                entry.favoriteId,
                entry.url,
                entry.actionList);
            if (appActs.length > 0) {
                if (acts.length > 0)
                    acts.push({ type: "separator" });
                for (let j = 0; j < appActs.length; ++j) {
                    const tagged = Object.assign({}, appActs[j]);
                    tagged.resolvedModel = searchPage.appsModel;
                    tagged.resolvedIndex = entry.row;
                    tagged.matchIndex = row;
                    acts.push(tagged);
                }
            }
        }
        return { actions: acts, entry: entry };
    }

    readonly property int effectivePreviewIndex: {
        const rev = searchPage.previewRevision;
        void rev;
        if (resultsView.count <= 0)
            return -1;
        const cur = resultsView.currentIndex;
        if (rowSelectable(cur))
            return cur;
        return firstSelectable(0, 1);
    }

    readonly property var currentResultData: {
        const rev = searchPage.previewRevision;
        void rev;
        const row = effectivePreviewIndex;
        if (row < 0 || row >= resultsView.count)
            return null;
        // Read strictly via QAbstractItemModel::data() in C++ (readResultRole) rather than
        // dereferencing resultsView.currentItem.model: holding an external QV4 JS reference to
        // QQmlDMAbstractItemModelData pins QQmlDelegateModelItem::scriptRef during rowsRemoved /
        // rowsMoved (QTBUG-107588) and leaves zombie delegates overlapping live search results.
        const display = String(readResultRole(row, "display", Qt.DisplayRole) || "");
        const subtext = String(readResultRole(row, "subtext") || "");
        const category = String(readResultRole(row, "category", Milou.ResultsModel.CategoryRole) || "");
        const decoration = readResultRole(row, "decoration", Qt.DecorationRole);
        const urls = readResultRole(row, "urls") || [];
        const rawActions = readResultRole(row, "actions") || [];
        const built = buildResultContextActions(row, urls, rawActions);
        const matchedApp = built.entry;
        const iconEntry = matchedApp || ({
            decoration: decoration,
            url: urls[0] || ""
        });
        const kcmGlyphRole = matchedApp ? "" : Tools.searchResultGlyphRole(iconEntry);
        const useResolvedAppIcon = !!(matchedApp || Tools.isFolderEntry(iconEntry)
            || Tools.desktopApplicationId(iconEntry) || String(iconEntry.url).startsWith("file:"));
        const iconSource = useResolvedAppIcon
            ? Tools.applicationIconSource(iconEntry,
                relative => StandardPaths.locate(StandardPaths.GenericDataLocation,
                    relative, StandardPaths.LocateFile),
                searchPage.isDark)
            : (decoration || "");
        const iconFallback = useResolvedAppIcon
            ? Tools.entryFallbackIcon(iconEntry)
            : "application-x-executable";

        const previewRows = [{
            text: i18n("Open"),
            icon: "document-open-symbolic",
            actionId: "_milou_open",
            primary: true,
            kind: "open",
            matchIndex: row
        }];
        for (let i = 0; i < built.actions.length; ++i) {
            const act = built.actions[i];
            if (!act || act.type === "title" || act.enabled === false)
                continue;
            if (act.type === "separator") {
                if (previewRows.length > 0 && previewRows[previewRows.length - 1].type !== "separator")
                    previewRows.push({ type: "separator" });
                continue;
            }
            if (!act.text)
                continue;
            previewRows.push(act);
        }
        while (previewRows.length > 0 && previewRows[previewRows.length - 1].type === "separator")
            previewRows.pop();

        let subtitle = "";
        if (category && subtext && subtext !== display && subtext !== category)
            subtitle = category + " \u2022 " + subtext;
        else if (subtext && subtext !== display)
            subtitle = subtext;
        else
            subtitle = category;

        return {
            row: row,
            display: display,
            subtitle: subtitle,
            kcmGlyphRole: kcmGlyphRole,
            iconSource: iconSource,
            iconFallback: iconFallback,
            actions: previewRows
        };
    }

    readonly property bool showPreviewPane: resultsView.count > 0 && width >= 620 && currentResultData !== null

    function triggerPreviewAction(action, anchorItem) {
        if (!action)
            return;
        const row = action.matchIndex;
        if (row === undefined || row < 0 || row >= resultsView.count)
            return;
        resultsView.currentIndex = row;
        if (action.kind === "open") {
            searchPage.activateCurrent();
            return;
        }
        if (Array.isArray(action.subActions) && action.subActions.length > 0) {
            const pos = anchorItem
                ? anchorItem.mapToItem(searchPage, 0, anchorItem.height)
                : Qt.point(previewCard.x, previewCard.y + 32);
            searchPage.contextMenuRequested(action.subActions, pos.x, pos.y, {
                model: resultsView.model,
                index: row,
                kind: "milou",
                matchIndex: row,
                resolvedModel: action.resolvedModel,
                resolvedIndex: action.resolvedIndex
            });
            return;
        }
        if (action.actionId === "_milou_runner_action" && action.actionArgument
                && typeof action.actionArgument.actionIndex !== "undefined") {
            resultsView.runAction(action.actionArgument.actionIndex);
            return;
        }
        const targetModel = action.resolvedModel || resultsView.model;
        const targetIndex = action.resolvedIndex !== undefined ? action.resolvedIndex : row;
        const shouldClose = (Tools.triggerAction(targetModel, targetIndex, action.actionId, action.actionArgument) === true);
        if (typeof action.actionId === "string" && action.actionId.indexOf("_kicker_favorite_") === 0)
            ++searchPage.previewRevision;
        if (shouldClose)
            searchPage.applicationActivated();
    }

    // Emitted by result delegates when the user right-clicks.  The shell
    // (MenuRepresentation) owns the shared ContextMenu instance and opens
    // it — delegates inside Milou.ResultsView can't resolve that id
    // directly due to Qt 6 Repeater delegate scoping.
    signal contextMenuRequested(var actions, real globalX, real globalY, var context)
    signal focusSearchRequested
    signal applicationActivated

    // Track collapsed categories as a comma-separated string so QML
    // binding updates fire reliably (var objects don't notify on nested
    // key changes).
    property string collapsedCategories: ""

    // The pointer selects a result only once it really moves, as on
    // Windows: results that appear under a resting pointer (you opened
    // Start with the mouse over it and typed) must not steal the
    // selection from the best match that Enter runs. Qt sends hover
    // events when content moves under a still pointer, so movement is
    // judged by screen position. Reset whenever the query changes.
    property point lastPointer: Qt.point(-1, -1)
    property bool pointerMoved: false

    function trackPointer(item, x, y) {
        const p = item.mapToGlobal(x, y);
        if (lastPointer.x >= 0 && (Math.abs(p.x - lastPointer.x) > 1 || Math.abs(p.y - lastPointer.y) > 1)) {
            pointerMoved = true;
        }
        lastPointer = p;
        return pointerMoved;
    }

    property bool emptyStateReady: false
    Timer {
        id: emptyStateSettleTimer
        interval: 150
        repeat: false
        onTriggered: searchPage.emptyStateReady = true
    }

    Connections {
        target: resultsView
        function onQueryStringChanged() {
            searchPage.pointerMoved = false;
            searchPage.collapsedCategories = "";
            searchPage.emptyStateReady = false;
            if (resultsView.queryString.trim().length > 0 && resultsView.count === 0)
                emptyStateSettleTimer.restart();
            else
                emptyStateSettleTimer.stop();
        }
        function onCountChanged() {
            if (resultsView.count > 0) {
                emptyStateSettleTimer.stop();
                searchPage.emptyStateReady = false;
                if (!searchPage.rowSelectable(resultsView.currentIndex))
                    resultsView.currentIndex = searchPage.firstSelectable(0, 1);
            } else if (resultsView.queryString.trim().length > 0) {
                emptyStateSettleTimer.restart();
            }
            ++searchPage.previewRevision;
        }
    }

    function isCollapsed(cat) {
        if (!cat) return false
        var parts = collapsedCategories.split(",")
        return parts.indexOf(cat) >= 0
    }

    function toggleCollapsed(cat) {
        if (!cat) return
        var parts = collapsedCategories ? collapsedCategories.split(",") : []
        var idx = parts.indexOf(cat)
        if (idx >= 0) {
            parts.splice(idx, 1)
        } else {
            parts.push(cat)
        }
        collapsedCategories = parts.join(",")
        resultsView.forceLayout()
        if (!rowSelectable(resultsView.currentIndex))
            resultsView.currentIndex = firstSelectable(0, 1);
    }

    function rowSelectable(row) {
        if (row < 0 || row >= resultsView.count) return false;
        const model = resultsView.model;
        const index = model.index(row, 0);
        return !isCollapsed(model.data(index, Milou.ResultsModel.CategoryRole))
            && model.data(index, Milou.ResultsModel.EnabledRole) !== false;
    }

    function firstSelectable(row, direction) {
        for (let i = row; i >= 0 && i < resultsView.count; i += direction) {
            if (rowSelectable(i)) return i;
        }
        return -1;
    }

    function moveSelection(direction) {
        const current = resultsView.currentIndex;
        const start = current < 0 ? (direction > 0 ? 0 : resultsView.count - 1) : current + direction;
        const next = firstSelectable(start, direction);
        if (next < 0) return false;
        resultsView.currentIndex = next;
        resultsView.positionViewAtIndex(next, ListView.Contain);
        return true;
    }

    function activateFilter(runner) {
        if (resultsView.singleRunner === runner) return;
        const query = resultsView.queryString;
        resultsView.singleRunner = runner;
        resultsView.queryString = "";
        resultsView.queryString = query;
    }

    function tryActivate(row, col) {
        if (resultsView.count > 0) {
            const start = Math.max(0, Math.min(row, resultsView.count - 1));
            const next = firstSelectable(start, 1);
            resultsView.currentIndex = next >= 0 ? next : firstSelectable(start - 1, -1);
            if (resultsView.currentIndex >= 0) resultsView.forceActiveFocus();
        }
    }

    function navigateUp() { moveSelection(-1); }
    function navigateDown() { moveSelection(1); }

    function activateCurrent() {
        const row = resultsView.currentIndex;
        if (!rowSelectable(row)) return;
        // Do not queue an unrelated first result if the custom delegate
        // is hidden or the query is still changing. Close only on success.
        if (resultsView.model.run(resultsView.model.index(row, 0)))
            resultsView.activated();
    }

    function activateFirstResult() {
        resultsView.currentIndex = firstSelectable(0, 1);
        activateCurrent();
    }

    // ── Filter pills (rounded chips) ────────────────────────────────────
    Flow {
        id: filterPillsWrapper
        anchors.top: parent.top
        anchors.topMargin: Kirigami.Units.smallSpacing
        anchors.left: parent.left
        anchors.right: parent.right
        layoutDirection: searchPage.LayoutMirroring.enabled ? Qt.RightToLeft : Qt.LeftToRight
        visible: searchPage.searching
        height: implicitHeight
        spacing: Kirigami.Units.smallSpacing

        Repeater {
            // Runner ids must match the runners loaded by main.qml's
            // RunnerModel.  "" means "all runners".
            model: [
                { label: i18n("All"),      runner: "" },
                { label: i18n("Apps"),     runner: "krunner_services" },
                { label: i18n("Files"),    runner: "baloosearch" },
                { label: i18n("Settings"), runner: "krunner_systemsettings" },
                { label: i18n("Actions"),  runner: "krunner_powerdevil" }
            ]
            delegate: Rectangle {
                id: filterPill
                required property var modelData

                readonly property bool active: resultsView.singleRunner === modelData.runner
                readonly property bool dark: ColorType.isDark(Kirigami.Theme.backgroundColor)
                readonly property color pillAccent: ColorType.accentForSurface(
                    ColorType.shellAccentSource(Kirigami.Theme.focusColor, Kirigami.Theme.highlightColor),
                    Kirigami.Theme.backgroundColor, dark ? 4.5 : 3)

                radius: height / 2
                implicitHeight: Math.max(28, pillLabel.implicitHeight + 8)
                implicitWidth: pillLabel.implicitWidth + Kirigami.Units.largeSpacing * 2
                width: Math.max(1, Math.min(implicitWidth, filterPillsWrapper.width))
                height: implicitHeight
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: modelData.label
                Accessible.onPressAction: searchPage.activateFilter(modelData.runner)
                Keys.onReturnPressed: searchPage.activateFilter(modelData.runner)
                Keys.onEnterPressed: searchPage.activateFilter(modelData.runner)
                Keys.onSpacePressed: searchPage.activateFilter(modelData.runner)
                color: active
                       ? ColorType.accentFillBrush(dark, pillAccent, Kirigami.Theme.backgroundColor,
                             true, pillHover.containsMouse, pillHover.containsPress)
                       : (pillHover.containsPress
                          ? Qt.rgba(Kirigami.Theme.textColor.r,
                                    Kirigami.Theme.textColor.g,
                                    Kirigami.Theme.textColor.b, 0.12)
                          : pillHover.containsMouse
                          ? Qt.rgba(Kirigami.Theme.textColor.r,
                                    Kirigami.Theme.textColor.g,
                                    Kirigami.Theme.textColor.b, Theme.buttonFlatHoverOpacity)
                          : Qt.rgba(Kirigami.Theme.textColor.r,
                                    Kirigami.Theme.textColor.g,
                                    Kirigami.Theme.textColor.b, Theme.buttonFlatBackgroundOpacity))
                border.width: active && !activeFocus ? 0 : 1
                border.color: activeFocus ? pillAccent
                    : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g,
                        Kirigami.Theme.textColor.b, Theme.buttonBorderOpacity)
                Behavior on color { ColorAnimation { duration: Kirigami.Units.shortDuration > 0 ? ControlMetrics.microInteractionDuration : 0 } }

                PlasmaComponents3.Label {
                    id: pillLabel
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                    text: filterPill.modelData.label
                    color: filterPill.active
                        ? ColorType.contrastingForeground(filterPill.pillAccent)
                        : Kirigami.Theme.textColor
                    font.pixelSize: 12
                    font.weight: filterPill.active ? Font.DemiBold : Font.Normal
                }

                MouseArea {
                    id: pillHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: searchPage.activateFilter(filterPill.modelData.runner)
                }
            }
        }

     }

    // ── 26H2 Two-column search results + right-hand preview card ───────
    RowLayout {
        id: resultsSplitLayout
        anchors {
            top: filterPillsWrapper.bottom
            topMargin: Kirigami.Units.largeSpacing
            left: parent.left
            right: parent.right
            bottom: parent.bottom
        }
        spacing: 12

        Item {
            id: leftResultsColumn
            Layout.fillWidth: true
            Layout.fillHeight: true
            HoverHandler { id: leftResultsHover }

            Milou.ResultsView {
                id: resultsView
                anchors.fill: parent
                clip: true
                highlight: null
                // queryField is left null — we drive queryString explicitly from
                // the shell's search field. Setting it to a foreign id that
                // isn't in scope here throws a ReferenceError.
                queryField: null
                // queryString is set explicitly by the shell on text change.
                limit: 50

                // Milou ranks favorite runners before relevance. A fuzzy app
                // like "Power options" would otherwise win even for "powerp".
                // This order is local to the view; reset restores KDE's list.
                readonly property bool preferArtCraft: !singleRunner && Tools.officeAlias(queryString) !== ""
                onPreferArtCraftChanged: {
                    if (!(model instanceof Milou.ResultsModel)) return;
                    if (preferArtCraft) {
                        const runner = "plasma-w11-artcraft";
                        model.favoriteIds = [runner].concat(model.favoriteIds.filter(id => id !== runner));
                    } else {
                        model.favoriteIds = undefined;
                    }
                }

                onActivated: searchPage.applicationActivated()

                readonly property int effectiveEdgeOffset: searchPage.showPreviewPane ? 0 : searchPage.scrollbarEdgeOffset
                readonly property int scrollGutter: effectiveEdgeOffset > 0 ? 0 : StartMetrics.contentScrollGutter
                readonly property real contentColumnWidth: Math.max(1, width - scrollGutter)
                PlasmaComponents3.ScrollBar.vertical: StartScrollBar {
                    objectName: "wmStartSearchScrollBar"
                    parent: leftResultsColumn
                    anchors.top: resultsView.top
                    anchors.bottom: resultsView.bottom
                    anchors.right: resultsView.right
                    anchors.rightMargin: -resultsView.effectiveEdgeOffset
                    visible: resultsView.visible && size < 0.995
                    viewportHovered: leftResultsHover.hovered
                    scrolling: resultsView.moving
                    z: 5
                }
                StartWheelHandler {
                    view: resultsView
                    rowHeight: 38
                }

                component CategoryHeader: Rectangle {
                    required property string section
                    objectName: "wmSearchCategory"
                    width: resultsView.contentColumnWidth
                    height: headerRow.implicitHeight + Kirigami.Units.smallSpacing
                    radius: ControlMetrics.controlCornerRadius
                    color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g,
                        Kirigami.Theme.textColor.b, headerMouse.containsPress ? 0.12 : headerMouse.containsMouse ? 0.07 : 0)
                    Behavior on color { ColorAnimation { duration: Kirigami.Units.shortDuration > 0 ? ControlMetrics.microInteractionDuration : 0 } }
                    Accessible.role: Accessible.Button
                    Accessible.name: section
                    Accessible.onPressAction: searchPage.toggleCollapsed(section)

                    RowLayout {
                        id: headerRow
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: Kirigami.Units.smallSpacing

                        Item {
                            Layout.preferredWidth: Kirigami.Units.iconSizes.small
                            Layout.preferredHeight: Kirigami.Units.iconSizes.small
                            NativeGlyph {
                                anchors.fill: parent
                                roleName: searchPage.isCollapsed(section)
                                    ? (headerRow.LayoutMirroring.enabled ? "arrow-left-symbolic" : "arrow-right-symbolic")
                                    : "arrow-down-symbolic"
                                opacity: Theme.dimmedIconOpacity
                            }
                        }

                        PlasmaComponents3.Label {
                            text: section
                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                            color: Kirigami.Theme.disabledTextColor
                            font.pointSize: Kirigami.Theme.defaultFont.pointSize * 0.85
                            font.weight: Font.DemiBold
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 1
                            color: Qt.rgba(Kirigami.Theme.textColor.r,
                                           Kirigami.Theme.textColor.g,
                                           Kirigami.Theme.textColor.b, Theme.headerSeparatorOpacity)
                        }
                    }

                    MouseArea {
                        id: headerMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: searchPage.toggleCollapsed(section)
                    }
                }

                // Keep each heading in its first live row. Qt's separate section
                // delegates can outlive removed Milou results across searches.
                delegate: Item {
                    id: resultDelegate

                    width: resultsView.contentColumnWidth
                    readonly property string category: ListView.section
                    readonly property bool categoryCollapsed: searchPage.isCollapsed(category)
                    readonly property bool isBestMatch: index === 0
                    visible: index >= 0 && index < resultsView.count
                    height: heading.implicitHeight + (categoryCollapsed ? 0 : (isBestMatch ? 44 : 38))

                    required property int index
                    required property var model
                    readonly property bool isCurrent: ListView.isCurrentItem
                    readonly property bool pointerHovered: resultMouse.containsMouse && searchPage.pointerMoved
                    readonly property var matchedApp: typeof searchPage.appLookup === "function"
                        ? searchPage.appLookup(resultDelegate.model.urls) : null

                    Loader {
                        id: heading
                        active: resultDelegate.category.length > 0
                            && (resultDelegate.index === 0 || resultDelegate.category !== resultDelegate.ListView.previousSection)
                        sourceComponent: CategoryHeader { section: resultDelegate.category }
                    }

                    Item {
                        id: resultBody
                        anchors.fill: parent
                        anchors.topMargin: heading.implicitHeight
                        visible: !resultDelegate.categoryCollapsed
                        enabled: resultDelegate.model.enabled !== false
                        Accessible.role: Accessible.ListItem
                        Accessible.name: resultDelegate.model.display || ""
                        Accessible.selected: resultDelegate.isCurrent

                        // Win11 card-row hover/selected fill
                        Rectangle {
                            anchors.fill: parent
                            radius: ControlMetrics.controlCornerRadius
                            color: ColorType.rowFill(
                                searchPage.isDark,
                                resultDelegate.isCurrent,
                                resultDelegate.pointerHovered,
                                resultMouse.containsPress)
                            Behavior on color {
                                ColorAnimation {
                                    duration: Kirigami.Units.shortDuration > 0 ? ControlMetrics.microInteractionDuration : 0
                                }
                            }
                        }

                        // Win11 3x16px leading accent selection indicator
                        Rectangle {
                            objectName: "wmSearchSelectionIndicator"
                            anchors.left: parent.left
                            anchors.leftMargin: 2
                            anchors.verticalCenter: parent.verticalCenter
                            width: ControlMetrics.listSelectionPillWidth
                            height: resultMouse.containsPress
                                ? ControlMetrics.listSelectionPillPressedHeight
                                : ControlMetrics.listSelectionPillHeight
                            radius: 1.5
                            color: searchPage.accentColor
                            visible: resultDelegate.isCurrent
                            Behavior on height {
                                NumberAnimation {
                                    duration: Kirigami.Units.shortDuration > 0 ? ControlMetrics.controlFastDuration : 0
                                    easing.type: Easing.OutCubic
                                }
                            }
                        }

                        RowLayout {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: Kirigami.Units.largeSpacing + 2
                            anchors.right: parent.right
                            anchors.rightMargin: Kirigami.Units.largeSpacing
                            spacing: Kirigami.Units.largeSpacing

                            Item {
                                Layout.preferredWidth: StartMetrics.listAppIconSize
                                Layout.preferredHeight: StartMetrics.listAppIconSize
                                readonly property var iconEntry: resultDelegate.matchedApp || ({
                                    decoration: resultDelegate.model.decoration,
                                    url: (resultDelegate.model.urls || [])[0] || ""
                                })
                                readonly property string kcmGlyphRole: resultDelegate.matchedApp
                                    ? ""
                                    : Tools.searchResultGlyphRole(iconEntry)

                                NativeGlyph {
                                    id: kcmSearchGlyph
                                    anchors.centerIn: parent
                                    width: 20
                                    height: 20
                                    roleName: parent.kcmGlyphRole
                                    visible: parent.kcmGlyphRole.length > 0 && nativeSource.length > 0
                                }

                                ApplicationIcon {
                                    anchors.fill: parent
                                    visible: !kcmSearchGlyph.visible
                                    roundToIconSize: false
                                    source: resultDelegate.matchedApp || Tools.isFolderEntry(parent.iconEntry)
                                            || Tools.desktopApplicationId(parent.iconEntry) || String(parent.iconEntry.url).startsWith("file:")
                                        ? Tools.applicationIconSource(parent.iconEntry,
                                            relative => StandardPaths.locate(StandardPaths.GenericDataLocation,
                                                relative, StandardPaths.LocateFile),
                                            searchPage.isDark)
                                        : resultDelegate.model.decoration || ""
                                    fallback: resultDelegate.matchedApp || Tools.isFolderEntry(parent.iconEntry)
                                            || Tools.desktopApplicationId(parent.iconEntry) || String(parent.iconEntry.url).startsWith("file:")
                                        ? Tools.entryFallbackIcon(parent.iconEntry) : "application-x-executable"
                                    animated: false
                                }
                            }

                            PlasmaComponents3.Label {
                                id: displayLabel
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                                color: Kirigami.Theme.textColor
                                text: resultDelegate.model.display || ""
                                font.pointSize: Kirigami.Theme.defaultFont.pointSize - 1
                                font.weight: resultDelegate.isBestMatch ? Font.DemiBold : Font.Normal
                                textFormat: Text.PlainText
                                verticalAlignment: Text.AlignVCenter
                            }

                            PlasmaComponents3.Label {
                                visible: text.length > 0 && !searchPage.showPreviewPane
                                opacity: Theme.dimmedTextOpacity
                                elide: Text.ElideRight
                                maximumLineCount: 1
                                color: Kirigami.Theme.textColor
                                text: resultDelegate.model.subtext || ""
                                textFormat: Text.PlainText
                                font.pointSize: Kirigami.Theme.defaultFont.pointSize - 2
                                verticalAlignment: Text.AlignVCenter
                                Layout.maximumWidth: resultsView.width * 0.35
                            }
                        }

                        MouseArea {
                            id: resultMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            cursorShape: Qt.PointingHandCursor
                            onClicked: mouse => {
                                resultsView.currentIndex = resultDelegate.index
                                if (mouse.button === Qt.RightButton) {
                                    resultDelegate.openResultContextMenu(mouse.x, mouse.y)
                                    return
                                }
                                searchPage.activateCurrent()
                            }
                            onEntered: {
                                if (searchPage.trackPointer(resultMouse, mouseX, mouseY)) {
                                    resultsView.currentIndex = resultDelegate.index
                                }
                            }
                            onPositionChanged: mouse => {
                                if (searchPage.trackPointer(resultMouse, mouse.x, mouse.y)) {
                                    resultsView.currentIndex = resultDelegate.index
                                }
                            }
                        }
                    }

                    function openResultContextMenu(localX, localY) {
                        const built = searchPage.buildResultContextActions(
                            resultDelegate.index,
                            resultDelegate.model.urls,
                            resultDelegate.model.actions);
                        if (built.actions.length === 0)
                            return;

                        const ctx = {
                            model: resultsView.model,
                            index: resultDelegate.index,
                            kind: "milou",
                            matchIndex: resultDelegate.index
                        };
                        if (built.entry) {
                            ctx.resolvedModel = searchPage.appsModel;
                            ctx.resolvedIndex = built.entry.row;
                        }

                        const pos = resultBody.mapToItem(searchPage, localX, localY);
                        searchPage.contextMenuRequested(built.actions, pos.x, pos.y, ctx);
                    }
                }

                Keys.onReturnPressed: searchPage.activateCurrent()
                Keys.onEnterPressed: searchPage.activateCurrent()

                Keys.onUpPressed: event => {
                    event.accepted = true;
                    if (!searchPage.moveSelection(-1)) searchPage.focusSearchRequested();
                }
                Keys.onDownPressed: event => {
                    event.accepted = true;
                    searchPage.moveSelection(1);
                }
                // The inherited Milou Tab handlers expect its native delegate.
                // Our custom delegate has no per-action focus, so move by row.
                Keys.onTabPressed: event => {
                    event.accepted = true;
                    if (!searchPage.moveSelection(1)) searchPage.focusSearchRequested();
                }
                Keys.onBacktabPressed: event => {
                    event.accepted = true;
                    if (!searchPage.moveSelection(-1)) searchPage.focusSearchRequested();
                }
                Keys.onPressed: event => {
                    if (event.key === Qt.Key_Home || event.key === Qt.Key_End) {
                        currentIndex = searchPage.firstSelectable(event.key === Qt.Key_Home ? 0 : count - 1,
                            event.key === Qt.Key_Home ? 1 : -1);
                        event.accepted = true;
                    }
                }
            }
        }

        // ── Right column: Windows 11 26H2 result preview & actions card ──
        Rectangle {
            id: previewCard
            objectName: "wmStartSearchPreviewPane"
            visible: searchPage.showPreviewPane
            Layout.preferredWidth: 316
            Layout.minimumWidth: 316
            Layout.maximumWidth: 316
            Layout.fillHeight: true
            radius: ControlMetrics.cardSurfaceRadius
            color: searchPage.cardSurfaceFill
            border.width: 1
            border.color: searchPage.cardSurfaceBorder
            clip: true
            HoverHandler { id: previewHover }

            ColumnLayout {
                anchors.fill: parent
                anchors.topMargin: 24
                anchors.bottomMargin: 12
                spacing: 12

                // Hero icon + centered 15px DemiBold title + 12px subtitle
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 16
                    Layout.rightMargin: 16
                    spacing: 8

                    Item {
                        Layout.preferredWidth: 48
                        Layout.preferredHeight: 48
                        Layout.alignment: Qt.AlignHCenter

                        NativeGlyph {
                            id: previewKcmGlyph
                            anchors.centerIn: parent
                            width: 32
                            height: 32
                            roleName: searchPage.currentResultData ? searchPage.currentResultData.kcmGlyphRole : ""
                            visible: roleName.length > 0 && nativeSource.length > 0
                        }

                        ApplicationIcon {
                            anchors.fill: parent
                            visible: !previewKcmGlyph.visible
                            roundToIconSize: false
                            animated: false
                            source: searchPage.currentResultData ? searchPage.currentResultData.iconSource : ""
                            fallback: searchPage.currentResultData ? searchPage.currentResultData.iconFallback : "application-x-executable"
                        }
                    }

                    PlasmaComponents3.Label {
                        objectName: "wmStartSearchPreviewTitle"
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: searchPage.currentResultData ? searchPage.currentResultData.display : ""
                        textFormat: Text.PlainText
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                        color: Kirigami.Theme.textColor
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }

                    PlasmaComponents3.Label {
                        objectName: "wmStartSearchPreviewSubtitle"
                        Layout.fillWidth: true
                        visible: text.length > 0
                        horizontalAlignment: Text.AlignHCenter
                        text: searchPage.currentResultData ? searchPage.currentResultData.subtitle : ""
                        textFormat: Text.PlainText
                        font.pixelSize: 12
                        color: Kirigami.Theme.disabledTextColor
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.leftMargin: 16
                    Layout.rightMargin: 16
                    Layout.preferredHeight: 1
                    color: searchPage.dividerColor
                }

                ListView {
                    id: previewActionList
                    objectName: "wmStartSearchPreviewActions"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.leftMargin: 8
                    Layout.rightMargin: 8
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    spacing: 2
                    model: searchPage.currentResultData ? searchPage.currentResultData.actions : []

                    PlasmaComponents3.ScrollBar.vertical: StartScrollBar {
                        viewportHovered: previewHover.hovered
                        scrolling: previewActionList.moving
                    }
                    StartWheelHandler {
                        view: previewActionList
                        rowHeight: 34
                    }

                    delegate: Item {
                        id: actionDelegate
                        required property int index
                        required property var modelData
                        readonly property bool isSeparator: modelData.type === "separator"
                        readonly property bool isPrimary: !!modelData.primary
                        readonly property string resolvedRole: isSeparator ? "" : Tools.actionIconRole(modelData)
                        readonly property string fallbackRole: isSeparator ? "" : Tools.actionFallbackIconRole(modelData)
                        readonly property bool recentDocRow: !isSeparator && modelData.actionId === "_kicker_recentDocument"
                        width: previewActionList.width
                        height: isSeparator ? 9 : (isPrimary ? 36 : 34)
                        enabled: !isSeparator
                        activeFocusOnTab: !isSeparator
                        Accessible.role: isSeparator ? Accessible.Separator : Accessible.Button
                        Accessible.name: isSeparator ? "" : (modelData.text || "")
                        Accessible.onPressAction: if (!isSeparator) searchPage.triggerPreviewAction(modelData, actionDelegate)
                        Keys.onReturnPressed: event => {
                            if (!isSeparator && !event.isAutoRepeat)
                                searchPage.triggerPreviewAction(modelData, actionDelegate);
                        }
                        Keys.onEnterPressed: event => {
                            if (!isSeparator && !event.isAutoRepeat)
                                searchPage.triggerPreviewAction(modelData, actionDelegate);
                        }
                        Keys.onSpacePressed: event => {
                            if (!isSeparator && !event.isAutoRepeat)
                                searchPage.triggerPreviewAction(modelData, actionDelegate);
                        }

                        Rectangle {
                            visible: actionDelegate.isSeparator
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            height: 1
                            color: searchPage.dividerColor
                        }

                        Rectangle {
                            visible: !actionDelegate.isSeparator
                            anchors.fill: parent
                            radius: ControlMetrics.controlCornerRadius
                            color: (actionMouse.containsPress || actionMouse.containsMouse || actionDelegate.activeFocus)
                                ? ColorType.rowFill(
                                    searchPage.isDark,
                                    actionDelegate.activeFocus,
                                    actionMouse.containsMouse,
                                    actionMouse.containsPress)
                                : (actionDelegate.isPrimary
                                    ? (searchPage.isDark ? Qt.rgba(1, 1, 1, 0.045) : Qt.rgba(0, 0, 0, 0.035))
                                    : "transparent")
                            Behavior on color {
                                ColorAnimation {
                                    duration: Kirigami.Units.shortDuration > 0 ? ControlMetrics.microInteractionDuration : 0
                                }
                            }
                        }

                        RowLayout {
                            visible: !actionDelegate.isSeparator
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            spacing: 10

                            Item {
                                Layout.preferredWidth: 16
                                Layout.preferredHeight: 16
                                Layout.alignment: Qt.AlignVCenter

                                NativeGlyph {
                                    id: previewActionGlyph
                                    anchors.fill: parent
                                    visible: nativeSource.length > 0
                                    roleName: actionDelegate.recentDocRow
                                        ? (!actionDelegate.modelData.icon ? "document-open-symbolic" : "")
                                        : actionDelegate.resolvedRole
                                    fallbackRoleName: actionDelegate.recentDocRow ? "" : actionDelegate.fallbackRole
                                }

                                Kirigami.Icon {
                                    anchors.fill: parent
                                    // Only a recent document owns its MIME/application icon.
                                    // Action rows use the same private role resolution as the
                                    // shared Start context menu, never a raw Breeze fallback.
                                    visible: actionDelegate.recentDocRow && !!actionDelegate.modelData.icon
                                    source: visible ? actionDelegate.modelData.icon : ""
                                    fallback: actionDelegate.recentDocRow ? "application-octet-stream" : ""
                                    isMask: false
                                    color: Kirigami.Theme.textColor
                                    roundToIconSize: false
                                    active: false
                                }
                            }

                            PlasmaComponents3.Label {
                                Layout.fillWidth: true
                                text: actionDelegate.isSeparator ? "" : (actionDelegate.modelData.text || "")
                                textFormat: Text.PlainText
                                elide: Text.ElideRight
                                font.pixelSize: 13
                                font.weight: actionDelegate.isPrimary ? Font.DemiBold : Font.Normal
                                color: Kirigami.Theme.textColor
                                verticalAlignment: Text.AlignVCenter
                            }

                            Item {
                                visible: !actionDelegate.isSeparator
                                    && Array.isArray(actionDelegate.modelData.subActions)
                                    && actionDelegate.modelData.subActions.length > 0
                                Layout.preferredWidth: 14
                                Layout.preferredHeight: 14
                                Layout.alignment: Qt.AlignVCenter
                                NativeGlyph {
                                    anchors.fill: parent
                                    roleName: actionDelegate.LayoutMirroring.enabled ? "go-previous-symbolic" : "go-next-symbolic"
                                    opacity: 0.7
                                }
                            }
                        }

                        MouseArea {
                            id: actionMouse
                            visible: !actionDelegate.isSeparator
                            enabled: !actionDelegate.isSeparator
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: searchPage.triggerPreviewAction(actionDelegate.modelData, actionDelegate)
                        }
                    }
                }
            }
        }
    }

    PlasmaComponents3.Label {
        id: emptyResultsLabel
        objectName: "wmStartSearchNoResults"
        anchors.centerIn: resultsSplitLayout
        width: Math.max(0, resultsSplitLayout.width - 32)
        visible: searchPage.emptyStateReady && resultsView.count === 0 && resultsView.queryString.trim().length > 0
        text: i18n("No results found for \"%1\"", resultsView.queryString.trim())
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        horizontalAlignment: Text.AlignHCenter
        color: Kirigami.Theme.disabledTextColor
        font: Kirigami.Theme.defaultFont
    }
}
