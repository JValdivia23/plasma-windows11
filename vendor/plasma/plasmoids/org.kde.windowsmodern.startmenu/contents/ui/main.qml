/***************************************************************************
 *   Ported from com.jeysef.windowsmodernstartmenu
 *   License: GPL-3.0-or-later
 *   Author: Jeysef
 ***************************************************************************/

import QtQuick
import QtQuick.Layouts

import org.kde.plasma.plasmoid

import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

import org.kde.plasma.private.kicker 0.1 as Kicker
import "taskbarGeometry.js" as TaskbarGeometry

PlasmoidItem {

    id: kicker

    readonly property bool inPanel: (Plasmoid.location === PlasmaCore.Types.TopEdge
                                     || Plasmoid.location === PlasmaCore.Types.RightEdge
                                     || Plasmoid.location === PlasmaCore.Types.BottomEdge
                                     || Plasmoid.location === PlasmaCore.Types.LeftEdge)
    readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
    readonly property bool horizontal: Plasmoid.formFactor === PlasmaCore.Types.Horizontal
    readonly property int buttonExtent: TaskbarGeometry.panelButtonExtent(vertical ? width : height)

    Layout.minimumWidth: inPanel && horizontal ? buttonExtent : (vertical ? 0 : Kirigami.Units.iconSizes.large)
    Layout.maximumWidth: inPanel && horizontal ? buttonExtent : Number.POSITIVE_INFINITY
    Layout.preferredWidth: Layout.minimumWidth
    Layout.minimumHeight: inPanel && vertical ? buttonExtent : (horizontal ? 0 : Kirigami.Units.iconSizes.large)
    Layout.maximumHeight: inPanel && vertical ? buttonExtent : Number.POSITIVE_INFINITY
    Layout.preferredHeight: Layout.minimumHeight

    preferredRepresentation: compactRep
    compactRepresentation: compactRep
    fullRepresentation: compactRep

    function action_menuedit() {
        processRunner.runMenuEditor();
    }

    Component {
        id: compactRep
        CompactRepresentation {
            launcherApplet: kicker
            launcherRootModel: rootModel
            launcherFavorites: kicker.globalFavorites
        }
    }

    // The native applet owns the actions for its entire lifetime. The
    // representation may be created later or replaced by the framework.
    readonly property var startButton: compactRepresentationItem || fullRepresentationItem
    readonly property MenuRepresentation searchWindow: startButton?.dashWindow ?? null

    Plasmoid.onActivated: {
        if (kicker.startButton)
            kicker.startButton.activateStart();
    }

    Connections {
        target: Plasmoid
        ignoreUnknownSignals: true
        function onDestroyedChanged() {
            if (Plasmoid.destroyed && kicker.searchWindow)
                kicker.searchWindow.closePopup();
        }
        function onContainmentChanged() {
            if (kicker.searchWindow)
                kicker.searchWindow.closePopup();
        }
    }

    PlasmaCore.Action {
        id: quickLinksAction
        enabled: !Plasmoid.destroyed && kicker.searchWindow !== null
        text: i18n("Quick links")
        onTriggered: if (kicker.searchWindow) kicker.searchWindow.toggleQuickLinks()
    }

    PlasmaCore.Action {
        id: openSearchAction
        enabled: !Plasmoid.destroyed && kicker.searchWindow !== null
        property var searchAnchor: null
        property bool taskbarBox: false
        property string searchActionMode: "toggle"
        text: i18n("Search")
        onTriggered: {
            const window = kicker.searchWindow;
            const anchor = searchAnchor;
            const box = taskbarBox;
            const mode = searchActionMode || "toggle";
            searchAnchor = null;
            taskbarBox = false;
            searchActionMode = "toggle";
            if (window)
                window.openSearch(anchor, box, mode);
        }
    }

    PlasmaCore.Action {
        id: searchStateAction
        enabled: !Plasmoid.destroyed && (kicker.searchWindow?.taskbarSearchActive ?? false)
        readonly property string queryText: kicker.searchWindow?.taskbarQuery ?? ""
        readonly property int queryCursor: kicker.searchWindow?.taskbarCursor ?? 0
        readonly property bool queryFocused: kicker.searchWindow?.taskbarEditorFocused ?? false
    }

    property QtObject globalFavorites: rootModel.favoritesModel
    property QtObject systemFavorites: rootModel.systemFavoritesModel

    Plasmoid.icon: Plasmoid.configuration.useCustomButtonImage
                   ? Plasmoid.configuration.customButtonImage
                   : Plasmoid.configuration.icon

    onSystemFavoritesChanged: {
        if (systemFavorites) {
            systemFavorites.favorites = Plasmoid.configuration.favoriteSystemActions;
        }
    }

    Kicker.RootModel {
        id: rootModel

        autoPopulate: false

        appNameFormat: 0
        flat: true
        sorted: true
        showAllAppsCategorized: false
        showSeparators: false
        appletInterface: kicker
        showAllApps: true
        showRecentApps: Plasmoid.configuration.showRecentApps
        showRecentDocs: Plasmoid.configuration.showRecentDocs
        showPowerSession: false

        onShowRecentAppsChanged: {
            Plasmoid.configuration.showRecentApps = showRecentApps;
        }

        onShowRecentDocsChanged: {
            Plasmoid.configuration.showRecentDocs = showRecentDocs;
        }

        Component.onCompleted: {
            favoritesModel.initForClient("org.kde.plasma.kicker.favorites.instance-" + Plasmoid.id)

            if (!Plasmoid.configuration.favoritesPortedToKAstats) {
                if (favoritesModel.count < 1) {
                    favoritesModel.portOldFavorites(Plasmoid.configuration.favoriteApps);
                }
                Plasmoid.configuration.favoritesPortedToKAstats = true;
            }
        }
    }

    Connections {
        target: globalFavorites

        function onFavoritesChanged() {
            Plasmoid.configuration.favoriteApps = target.favorites;
        }
    }

    Connections {
        target: systemFavorites

        function onFavoritesChanged() {
            if (Plasmoid.configuration && target)
                Plasmoid.configuration.favoriteSystemActions = target.favorites;
        }
    }

    Connections {
        target: Plasmoid.configuration

        function onFavoriteAppsChanged() {
            globalFavorites.favorites = Plasmoid.configuration.favoriteApps;
        }

        function onFavoriteSystemActionsChanged() {
            systemFavorites.favorites = Plasmoid.configuration.favoriteSystemActions;
        }

        function onHiddenApplicationsChanged() {
            rootModel.refresh();
        }
    }

    Kicker.ProcessRunner {
        id: processRunner
    }

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: i18n("Edit Applications…")
            // KDE menu editor action mapped to 26H2 SegoeIcons AllApps (U+E71D).
            icon.name: "kmenuedit-symbolic"
            visible: Plasmoid.immutability !== PlasmaCore.Types.SystemImmutable
            onTriggered: processRunner.runMenuEditor()
        }
    ]

    Component.onCompleted: {
        Plasmoid.setInternalAction("windowsModernQuickLinks", quickLinksAction);
        Plasmoid.setInternalAction("windowsModernSearch", openSearchAction);
        Plasmoid.setInternalAction("windowsModernSearchSelected", searchStateAction);
        // Never force optional footer shortcuts on. Preserve saved choices.
        if (!Plasmoid.configuration.footerShortcutsMigrated)
            Plasmoid.configuration.footerShortcutsMigrated = true;
        if (Plasmoid.hasOwnProperty("activationTogglesExpanded")) {
            Plasmoid.activationTogglesExpanded = true;
        }
    }
}
