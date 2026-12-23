// Exercise the same functions used by the tray, without touching a real session.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const js = path.join(__dirname, "../vendor/plasma/plasmoids/org.plasmaw11.battery/contents/ui/energy.js");
const energy = {};
vm.runInNewContext(fs.readFileSync(js, "utf8"), energy);

const battery = { Type: 2, IsPresent: true, State: 2, Energy: 8, EnergyFull: 25.5,
                  UpdateTime: 1000, EnergyRate: 2.3 };
const start = energy.reading(battery, true, 1000);
assert.equal(energy.rate(battery), 2.3);
assert.equal(energy.rate({...battery, State: 1, EnergyRate: -13.2}), 13.2);
for (const State of [0, 3, 4, 5, 6]) {
    assert.equal(energy.rate({...battery, State}), 0);
}
assert.equal(energy.rate({...battery, EnergyRate: NaN}), 0);
assert.equal(energy.reading(battery, false, 1000), null);
assert.equal(energy.reading(battery, true, 1046), null);
for (const change of [{Type: 5}, {IsPresent: false}, {State: 1}, {Energy: 28}, {EnergyFull: 0}]) {
    assert.equal(energy.reading({...battery, ...change}, true, 1000), null);
}
const end = energy.reading({...battery, Energy: 7.5, UpdateTime: 8200}, true, 8200);
const sleeping = energy.measure(start, end, 300, 7200);
assert.equal(energy.recent(sleeping, 25.5, 8300), 0.25);
assert.equal(energy.interval(energy.latest(sleeping, 25.5, 8300).elapsed), "2 h");
assert.equal(energy.interval(3900), "1 h 5 min");
assert.equal(energy.interval(300), "5 min");
assert.equal(energy.latest(sleeping, 25.5, 8000), null);
assert.equal(energy.duration(end.energy / 0.25), "1 d 6 h");
assert.equal(energy.duration(0.5), "30 min");
assert.equal(energy.duration(12.4), "12 h");
assert.equal(energy.duration(48), "2 d");
assert.equal(energy.duration(Infinity), "");
const idle = energy.measure(start, {...end, energy: 7.875, updated: 1180}, 60, 180);
assert.equal(energy.recent(idle, 25.5, 8400), 2.5);
assert.equal(energy.recent(sleeping, 24, 8300), 0);
assert.equal(energy.recent(sleeping, 25.5, 8200 + 7 * 86400), 0);
assert.equal(energy.recent("invalid", 25.5, 8300), 0);
assert.equal(energy.measure(start, end, 300, 299), "");
assert.equal(energy.measure(start, end, 60, 59), "");
for (const bad of [start, null, {...end, energy: 9}, {...end, full: 26}, {...end, updated: 1000}]) {
    assert.equal(energy.measure(start, bad, 300, 7200), "");
}
console.log("OK · carga, descarga, inactividad, suspensión y datos incompletos");
