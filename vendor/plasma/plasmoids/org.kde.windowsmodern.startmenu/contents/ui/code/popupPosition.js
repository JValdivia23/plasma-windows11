// SPDX-License-Identifier: GPL-3.0-or-later
.import "popupGeometry.js" as Geometry
// Share the window, frame and height, not the Start/Search width.
// Search home and results have the same wider size, independent of the query.
// Clamp both modes to the same available logical screen geometry.
function surfaceSize(mode, screen, panelExtent, vertical, margin, searching) {
    const screenWidth = screen && Number.isFinite(screen.width) ? screen.width : 0;
    const screenHeight = screen && Number.isFinite(screen.height) ? screen.height : 0;
    // Windows 11 26H2 Build 26300.9974 retail StartMenuExperienceHost activates
    // StartDocked.dll at 642x750 outer (626x734 inner inside 2*8px KSVG dialog
    // frame margins, 6x96 pinned columns), while Client.Core/StartMenu.dll's
    // 834x890 (818x874 inner, 8x96 columns) remains behind an off-by-default
    // Velocity feature gate. Keep Automatic (mode 0) and Small (mode 1) at the
    // standard 626x734 / 758x734 26H2 extents, reserving 818x874 for explicit
    // Large selection (mode 2).
    const large = mode === 2;
    const startWidth = large ? 818 : 626;
    // SearchUx.UI.dll (@0x180b65070) / SearchUx.Core.dll (@0x1800ab450):
    // WideAtStartupDelta = 440 over the 334px base split pane = 774px outer flyout
    // (758px inner rootItem width; 992px inner only when explicit Large mode 2 is chosen).
    const searchWidth = large ? 992 : 758;
    const wantedWidth = searching ? searchWidth : startWidth;
    const wantedHeight = large ? 874 : 734;
    const panelValue = Number(panelExtent);
    const marginValue = Number(margin);
    const panel = Number.isFinite(panelValue) ? Math.max(0, panelValue) : 0;
    const inset = Number.isFinite(marginValue) ? 2 * Math.max(0, marginValue) : 0;
    return {
        width: Math.min(wantedWidth, Geometry.availableExtent(screenWidth, vertical ? panel : 0, inset, wantedWidth)),
        height: Math.min(wantedHeight, Geometry.availableExtent(screenHeight, vertical ? 0 : panel, inset, wantedHeight))
    };
}

