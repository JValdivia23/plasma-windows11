// SPDX-License-Identifier: LGPL-2.0-or-later
// UPower's DisplayDevice aggregates the system batteries (Wh and W).
// Only use fresh measurements from one uninterrupted discharge period.
const freshness = 45
const lifetime = 7 * 86400

function reading(device, onBattery, time) {
    const energy = Number(device.Energy)
    const full = Number(device.EnergyFull)
    const updated = Number(device.UpdateTime)
    if (!device.IsPresent || Number(device.Type) !== 2 || !onBattery || Number(device.State) !== 2
        || !(energy > 0 && energy <= full && Number.isFinite(full))
        || !(updated > 0 && updated <= time + 1 && updated >= time - freshness)) {
        return null
    }
    return {energy, full, updated, time}
}

function rate(device) {
    const watts = Math.abs(Number(device.EnergyRate))
    return [1, 2].includes(Number(device.State)) && Number.isFinite(watts) && watts > 0 ? watts : 0
}

function measure(start, end, minimum, elapsed) {
    if (!start || !end || start.full !== end.full || end.updated <= start.updated
        || !(elapsed >= minimum && elapsed <= lifetime) || end.energy >= start.energy) {
        return ""
    }
    const watts = (start.energy - end.energy) * 3600 / elapsed
    return JSON.stringify({watts, time: end.time, full: end.full, elapsed})
}

function latest(sample, full, now) {
    if (!sample) return null
    try {
        const v = JSON.parse(sample)
        if (full > 0 && v.full === full && Number.isFinite(v.time) && v.time <= now && now - v.time < lifetime
            && v.watts > 0 && Number.isFinite(v.watts)) return v
    } catch (_) {}
    return null
}

function recent(sample, full, now) {
    return latest(sample, full, now)?.watts ?? 0
}

function interval(seconds) {
    if (!(seconds > 0 && Number.isFinite(seconds))) return ""
    const minutes = Math.round(seconds / 60)
    const hours = Math.floor(minutes / 60)
    if (!hours) return minutes + " min"
    return hours + " h" + (minutes % 60 ? " " + minutes % 60 + " min" : "")
}

function duration(hours) {
    if (!(hours > 0 && Number.isFinite(hours))) return ""
    if (hours < 1) return Math.max(1, Math.round(hours * 60)) + " min"
    const h = Math.round(hours)
    if (h < 24) return h + " h"
    return Math.floor(h / 24) + " d" + (h % 24 ? " " + h % 24 + " h" : "")
}
