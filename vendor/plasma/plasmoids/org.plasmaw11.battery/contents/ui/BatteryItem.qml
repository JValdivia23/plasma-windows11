/*
    SPDX-FileCopyrightText: 2012-2013 Daniel Nicoletti <dantti12@gmail.com>
    SPDX-FileCopyrightText: 2013-2015 Kai Uwe Broulik <kde@privat.broulik.de>

    SPDX-License-Identifier: LGPL-2.0-or-later
*/

import QtQuick
import QtQuick.Layouts

import org.kde.coreaddons as KCoreAddons
import org.kde.plasma.components as PlasmaComponents3
import org.kde.plasma.workspace.components as WorkspaceComponents
import org.kde.kirigami as Kirigami

import org.kde.plasma.private.battery

PlasmaComponents3.ItemDelegate {
    id: root

    property int batteryPercent: 0

    readonly property bool batteryPercentKnown: root.batteryPercent >= 0

    property int batteryCapacity: 0

    property real batteryEnergy: 0.0

    property PowerReadings readings
    readonly property bool showDetails: root.batteryIsPowerSupply && root.batteryPluggedIn
        && root.batteryType === "Battery" && !!root.readings?.present
    readonly property bool showFlow: root.showDetails && root.readings.flowing

    function watts(value: real): string {
        if (!(value > 0)) return "—";
        const belowLimit = value < 0.005;
        const display = belowLimit ? 0.01 : value;
        return (belowLimit ? "< " : "") + display.toLocaleString(Qt.locale(), "f", value < 1 ? 2 : 1) + " W";
    }

    // NOTE: According to the UPower spec this property is only valid for primary batteries, however
    // UPower seems to set the Present property false when a device is added but not probed yet
    property bool batteryPluggedIn: false

    property bool batteryIsPowerSupply: false

    property int batteryChargeState: 0

    property string batteryPrettyName: ""

    property string batteryType: ""


    readonly property bool isBroken: root.batteryCapacity > 0 && root.batteryCapacity < 50

    property bool pluggedIn: false

    property int remainingTime: 0

    property int chargeStopThreshold: 0

    // Existing instance of a slider to use as a reference to calculate extra
    // margins for a progress bar, so that the row of labels on top of it
    // could visually look as if it were on the same distance from the bar as
    // they are from the slider.
    property PlasmaComponents3.Slider matchHeightOfSlider: PlasmaComponents3.Slider {}
    readonly property real extraMargin: Math.max(0, Math.floor((matchHeightOfSlider.height - chargeBar.height) / 2))

    background.visible: highlighted
    highlighted: activeFocus
    hoverEnabled: false
    text: batteryPrettyName

    Accessible.description: `${isPowerSupplyLabel.text} ${percentLabel.text}; ${details.Accessible.description}`

    contentItem: RowLayout {
        spacing: Kirigami.Units.gridUnit

        WorkspaceComponents.BatteryIcon {
            id: batteryIcon

            Layout.alignment: Qt.AlignTop
            Layout.preferredWidth: Kirigami.Units.iconSizes.medium
            Layout.preferredHeight: Kirigami.Units.iconSizes.medium

            batteryType: root.batteryType
            percent: Math.max(0, root.batteryPercent)
            hasBattery: root.batteryPluggedIn && root.batteryPercentKnown
            pluggedIn: root.pluggedIn && root.batteryIsPowerSupply
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: root.batteryPluggedIn ? Qt.AlignTop : Qt.AlignVCenter
            spacing: 0

            RowLayout {
                spacing: Kirigami.Units.smallSpacing

                PlasmaComponents3.Label {
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                    text: root.text
                    textFormat: Text.PlainText
                }

                PlasmaComponents3.Label {
                    id: isPowerSupplyLabel
                    objectName: "statusLabel"
                    text: {
                        if (root.batteryPluggedIn) {
                            switch (root.batteryChargeState) {
                            case BatteryControlModel.Charging:
                                return i18nd("plasma_applet_org.kde.plasma.battery", "Charging");
                            case BatteryControlModel.Discharging:
                                return i18nd("plasma_applet_org.kde.plasma.battery", "Discharging");
                            case BatteryControlModel.FullyCharged:
                                return i18nd("plasma_applet_org.kde.plasma.battery", "Fully Charged");
                            default:
                                return i18nd("plasma_applet_org.kde.plasma.battery", "Not Charging");
                            }
                        }
                        return i18ndc("plasma_applet_org.kde.plasma.battery", "Battery is currently not present in the bay", "Not present");
                    }
                    textFormat: Text.PlainText
                    // For non-power supply batteries only show a state when it adds
                    // useful information. An unknown percentage with a discharging
                    // state commonly means that a wireless component is unavailable.
                    visible: !root.showFlow && (root.batteryIsPowerSupply
                        || root.batteryChargeState === BatteryControlModel.Charging
                        || (root.batteryPercentKnown && root.batteryChargeState !== BatteryControlModel.NoCharge))
                    opacity: 0.75
                }

                PlasmaComponents3.Label {
                    id: percentLabel
                    objectName: "percentageLabel"
                    horizontalAlignment: Text.AlignRight
                    visible: root.batteryPluggedIn
                    text: root.batteryPercentKnown
                        ? i18ndc("plasma_applet_org.kde.plasma.battery", "Placeholder is battery percentage", "%1%", root.batteryPercent)
                        : i18ndc("plasma_applet_org.kde.plasma.battery", "@info Battery percentage is unknown", "Unknown")
                    textFormat: Text.PlainText
                }
            }

            PlasmaComponents3.ProgressBar {
                id: chargeBar
                objectName: "chargeBar"

                Layout.fillWidth: true
                Layout.topMargin: root.extraMargin
                Layout.bottomMargin: root.extraMargin

                from: 0
                to: 100
                visible: root.batteryPluggedIn && root.batteryPercentKnown
                value: root.batteryPercent
            }

            GridLayout {
                id: details

                Layout.fillWidth: true
                Layout.topMargin: Kirigami.Units.smallSpacing

                columns: 2
                columnSpacing: Kirigami.Units.smallSpacing
                rowSpacing: 0

                Accessible.description: {
                    let description = [];
                    for (const child of children) {
                        if (child.visible && child instanceof Text) {
                            description.push(child.text);
                        }
                    }
                    return description.join(" ");
                }

                component LeftLabel : PlasmaComponents3.Label {
                    property string hint: ""
                    PlasmaComponents3.ToolTip.text: hint
                    PlasmaComponents3.ToolTip.visible: hint.length > 0 && hover.hovered
                    HoverHandler { id: hover }
                    // fillWidth is true, so using internal alignment
                    horizontalAlignment: Text.AlignLeft
                    Layout.fillWidth: true
                    font: Kirigami.Theme.smallFont
                    textFormat: Text.PlainText
                    wrapMode: Text.WordWrap
                    opacity: 0.75
                }
                component RightLabel : PlasmaComponents3.Label {
                    // fillWidth is false, so using external (grid-cell-internal) alignment
                    Layout.alignment: Qt.AlignRight
                    Layout.fillWidth: false
                    font: Kirigami.Theme.smallFont
                    horizontalAlignment: Text.AlignRight
                    textFormat: Text.PlainText
                }

                PlasmaComponents3.Label {
                    Layout.fillWidth: true
                    Layout.columnSpan: 2

                    text: root.isBroken
                        ? i18nd("plasma_applet_org.kde.plasma.battery", "This battery's health is at only %1% and it should be replaced. Contact the manufacturer.", root.batteryCapacity)
                        : ""
                    textFormat: Text.PlainText
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.neutralTextColor
                    visible: root.isBroken
                    wrapMode: Text.WordWrap
                }

                readonly property bool remainingTimeRowVisible: root.remainingTime > 0
                    && root.batteryIsPowerSupply
                    && [BatteryControlModel.Discharging, BatteryControlModel.Charging].includes(root.batteryChargeState)

                readonly property bool isEstimatingRemainingTime: root.batteryIsPowerSupply
                    && root.remainingTime === 0
                    && root.batteryChargeState === BatteryControlModel.Discharging

                LeftLabel {
                    text: root.batteryChargeState === BatteryControlModel.Charging
                        ? i18nd("plasma_applet_org.kde.plasma.battery", "Time To Full:")
                        : i18nd("plasma_applet_org.kde.plasma.battery", "Remaining Time:")

                    visible: details.remainingTimeRowVisible || details.isEstimatingRemainingTime
                }

                RightLabel {
                    text: details.isEstimatingRemainingTime ? i18ndc("plasma_applet_org.kde.plasma.battery", "@info", "Estimating…")
                        : KCoreAddons.Format.formatDuration(root.remainingTime, KCoreAddons.FormatTypes.HideSeconds)
                    visible: details.remainingTimeRowVisible || details.isEstimatingRemainingTime
                }

                LeftLabel {
                    text: i18n("Battery Size:")
                    hint: i18n("Usable energy at full charge, across all internal batteries.")
                    visible: root.showDetails
                }
                RightLabel {
                    text: root.showDetails && root.readings.size > 0
                        ? root.readings.size.toLocaleString(Qt.locale(), "f", 1) + " Wh" : "—"
                    visible: root.showDetails
                }

                readonly property bool healthRowVisible: root.batteryIsPowerSupply && root.batteryPluggedIn

                LeftLabel {
                    text: i18nd("plasma_applet_org.kde.plasma.battery", "Battery Health:")
                    visible: details.healthRowVisible
                }

                RightLabel {
                    text: details.healthRowVisible && root.batteryCapacity > 0
                        ? i18ndc("plasma_applet_org.kde.plasma.battery", "Placeholder is battery health percentage", "%1%", root.batteryCapacity)
                        : "—"
                    visible: details.healthRowVisible
                }

                LeftLabel {
                    text: root.readings?.charging ? i18n("Charging:") : i18n("Discharging:")
                    hint: i18n("Current power flowing into or out of the system batteries.")
                    visible: root.showFlow
                }
                RightLabel {
                    text: root.showFlow ? root.watts(root.readings.watts) : "—"
                    visible: root.showFlow
                }
                LeftLabel {
                    text: i18n("Idle Power:")
                    hint: i18n("Average while awake and idle or locked for at least one minute on battery.")
                    visible: root.showDetails
                }
                RightLabel {
                    text: root.showDetails ? root.watts(root.readings.idleWatts) : "—"
                    visible: root.showDetails
                }
                LeftLabel {
                    text: i18n("Deep Sleep:")
                    hint: root.readings?.sleepInterval
                        ? i18n("Energy used during the last sleep: %1 in %2.", root.readings.sleepLoss, root.readings.sleepInterval)
                        : i18n("Average power during sleep. Requires at least five minutes suspended on battery. Closing the lid alone does not count.")
                    visible: root.showDetails
                }
                RightLabel {
                    text: root.showDetails ? root.watts(root.readings.standbyWatts) : "—"
                    visible: root.showDetails
                }
                LeftLabel {
                    text: i18n("Standby:")
                    hint: i18n("Estimated time the remaining charge would last at the last measured sleep power.")
                    visible: root.showDetails
                }
                RightLabel {
                    text: root.showDetails && root.readings.standby ? "≈ " + root.readings.standby : "—"
                    visible: root.showDetails
                }
            }

            InhibitionHint {
                Layout.fillWidth: true
                Layout.topMargin: Kirigami.Units.smallSpacing

                visible: root.pluggedIn && root.batteryIsPowerSupply && root.batteryType === "Battery"
                    && root.chargeStopThreshold > 0 && root.chargeStopThreshold < 100
                iconSource: "kt-speed-limits" // FIXME good icon
                text: i18nd("plasma_applet_org.kde.plasma.battery", "Battery is configured to charge up to approximately %1%.", root.chargeStopThreshold)
            }
        }
    }
}
