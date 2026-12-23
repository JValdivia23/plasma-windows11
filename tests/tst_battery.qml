// Run by test_battery.py with private locales, simulated readings and no live buses.
import QtQuick
import QtTest
import org.kde.ki18n
import org.kde.plasma.private.battery
import "../vendor/plasma/plasmoids/org.plasmaw11.battery/contents/ui" as Battery

Item {
    width: 360
    height: 400

    // Provide the same translation domain as Plasma's applet context.
    KLocalizedQmlContext {
        id: catalog
        translationDomain: "plasma_applet_org.plasmaw11.battery"
    }
    function i18n(...args) { return catalog.i18n(...args) }
    function i18nd(...args) { return catalog.i18nd(...args) }
    function i18ndc(...args) { return catalog.i18ndc(...args) }

    Battery.PowerReadings {
        id: meter
        expanded: true
        settings: QtObject {
            property string idleSample: JSON.stringify({watts: 2.32, full: 25.5, time: 100})
            property string standbySample: JSON.stringify({watts: 0.25, full: 25.5, time: 100, elapsed: 7200})
        }
        device: ({Type: 2, IsPresent: true, State: 2, EnergyFull: 25.5, Energy: 7.5, EnergyRate: 2.2})
    }

    Battery.BatteryItem {
        id: row
        width: parent.width
        batteryType: "Battery"
        batteryPrettyName: i18nd("plasmashellprivateplugin", "Battery")
        batteryChargeState: meter.charging ? BatteryControlModel.Charging : BatteryControlModel.Discharging
        batteryCapacity: 95
        batteryPluggedIn: true
        batteryIsPowerSupply: true
        batteryPercent: 29
        readings: meter
    }

    TestCase {
        name: "Battery"
        when: windowShown
        function test_spanish() {
            meter.now = 110
            const decimal = Qt.locale().name === "es_ES" ? "," : "."
            compare(row.text, "Batería")
            verify(row.Accessible.description.includes(`Capacidad: 25${decimal}5 Wh`))
            verify(row.Accessible.description.includes(`Descargando: 2${decimal}2 W`))
            verify(row.Accessible.description.includes(`En reposo: 2${decimal}3 W`))
            verify(row.Accessible.description.includes(`Consumo en suspensión: 0${decimal}25 W`))
            verify(row.Accessible.description.includes("Autonomía en espera: ≈ 1 d 6 h"))
            compare(meter.sleepLoss, `0${decimal}500 Wh`)
            compare(row.watts(0.002), `< 0${decimal}01 W`)
            meter.device = Object.assign({}, meter.device, {State: 1, EnergyRate: 16.2})
            verify(row.Accessible.description.includes(`Cargando: 16${decimal}2 W`))
            verify(!row.Accessible.description.includes("Descargando:"))
            meter.settings.standbySample = ""
            verify(row.Accessible.description.includes("Consumo en suspensión: — Autonomía en espera: —"))
        }
    }
}
