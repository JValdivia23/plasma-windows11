// SPDX-License-Identifier: LGPL-2.0-or-later
import QtQuick
import org.kde.plasma.workspace.dbus as DBus
import "energy.js" as Energy

// Lives with the tray icon, even while the popup is closed. All updates are
// event-driven. No polling, wakeups, inhibitors or privileged sleep hooks.
Item {
    id: meter
    visible: false
    required property var settings
    required property bool expanded

    // Reading a not-yet-populated QQmlPropertyMap creates empty entries in
    // Qt 6.12. Apply UPower's initial snapshot and subsequent deltas instead.
    property var device: ({})
    property bool onBattery: false
    readonly property bool present: !!device.IsPresent && Number(device.Type) === 2
    readonly property real size: present ? Number(device.EnergyFull) || 0 : 0
    readonly property real watts: present ? Energy.rate(device) : 0
    readonly property bool charging: Number(device.State) === 1
    readonly property bool flowing: present && [1, 2].includes(Number(device.State))
    readonly property real idleWatts: Energy.recent(settings.idleSample, size, now)
    readonly property var sleepMeasurement: Energy.latest(settings.standbySample, size, now)
    readonly property real standbyWatts: sleepMeasurement?.watts ?? 0
    readonly property string sleepInterval: sleepMeasurement?.elapsed
        ? Energy.interval(sleepMeasurement.elapsed) : ""
    readonly property string sleepLoss: sleepInterval
        ? (standbyWatts * sleepMeasurement.elapsed / 3600).toLocaleString(Qt.locale(), "f", 3) + " Wh" : ""
    readonly property string standby: standbyWatts > 0
        ? Energy.duration(Number(device.Energy) / standbyWatts) : ""

    property double now: Date.now() / 1000
    property bool locked: false
    property bool idleHint: false
    readonly property bool idle: locked || idleHint
    property double idleSince: 0
    property var idleStart: null
    property bool sleeping: false
    property var sleepStart: null
    property double resumed: 0

    function sample() {
        now = Date.now() / 1000
        return Energy.reading(device, onBattery, now)
    }

    function finishIdle() {
        const end = sample()
        if (idleStart && end && end.time - idleSince >= 60) {
            const value = Energy.measure(idleStart, end, 60, end.updated - idleStart.updated)
            if (value) settings.idleSample = value
        }
        idleStart = null
    }

    function refreshSample() {
        const end = sample()
        if (!onBattery || !present || Number(device.State) !== 2) {
            idleStart = sleepStart = null
            return
        }
        if (sleeping) return
        if (sleepStart) {
            // logind may signal resume before UPower refreshes its cache.
            if (now - resumed <= 45) {
                if (!end || end.updated < Math.floor(resumed) - 1 || end.updated <= sleepStart.updated) return
                const value = Energy.measure(sleepStart, end, 300, resumed - sleepStart.time)
                if (value) settings.standbySample = value
            }
            sleepStart = null
        }
        // A cached reading from before lock or resume includes active use.
        if (idle && !idleStart && end && end.updated >= Math.floor(Math.max(idleSince, resumed))) {
            idleStart = end
        }
    }

    onExpandedChanged: if (expanded) now = Date.now() / 1000
    onIdleChanged: {
        if (idle) {
            idleSince = Date.now() / 1000
            Qt.callLater(refreshSample)
        } else if (idleStart) finishIdle()
    }

    DBus.Properties {
        id: battery
        busType: DBus.BusType.System
        service: "org.freedesktop.UPower"
        path: "/org/freedesktop/UPower/devices/DisplayDevice"
        iface: "org.freedesktop.UPower.Device"
        onPropertiesChanged: function(iface, changed, invalidated) {
            const next = Object.assign({}, meter.device, changed)
            for (const key of invalidated) delete next[key]
            meter.device = next
            Qt.callLater(meter.refreshSample)
        }
    }
    DBus.Properties {
        id: power
        busType: DBus.BusType.System
        service: "org.freedesktop.UPower"
        path: "/org/freedesktop/UPower"
        iface: service
        onPropertiesChanged: function(iface, changed, invalidated) {
            if ("OnBattery" in changed) meter.onBattery = changed.OnBattery
            if (invalidated.includes("OnBattery")) meter.onBattery = false
            Qt.callLater(meter.refreshSample)
        }
    }
    DBus.Properties {
        id: login
        busType: DBus.BusType.System
        service: "org.freedesktop.login1"
        path: "/org/freedesktop/login1"
        iface: "org.freedesktop.login1.Manager"
        onPropertiesChanged: function(iface, changed, invalidated) {
            if ("IdleHint" in changed) meter.idleHint = changed.IdleHint
            if (invalidated.includes("IdleHint")) meter.idleHint = false
        }
    }
    DBus.SignalWatcher {
        busType: DBus.BusType.Session
        service: "org.freedesktop.ScreenSaver"
        path: "/ScreenSaver"
        iface: service
        function dbusActiveChanged(active) {
            meter.locked = active
        }
    }
    DBus.SignalWatcher {
        busType: DBus.BusType.System
        service: login.service
        path: login.path
        iface: login.iface
        function dbusPrepareForSleep(sleeping) {
            meter.sleeping = sleeping
            if (sleeping) {
                meter.finishIdle()
                meter.sleepStart = meter.sample()
            } else {
                meter.resumed = Date.now() / 1000
                battery.updateAll()
                Qt.callLater(meter.refreshSample)
            }
        }
    }
}