// Explicit alignment uses the actual panel span; auto uses the button.
function horizontalAnchorOffset(mode, screen, button, panel, popupWidth, searchAnchor, mirrored, taskbarBox) {
    if (!screen || !button || !Number.isFinite(screen.x)
            || !Number.isFinite(screen.width) || screen.width <= 0
            || !Number.isFinite(button.x) || !Number.isFinite(button.width)
            || button.width <= 0 || button.x < screen.x - 1
            || button.x + button.width > screen.x + screen.width + 1)
        return 0;
    const validPanel = panel && Number.isFinite(panel.x) && Number.isFinite(panel.width)
        && panel.width > 0 && button.x >= panel.x - 1
        && button.x + button.width <= panel.x + panel.width + 1;
    const span = validPanel ? panel : screen;
    const left = Math.max(screen.x, span.x);
    const right = Math.min(screen.x + screen.width, span.x + span.width);
    if (right <= left) return 0;
    const buttonCenter = button.x + button.width / 2;
    const hasPopupWidth = Number.isFinite(popupWidth) && popupWidth > 0;
    let center = buttonCenter;
    const validSearchAnchor = searchAnchor && Number.isFinite(searchAnchor.x)
        && Number.isFinite(searchAnchor.width) && searchAnchor.width > 0
        && searchAnchor.x >= screen.x - 1
        && searchAnchor.x + searchAnchor.width <= screen.x + screen.width + 1;
    if (validSearchAnchor && taskbarBox) {
        // twinui.pcshell.dll @0x1802edb34..0x1802edbf7 & @0x18040d548..0x18040d771:
        // Full Taskbar SearchBox mode ([r8+0x50] == 2) aligns the 774 DIP Search flyout's
        // leading edge directly to the Taskbar SearchBox on both leading and centered
        // taskbars, falling back to panel center on centered layouts if overflowing.
        center = !hasPopupWidth
            ? searchAnchor.x + searchAnchor.width / 2
            : mirrored
            ? searchAnchor.x + searchAnchor.width - popupWidth / 2
            : searchAnchor.x + popupWidth / 2;
        if (hasPopupWidth && (mode === 1 || mode === 2)) {
            const half = popupWidth / 2;
            const minFit = screen.x + Geometry.popupGap() + half;
            const maxFit = screen.x + screen.width - Geometry.popupGap() - half;
            if (center < minFit || center > maxFit)
                center = (left + right) / 2;
        }
    } else if (mode === 1 || mode === 2) {
        center = (left + right) / 2;
    } else if (validSearchAnchor) {
        // Restore the stable release's separate Taskbar Search anchor.
        // On a leading-aligned panel the flyout starts at Search's own leading
        // edge, even when Search is immediately adjacent to Start. A Start-origin
        // search has no searchAnchor and retains Start's placement.
        const rtlLeading = !!mirrored && right - (button.x + button.width) <= button.width + Geometry.popupGap();
        const ltrLeading = !mirrored && (mode === 3 || button.x - left <= button.width + Geometry.popupGap());
        center = rtlLeading && hasPopupWidth
            ? searchAnchor.x + searchAnchor.width - popupWidth / 2
            : ltrLeading && hasPopupWidth
            ? searchAnchor.x + popupWidth / 2
            : searchAnchor.x + searchAnchor.width / 2;
    } else if (mode === 3) {
        center = left + Math.min(right - left, hasPopupWidth ? popupWidth : button.width) / 2;
    }
    // Reserve the shared logical-pixel screen inset wherever the popup fits.
    // The compositor still handles final placement and vertical work areas.
    if (hasPopupWidth) {
        const half = popupWidth / 2;
        const minCenter = screen.x + Geometry.popupGap() + half;
        const maxCenter = screen.x + screen.width - Geometry.popupGap() - half;
        center = minCenter <= maxCenter
            ? Math.max(minCenter, Math.min(maxCenter, center))
            : screen.x + screen.width / 2;
    }
    return Math.round(center - buttonCenter);
}

// Compute both local x and width for the panel anchor item so its center equals
// the target popup center AND its width matches the popup's outer width whenever
// the panel permits. In libPlasmaQuick's Dialog::popupPosition (AppletPopup),
// KDE snaps popups to screen center if abs(popupCenter - screenCenter) <
// (popupWidth/2 - visualParent.width/2); matching visualParent.width to popupWidth
// reduces that snap radius to 0 so leading-edge Start and Search never jump to
// the middle of the screen.
function horizontalAnchorSpan(mode, screen, button, panel, popupWidth, searchAnchor, mirrored, taskbarBox) {
    const buttonX = button && Number.isFinite(button.x) ? button.x : 0;
    const buttonWidth = button && Number.isFinite(button.width) && button.width > 0 ? button.width : 0;
    if (buttonWidth <= 0)
        return { x: 0, width: 0 };
    const offset = horizontalAnchorOffset(mode, screen, button, panel, popupWidth, searchAnchor, mirrored, taskbarBox);
    const desiredCenter = buttonX + buttonWidth / 2 + offset;
    const validScreen = screen && Number.isFinite(screen.x) && Number.isFinite(screen.width) && screen.width > 0;
    const validPanel = validScreen && panel && Number.isFinite(panel.x) && Number.isFinite(panel.width)
        && panel.width > 0 && buttonX >= panel.x - 1
        && buttonX + buttonWidth <= panel.x + panel.width + 1;
    const targetWidth = Number.isFinite(popupWidth) && popupWidth > buttonWidth ? popupWidth : buttonWidth;
    let halfSpan = targetWidth / 2;
    if (validPanel) {
        const maxSymmetricHalf = Math.min(desiredCenter - panel.x, panel.x + panel.width - desiredCenter);
        halfSpan = Math.max(buttonWidth / 2, Math.min(halfSpan, maxSymmetricHalf));
    }
    const spanWidth = Math.max(1, Math.round(halfSpan * 2));
    return {
        x: Math.round(desiredCenter - spanWidth / 2 - buttonX),
        width: spanWidth
    };
}
