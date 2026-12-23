/*
    SPDX-FileCopyrightText: 2026 Jeysef <jeysef@users.noreply.github.com>
    SPDX-License-Identifier: GPL-3.0-or-later

    A Windows 11 taskbar button: a 44x48 DIP cell (40x40 DIP hover/active tile)
    with a centred glyph optical-matched to Start and Icon Tasks, smooth color
    crossfade between idle white and active/hovered colored artwork, and
    Windows 11 elastic press-and-spring-rebound motion.

    Shared by the Search and Task View applets. Each package carries an
    identical copy (verify-all.sh checks that they don't drift); the file
    has no Plasma imports so tests can render it headless.
*/

import QtQuick
import "taskbarGeometry.js" as TaskbarGeometry

import org.kde.kirigami as Kirigami

MouseArea {
    id: button

    // Resolve the icon through the same theme as the native applets.
    property string iconName
    property string hoverIconName: ""
    property bool iconIsMask: true
    property bool hoverIconIsMask: true
    property string selectedIconName: ""
    property bool selectedIconIsMask: iconIsMask
    property bool selected: false
    property bool fullBleedGlyph: false
    property bool opticalSearchGlyph: false
    property bool searchTiltAnimation: false
    property Component customGlyph: null
    // Only a reviewed absolute native resource path is passed by our applets.
    property string fallbackIconName: ""
    // Accessible name ("Search"); also what screen readers announce.
    property string text
    property string description

    readonly property bool useHoverOrPressedIcon: !selected && (showHovered || showPressed) && hoverIconName.length > 0
    readonly property string effectiveIconName: selected && selectedIconName.length > 0
        ? selectedIconName : useHoverOrPressedIcon ? hoverIconName : iconName
    readonly property bool effectiveIconIsMask: selected && selectedIconName.length > 0
        ? selectedIconIsMask : useHoverOrPressedIcon ? hoverIconIsMask : iconIsMask

    // Smooth crossfade layer when transitioning between idle monochrome white
    // and colored Search artwork on hover, press, or open state.
    readonly property string activeColorOverlaySource: selected && selectedIconName.length > 0
        ? selectedIconName : hoverIconName
    readonly property bool activeColorOverlayIsMask: selected && selectedIconName.length > 0
        ? selectedIconIsMask : hoverIconIsMask
    readonly property bool useSmoothColorOverlay: iconName.length > 0
        && activeColorOverlaySource.length > 0
        && activeColorOverlaySource !== iconName
        && !iconIsMask && !activeColorOverlayIsMask
    readonly property bool showColoredState: selected || ((showHovered || showPressed) && hoverIconName.length > 0)

    // Preview/test hooks: draw a state without a pointer.
    property bool forceHovered: false
    property bool forcePressed: false
    property bool suppressLatchedHover: false
    property bool closingPress: false
    property bool wasSelectedOnPress: false

    signal triggered()

    onSelectedChanged: {
        if (!selected) {
            closingPress = false;
            if (focus)
                focus = false;
            if (containsMouse && !forceHovered)
                suppressLatchedHover = true;
        } else if (containsMouse && !forceHovered && !containsPress) {
            suppressLatchedHover = true;
        }
    }

    readonly property bool showPressed: forcePressed || containsPress
    readonly property bool showHovered: forceHovered || (!closingPress && !suppressLatchedHover && containsMouse) || (activeFocus && !selected)
    readonly property bool animationsEnabled: Kirigami.Units.shortDuration > 0

    // The colour scheme decides: light text means a dark taskbar.
    readonly property bool darkTheme: Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.textColor)
                                      === Kirigami.ColorUtils.Light

    // Task View (full-bleed 24x24 SVG) uses the 24 DIP optical canvas; imported
    // 64x64 Search PNGs (with 3px transparent bearing + thin circular ring) use
    // 26 DIP (~23.8 DIP visible ink); padded 48/64px app icons use 28 DIP (~24.5 DIP ink).
    readonly property int glyphSize: opticalSearchGlyph
        ? TaskbarGeometry.searchGlyphSize(width, height)
        : (fullBleedGlyph
            ? TaskbarGeometry.shellGlyphSize(width, height)
            : TaskbarGeometry.iconCanvasSize(width, height))

    property real iconScale: 1.0
    property real iconRotation: 0.0
    property bool pendingSpring: false

    onShowPressedChanged: {
        if (customGlyph !== null) {
            iconScale = 1.0;
            iconRotation = 0.0;
            return;
        }
        if (!animationsEnabled) {
            pressAnim.stop();
            springAnim.stop();
            cancelScaleAnim.stop();
            pendingSpring = false;
            iconScale = showPressed ? 0.86 : 1.0;
            iconRotation = 0.0;
            return;
        }
        if (showPressed) {
            pendingSpring = false;
            springAnim.stop();
            cancelScaleAnim.stop();
            pressAnim.restart();
        } else if (showHovered || selected) {
            if (pressAnim.running && iconScale > 0.90) {
                pendingSpring = true;
            } else {
                pressAnim.stop();
                cancelScaleAnim.stop();
                springAnim.restart();
            }
        } else {
            pendingSpring = false;
            pressAnim.stop();
            springAnim.stop();
            iconRotation = 0.0;
            cancelScaleAnim.restart();
        }
    }

    NumberAnimation {
        id: pressAnim
        target: button
        property: "iconScale"
        to: 0.86
        duration: 80
        easing.type: Easing.BezierSpline
        easing.bezierCurve: [0.16, 0.53, 0.35, 1.0, 1.0, 1.0]
        onFinished: {
            if (button.pendingSpring) {
                button.pendingSpring = false;
                springAnim.restart();
            }
        }
    }

    SequentialAnimation {
        id: springAnim
        NumberAnimation {
            target: button
            property: "iconScale"
            to: 1.025
            duration: 130
            easing.type: Easing.BezierSpline
            easing.bezierCurve: [0.24, 0.42, 0.32, 1.0, 1.0, 1.0]
        }
        NumberAnimation {
            target: button
            property: "iconScale"
            to: 1.0
            duration: 135
            easing.type: Easing.BezierSpline
            easing.bezierCurve: [0.35, 0.52, 0.52, 0.99, 1.0, 1.0]
        }
    }

    NumberAnimation {
        id: cancelScaleAnim
        target: button
        property: "iconScale"
        to: 1.0
        duration: 120
        easing.type: Easing.OutCubic
    }

    function pulseKeyboardTrigger() {
        if (!animationsEnabled)
            return;
        pendingSpring = false;
        pressAnim.stop();
        cancelScaleAnim.stop();
        iconScale = 0.90;
        springAnim.restart();
    }

    hoverEnabled: true
    activeFocusOnTab: true

    onEntered: suppressLatchedHover = false
    onPositionChanged: suppressLatchedHover = false
    onExited: {
        suppressLatchedHover = false;
        closingPress = false;
    }
    onPressed: {
        if (button.focus)
            button.focus = false;
        wasSelectedOnPress = button.selected;
        closingPress = button.selected;
    }
    onCanceled: {
        wasSelectedOnPress = false;
        closingPress = false;
    }
    onClicked: button.triggered()

    Keys.onPressed: event => {
        switch (event.key) {
        case Qt.Key_Space:
        case Qt.Key_Enter:
        case Qt.Key_Return:
        case Qt.Key_Select:
            if (!event.isAutoRepeat) {
                button.wasSelectedOnPress = button.selected;
                button.pulseKeyboardTrigger();
                button.triggered();
            }
            event.accepted = true;
            break;
        }
    }

    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.description: description
    Accessible.onPressAction: {
        button.wasSelectedOnPress = button.selected;
        button.triggered();
    }

    // In a 44x48 DIP panel cell, Math.min(width, height) - 2*tileInset gives a
    // centred 40x40 DIP square hover tile ([2, 4, 2, 4] margins, matching
    // TaskbarConstants.xbf TaskbarButtonHitTestableMargin).
    readonly property real tileInset: TaskbarGeometry.panelTileInset()
    readonly property real tileSize: Math.max(0, Math.min(width, height) - 2 * tileInset)

    Rectangle {
        id: tile

        readonly property bool visibleState: button.selected || button.showHovered || button.showPressed
        property color lastFillColor: TaskbarGeometry.tileFillColor(button.darkTheme, false, true, false, false)
        property color lastStrokeColor: TaskbarGeometry.tileStrokeColor(button.darkTheme, false, true, false, false)
        readonly property color targetFill: TaskbarGeometry.tileFillColor(
            button.darkTheme, button.selected, button.showHovered, button.showPressed, false)
        readonly property color targetStroke: TaskbarGeometry.tileStrokeColor(
            button.darkTheme, button.selected, button.showHovered, button.showPressed, false)
        readonly property color restFadeFill: TaskbarGeometry.tileFillColor(
            button.darkTheme, false, true, false, false)
        onTargetFillChanged: if (visibleState) lastFillColor = button.closingPress ? restFadeFill : targetFill
        onTargetStrokeChanged: if (visibleState) lastStrokeColor = targetStroke
        Component.onCompleted: {
            if (visibleState) {
                lastFillColor = targetFill;
                lastStrokeColor = targetStroke;
            }
        }

        anchors.centerIn: parent
        width: button.tileSize
        height: button.tileSize
        radius: TaskbarGeometry.panelTileCornerRadius
        visible: width > 0 && height > 0 && opacity > 0.01
        opacity: visibleState ? 1 : 0
        color: visibleState ? targetFill : lastFillColor
        border.width: opacity > 0.01 ? 1 : 0
        border.color: visibleState ? targetStroke : lastStrokeColor

        Behavior on opacity {
            enabled: button.animationsEnabled
            NumberAnimation { duration: Kirigami.Units.shortDuration; easing.type: Easing.OutCubic }
        }
        Behavior on color {
            enabled: button.animationsEnabled && tile.visibleState
            ColorAnimation { duration: 120; easing.type: Easing.OutCubic }
        }
    }

    Item {
        anchors.centerIn: parent
        width: button.glyphSize
        height: button.glyphSize
        scale: button.iconScale
        rotation: button.iconRotation
        opacity: button.customGlyph === null && button.showPressed
            ? TaskbarGeometry.iconPressedOpacity(button.darkTheme) : 1.0

        Behavior on opacity {
            enabled: button.animationsEnabled
            NumberAnimation { duration: 80; easing.type: Easing.OutCubic }
        }

        Loader {
            id: customGlyphLoader
            anchors.fill: parent
            active: button.customGlyph !== null
            visible: active
            sourceComponent: button.customGlyph
        }

        Kirigami.Icon {
            objectName: "taskbarButtonIcon"
            anchors.fill: parent
            roundToIconSize: false
            source: button.useSmoothColorOverlay ? button.iconName : button.effectiveIconName
            fallback: ""
            visible: button.customGlyph === null && button.glyphSize > 0 && (button.useSmoothColorOverlay
                ? button.iconName.length > 0 : button.effectiveIconName.length > 0)
            opacity: button.useSmoothColorOverlay ? (button.showColoredState ? 0.0 : 1.0) : 1.0
            isMask: button.useSmoothColorOverlay ? button.iconIsMask : button.effectiveIconIsMask
            color: Kirigami.Theme.textColor

            Behavior on opacity {
                enabled: button.animationsEnabled
                NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
            }
        }

        Kirigami.Icon {
            objectName: "taskbarButtonColorOverlay"
            anchors.fill: parent
            roundToIconSize: false
            source: button.useSmoothColorOverlay ? button.activeColorOverlaySource : ""
            fallback: ""
            visible: button.customGlyph === null && button.glyphSize > 0 && button.useSmoothColorOverlay
            opacity: button.useSmoothColorOverlay && button.showColoredState ? 1.0 : 0.0
            isMask: false
            color: Kirigami.Theme.textColor

            Behavior on opacity {
                enabled: button.animationsEnabled
                NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
            }
        }
    }
}
