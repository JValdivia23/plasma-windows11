/***************************************************************************
 *   License: GPL-3.0-or-later
 *   Author: Jeysef
 *
 *   Start menu configuration UI (Windows 11 Settings card layout).
 ***************************************************************************/

import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM
import org.kde.iconthemes as KIconThemes
import org.kde.plasma.private.kicker 0.1 as Kicker
import "components"
import "code/footerLocations.js" as Locations

// qmllint disable unqualified
KCM.SimpleKCM {
    id: configGeneral

    property string cfg_icon: Plasmoid.configuration.icon
    property bool cfg_useCustomButtonImage: Plasmoid.configuration.useCustomButtonImage
    property string cfg_customButtonImage: Plasmoid.configuration.customButtonImage
    // Keep the persisted 0/2/3 values; legacy 1 maps to centered at panel.
    property int cfg_displayPosition: Plasmoid.configuration.displayPosition
    property alias cfg_showRightColumn: showRightColumn.checked
    property alias cfg_showShutdownButton: showShutdownButton.checked
    property alias cfg_showSleepButton: showSleepButton.checked
    property alias cfg_showRestartButton: showRestartButton.checked
    property var cfg_rightColumnItems: Locations.normalize(Plasmoid.configuration.rightColumnItems)
    property alias cfg_allAppsSortMode: allAppsSortMode.currentIndex
    property alias cfg_menuTranslucency: menuTranslucency.currentIndex
    property alias cfg_startMenuSize: startMenuSize.currentIndex
    property alias cfg_showPinnedSection: pinnedSection.checked
    property alias cfg_showAllPinned: showAllPinned.checked
    property alias cfg_showRecentSection: recentSection.checked
    property alias cfg_showAllSection: allSection.checked
    property alias cfg_hideAccountIdentity: hideAccountIdentity.checked
    property alias cfg_allAppsViewMode: allAppsViewMode.currentIndex
    property alias cfg_showRecentApps: recentApps.checked
    property alias cfg_showRecentDocs: recentDocs.checked
    property alias cfg_showSearchSuggestions: searchSuggestions.checked
    property alias cfg_showSearchQuickSearches: searchQuickSearches.checked
    property alias cfg_showSearchTopApps: searchTopApps.checked

    readonly property bool usingDefaultStartLogo: !cfg_useCustomButtonImage && cfg_icon === "start-here"

    Kicker.ProcessRunner {
        id: menuEditorRunner
    }

    ColumnLayout {
        spacing: 0

        ColumnLayout {
            id: settingsColumn
            Layout.alignment: Qt.AlignHCenter
            Layout.fillWidth: true
            Layout.maximumWidth: 680
            Layout.leftMargin: 16
            Layout.rightMargin: 16
            Layout.topMargin: 8
            Layout.bottomMargin: 20
            spacing: 10

            readonly property int comboWidth: Math.max(
                200,
                displayPosition.implicitWidth,
                startMenuSize.implicitWidth,
                menuTranslucency.implicitWidth,
                allAppsViewMode.implicitWidth,
                allAppsSortMode.implicitWidth
            )

            SectionHeader {
                text: i18n("Appearance & Layout")
            }

            SettingsCard {
                SettingRow {
                    label: i18n("Icon:")

                    Button {
                        id: iconButton
                        implicitWidth: Kirigami.Units.iconSizes.medium + Kirigami.Units.smallSpacing * 3
                        implicitHeight: Kirigami.Units.iconSizes.medium + Kirigami.Units.smallSpacing * 3
                        checkable: true
                        checked: false
                        onPressed: iconMenu.opened ? iconMenu.close() : iconMenu.open()

                        StartLogoIcon {
                            anchors.centerIn: parent
                            width: Kirigami.Units.iconSizes.smallMedium
                            height: width
                            visible: configGeneral.usingDefaultStartLogo
                        }

                        Kirigami.Icon {
                            id: previewFrame
                            anchors.centerIn: parent
                            width: Kirigami.Units.iconSizes.medium
                            height: width
                            visible: !configGeneral.usingDefaultStartLogo
                            source: configGeneral.cfg_useCustomButtonImage
                                    ? configGeneral.cfg_customButtonImage
                                    : configGeneral.cfg_icon
                        }

                        Menu {
                            id: iconMenu
                            y: parent.height
                            onClosed: iconButton.checked = false

                            MenuItem {
                                text: i18nc("@item:inmenu Open icon chooser dialog", "Choose…")
                                icon.name: "document-open-folder-symbolic"
                                onClicked: iconDialog.open()
                            }
                            MenuItem {
                                text: i18nc("@item:inmenu Reset icon to default", "Clear Icon")
                                icon.name: "edit-clear-symbolic"
                                onClicked: {
                                    configGeneral.cfg_icon = "start-here"
                                    configGeneral.cfg_useCustomButtonImage = false
                                }
                            }
                        }

                        KIconThemes.IconDialog {
                            id: iconDialog

                            function setCustomButtonImage(image) {
                                configGeneral.cfg_customButtonImage = image
                                    || configGeneral.cfg_icon
                                    || "start-here"
                                configGeneral.cfg_useCustomButtonImage = true
                            }

                            onIconNameChanged: setCustomButtonImage(iconName)
                        }
                    }
                }

                CardDivider {}

                SettingRow {
                    label: i18n("Menu position:")

                    ComboBox {
                        id: displayPosition
                        Layout.preferredWidth: settingsColumn.comboWidth
                        model: [
                            i18n("Follow Start button"),
                            i18n("Center at panel"),
                            i18n("Left at panel"),
                        ]
                        currentIndex: configGeneral.cfg_displayPosition === 3 ? 2
                                    : configGeneral.cfg_displayPosition === 1
                                      || configGeneral.cfg_displayPosition === 2 ? 1 : 0
                        onActivated: function(index) {
                            configGeneral.cfg_displayPosition = index === 2 ? 3 : index === 1 ? 2 : 0;
                        }
                    }
                }

                CardDivider {}

                SettingRow {
                    label: i18n("Start menu size:")

                    ComboBox {
                        id: startMenuSize
                        Layout.preferredWidth: settingsColumn.comboWidth
                        model: [i18n("Automatic"), i18n("Small"), i18n("Large")]
                    }
                }

                CardDivider {}

                SettingRow {
                    label: i18n("Menu translucency:")

                    ComboBox {
                        id: menuTranslucency
                        Layout.preferredWidth: settingsColumn.comboWidth
                        model: [
                            i18n("Follow desktop theme"),
                            i18n("Translucent"),
                            i18n("Opaque")
                        ]
                    }
                }
            }

            SectionHeader {
                text: i18n("Home & All Apps")
            }

            SettingsCard {
                SettingBlock {
                    label: i18n("Pinned apps:")

                    CheckBox {
                        id: pinnedSection
                        text: i18n("Show pinned section")
                    }

                    CheckBox {
                        id: showAllPinned
                        enabled: pinnedSection.checked
                        leftPadding: mirrored ? 0 : (pinnedSection.indicator.width + pinnedSection.spacing)
                        rightPadding: mirrored ? (pinnedSection.indicator.width + pinnedSection.spacing) : 0
                        text: i18n("Expand all pinned apps by default")
                    }
                }

                CardDivider {}

                SettingBlock {
                    label: i18n("Recommendations:")

                    CheckBox {
                        id: recentSection
                        text: i18n("Show recent section")
                    }

                    CheckBox {
                        id: recentApps
                        enabled: recentSection.checked
                        leftPadding: mirrored ? 0 : (recentSection.indicator.width + recentSection.spacing)
                        rightPadding: mirrored ? (recentSection.indicator.width + recentSection.spacing) : 0
                        text: i18n("Show recent applications")
                    }

                    CheckBox {
                        id: recentDocs
                        enabled: recentSection.checked
                        leftPadding: mirrored ? 0 : (recentSection.indicator.width + recentSection.spacing)
                        rightPadding: mirrored ? (recentSection.indicator.width + recentSection.spacing) : 0
                        text: i18n("Show recent files")
                    }
                }

                CardDivider {}

                SettingRow {
                    label: i18n("All apps:")

                    CheckBox {
                        id: allSection
                        text: i18n("Show all apps section")
                    }
                }

                CardDivider {}

                SettingRow {
                    label: i18n("All apps view:")

                    ComboBox {
                        id: allAppsViewMode
                        Layout.preferredWidth: settingsColumn.comboWidth
                        model: [i18n("List"), i18n("Grid"), i18n("Category")]
                        enabled: allSection.checked
                    }
                }

                CardDivider {}

                SettingRow {
                    label: i18n("All apps sort:")

                    ComboBox {
                        id: allAppsSortMode
                        Layout.preferredWidth: settingsColumn.comboWidth
                        enabled: allSection.checked
                        model: [
                            i18n("Name (A-Z)"),
                            i18n("Name (Z-A)"),
                            i18n("Newest first"),
                            i18n("Oldest first"),
                            i18n("Category")
                        ]
                    }
                }

                CardDivider {}

                SettingRow {
                    label: i18n("Application catalog:")

                    Button {
                        icon.name: "kmenuedit-symbolic"
                        text: i18n("Edit Applications…")
                        onClicked: menuEditorRunner.runMenuEditor()
                    }
                }
            }

            SectionHeader {
                text: i18n("Footer & Power")
            }

            SettingsCard {
                SettingRow {
                    label: i18n("Account:")

                    CheckBox {
                        id: hideAccountIdentity
                        text: i18n("Hide your name and profile picture on Start")
                    }
                }

                CardDivider {}

                SettingBlock {
                    label: i18n("Power menu:")

                    CheckBox {
                        id: showShutdownButton
                        text: i18n("Show power button")
                    }

                    RowLayout {
                        spacing: 16
                        enabled: showShutdownButton.checked

                        CheckBox {
                            id: showSleepButton
                            leftPadding: mirrored ? 0 : (showShutdownButton.indicator.width + showShutdownButton.spacing)
                            rightPadding: mirrored ? (showShutdownButton.indicator.width + showShutdownButton.spacing) : 0
                            text: i18n("Show Sleep option")
                        }

                        CheckBox {
                            id: showRestartButton
                            text: i18n("Show Restart option")
                        }
                    }
                }

                CardDivider {}

                SettingBlock {
                    label: i18n("Folder shortcuts:")

                    CheckBox {
                        id: showRightColumn
                        text: i18n("Show folder shortcuts in footer")
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: showRightColumn.indicator.width + showRightColumn.spacing
                        columns: 2
                        columnSpacing: 16
                        rowSpacing: 4
                        enabled: showRightColumn.checked

                        Repeater {
                            model: Locations.locations(i18n)
                            delegate: CheckBox {
                                required property var modelData
                                text: modelData.text
                                checked: configGeneral.cfg_rightColumnItems.indexOf(modelData.key) >= 0
                                onToggled: configGeneral.cfg_rightColumnItems =
                                    Locations.toggle(configGeneral.cfg_rightColumnItems, modelData.key, checked)
                            }
                        }
                    }
                }
            }

            SectionHeader {
                text: i18n("Search")
            }

            SettingsCard {
                SettingBlock {
                    label: i18n("Search home:")

                    CheckBox {
                        id: searchSuggestions
                        text: i18n("Show suggested items in Search")
                    }

                    CheckBox {
                        id: searchQuickSearches
                        text: i18n("Show quick searches")
                    }

                    CheckBox {
                        id: searchTopApps
                        text: i18n("Show top apps in Search")
                    }
                }

                CardDivider {}

                SettingRow {
                    label: i18n("Search providers:")

                    Button {
                        icon.name: "configure-symbolic"
                        text: i18n("Configure Search Plugins…")
                        onClicked: KCM.KCMLauncher.openSystemSettings("kcm_plasmasearch")
                    }
                }
            }
        }
    }

    component SectionHeader: Label {
        Layout.fillWidth: true
        Layout.topMargin: 4
        font.weight: Font.DemiBold
        textFormat: Text.PlainText
    }

    component SettingsCard: Rectangle {
        readonly property bool darkSurface: Kirigami.Theme.backgroundColor.hslLightness < 0.5
        default property alias cardData: cardColumn.data
        Layout.fillWidth: true
        implicitHeight: cardColumn.implicitHeight + 2
        radius: 6
        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, darkSurface ? 0.045 : 0.035)
        border.width: 1
        border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, darkSurface ? 0.085 : 0.09)

        ColumnLayout {
            id: cardColumn
            anchors {
                left: parent.left
                right: parent.right
                top: parent.top
                margins: 1
            }
            spacing: 0
        }
    }

    component CardDivider: Rectangle {
        readonly property bool darkSurface: Kirigami.Theme.backgroundColor.hslLightness < 0.5
        Layout.fillWidth: true
        implicitHeight: 1
        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, darkSurface ? 0.07 : 0.075)
    }

    component SettingRow: Item {
        id: rowRoot
        property string label: ""
        default property alias controlData: rowControls.data
        Layout.fillWidth: true
        implicitHeight: Math.max(50, rowInner.implicitHeight + 20)

        RowLayout {
            id: rowInner
            anchors {
                fill: parent
                leftMargin: 16
                rightMargin: 16
                topMargin: 10
                bottomMargin: 10
            }
            spacing: 16

            Label {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                text: rowRoot.label.replace(/[:：]\s*$/, "")
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }

            RowLayout {
                id: rowControls
                Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                spacing: 8
            }
        }
    }

    component SettingBlock: Item {
        id: blockRoot
        property string label: ""
        default property alias blockData: blockCol.data
        Layout.fillWidth: true
        implicitHeight: blockOuter.implicitHeight + 24

        ColumnLayout {
            id: blockOuter
            anchors {
                fill: parent
                leftMargin: 16
                rightMargin: 16
                topMargin: 12
                bottomMargin: 12
            }
            spacing: 8

            Label {
                Layout.fillWidth: true
                text: blockRoot.label.replace(/[:：]\s*$/, "")
                textFormat: Text.PlainText
            }

            ColumnLayout {
                id: blockCol
                Layout.fillWidth: true
                spacing: 4
            }
        }
    }
}
// qmllint enable unqualified
