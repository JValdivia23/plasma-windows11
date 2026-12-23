// SPDX-License-Identifier: GPL-3.0-or-later
// Local adaptation: use Plasma's symbolic icons without a Windows resource pack.
import QtQuick
import QtQuick.Window
import org.kde.kirigami as Kirigami

Kirigami.Icon {
    id: glyph
    property string roleName: ""
    // Only use a fallback when it describes the same real device category.
    property string fallbackRoleName: ""
    property color foreground: Kirigami.Theme.textColor
    readonly property var equivalents: ({
        "wm-night-light-symbolic": "weather-clear-night-symbolic",
        "wm-start-music-symbolic": "folder-music-symbolic",
        "wm-inprivate-symbolic": "view-private-symbolic",
        "wm-add-desktop-symbolic": "list-add-symbolic",
        "wm-clear-recent-symbolic": "edit-clear-history-symbolic",
        "wm-forget-item-symbolic": "list-remove-symbolic",
        "wm-open-with-symbolic": "document-open-symbolic"
    })
    readonly property string nativeSource: equivalents[roleName] || roleName || fallbackRoleName
    source: nativeSource
    fallback: fallbackRoleName || "go-next-symbolic"
    visible: nativeSource.length > 0
    isMask: roleName !== "shelly"
    color: foreground
    animated: false
    roundToIconSize: false
}
