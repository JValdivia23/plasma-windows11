// SPDX-License-Identifier: GPL-3.0-or-later
.pragma library

// Move through visible, enabled menu rows, wrapping in either direction.
function nextEnabledIndex(available, current, direction) {
    const count = available.length;
    if (count === 0) return -1;
    const step = direction < 0 ? -1 : 1;
    const start = current >= 0 && current < count ? current : (step > 0 ? -1 : 0);
    for (let offset = 1; offset <= count; ++offset) {
        const index = (start + step * offset + count * 2) % count;
        if (available[index]) return index;
    }
    return -1;
}

// Account and power use the same placement in logical scene coordinates.
// Prefer above the footer, otherwise use the side with enough room.
// Limit the scrollable menu to the chosen side instead of covering its anchor.
function popupPosition(anchor, width, height, popupWidth, popupHeight, gap, edge, alignLeft) {
    const alignedX = alignLeft ? anchor.x : anchor.x + anchor.width - popupWidth;
    const aboveSpace = Math.max(0, anchor.y - gap - edge);
    const belowY = anchor.y + anchor.height + gap;
    const belowSpace = Math.max(0, height - edge - belowY);
    const above = aboveSpace >= popupHeight
        || (belowSpace < popupHeight && aboveSpace >= belowSpace);
    const menuHeight = Math.max(0, Math.min(popupHeight, above ? aboveSpace : belowSpace));
    return {
        x: Math.max(edge, Math.min(alignedX, width - popupWidth - edge)),
        y: above ? anchor.y - gap - menuHeight : belowY,
        height: menuHeight
    };
}
