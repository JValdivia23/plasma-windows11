// SPDX-License-Identifier: GPL-3.0-or-later
.pragma library

// Shared WinUI geometry and cross-module surface metrics.
// Resource-backed values and project-specific targets are identified below.
// Keep host-specific layout, spacing and state geometry in owner metrics.
// WinUI 21h1_themeresources.xbf: ControlCornerRadius.
const controlCornerRadius = 4;
// Windows.UI.Logon CommonStyles.xbf: OverlayCornerRadius.
const overlayCornerRadius = 8;
// Existing Start/Search/Alt+Tab card-surface target, shared without changing its value.
// It is a project surface metric, not the equal-valued popup overlay token.
const cardSurfaceRadius = 8;

// Project calibration of Fluent elevation tiers, in logical pixels.
// Keep these values aligned with popup-frames.py and cornerseffect.cpp.
// Elevation itself is not a pixel radius. Native window shadows remain
// owned by the decoration or compositor; these are for in-scene menus.
const popupShadowSpread = 16;
const popupShadowOffsetY = 3;
const popupShadowOpacity = 0.22;
const tooltipShadowSpread = 12;
const tooltipShadowOffsetY = 2;
const tooltipShadowOpacity = 0.16;
// WinUI 21h1_themeresources.xbf: MenuFlyoutThemeMinHeight.
const menuItemMinimumHeight = 32;
// TaskbarResources.xbf: SearchBoxRoundCornerRadius.
const searchBoxCornerRadius = 16;
// WinUI 21h1_themeresources.xbf: ScrollBarVerticalThumbMinHeight / ScrollBarHorizontalThumbMinWidth.
const scrollBarThumbMinimumExtent = 30;
// WinUI 21h1_themeresources.xbf: ComboBoxItemPillWidth, ComboBoxItemPillHeight and ComboBoxItemPillMinScale (16 * 0.625 = 10).
const listSelectionPillWidth = 3;
const listSelectionPillHeight = 16;
const listSelectionPillPressedHeight = 10;
// WinUI 21h1_themeresources.xbf: ControlFasterAnimationDuration / ScrollBarOpacityChangeDuration (83ms),
// ControlFastAnimationDuration / ScrollBarExpandDuration / ComboBoxItemScaleAnimationDuration (167ms),
// and ControlNormalAnimationDuration (250ms).
const controlFasterDuration = 83;
const controlFastDuration = 167;
const controlNormalDuration = 250;
// Existing Start/Search hover, focus and drag micro-interaction target.
// Project-owned timing, not claimed as a native XAML resource value.
const microInteractionDuration = 90;

// Windows 11 26H2 Build 26300.9974 TaskbarThemeLight.xbf, TaskbarThemeDark.xbf & TaskListButtonResources.xbf:
// Light ARGB: Primary=#B3FFFFFF, Secondary=#80FFFFFF, Tertiary=#4CFFFFFF,
//             GradientStrokeSecondary=#05000000..#0F000000 (~#0A000000 rest/hover, #0F000000 active+hover),
//             Quinary=#05000000, IconPressedOpacity=0.7.
// Dark ARGB:  Primary=#15FFFFFF, Secondary=#0FFFFFFF, Tertiary=#0AFFFFFF, Stroke=#20FFFFFF,
//             Quinary=#0AFFFFFF, IconPressedOpacity=0.8.
function taskbarIconPressedOpacity(dark) {
    return dark ? 0.8 : 0.7;
}

function taskbarTileFill(dark, active, hovered, pressed, attention) {
    if (attention) {
        if (pressed)
            return dark ? "#FF8A5259" : "#FFFEEEF0";
        if (hovered)
            return dark ? "#FF7F434A" : "#FFF8E7E5";
        return dark ? "#FF4C302F" : "#FFE9AFAA";
    }
    if (!active && !hovered && !pressed)
        return "#00FFFFFF";
    if (pressed)
        return dark ? "#0AFFFFFF" : "#4CFFFFFF";
    if (active && hovered)
        return dark ? "#15FFFFFF" : "#B3FFFFFF";
    return dark ? "#0FFFFFFF" : "#80FFFFFF";
}

function taskbarTileStroke(dark, active, hovered, pressed, attention) {
    if (!active && !hovered && !pressed && !attention)
        return "#00000000";
    if (pressed && !attention)
        return dark ? "#0AFFFFFF" : "#05000000";
    if (!dark && !attention)
        return active && hovered ? "#0F000000" : "#0A000000";
    return dark ? "#20FFFFFF" : "#17000000";
}

function taskbarRunningIndicatorColor(dark, active, attention, accentColor) {
    if (attention)
        return dark ? "#FFFF99A4" : "#FFC42B1C";
    if (active)
        return accentColor;
    return dark ? "#8BFFFFFF" : "#72000000";
}

// KDE Plasma / Kirigami SVG & FreeType optical calibration for 16 DIP taskbar tray slots,
// preserving genuine Windows 11 26H2 relative visual hierarchy:
// - Overflow chevron ("^", 0.750x0.408em): 1.000x (16 DIP -> 18x10px at 150%).
// - Status pictograms (Wi-Fi 0.704em, Volume 0.842em, Battery 0.625em body): 1.0625x (17 DIP ->
//   Wi-Fi 25x18px, Volume 25x21px, Battery 32x21px at 150%), while full-bleed 1.000em vertical
//   glyphs (Bluetooth, USB, etc.) render at their genuine 1.000em SegoeIcons proportion (~26px @ 150%)
//   on the panel while normalizing to ~22px inside the compact 5-column "^" overflow grid.
// - Full-em CJK IME indicators ("中"/"英") and Notification Bell: 1.0625x (17 DIP -> 26px physical
//   canvas @ 150%, ~24-25px ink), matching Windows 11 26H2's uniform tray FontIcon em-square.
// - Third-party freedesktop panel SNI icons: 1.0625x (17 DIP -> ~22px ink).
// - Overflow ("^") hidden icons grid: uniform 16 DIP status slot + 18 DIP padded-app
//   canvas so every cell in the grid shares a uniform ~21-22px optical size without big/small jumps.
function clampPanelExtent(base, minVal, maxExtent) {
    if (maxExtent === undefined || !Number.isFinite(maxExtent))
        return Math.max(minVal, base);
    return Math.max(1, Math.min(Math.max(1, Math.floor(maxExtent)), Math.max(minVal, base)));
}

function panelChevronExtent(slotSize, maxExtent) {
    return clampPanelExtent(Math.round(slotSize), 12, maxExtent);
}

function panelStatusGlyphExtent(slotSize, maxExtent) {
    return clampPanelExtent(Math.round(slotSize * 1.0625), 1, maxExtent);
}

function panelAppIconExtent(slotSize, maxExtent) {
    return clampPanelExtent(Math.round(slotSize * 1.0625), 1, maxExtent);
}

function overflowStatusGlyphExtent(slotSize, maxExtent) {
    return clampPanelExtent(Math.round(slotSize), 1, maxExtent);
}

function overflowAppIconExtent(slotSize, maxExtent) {
    return clampPanelExtent(Math.round(slotSize * 1.125), 1, maxExtent);
}

function panelImeGlyphExtent(slotSize, maxExtent) {
    return clampPanelExtent(Math.round(slotSize * 1.0625), 11, maxExtent);
}

function panelProminentGlyphExtent(slotSize, maxExtent) {
    return clampPanelExtent(Math.round(slotSize * 1.0625), 1, maxExtent);
}

function panelImeFontPixelSize(slotSize, maxExtent) {
    return clampPanelExtent(Math.round(slotSize), 10, maxExtent);
}
