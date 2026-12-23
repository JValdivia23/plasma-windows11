// SPDX-License-Identifier: GPL-3.0-or-later
// Vector Windows 11 26H2 4-pane Start emblem calibrated against Taskbar.View.dll
// (AnimatedVisuals.StartDark / StartLight 85-frame Lottie timelines) and 265-frame
// 26H2 reference video capture:
// - FrameAnimation with clamped per-frame delta (<= 20ms) prevents GUI popup-mapping
//   stalls from ever swallowing press or highlight frames, with zero idle wakeups.
// - Unified press (1.0 -> 0.80), spring overshoot (0.80 -> 1.042 -> 1.0, Bezier
//   [0.085, 0.755, 0.259, 1.0]), and sequential 4-pane clockwise royal-blue +
//   ice-cyan highlight wave (Top-Left -> Top-Right -> Bottom-Right -> Bottom-Left).
import QtQuick
import org.kde.kirigami as Kirigami

Item {
    id: logo
    objectName: "wmStartLogoIcon"

    property bool hovered: false
    property bool pressed: false
    property bool menuOpen: false
    property real animScale: 1.0
    property real pressTint: 0.0
    property real reboundGleam: 0.0
    property real innerPull: 0.0
    property real orbitAngle: -Math.PI * 0.75
    property real orbitMix: 0.0
    property real waveProgress: 0.0
    property real activeMix: menuOpen ? 1.0 : 0.0

    onPressedChanged: {
        if (!pressed && elasticPhase === "idle" && (animScale < 0.99 || pressTint > 0.01 || innerPull > 0.01)) {
            cancelPress();
        }
    }
    onVisibleChanged: {
        if (!visible) {
            stopElastic();
            animScale = 1.0;
            pressTint = 0.0;
            reboundGleam = 0.0;
            innerPull = 0.0;
        }
    }

    property string elasticPhase: "idle" // "idle" | "press" | "reboundUp" | "reboundSettle" | "cancel"
    property real elasticElapsed: 0.0
    property real phaseStartScale: 1.0
    property real phaseStartTint: 0.0
    property real phaseStartGleam: 0.0
    property real phaseStartPull: 0.0
    property bool pendingRelease: false
    property bool pendingCancel: false
    property bool waveActive: false
    property real waveElapsed: 0.0

    readonly property bool animationsEnabled: Kirigami.Units.shortDuration > 0
    readonly property bool isDarkPanel: Kirigami.Theme.textColor.hsvValue >= 0.5

    // Duration constants (seconds) calibrated to 85-frame @ ~190fps / 60fps Lottie timeline
    readonly property real pressDurationSec: 0.072
    readonly property real reboundUpDurationSec: 0.115
    readonly property real reboundSettleDurationSec: 0.130
    readonly property real cancelDurationSec: 0.125
    readonly property real waveDurationSec: 0.440

    Behavior on activeMix {
        enabled: logo.animationsEnabled
        NumberAnimation {
            duration: 165
            easing.type: Easing.OutCubic
        }
    }

    // Cubic-bezier evaluator matching StartDark.cpp keyframe splines
    function cubicBezierY(x1, y1, x2, y2, t) {
        const clamped = Math.max(0.0, Math.min(1.0, t));
        if (clamped <= 0.0 || clamped >= 1.0)
            return clamped;
        let u = clamped;
        for (let i = 0; i < 5; ++i) {
            const inv = 1.0 - u;
            const bx = 3.0 * inv * inv * u * x1 + 3.0 * inv * u * u * x2 + u * u * u - clamped;
            const dbx = 3.0 * inv * inv * x1 + 6.0 * inv * u * (x2 - x1) + 3.0 * u * u * (1.0 - x2);
            if (Math.abs(dbx) < 1e-5)
                break;
            u = Math.max(0.0, Math.min(1.0, u - bx / dbx));
        }
        const inv = 1.0 - u;
        return 3.0 * inv * inv * u * y1 + 3.0 * inv * u * u * y2 + u * u * u;
    }

    function mixColor(a, b, t) {
        const ca = Qt.color(a);
        const cb = Qt.color(b);
        const k = Math.max(0.0, Math.min(1.0, t));
        return Qt.rgba(
            ca.r + (cb.r - ca.r) * k,
            ca.g + (cb.g - ca.g) * k,
            ca.b + (cb.b - ca.b) * k,
            1.0
        );
    }

    // Sequential clockwise pane windows from Taskbar.View.dll StartDark/StartLight:
    // 0: Top-Left [0.00..0.36], 1: Top-Right [0.20..0.58],
    // 2: Bottom-Right [0.42..0.80], 3: Bottom-Left [0.62..1.00].
    function paneWaveColor(paneIndex, baseColor) {
        if (logo.orbitMix <= 0.001)
            return baseColor;
        const starts = [0.00, 0.20, 0.42, 0.62];
        const ends = [0.36, 0.58, 0.80, 1.00];
        const s = starts[paneIndex];
        const e = ends[paneIndex];
        const p = logo.waveProgress;
        if (p <= s || p >= e)
            return baseColor;

        const u = (p - s) / (e - s);
        const royalHex = logo.isDarkPanel ? "#014A8E" : "#003B78";
        const crestHex = logo.isDarkPanel ? "#C2F6FF" : "#9EEFFF";

        let c = baseColor;
        if (u < 0.52) {
            const trough = Math.sin((u / 0.52) * Math.PI) * logo.orbitMix;
            c = logo.mixColor(c, royalHex, trough * 0.88);
        }
        if (u > 0.38) {
            const crest = Math.sin(((u - 0.38) / 0.62) * Math.PI) * logo.orbitMix;
            c = logo.mixColor(c, crestHex, crest * 0.76);
        }
        return c;
    }

    function paneStopColor(paneIndex, darkRestHex, lightRestHex, pressedHex, gleamHex) {
        const restHex = logo.isDarkPanel ? darkRestHex : lightRestHex;
        const activeRest = logo.mixColor(restHex, gleamHex, logo.activeMix * 0.10);
        const withGleam = logo.mixColor(activeRest, gleamHex, logo.reboundGleam * 0.30);
        const withPress = logo.mixColor(withGleam, pressedHex, logo.pressTint * 0.72);
        return logo.paneWaveColor(paneIndex, withPress);
    }

    function startPhase(phase) {
        phaseStartScale = animScale;
        phaseStartTint = pressTint;
        phaseStartGleam = reboundGleam;
        phaseStartPull = innerPull;
        elasticElapsed = 0.0;
        elasticPhase = phase;
    }

    function stopElastic() {
        pendingRelease = false;
        pendingCancel = false;
        elasticPhase = "idle";
        elasticElapsed = 0.0;
    }

    function beginPress() {
        pendingRelease = false;
        pendingCancel = false;
        reboundGleam = 0.0;
        if (!animationsEnabled) {
            elasticPhase = "idle";
            animScale = 0.80;
            pressTint = 1.0;
            innerPull = 1.0;
            return;
        }
        startPhase("press");
    }

    function releaseWithSpring() {
        if (!animationsEnabled) {
            stopElastic();
            animScale = 1.0;
            pressTint = 0.0;
            reboundGleam = 0.0;
            innerPull = 0.0;
            return;
        }
        if (elasticPhase === "press" && animScale > 0.86) {
            pendingCancel = false;
            pendingRelease = true;
            return;
        }
        pendingRelease = false;
        pendingCancel = false;
        startPhase("reboundUp");
    }

    function cancelPress() {
        if (!animationsEnabled) {
            stopElastic();
            animScale = 1.0;
            pressTint = 0.0;
            reboundGleam = 0.0;
            innerPull = 0.0;
            return;
        }
        if (elasticPhase === "press" && animScale > 0.88) {
            pendingRelease = false;
            pendingCancel = true;
            return;
        }
        pendingRelease = false;
        pendingCancel = false;
        startPhase("cancel");
    }

    // Complete press -> spring rebound cycle for Meta/keyboard activation so
    // keyboard and mouse triggers share identical elastic feedback without dropped frames.
    function triggerTapCycle() {
        reboundGleam = 0.0;
        if (!animationsEnabled) {
            stopElastic();
            animScale = 1.0;
            pressTint = 0.0;
            innerPull = 0.0;
            return;
        }
        pendingCancel = false;
        pendingRelease = true;
        startPhase("press");
    }

    function triggerOrbit() {
        if (!animationsEnabled) {
            waveActive = false;
            waveElapsed = 0.0;
            waveProgress = 0.0;
            orbitAngle = -Math.PI * 0.75;
            orbitMix = 0.0;
            return;
        }
        waveElapsed = 0.0;
        waveProgress = 0.0;
        orbitAngle = -Math.PI * 0.75;
        orbitMix = 0.12;
        waveActive = true;
    }

    FrameAnimation {
        id: frameDriver
        running: logo.elasticPhase !== "idle" || logo.waveActive
        onTriggered: {
            // Clamp per-VSync step to <= 20ms so synchronous popup creation/mapping
            // on the GUI thread can never skip or swallow press/wave keyframes.
            const dt = Math.max(0.001, Math.min(frameTime, 0.020));

            if (logo.elasticPhase === "press") {
                logo.elasticElapsed += dt;
                const t = Math.min(1.0, logo.elasticElapsed / logo.pressDurationSec);
                const eScale = logo.cubicBezierY(0.16, 0.53, 0.35, 1.0, t);
                const eTint = 1.0 - Math.pow(1.0 - t, 3.0);
                logo.animScale = logo.phaseStartScale + (0.80 - logo.phaseStartScale) * eScale;
                logo.pressTint = logo.phaseStartTint + (1.0 - logo.phaseStartTint) * eTint;
                logo.innerPull = logo.phaseStartPull + (1.0 - logo.phaseStartPull) * eScale;
                if (t >= 1.0) {
                    if (logo.pendingRelease) {
                        logo.pendingRelease = false;
                        logo.startPhase("reboundUp");
                    } else if (logo.pendingCancel) {
                        logo.pendingCancel = false;
                        logo.startPhase("cancel");
                    } else {
                        logo.elasticPhase = "idle";
                    }
                }
            } else if (logo.elasticPhase === "reboundUp") {
                logo.elasticElapsed += dt;
                const t = Math.min(1.0, logo.elasticElapsed / logo.reboundUpDurationSec);
                // Exact StartDark.cpp spring overshoot spline [0.085, 0.755, 0.259, 1.0]
                const eSpring = logo.cubicBezierY(0.085, 0.755, 0.259, 1.0, t);
                const eFade = 1.0 - Math.pow(1.0 - Math.min(1.0, logo.elasticElapsed / 0.085), 3.0);
                logo.animScale = logo.phaseStartScale + (1.042 - logo.phaseStartScale) * eSpring;
                logo.pressTint = logo.phaseStartTint * (1.0 - eFade);
                logo.innerPull = logo.phaseStartPull * (1.0 - eSpring);
                logo.reboundGleam = logo.phaseStartGleam + (1.0 - logo.phaseStartGleam) * eSpring;
                if (t >= 1.0) {
                    logo.pressTint = 0.0;
                    logo.innerPull = 0.0;
                    logo.startPhase("reboundSettle");
                }
            } else if (logo.elasticPhase === "reboundSettle") {
                logo.elasticElapsed += dt;
                const t = Math.min(1.0, logo.elasticElapsed / logo.reboundSettleDurationSec);
                const eSettle = logo.cubicBezierY(0.35, 0.52, 0.52, 0.99, t);
                logo.animScale = logo.phaseStartScale + (1.0 - logo.phaseStartScale) * eSettle;
                logo.reboundGleam = logo.phaseStartGleam * (1.0 - eSettle);
                if (t >= 1.0) {
                    logo.animScale = 1.0;
                    logo.pressTint = 0.0;
                    logo.reboundGleam = 0.0;
                    logo.innerPull = 0.0;
                    logo.elasticPhase = "idle";
                }
            } else if (logo.elasticPhase === "cancel") {
                logo.elasticElapsed += dt;
                const t = Math.min(1.0, logo.elasticElapsed / logo.cancelDurationSec);
                const eOut = 1.0 - Math.pow(1.0 - t, 3.0);
                logo.animScale = logo.phaseStartScale + (1.0 - logo.phaseStartScale) * eOut;
                logo.pressTint = logo.phaseStartTint * (1.0 - eOut);
                logo.reboundGleam = logo.phaseStartGleam * (1.0 - eOut);
                logo.innerPull = logo.phaseStartPull * (1.0 - eOut);
                if (t >= 1.0) {
                    logo.animScale = 1.0;
                    logo.pressTint = 0.0;
                    logo.reboundGleam = 0.0;
                    logo.innerPull = 0.0;
                    logo.elasticPhase = "idle";
                }
            }

            if (logo.waveActive) {
                logo.waveElapsed += dt;
                const wt = Math.min(1.0, logo.waveElapsed / logo.waveDurationSec);
                logo.waveProgress = logo.cubicBezierY(0.20, 0.32, 0.34, 1.0, wt);
                logo.orbitAngle = -Math.PI * 0.75 + logo.waveProgress * Math.PI * 2.0;
                if (wt < 0.10) {
                    logo.orbitMix = Math.max(0.12, wt / 0.10);
                } else if (wt <= 0.78) {
                    logo.orbitMix = 1.0;
                } else {
                    logo.orbitMix = Math.max(0.0, 1.0 - (wt - 0.78) / 0.22);
                }
                if (wt >= 1.0) {
                    logo.waveActive = false;
                    logo.waveProgress = 0.0;
                    logo.orbitMix = 0.0;
                    logo.orbitAngle = -Math.PI * 0.75;
                }
            }
        }
    }

    // Geometry matches Taskbar.View.dll 64x64 4-pane grid (4px inset, two 27px panes, 2px center gap, 4px outer radius).
    readonly property real unit: Math.min(width, height) / 64.0
    readonly property real baseInset: Math.round(4.0 * unit * 2.0) / 2.0
    readonly property real baseGap: Math.max(1.0, Math.round(2.0 * unit * 2.0) / 2.0)
    readonly property real paneExtent: Math.max(1.0, (Math.min(width, height) - 2.0 * baseInset - baseGap) / 2.0)
    readonly property real pullOffset: logo.innerPull * Math.max(0.35, 0.55 * unit)
    readonly property real outerRadius: Math.max(1.5, 4.0 * unit)

    Item {
        id: emblemCanvas
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height)
        height: width
        transform: Scale {
            origin.x: emblemCanvas.width / 2
            origin.y: emblemCanvas.height / 2
            xScale: logo.animScale
            yScale: logo.animScale
        }

        // Pane 0: Top-left
        Rectangle {
            x: logo.baseInset + logo.pullOffset
            y: logo.baseInset + logo.pullOffset
            width: logo.paneExtent
            height: width
            topLeftRadius: logo.outerRadius
            topRightRadius: 0
            bottomLeftRadius: 0
            bottomRightRadius: 0
            antialiasing: true
            gradient: Gradient {
                GradientStop { position: 0.0; color: logo.paneStopColor(0, "#67CEFC", "#4CC2FF", "#1E88E5", "#B8F4FF") }
                GradientStop { position: 1.0; color: logo.paneStopColor(0, "#3BAAEB", "#2997EE", "#0F72D4", "#8CE6FF") }
            }
        }

        // Pane 1: Top-right
        Rectangle {
            x: emblemCanvas.width - logo.baseInset - width - logo.pullOffset
            y: logo.baseInset + logo.pullOffset
            width: logo.paneExtent
            height: width
            topLeftRadius: 0
            topRightRadius: logo.outerRadius
            bottomLeftRadius: 0
            bottomRightRadius: 0
            antialiasing: true
            gradient: Gradient {
                GradientStop { position: 0.0; color: logo.paneStopColor(1, "#36A5EC", "#2899F5", "#1479DC", "#A6EEFF") }
                GradientStop { position: 1.0; color: logo.paneStopColor(1, "#2496E0", "#1182DE", "#0B66C6", "#78DAFF") }
            }
        }

        // Pane 3: Bottom-left (clockwise index 3)
        Rectangle {
            x: logo.baseInset + logo.pullOffset
            y: emblemCanvas.height - logo.baseInset - height - logo.pullOffset
            width: logo.paneExtent
            height: width
            topLeftRadius: 0
            topRightRadius: 0
            bottomLeftRadius: logo.outerRadius
            bottomRightRadius: 0
            antialiasing: true
            gradient: Gradient {
                GradientStop { position: 0.0; color: logo.paneStopColor(3, "#1E91E0", "#0E80DC", "#0B68C8", "#8CE4FF") }
                GradientStop { position: 1.0; color: logo.paneStopColor(3, "#1588D9", "#046EC8", "#0658B6", "#6AD2FA") }
            }
        }

        // Pane 2: Bottom-right (clockwise index 2)
        Rectangle {
            x: emblemCanvas.width - logo.baseInset - width - logo.pullOffset
            y: emblemCanvas.height - logo.baseInset - height - logo.pullOffset
            width: logo.paneExtent
            height: width
            topLeftRadius: 0
            topRightRadius: 0
            bottomLeftRadius: 0
            bottomRightRadius: logo.outerRadius
            antialiasing: true
            gradient: Gradient {
                GradientStop { position: 0.0; color: logo.paneStopColor(2, "#0D83DA", "#0674CE", "#055CB8", "#84E0FF") }
                GradientStop { position: 1.0; color: logo.paneStopColor(2, "#057BD3", "#005FB8", "#024DA4", "#60CAFA") }
            }
        }
    }
}
