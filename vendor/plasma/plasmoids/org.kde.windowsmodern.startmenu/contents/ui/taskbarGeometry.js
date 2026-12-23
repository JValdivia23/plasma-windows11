// SPDX-License-Identifier: GPL-3.0-or-later
.pragma library

// Windows 11 26H2 TaskbarConstants.xbf (@4694, @4520):
// MediumTaskbarButtonExtent = 44 DIP on a 48 DIP taskbar,
// TaskbarButtonHitTestableMargin = [2, 4, 2, 4] -> 40x40 DIP hover/active tile,
// 24..24.5 DIP optical icon ink across Start, Search, Task View, and app icons.
// Padded 48/64px app & Start icons (~0.875 ink ratio) use a 28 DIP canvas
// (28 * 0.875 = 24.5 DIP); full-bleed shell assets (Search, Task View) use 24 DIP.
const panelButtonWidth = 44;
const iconCanvas = 28;
const searchGlyphCanvas = 26;
const shellGlyphCanvas = 24;
const tileInset = 2;

// Windows 11 26H2 JumpViewUI/RefreshedStyles.xbf: TaskbarJumpListFrameWidth = 294 (@5862),
// JumpListControlWidth = 294 (@5871), ToolTipMargin = 12 (TaskbarConstants.xbf @5188).
const taskbarJumpListWidth = 294;
const taskbarToolTipMargin = 12;

function panelTileInset() { return tileInset; }

function panelButtonExtent(thickness) {
    if (thickness <= 0)
        return 0;
    return thickness >= 44
        ? Math.round(thickness * panelButtonWidth / 48)
        : Math.floor(thickness);
}

function iconCanvasSize(width, height) {
    return Math.max(0, Math.min(iconCanvas, Math.floor(Math.min(width, height) - 2 * tileInset)));
}

function searchGlyphSize(width, height) {
    return Math.max(0, Math.min(searchGlyphCanvas, Math.floor(Math.min(width, height) - 2 * tileInset)));
}

function shellGlyphSize(width, height) {
    return Math.max(0, Math.min(shellGlyphCanvas, Math.floor(Math.min(width, height) - 2 * tileInset)));
}

// Windows 11 26H2 Build 26300.9974 TaskbarThemeLight.xbf, TaskbarThemeDark.xbf & TaskListButtonResources.xbf:
// Light ARGB: Primary=#B3FFFFFF, Secondary=#80FFFFFF, Tertiary=#4CFFFFFF, Stroke=#17000000,
//             Quinary=#05000000, IconPressedOpacity=0.7.
// Dark ARGB:  Primary=#15FFFFFF, Secondary=#0FFFFFFF, Tertiary=#0AFFFFFF, Stroke=#20FFFFFF,
//             Quinary=#0AFFFFFF, IconPressedOpacity=0.8.
const panelTileCornerRadius = 4;
const multiWindowTrailingInset = 3;

function iconPressedOpacity(dark) {
    return dark ? 0.8 : 0.7;
}

function tileFillColor(dark, active, hovered, pressed, attention) {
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

function tileStrokeColor(dark, active, hovered, pressed, attention) {
    if (!active && !hovered && !pressed && !attention)
        return "#00000000";
    if (pressed && !attention)
        return dark ? "#0AFFFFFF" : "#05000000";
    return dark ? "#20FFFFFF" : "#17000000";
}
