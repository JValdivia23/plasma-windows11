/***************************************************************************
 *   License: GPL-3.0-or-later
 *   Author: Jeysef
 *
 *   Start button that creates and manages a PlasmaCore.Dialog popup.
 *   Pattern matches working plasmoids (Start.Next.Menu, menu.11.next).
 ***************************************************************************/

import QtQuick
import QtQuick.Layouts
import "components"
import "taskbarGeometry.js" as TaskbarGeometry

import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

Item {
    id: root

    readonly property var screenGeometry: Plasmoid.screenGeometry
    readonly property bool inPanel: (Plasmoid.location == PlasmaCore.Types.TopEdge
                                     || Plasmoid.location == PlasmaCore.Types.RightEdge
                                     || Plasmoid.location == PlasmaCore.Types.BottomEdge
                                     || Plasmoid.location == PlasmaCore.Types.LeftEdge)
    readonly property bool vertical: (Plasmoid.formFactor == PlasmaCore.Types.Vertical)
    readonly property bool useCustomButtonImage: (Plasmoid.configuration.useCustomButtonImage
                                                  && Plasmoid.configuration.customButtonImage.length != 0)
    property var launcherApplet: null
    property var launcherRootModel: null
    property var launcherFavorites: null
    property MenuRepresentation dashWindow: null
    property real logoScale: 1

    readonly property int buttonCellExtent: inPanel
        ? TaskbarGeometry.panelButtonExtent(vertical ? width : height)
        : Kirigami.Units.iconSizes.large
    implicitWidth: inPanel ? (vertical ? width : buttonCellExtent) : Kirigami.Units.iconSizes.large
    implicitHeight: inPanel ? (vertical ? buttonCellExtent : height) : Kirigami.Units.iconSizes.large
    Layout.minimumWidth: inPanel && !vertical ? buttonCellExtent : 0
    Layout.maximumWidth: inPanel && !vertical ? buttonCellExtent : Number.POSITIVE_INFINITY
    Layout.preferredWidth: inPanel && !vertical ? buttonCellExtent : implicitWidth
    Layout.minimumHeight: inPanel && vertical ? buttonCellExtent : 0
    Layout.maximumHeight: inPanel && vertical ? buttonCellExtent : Number.POSITIVE_INFINITY
    Layout.preferredHeight: inPanel && vertical ? buttonCellExtent : implicitHeight

    // Both mouse clicks and Win/Meta key activations trigger the calibrated 26H2
    // press (1.0 -> 0.80), spring rebound (0.80 -> 1.042 -> 1.0), and sequential
    // 4-pane clockwise highlight wave. When opening from closed state, reserve one
    // 16ms VSync frame so the panel commits frame 1 before Start popup mapping runs.
    Timer {
        id: openLeadTimer
        interval: 4
        repeat: false
        onTriggered: {
            if (root.dashWindow)
                root.dashWindow.toggleMenu();
        }
    }

    function activateStart(pointerActivation = false, closeOnly = false, switchFromTaskbarSearch = false) {
        if (!dashWindow) return;
        startToolTip.hideImmediately();
        if (root.useDefaultLogo) {
            if (!pointerActivation)
                startLogo.triggerTapCycle();
            startLogo.triggerOrbit();
        } else if (!pointerActivation) {
            pressMotion.stop();
            settleMotion.stop();
            releaseMotion.stop();
            keyboardMotion.restart();
        }

        if (pointerActivation && closeOnly) {
            openLeadTimer.stop();
            dashWindow.dismissPopupFromUser();
            return;
        }
        if (pointerActivation && switchFromTaskbarSearch) {
            openLeadTimer.stop();
            dashWindow.switchToStartMenu();
            return;
        }
        if (openLeadTimer.running) {
            openLeadTimer.stop();
            if (dashWindow.popupVisible)
                dashWindow.toggleMenu();
            return;
        }
        if (!dashWindow.popupVisible && Kirigami.Units.shortDuration > 0) {
            openLeadTimer.restart();
        } else {
            dashWindow.toggleMenu();
        }
    }
    NumberAnimation {
        id: pressMotion
        target: root
        property: "logoScale"
        to: 0.80
        duration: Math.min(72, Kirigami.Units.shortDuration)
        easing.type: Easing.OutCubic
    }
    SequentialAnimation {
        id: keyboardMotion
        NumberAnimation {
            target: root
            property: "logoScale"
            to: 0.80
            duration: Math.min(72, Kirigami.Units.shortDuration)
            easing.type: Easing.OutCubic
        }
        ScriptAction { script: releaseMotion.restart() }
    }
    NumberAnimation {
        id: settleMotion
        target: root
        property: "logoScale"
        to: 1
        duration: Math.min(167, Kirigami.Units.shortDuration)
        easing.type: Easing.OutCubic
    }
    SequentialAnimation {
        id: releaseMotion
        NumberAnimation {
            target: root
            property: "logoScale"
            to: 1.035
            duration: Math.min(167, Kirigami.Units.shortDuration)
            easing.type: Easing.OutCubic
        }
        NumberAnimation {
            target: root
            property: "logoScale"
            to: 1
            duration: Math.min(83, Kirigami.Units.shortDuration)
            easing.type: Easing.OutQuad
        }
    }

    Plasmoid.status: dashWindow && dashWindow.popupVisible ? PlasmaCore.Types.RequiresAttentionStatus : PlasmaCore.Types.PassiveStatus

    // Expose the button to screen readers and accessibility tools: without
    // these the Start button is absent from the accessibility tree.
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: i18nc("@action:button the Start menu button", "Start")
    Accessible.description: i18nc("@info:tooltip", "Open the Start menu")
    Accessible.onPressAction: root.activateStart()

    Keys.onPressed: event => {
        switch (event.key) {
        case Qt.Key_Space:
        case Qt.Key_Enter:
        case Qt.Key_Return:
        case Qt.Key_Select:
            if (!event.isAutoRepeat) root.activateStart();
            event.accepted = true;
            break;
        }
    }

    // Use the same 28px icon canvas as task icons. The default logo keeps
    // its original 4px optical inset on the 64px artwork canvas.
    readonly property bool useDefaultLogo: !useCustomButtonImage && Plasmoid.configuration.icon === "start-here"
    readonly property int cellThickness: vertical ? width : height
    // Match the task icon canvas at 28 logical pixels, including the
    // original optical inset. Qt applies fractional output scaling.
    readonly property int startIconSize: inPanel
        ? TaskbarGeometry.iconCanvasSize(width, height)
        : Math.max(0, Math.floor(Math.min(width, height)))

    readonly property bool darkPanel: Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.textColor)
        === Kirigami.ColorUtils.Light
    readonly property bool menuActive: root.dashWindow?.menuShown ?? false
    readonly property bool taskbarSearchOpen: root.dashWindow?.taskbarSearchActive ?? false
    property bool suppressLatchedHover: false
    property bool closingPress: false
    property bool pressWasMenuActive: false
    property bool pressWasTaskbarSearch: false
    readonly property bool effectiveMouseHovered: !root.closingPress && !root.suppressLatchedHover && mouseArea.containsMouse
    readonly property bool buttonHovered: root.effectiveMouseHovered || (root.activeFocus && !root.taskbarSearchOpen && !root.menuActive)
    readonly property bool buttonPressed: mouseArea.containsPress
    onMenuActiveChanged: {
        if (menuActive) {
            startToolTip.hideImmediately();
            if (mouseArea.containsMouse && !mouseArea.containsPress)
                suppressLatchedHover = true;
        } else {
            closingPress = false;
            if (root.focus)
                root.focus = false;
            if (mouseArea.containsMouse)
                suppressLatchedHover = true;
        }
    }
    onTaskbarSearchOpenChanged: {
        if (taskbarSearchOpen && root.focus)
            root.focus = false;
    }
    readonly property real tileInset: TaskbarGeometry.panelTileInset()
    readonly property real tileSize: Math.max(0, Math.min(width, height) - 2 * tileInset)

    Rectangle {
        id: hoverTile
        anchors.centerIn: parent
        width: root.tileSize
        height: root.tileSize
        radius: TaskbarGeometry.panelTileCornerRadius
        readonly property bool activeVisualState: root.inPanel && width > 0 && height > 0
            && (root.menuActive || root.buttonHovered || root.buttonPressed)
        readonly property color targetFillColor: TaskbarGeometry.tileFillColor(
            root.darkPanel, root.menuActive, root.buttonHovered, root.buttonPressed, false)
        readonly property color targetStrokeColor: TaskbarGeometry.tileStrokeColor(
            root.darkPanel, root.menuActive, root.buttonHovered, root.buttonPressed, false)
        readonly property color restFadeFill: TaskbarGeometry.tileFillColor(
            root.darkPanel, false, true, false, false)
        property color lastFillColor: "transparent"
        property color lastStrokeColor: "transparent"
        onTargetFillColorChanged: if (activeVisualState && targetFillColor.a > 0)
            lastFillColor = root.closingPress ? restFadeFill : targetFillColor
        onTargetStrokeColorChanged: if (activeVisualState && targetStrokeColor.a > 0) lastStrokeColor = targetStrokeColor
        Component.onCompleted: {
            if (activeVisualState) {
                if (targetFillColor.a > 0) lastFillColor = targetFillColor;
                if (targetStrokeColor.a > 0) lastStrokeColor = targetStrokeColor;
            }
        }
        opacity: activeVisualState ? 1 : 0
        visible: opacity > 0.01
        color: activeVisualState ? targetFillColor : lastFillColor
        border.width: opacity > 0.01 ? 1 : 0
        border.color: activeVisualState ? targetStrokeColor : lastStrokeColor

        Behavior on opacity {
            enabled: Kirigami.Units.shortDuration > 0
            NumberAnimation { duration: 83; easing.type: Easing.OutCubic }
        }
        Behavior on color {
            enabled: Kirigami.Units.shortDuration > 0
            ColorAnimation { duration: 120; easing.type: Easing.OutCubic }
        }
    }

    StartLogoIcon {
        id: startLogo
        anchors.centerIn: parent
        width: root.startIconSize
        height: root.startIconSize
        visible: root.useDefaultLogo
        hovered: root.effectiveMouseHovered
        pressed: mouseArea.containsPress
        menuOpen: root.menuActive
    }

    Kirigami.Icon {
        id: buttonIcon

        anchors.centerIn: parent
        width: root.startIconSize
        height: root.startIconSize
        visible: !root.useDefaultLogo
        roundToIconSize: false
        source: useCustomButtonImage ? Plasmoid.configuration.customButtonImage : Plasmoid.configuration.icon
        active: false
        scale: root.logoScale
        opacity: !root.useDefaultLogo && root.buttonPressed
            ? TaskbarGeometry.iconPressedOpacity(root.darkPanel) : 1.0
        smooth: true
    }

    MouseArea {
        id: mouseArea

        anchors.fill: parent
        hoverEnabled: true
        property bool suppressQuickLinksToggle: false
        acceptedButtons: root.inPanel && !(Plasmoid.containment?.corona?.editMode ?? false)
            ? Qt.LeftButton | Qt.RightButton : Qt.LeftButton

        onEntered: root.suppressLatchedHover = false
        onExited: {
            root.suppressLatchedHover = false;
            root.closingPress = false;
        }
        onPositionChanged: root.suppressLatchedHover = false
        onPressed: mouse => {
            startToolTip.hideImmediately();
            root.suppressLatchedHover = false;
            const quickLinksOpen = !!(root.dashWindow && root.dashWindow.quickLinksShown);
            root.pressWasMenuActive = mouse.button === Qt.LeftButton && (root.menuActive || quickLinksOpen);
            root.pressWasTaskbarSearch = mouse.button === Qt.LeftButton && !root.pressWasMenuActive && root.taskbarSearchOpen;
            root.closingPress = mouse.button === Qt.LeftButton && root.menuActive;
            if (mouse.button === Qt.RightButton) {
                suppressQuickLinksToggle = quickLinksOpen;
                if (suppressQuickLinksToggle)
                    root.dashWindow.toggleQuickLinks(true);
                return;
            }
            if (root.focus)
                root.focus = false;
            if (root.useDefaultLogo) {
                startLogo.beginPress();
            } else {
                keyboardMotion.stop();
                settleMotion.stop();
                releaseMotion.stop();
                pressMotion.restart();
            }
        }
        onCanceled: {
            suppressQuickLinksToggle = false;
            root.pressWasMenuActive = false;
            root.pressWasTaskbarSearch = false;
            root.closingPress = false;
            if (root.useDefaultLogo) {
                startLogo.cancelPress();
            } else {
                pressMotion.stop();
                releaseMotion.stop();
                settleMotion.restart();
            }
        }
        onReleased: mouse => {
            if (mouse.button === Qt.RightButton) return;
            if (root.useDefaultLogo) {
                if (containsMouse) startLogo.releaseWithSpring();
                else startLogo.cancelPress();
            } else {
                pressMotion.stop();
                if (containsMouse) releaseMotion.restart();
                else settleMotion.restart();
            }
        }
        onClicked: mouse => {
            if (mouse.button === Qt.RightButton) {
                if (suppressQuickLinksToggle) {
                    suppressQuickLinksToggle = false;
                    return;
                }
                if (root.dashWindow) root.dashWindow.toggleQuickLinks(true);
            } else {
                const closeOnly = root.pressWasMenuActive;
                const switchFromSearch = root.pressWasTaskbarSearch;
                root.pressWasMenuActive = false;
                root.pressWasTaskbarSearch = false;
                root.activateStart(true, closeOnly, switchFromSearch);
            }
        }

        PlasmaCore.ToolTipArea {
            id: startToolTip
            anchors.fill: parent
            active: !(root.dashWindow?.popupVisible ?? false) && !mouseArea.containsPress && !root.suppressLatchedHover
            mainText: i18nc("@action:button the Start menu button", "Start")
            textFormat: Text.PlainText
        }
    }

    Component.onCompleted: {
        dashWindow = menuRepComponent.createObject(root, {
            anchorButton: root,
            launcherApplet: Qt.binding(() => root.launcherApplet),
            launcherRootModel: Qt.binding(() => root.launcherRootModel),
            launcherFavorites: Qt.binding(() => root.launcherFavorites),
        });
    }

    Component {
        id: menuRepComponent
        MenuRepresentation {}
    }
}
