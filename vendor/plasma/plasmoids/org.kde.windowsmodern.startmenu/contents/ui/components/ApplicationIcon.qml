// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Window
import org.kde.kirigami as Kirigami
import "../code/tools.js" as Tools

Item {
    id: root
    property var source: ""
    property string fallback: ""
    property alias animated: themed.animated
    property alias roundToIconSize: themed.roundToIconSize
    readonly property string localPath: Tools.localIconPath(source)

    // An explicit artwork path must not be resolved again by the icon theme.
    Image {
        id: artwork
        anchors.fill: parent
        source: root.localPath
            ? "file://" + root.localPath.split("/").map(segment => encodeURIComponent(segment)).join("/")
            : ""
        fillMode: Image.PreserveAspectFit
        sourceSize.width: Math.max(1, Math.ceil(width * Screen.devicePixelRatio))
        sourceSize.height: Math.max(1, Math.ceil(height * Screen.devicePixelRatio))
        visible: status === Image.Ready
    }

    Kirigami.Icon {
        id: themed
        anchors.fill: parent
        visible: artwork.status !== Image.Ready
        source: visible ? root.source : ""
        fallback: root.fallback
        roundToIconSize: false
        animated: false
    }
}
