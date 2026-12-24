// Run via PlasmaShell.evaluateScript. Plasma 6.8's tray is itself a containment.
// Never replace its other widgets or assume a panel, tray or battery ID.
(function () {
    const list = panels();
    if (list.length !== 1) throw new Error("Expected one panel");
    const trays = list[0].widgets().filter(w => w.type === "org.kde.plasma.systemtray");
    if (trays.length !== 1) throw new Error("Expected one system tray");
    const tray = trays[0];
    const result = { entries: {} };
    tray.currentConfigGroup = ["General"];
    result.pin = tray.readConfig("pin", false) === true;
    if (changes.pin && result.pin !== changes.pin.before) {
        throw new Error("Tray configuration changed: pin");
    }
    for (const key of ["knownItems", "shownItems", "hiddenItems", "extraItems"]) {
        const items = String(tray.readConfig(key, "")).split(",").filter(Boolean);
        if (changes[key] && items.join(",") !== changes[key].before.join(",")) {
            throw new Error("Tray configuration changed: " + key);
        }
        result[key] = items;
    }
    for (const key of Object.keys(changes)) tray.writeConfig(key, changes[key].after);
    if (Object.keys(changes).length) tray.reloadConfig();
    tray.currentConfigGroup = ["Applets"];
    for (const id of Array.from(tray.configGroups)) {
        tray.currentConfigGroup = ["Applets", id];
        const plugin = tray.readConfig("plugin", "");
        if (plugin === "org.plasmaw11.tray") {
            tray.currentConfigGroup = ["Applets", id, "Configuration", "General"];
            result.entries[plugin] = {ready: tray.readConfig("layoutReady", false) === true};
            continue;
        }
        if (plugin !== "org.kde.plasma.battery" && plugin !== "org.plasmaw11.battery") continue;
        tray.currentConfigGroup = ["Applets", id, "Configuration", "General"];
        if (percentageTarget === plugin && tray.readConfig("showPercentage", false) !== true) {
            tray.writeConfig("showPercentage", true);
            tray.reloadConfig();
        }
        if (resetReady && plugin === "org.plasmaw11.battery") {
            tray.writeConfig("detailsReady", false);
            tray.reloadConfig();
        }
        result.entries[plugin] = {
            showPercentage: tray.readConfig("showPercentage", false),
            ready: tray.readConfig("detailsReady", false)
        };
    }
    print(JSON.stringify(result));
})();
