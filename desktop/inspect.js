(function () {
    const items = panels().map(p => ({
        id: p.id, height: p.height, location: p.location, floating: p.floating, screen: p.screen,
        width: screenGeometry(p.screen).width,
        widgets: p.widgets().map(w => {
            w.currentConfigGroup = ["General"];
            return {id: w.id, type: w.type, index: w.index, x: w.geometry.x,
                    width: w.geometry.width, launchers: w.readConfig("launchers", "")};
        }).sort((a, b) => a.index - b.index)
    }));
    print(JSON.stringify(items));
})();
