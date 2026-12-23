// Check the actual QML geometry functions outside a running Plasma session.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const dir = path.join(__dirname, "../vendor/plasma/plasmoids/org.kde.windowsmodern.startmenu/contents/ui/code");
const read = name => fs.readFileSync(path.join(dir, name + ".js"), "utf8")
    .replace(/^\.(pragma|import).*$/gm, "");
const ctx = {Geometry: {}};
vm.runInNewContext(read("popupGeometry"), ctx.Geometry);
vm.runInNewContext(read("popupPosition"), ctx);
for (const [width, height, panel] of [[1200, 800, 48], [800, 1200, 48], [1366, 768, 44]]) {
    for (const search of [false, true]) {
        const screen = {width, height, x: 0};
        const size = ctx.surfaceSize(0, screen, panel, false, 24, search);
        assert.ok(size.width <= width - 48 && size.height <= height - panel - 48);
        const button = {x: width / 2 - 130, width: 40};
        const dx = ctx.horizontalAnchorOffset(2, screen, button, screen, size.width, null, false, false);
        assert.equal(button.x + button.width / 2 + dx, width / 2);
    }
}
console.log("OK · Inicio y búsqueda: horizontal, vertical y portátil");
