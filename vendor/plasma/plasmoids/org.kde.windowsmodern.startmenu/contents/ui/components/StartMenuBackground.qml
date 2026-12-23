// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import org.kde.kirigami as Kirigami
import "../code/theme.js" as Theme
import "../code/startMenuMetrics.js" as Metrics
import "../code/controlMetrics.js" as ControlMetrics

Kirigami.ShadowedRectangle {
    readonly property bool dark: Theme.isDark(Kirigami.Theme.backgroundColor)
    property bool acrylicEnabled: false
    radius: Metrics.menuRadius
    color: acrylicEnabled ? Theme.menuAcrylicLayer(Kirigami.Theme.backgroundColor)
        : Theme.menuSurface(Kirigami.Theme.backgroundColor)
    border.width: Metrics.menuBorderWidth
    border.color: Theme.menuBorder(Kirigami.Theme.backgroundColor)
    shadow.size: ControlMetrics.popupShadowSpread
    shadow.yOffset: ControlMetrics.popupShadowOffsetY
    shadow.color: Qt.rgba(0, 0, 0, ControlMetrics.popupShadowOpacity)
}
