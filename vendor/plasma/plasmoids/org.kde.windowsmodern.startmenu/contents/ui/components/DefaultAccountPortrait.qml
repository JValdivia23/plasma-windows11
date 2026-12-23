// SPDX-License-Identifier: LGPL-2.0-or-later
import QtQuick
import QtQuick.Window
import QtCore
import Qt5Compat.GraphicalEffects
import "nativeAssetCache.js" as NativeAssets

// Renders the genuine Windows 11 26H2 default account portrait imported from
// ProgramData/Microsoft/User Account Pictures/user.png, or the Segoe Fluent
// Contact glyph when account identity display is hidden.
Rectangle {
    id: portrait
    objectName: "wmDefaultAccountPortrait"
    property bool compact: false
    property bool showImported: true
    readonly property real dpr: Math.max(1, Window.window ? Window.window.devicePixelRatio : 1)
    readonly property string importedSource: {
        if (!showImported) return "";
        const locate = rel => StandardPaths.locate(StandardPaths.GenericDataLocation, rel, StandardPaths.LocateFile);
        for (const suffix of [".png", ".jpg", ".bmp"]) {
            const path = NativeAssets.locateCached("windows-modern/shell-assets/account/default" + suffix, locate);
            if (path.length > 0) return path;
        }
        return "";
    }

    radius: Math.min(width, height) / 2
    color: compact ? "#F2F2F2" : "#10FFFFFF"

    Image {
        id: original
        objectName: "wmImportedDefaultAccount"
        anchors.fill: parent
        source: portrait.importedSource
        sourceSize: Qt.size(Math.max(1, Math.ceil(width * portrait.dpr)),
                            Math.max(1, Math.ceil(height * portrait.dpr)))
        asynchronous: true
        fillMode: Image.PreserveAspectCrop
        visible: portrait.showImported && status === Image.Ready
        layer.enabled: portrait.showImported && visible && GraphicsInfo.api !== GraphicsInfo.Software && (Window.window ? Window.window.visible : true)
        layer.effect: OpacityMask {
            maskSource: Rectangle {
                width: original.width
                height: original.height
                radius: Math.min(width, height) / 2
            }
        }
    }

    NativeGlyph {
        objectName: "wmDefaultAccountGlyph"
        anchors.centerIn: parent
        width: Math.round(Math.min(parent.width, parent.height) * (portrait.compact ? 0.62 : 0.56))
        height: width
        roleName: "user-identity-symbolic"
        foreground: portrait.compact ? "#7A7A7A" : "#E6FFFFFF"
        visible: (!portrait.showImported || original.status !== Image.Ready) && nativeSource.length > 0
    }
}
