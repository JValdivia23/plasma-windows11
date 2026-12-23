// The installer supplies `options` as JSON. Reuse the tray and its child applets.
(function () {
    const p = panels()[0];
    const plasma = "org.kde.plasma.";
    const start = "org.kde.windowsmodern.startmenu";
    const view = "org.kde.windowsmodern.taskview";
    const kickoff = plasma + "kickoff";
    const menu = options.native ? kickoff : start;
    function all(type) {
        return p.widgets().filter(w => w.type === type).sort((a, b) => a.index - b.index);
    }
    function ensure(type, n) {
        const widget = all(type)[n || 0] || p.addWidget(type);
        if (!widget || !widget.id) throw new Error("No se pudo crear " + type);
        return widget;
    }
    function configure(widget, group, config) {
        widget.currentConfigGroup = [group];
        for (const key in config) widget.writeConfig(key, config[key]);
        widget.reloadConfig();
    }
    if (options.stage === "add") {
        const button = ensure(menu);
        if (options.native) {
            configure(button, "General", {icon: options.logo});
        } else {
            configure(button, "General", {
                displayPosition: 2, numberColumns: 6, numberRows: 2,
                showPinnedSection: true, showRecentSection: false,
                showAllSection: true, showRightColumn: true,
                rightColumnItems: ["documents", "downloads", "thispc", "settings"],
                footerShortcutsMigrated: true, showSearchSuggestions: false
            });
            ensure(view);
        }
        ensure(plasma + "panelspacer");
        ensure(plasma + "panelspacer", 1);
        print(button.id);
        return;
    }
    if (options.stage === "configure") {
        if (all(menu).length !== 1) throw new Error("Falta el lanzador");
        for (const type of (options.native ? [start, view] : [kickoff])) {
            for (const w of all(type)) w.remove();
        }
        p.location = "bottom";
        p.height = options.height;
        p.floating = false;
        p.floatingApplets = false;
        p.alignment = "center";
        p.lengthMode = "fill";
        p.hiding = "normal";
        p.opacity = "translucent";
        for (const spacer of all(plasma + "panelspacer")) {
            configure(spacer, "General", {expanding: true});
        }
        configure(ensure(plasma + "icontasks"), "General", {
            launchers: ["applications:org.gnome.Nautilus.desktop", "preferred://browser"],
            fill: false, groupingStrategy: 1, onlyGroupWhenFull: false, maxStripes: 1,
            groupedTaskVisualization: 1, showToolTips: true, iconSpacing: 1,
            separateLaunchers: false, hideLauncherOnStart: true
        });
        configure(ensure(plasma + "digitalclock"), "Appearance", {
            showDate: true, dateDisplayFormat: 2, dateFormat: "shortDate", showSeconds: 0
        });
        configure(ensure(plasma + "showdesktop"), "General", {icon: options.peekIcon});
        for (const d of desktops()) {
            if (d.screen !== p.screen) continue;
            d.wallpaperPlugin = "org.kde.image";
            d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
            d.writeConfig("DynamicMode", 0);
            d.writeConfig("Image", options.wallpaper);
        }
        print("OK");
        return;
    }
    // Let Plasma finish instantiating/deleting the applets before reordering.
    const spacers = all(plasma + "panelspacer");
    const left = [spacers[0], all(menu)[0]];
    if (!options.native) left.push(all(view)[0]);
    left.push(all(plasma + "icontasks")[0], spacers[1]);
    const end = [plasma + "marginsseparator", plasma + "systemtray",
                 plasma + "digitalclock", plasma + "showdesktop"];
    const other = p.widgets().filter(w => !left.some(x => x.id === w.id) && !end.includes(w.type));
    const order = left.concat(other, ...end.map(all));
    // Moving each applet to index zero also works on releases that clamp the last index.
    for (let i = order.length - 1; i >= 0; --i) order[i].index = 0;
    print("OK");
})();
