// SPDX-License-Identifier: GPL-3.0-or-later
// WinUI 26H2 ScrollBar: 16px input hit rail, 2px panning indicator, 6px expanded thumb,
// 2px trailing-edge margin, 167ms width transition, 83ms opacity fade, and idle auto-hide.
// https://learn.microsoft.com/windows/apps/develop/ui/controls/scroll-controls
import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

QQC2.ScrollBar {
    id: bar
    policy: QQC2.ScrollBar.AsNeeded
    interactive: true
    z: 10
    width: 16
    padding: 0
    hoverEnabled: true
    stepSize: Math.max(0.01, size * 0.9)
    // WinUI 21h1_themeresources.xbf: ScrollBarVerticalThumbMinHeight = 30.
    minimumSize: height > 0 ? Math.min(1, 30 / height) : 0
    readonly property bool railHovered: pointer.hovered
    readonly property int thumbWidth: railHovered || pressed ? 6 : 2
    property bool viewportHovered: false
    property bool scrolling: false
    property bool recentActivity: false
    property bool activitySyncQueued: false
    property bool pendingActivityBump: false
    property bool dark: Kirigami.Theme.backgroundColor.hslLightness < 0.5
    readonly property color thumbBrush: Qt.color(dark
        ? (enabled ? "#8BFFFFFF" : "#3FFFFFFF")
        : (enabled ? "#72000000" : "#51000000"))

    function noteActivity() {
        if (size >= 0.995) {
            recentActivity = false;
            idleTimer.stop();
            return;
        }
        recentActivity = true;
        idleTimer.restart();
    }

    // Defer recentActivity mutations out of synchronous QML binding evaluation so
    // lazy evaluation of viewportHovered/scrolling/size inside indicatorVisible
    // never re-enters indicatorVisible via recentActivityChanged.
    function scheduleActivitySync(bump) {
        if (bump)
            pendingActivityBump = true;
        if (activitySyncQueued)
            return;
        activitySyncQueued = true;
        Qt.callLater(() => {
            const doBump = bar.pendingActivityBump;
            bar.pendingActivityBump = false;
            bar.activitySyncQueued = false;
            if (bar.size >= 0.995) {
                bar.recentActivity = false;
                idleTimer.stop();
                return;
            }
            if (bar.scrolling || bar.pressed || (doBump && bar.viewportHovered)) {
                bar.noteActivity();
            } else if (!bar.viewportHovered && !bar.railHovered) {
                bar.recentActivity = false;
                idleTimer.stop();
            }
        });
    }

    onViewportHoveredChanged: scheduleActivitySync(viewportHovered)
    onScrollingChanged: if (scrolling) scheduleActivitySync(true)
    onPositionChanged: if (viewportHovered || scrolling || pressed) scheduleActivitySync(true)
    onSizeChanged: if (size >= 0.995 && (recentActivity || idleTimer.running)) {
        scheduleActivitySync(false);
    }

    Timer {
        id: idleTimer
        interval: 1400
        onTriggered: {
            if (!bar.railHovered && !bar.pressed && !bar.scrolling)
                bar.recentActivity = false;
        }
    }

    // Guard against sub-pixel fractional-DPI rounding (e.g. 150% scale where
    // contentHeight and viewport height differ by < 0.5%).
    readonly property bool indicatorVisible: size < 0.995
        && (railHovered || pressed || scrolling || (viewportHovered && recentActivity))

    HoverHandler { id: pointer }

    background: Item {}
    contentItem: Item {
        implicitWidth: 16
        implicitHeight: 30
        Rectangle {
            x: bar.LayoutMirroring.enabled ? 2 : parent.width - width - 2
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: bar.thumbWidth
            radius: width / 2
            objectName: "wmFluentScrollThumb"
            color: bar.thumbBrush
            opacity: bar.indicatorVisible ? 1 : 0
            // WinUI 21h1_themeresources.xbf: ScrollBarOpacityChangeDuration (83ms)
            // and ScrollBarExpandDuration (167ms).
            Behavior on opacity {
                NumberAnimation { duration: Kirigami.Units.shortDuration > 0 ? 83 : 0 }
            }
            Behavior on width {
                NumberAnimation { duration: Kirigami.Units.shortDuration > 0 ? 167 : 0; easing.type: Easing.OutCubic }
            }
        }
    }
}
