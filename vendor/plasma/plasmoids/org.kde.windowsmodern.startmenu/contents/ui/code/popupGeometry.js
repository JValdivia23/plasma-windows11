// SPDX-License-Identifier: GPL-3.0-or-later
.pragma library

// Logical pixels, independent of applet scale. Match the gap between the
// visible panel and popup, not the smaller button's padded hit target.
const gap = 12;

function popupGap() { return gap; }

function availableExtent(extent, panelExtent, inset, fallback) {
    if (!Number.isFinite(extent) || extent <= 0) return fallback;
    const panel = Number.isFinite(panelExtent) ? Math.max(0, panelExtent) : 0;
    const margin = Number.isFinite(inset) ? Math.max(0, inset) : 0;
    return Math.max(1, Math.floor(extent - panel - margin));
}

function validRect(rect) {
    return rect && Number.isFinite(rect.x) && Number.isFinite(rect.y)
        && Number.isFinite(rect.width) && rect.width > 0
        && Number.isFinite(rect.height) && rect.height > 0;
}

function makeRect(x, y, width, height) {
    return typeof Qt !== "undefined" && typeof Qt.rect === "function"
        ? Qt.rect(x, y, width, height)
        : { x: x, y: y, width: width, height: height };
}

// Child panel applets (Start, Digital Clock, nested System Tray) often report an
// empty 0x0 Plasmoid.screenGeometry on Plasma 6 until/unless queried via the live
// panel QWindow's QScreen or parent panel Containment.
function resolveScreenGeometry(panelWindow, containment, plasmoidScreen) {
    const winScreen = panelWindow ? panelWindow.screen : null;
    if (winScreen && Number.isFinite(winScreen.width) && winScreen.width > 0
            && Number.isFinite(winScreen.height) && winScreen.height > 0) {
        return makeRect(
            Number.isFinite(winScreen.virtualX) ? winScreen.virtualX : 0,
            Number.isFinite(winScreen.virtualY) ? winScreen.virtualY : 0,
            winScreen.width,
            winScreen.height
        );
    }
    if (containment && validRect(containment.screenGeometry)) {
        return makeRect(
            containment.screenGeometry.x,
            containment.screenGeometry.y,
            containment.screenGeometry.width,
            containment.screenGeometry.height
        );
    }
    if (validRect(plasmoidScreen)) {
        return makeRect(
            plasmoidScreen.x,
            plasmoidScreen.y,
            plasmoidScreen.width,
            plasmoidScreen.height
        );
    }
    return makeRect(0, 0, 0, 0);
}

function normalOffset(edge, panel, anchor) {
    // During a screen or panel move, the two rectangles can briefly refer
    // to different outputs. Do not turn that stale delta into a popup jump.
    const valid = validRect(panel) && validRect(anchor)
        && anchor.x < panel.x + panel.width && anchor.x + anchor.width > panel.x
        && anchor.y < panel.y + panel.height && anchor.y + anchor.height > panel.y;
    const result = {x: 0, y: 0};
    switch (edge) {
    case "bottom":
        result.y = (valid ? panel.y - anchor.y : 0) - gap; break;
    case "top":
        result.y = (valid ? panel.y + panel.height - anchor.y - anchor.height : 0) + gap; break;
    case "left":
        result.x = (valid ? panel.x + panel.width - anchor.x - anchor.width : 0) + gap; break;
    case "right":
        result.x = (valid ? panel.x - anchor.x : 0) - gap; break;
    }
    return result;
}

function panelSlideOffset(edge, screen, panel, fallbackExtent) {
    if (validRect(screen) && validRect(panel)) {
        switch (edge) {
        case "bottom":
            return Math.max(0, Math.round(screen.y + screen.height - panel.y));
        case "top":
            return Math.max(0, Math.round(panel.y + panel.height - screen.y));
        case "left":
            return Math.max(0, Math.round(panel.x + panel.width - screen.x));
        case "right":
            return Math.max(0, Math.round(screen.x + screen.width - panel.x));
        }
    }
    return Math.max(0, Math.round(Number.isFinite(fallbackExtent) ? fallbackExtent : 0));
}

function notificationSlideOffset(edge, screen, panel, mirrored) {
    const slideEdge = mirrored ? "left" : "right";
    if (edge === slideEdge)
        return panelSlideOffset(edge, screen, panel, 0);
    return 0;
}
