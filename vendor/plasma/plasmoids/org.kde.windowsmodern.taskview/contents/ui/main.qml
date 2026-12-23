/*
    SPDX-FileCopyrightText: 2026 Jeysef <jeysef@users.noreply.github.com>
    SPDX-License-Identifier: GPL-3.0-or-later

    Windows 11 taskbar Task View button (optional; not on the default
    panel). Task View is KWin's Overview here, the effect Win+Tab opens
    (scripts/windows-shortcuts.py). The button invokes that global
    shortcut action, "Overview" of the "kwin" component (KWin
    src/plugins/overview/overvieweffect.cpp), so it does what the key does
    whatever key the user bound to it.
*/

import QtQuick
import QtQuick.Layouts
import QtCore

import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.workspace.dbus as DBus
import org.kde.kirigami as Kirigami
import "taskbarGeometry.js" as TaskbarGeometry

PlasmoidItem {
    id: root

    readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
    readonly property bool horizontal: Plasmoid.formFactor === PlasmaCore.Types.Horizontal

    function openTaskView(): void {
        taskViewTip.hideImmediately();
        // invokeShortcut has a default "context" argument, so D-Bus offers
        // both (s) and (ss); name the overload rather than let the D-Bus
        // module guess it from introspection.
        DBus.SessionBus.asyncCall({
            service: "org.kde.kglobalaccel",
            path: "/component/kwin",
            iface: "org.kde.kglobalaccel.Component",
            member: "invokeShortcut",
            arguments: ["Overview", "default"],
            signature: "(ss)",
        });
    }

    preferredRepresentation: fullRepresentation
    // Prefer the actual two-tone Windows shell artwork over the older
    // genuine Windows 11 E7C4 symbol. Never recolor the imported variants.
    readonly property bool darkSurface: Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.textColor)
        === Kirigami.ColorUtils.Light
    readonly property string shellTaskViewSource: String(StandardPaths.locate(StandardPaths.GenericDataLocation,
        "windows-modern/shell-assets/task-view/" + (darkSurface ? "dark" : "light") + ".svg", StandardPaths.LocateFile))
    readonly property string taskViewSource: shellTaskViewSource || String(StandardPaths.locate(StandardPaths.GenericDataLocation,
        "windows-modern/native-assets/icons/actions/windows-modern-task-view-symbolic.svg", StandardPaths.LocateFile))
    Plasmoid.icon: taskViewSource
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    Plasmoid.onActivated: openTaskView()

    // Match Windows 11 26H2 MediumTaskbarButtonExtent (44 DIP on a 48 DIP panel).
    readonly property int buttonExtent: TaskbarGeometry.panelButtonExtent(vertical ? width : height)
    Layout.minimumWidth: horizontal ? buttonExtent : (vertical ? 0 : Kirigami.Units.iconSizes.large)
    Layout.maximumWidth: horizontal ? buttonExtent : Number.POSITIVE_INFINITY
    Layout.preferredWidth: Layout.minimumWidth
    Layout.minimumHeight: vertical ? buttonExtent : (horizontal ? 0 : Kirigami.Units.iconSizes.large)
    Layout.maximumHeight: vertical ? buttonExtent : Number.POSITIVE_INFINITY
    Layout.preferredHeight: Layout.minimumHeight

    // i18ndc("plasma_applet_org.kde.windowsmodern.taskview", ) is put into the applet's context by Plasma, where qmllint
    // cannot see it.
    // qmllint disable unqualified
    TaskbarButton {
        id: taskViewButton
        anchors.fill: parent
        iconName: root.taskViewSource
        iconIsMask: root.shellTaskViewSource.length === 0
        fullBleedGlyph: true
        customGlyph: Component {
            TaskViewIcon {
                hovered: taskViewButton.showHovered
                pressed: taskViewButton.showPressed
                darkTheme: taskViewButton.darkTheme
                nativeSource: root.shellTaskViewSource
            }
        }
        text: i18ndc("plasma_applet_org.kde.windowsmodern.taskview", "@action:button taskbar button", "Task View")
        description: i18ndc("plasma_applet_org.kde.windowsmodern.taskview", "@info:tooltip", "Show all windows and desktops")
        onShowPressedChanged: if (showPressed) taskViewTip.hideImmediately()
        onTriggered: root.openTaskView()

        PlasmaCore.ToolTipArea {
            id: taskViewTip
            anchors.fill: parent
            active: !taskViewButton.showPressed && !taskViewButton.suppressLatchedHover
            mainText: i18ndc("plasma_applet_org.kde.windowsmodern.taskview", "@info:tooltip", "Task View")
            textFormat: Text.PlainText
        }
    }
    // qmllint enable unqualified
}
