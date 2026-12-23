// SPDX-License-Identifier: GPL-3.0-or-later
// Local adaptation: use the current Plasma theme for Search.
import QtQuick
import QtCore
import org.kde.kirigami as Kirigami
import "nativeAssetCache.js" as NativeAssets

Kirigami.Icon {
    id: glyph
    property string iconName: "search"
    property bool accented: false
    property bool forceMask: false
    property color foreground: Kirigami.Theme.textColor
    property bool darkSurface: Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.textColor)
        === Kirigami.ColorUtils.Light
    readonly property string themeName: darkSurface ? "dark" : "light"

    function locate(relative) {
        return NativeAssets.locateCached(relative,
            rel => StandardPaths.locate(StandardPaths.GenericDataLocation, rel, StandardPaths.LocateFile));
    }

    readonly property string nativeOnSource: locate("windows-modern/shell-assets/search/" + themeName + "-on.png")
    readonly property string nativeOffSource: locate("windows-modern/shell-assets/search/" + themeName + "-off.png")
    readonly property string legacyMaskSource: "edit-find-symbolic"
    readonly property string accentSource: nativeOffSource || legacyMaskSource
    readonly property bool hasColorSource: nativeOnSource.length > 0
    readonly property string colorSource: nativeOnSource || legacyMaskSource
    readonly property bool offIsMask: nativeOffSource.length === 0
    readonly property bool onIsMask: !hasColorSource
    readonly property string resolvedSource: accented ? accentSource : colorSource
    source: resolvedSource
    fallback: ""
    visible: resolvedSource.length > 0
    isMask: forceMask || (accented ? offIsMask : onIsMask)
    color: foreground
    roundToIconSize: false
    animated: false
}
