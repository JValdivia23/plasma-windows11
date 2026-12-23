// SPDX-License-Identifier: GPL-3.0-or-later
// Vector Windows 11 26H2 Task View glyph implementing AnimatedVisuals.TaskViewDark / TaskViewLight:
// reuses imported shell-assets/task-view/{dark,light}.svg (Taskview_Dark.svg / Taskview_Light.svg)
// directly at rest, and animates opposing two-pane parallax with the exact 26H2 diagonal gradients,
// 0.945 corner arcs, and 0.94 intersection region on hover, press, and release.
import QtQuick
import org.kde.kirigami as Kirigami
import "taskbarGeometry.js" as TaskbarGeometry

Item {
    id: icon
    objectName: "wmTaskViewIcon"

    property bool hovered: false
    property bool pressed: false
    property bool darkTheme: true
    property string nativeSource: ""
    property real parallax: 0.0
    property real pressScale: 1.0
    property bool pendingRelease: false
    readonly property bool animationsEnabled: Kirigami.Units.shortDuration > 0

    onHoveredChanged: {
        if (pressed)
            return;
        if (!animationsEnabled) {
            parallax = hovered ? 0.65 : 0.0;
            return;
        }
        releaseAnim.stop();
        hoverAnim.to = hovered ? 0.65 : 0.0;
        hoverAnim.restart();
    }

    onPressedChanged: {
        if (!animationsEnabled) {
            pressAnim.stop();
            releaseAnim.stop();
            hoverAnim.stop();
            pendingRelease = false;
            parallax = pressed ? -1.75 : (hovered ? 0.65 : 0.0);
            pressScale = pressed ? 0.92 : 1.0;
            return;
        }
        if (pressed) {
            pendingRelease = false;
            hoverAnim.stop();
            releaseAnim.stop();
            pressAnim.restart();
        } else if (hovered) {
            if (pressAnim.running && parallax > -1.0) {
                pendingRelease = true;
            } else {
                pressAnim.stop();
                releaseAnim.restart();
            }
        } else {
            pendingRelease = false;
            pressAnim.stop();
            releaseAnim.stop();
            cancelAnim.restart();
        }
    }

    function pulseTrigger() {
        if (!animationsEnabled)
            return;
        pressAnim.stop();
        hoverAnim.stop();
        parallax = -1.5;
        pressScale = 0.93;
        releaseAnim.restart();
    }

    NumberAnimation {
        id: hoverAnim
        target: icon
        property: "parallax"
        to: 0.65
        duration: 150
        easing.type: Easing.OutCubic
    }

    ParallelAnimation {
        id: pressAnim
        NumberAnimation {
            target: icon
            property: "parallax"
            to: -1.75
            duration: 85
            easing.type: Easing.BezierSpline
            easing.bezierCurve: [0.16, 0.53, 0.35, 1.0, 1.0, 1.0]
        }
        NumberAnimation {
            target: icon
            property: "pressScale"
            to: 0.92
            duration: 80
            easing.type: Easing.OutCubic
        }
        onFinished: {
            if (icon.pendingRelease) {
                icon.pendingRelease = false;
                releaseAnim.restart();
            }
        }
    }

    SequentialAnimation {
        id: releaseAnim
        ParallelAnimation {
            NumberAnimation {
                target: icon
                property: "parallax"
                to: 0.95
                duration: 145
                easing.type: Easing.BezierSpline
                easing.bezierCurve: [0.24, 0.42, 0.32, 1.0, 1.0, 1.0]
            }
            NumberAnimation {
                target: icon
                property: "pressScale"
                to: 1.02
                duration: 135
                easing.type: Easing.OutCubic
            }
        }
        ParallelAnimation {
            NumberAnimation {
                target: icon
                property: "parallax"
                to: icon.hovered ? 0.65 : 0.0
                duration: 140
                easing.type: Easing.OutQuad
            }
            NumberAnimation {
                target: icon
                property: "pressScale"
                to: 1.0
                duration: 130
                easing.type: Easing.OutQuad
            }
        }
    }

    ParallelAnimation {
        id: cancelAnim
        NumberAnimation {
            target: icon
            property: "parallax"
            to: 0.0
            duration: 130
            easing.type: Easing.OutCubic
        }
        NumberAnimation {
            target: icon
            property: "pressScale"
            to: 1.0
            duration: 120
            easing.type: Easing.OutCubic
        }
    }

    function roundedPanePath(x, y, w, h) {
        const x1 = (x + 1.0).toFixed(3);
        const x2 = (x + w - 1.0).toFixed(3);
        const xr = (x + w).toFixed(3);
        const xl = x.toFixed(3);
        const yt = y.toFixed(3);
        const y1 = (y + 1.0).toFixed(3);
        const y2 = (y + h - 1.0).toFixed(3);
        const yb = (y + h).toFixed(3);
        return "M" + x1 + "," + yt + "H" + x2 + "A.945,.945,0,0,1," + xr + "," + y1
            + "V" + y2 + "A.945,.945,0,0,1," + x2 + "," + yb + "H" + x1
            + "A.945,.945,0,0,1," + xl + "," + y2 + "V" + y1 + "A.945,.945,0,0,1," + x1 + "," + yt + "Z";
    }

    function buildAnimatedSvg(dark, p) {
        const dx = p;
        const dy = p * 0.88;
        const bx = 0.0 - dx;
        const by = 7.0 + dy;
        const fx = 6.0 + dx;
        const fy = 1.0 - dy;

        const g1x1 = ((dark ? 13.809 : 13.422) - dx).toFixed(3);
        const g1y1 = ((dark ? 23.330 : 23.159) + dy).toFixed(3);
        const g1x2 = ((dark ? 4.785 : 4.446) - dx).toFixed(3);
        const g1y2 = ((dark ? 7.700 : 6.597) + dy).toFixed(3);
        const g1c0 = dark ? "#575757" : "#201f1f";
        const g1c1 = dark ? "#727272" : "#484644";

        const g2x1 = (18.753 + dx).toFixed(3);
        const g2y1 = (16.313 - dy).toFixed(3);
        const g2x2 = (11.247 + dx).toFixed(3);
        const g2y2 = (1.687 - dy).toFixed(3);

        const g3c0 = dark ? "#b8b8ba" : "#b8b9bb";
        const g3c1 = dark ? "#babbbd" : "#bbbcbf";

        const ix1 = Math.max(bx, fx);
        const iy1 = Math.max(by, fy);
        const ix2 = Math.min(bx + 18.0, fx + 18.0);
        const iy2 = Math.min(by + 16.0, fy + 16.0);
        let overlapTag = "";
        if (ix2 - ix1 > 2.0 && iy2 - iy1 > 2.0) {
            const ox1 = ix1.toFixed(3);
            const ox1r = (ix1 + 1.0).toFixed(3);
            const ox2 = ix2.toFixed(3);
            const ox2l = (ix2 - 1.0).toFixed(3);
            const oy1 = iy1.toFixed(3);
            const oy1b = (iy1 + 0.99).toFixed(3);
            const oy2 = iy2.toFixed(3);
            const oy2t = (iy2 - 0.99).toFixed(3);
            overlapTag = "<path d='M" + ox2l + "," + oy1 + "H" + ox1 + "V" + oy2t
                + "A.94,.94,0,0,0," + ox1r + "," + oy2 + "H" + ox2 + "V" + oy1b
                + "A.94,.94,0,0,0," + ox2l + "," + oy1 + "Z' fill='url(#g3)'/>";
        }

        return "data:image/svg+xml," + encodeURIComponent(
            "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><defs>"
            + "<linearGradient id='g1' x1='" + g1x1 + "' y1='" + g1y1 + "' x2='" + g1x2 + "' y2='" + g1y2 + "' gradientUnits='userSpaceOnUse'>"
            + "<stop offset='0' stop-color='" + g1c0 + "'/><stop offset='1' stop-color='" + g1c1 + "'/></linearGradient>"
            + "<linearGradient id='g2' x1='" + g2x1 + "' y1='" + g2y1 + "' x2='" + g2x2 + "' y2='" + g2y2 + "' gradientUnits='userSpaceOnUse'>"
            + "<stop offset='0' stop-color='#d5d8dd'/><stop offset='1' stop-color='#ffffff'/></linearGradient>"
            + "<linearGradient id='g3' x1='14.785' y1='6.861' x2='9.131' y2='17.293' gradientUnits='userSpaceOnUse'>"
            + "<stop offset='0' stop-color='" + g3c0 + "'/><stop offset='1' stop-color='" + g3c1 + "'/></linearGradient>"
            + "</defs>"
            + "<path d='" + icon.roundedPanePath(bx, by, 18.0, 16.0) + "' fill='url(#g1)'/>"
            + "<path d='" + icon.roundedPanePath(fx, fy, 18.0, 16.0) + "' fill='url(#g2)'/>"
            + overlapTag + "</svg>");
    }

    opacity: pressed ? TaskbarGeometry.iconPressedOpacity(darkTheme) : 1.0
    Behavior on opacity {
        enabled: icon.animationsEnabled
        NumberAnimation { duration: 80; easing.type: Easing.OutCubic }
    }

    Image {
        id: glyphImage
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height)
        height: width
        scale: icon.pressScale
        smooth: true
        mipmap: false
        sourceSize: Qt.size(Math.max(1, Math.ceil(width * Screen.devicePixelRatio)),
                            Math.max(1, Math.ceil(height * Screen.devicePixelRatio)))
        source: Math.abs(icon.parallax) < 0.005 && icon.nativeSource.length > 0
            ? (icon.nativeSource.startsWith("/") ? "file://" + icon.nativeSource : icon.nativeSource)
            : icon.buildAnimatedSvg(icon.darkTheme, icon.parallax)
    }
}
