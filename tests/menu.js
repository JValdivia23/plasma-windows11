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

const tools = {}, groups = {}, locations = {};
vm.runInNewContext(read("tools"), tools);
vm.runInNewContext(read("startCategories"), groups);
vm.runInNewContext(read("footerLocations"), locations);
const store = "com.shellyorg.shelly.desktop";
const pinned = "applications:" + store;
for (const id of [store, pinned, "file:///usr/share/applications/" + store]) {
    assert.equal(groups.explicitCategory(id), "utilities");
    for (const dark of [true, false]) {
        const entry = {url: id, decoration: "shelly"};
        assert.equal(tools.applicationIconSource(entry, () => "/icons/hicolor/shelly.png", dark), "shelly");
    }
}
assert.equal(tools.applicationIconSource({favoriteId: "org.kde.discover.desktop"}), "plasmadiscover");
const panelScript = fs.readFileSync(path.join(__dirname, "../desktop/panel.js"), "utf8");
for (const shelly of [true, false]) {
    const items = [];
    const panel = {
        widgets: () => items,
        addWidget(type) {
            const widget = {type, id: items.length + 1, config: {},
                writeConfig(key, value) { this.config[key] = value; }, reloadConfig() {}};
            items.push(widget);
            return widget;
        }
    };
    const launchers = ["applications:org.gnome.Nautilus.desktop", "preferred://browser"];
    if (shelly) launchers.push(pinned);
    for (const stage of ["add", "configure", "add", "configure"]) {
        vm.runInNewContext(panelScript, {options: {shelly, launchers, stage, height: 48},
            panels: () => [panel], desktops: () => [], print() {}});
    }
    const tasks = items.filter(w => w.type === "org.kde.plasma.icontasks");
    assert.equal(tasks.length, 1);
    assert.deepEqual(tasks[0].config.launchers, launchers);
    const menu = items.find(w => w.type === "org.kde.windowsmodern.startmenu");
    assert.equal(menu.config.useShelly, shelly);
    const translate = text => text;
    const shortcut = locations.locations(translate, shelly).find(item => item.key === "update");
    assert.deepEqual(shortcut, locations.softwareCenter(translate, shelly));
    assert.equal(shortcut.command, shelly ? "shelly-ui" : "plasma-discover");
    if (shelly) assert.equal(shortcut.icon, "shelly");
}
console.log("OK · Icono de Shelly, categoría, accesos de Inicio y anclajes de la barra");

const home = "file:///home/ana/.local/share";
const launcher = "ai.storyteller.artcraft-launcher";
assert.equal(groups.explicitCategory(launcher), "utilities");
for (const [app, alias] of [["WordCraft", "Word"], ["GridCraft", "Excel"], ["DeckCraft", "PowerPoint"]]) {
    const id = "ai.storyteller." + app.toLowerCase();
    const desktop = id + ".desktop";
    const local = {display: app, url: home + "/applications/" + desktop};
    const system = {display: app, url: "file:///usr/share/applications/" + desktop};
    const svg = path.join(__dirname, "../assets/icons/PlasmaW11/apps", id + ".svg");
    assert.ok(fs.statSync(svg).isFile());
    for (const url of [id, desktop, "applications:" + desktop, local.url, system.url]) {
        assert.equal(groups.explicitCategory(url), "productivity");
        for (const dark of [true, false]) {
            const locate = () => "/usr/share/icons/hicolor/scalable/apps/" + id + ".svg";
            assert.equal(tools.applicationIconSource({url, decoration: id}, locate, dark), id);
            assert.equal(tools.applicationIconSource({favoriteId: url, decoration: {}}, locate, dark), id);
        }
    }
    assert.equal(tools.officeQuery("  " + alias.toUpperCase(), [local], home + "/"), app);
    assert.equal(tools.officeQuery(alias, [system], home), alias);
    assert.equal(tools.officeQuery("Microsoft " + alias, [system], home), app);
    for (let size = 3; size < alias.length; ++size) {
        const prefix = alias.slice(0, size);
        const ambiguous = "Power".startsWith(prefix);
        for (const entry of [local, system]) {
            assert.equal(tools.officeQuery(prefix, [entry], home), ambiguous ? prefix : app);
            assert.equal(tools.officeQuery("Microsoft " + prefix, [entry], home), app);
            assert.equal(tools.officeQuery(prefix, [{...entry, disabled: true}], home), prefix);
            assert.equal(tools.officeQuery(prefix, [entry, {display: prefix}], home), prefix);
        }
        assert.equal(tools.officeQuery(prefix, [], home), prefix);
    }
    if (alias === "PowerPoint") {
        assert.equal(tools.officeQuery("Power Point", [system], home), app);
        assert.equal(tools.officeQuery("Microsoft Power Point", [local], home), app);
        assert.equal(tools.officeQuery("Power  P", [local], home), app);
        assert.equal(tools.officeQuery("powerpoin", [system], home), app);
    }
    assert.equal(tools.officeQuery(alias, [], home), alias);
    assert.equal(tools.officeQuery(alias, [{...local, disabled: true}], home), alias);
    assert.equal(tools.officeQuery(alias, [local, {display: alias}], home), alias);
    for (const text of [app, alias + " report", alias + ".pdf", alias.slice(0, 2), "constructor",
                        "power plan", "power off", "powershell", "work", "excellent", "Microsoft ex"]) {
        assert.equal(tools.officeQuery(text, [local], home), text);
    }
}
for (const id of [launcher, "ai.storyteller.pdfcraft", "libreoffice-writer"]) {
    const original = "/usr/share/icons/hicolor/scalable/apps/" + id + ".svg";
    assert.equal(tools.applicationIconSource({url: id + ".desktop"}, () => original, true), original);
}
console.log("OK · Iconos de ArtCraft, categorías y búsquedas de aplicaciones instaladas");
