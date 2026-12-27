// Run the actual KWin script with a simulated clock, compositor and session bus.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const script = fs.readFileSync(path.join(__dirname, "../desktop/meet-window/contents/code/main.js"), "utf8");

function signal() {
    const callbacks = [];
    return {connect(fn) { callbacks.push(fn); }, emit(w) { callbacks.forEach(fn => fn(w)); }};
}
function windowFor(app, captionNormal = "", props = {}) {
    return {
        resourceClass: app, desktopFileName: app, captionNormal, normalWindow: true,
        minSize: {width: 500, height: 65}, maxSize: {width: 1e7, height: 1e7},
        width: 1536, height: 828, frameGeometry: {x: 0, y: 0, width: 1536, height: 828},
        keepAbove: false, moveable: true, resizeable: true, maximizeMode: 3,
        setMaximize(v, h) { this.maximizeMode = Number(v) + 2 * Number(h); },
        captionChanged: signal(), offscreenRenderingChanged: signal(), ...props,
    };
}
const chrome = "google-chrome-Profile_7";
const title = "Meet - aaa-bbbb-ccc";
const share = "meet.google.com está compartiendo una ventana";
const viewerId = "org.kde.gwenview";
function pip() {
    return windowFor(chrome, title, {minSize: {width: 240, height: 86},
        maxSize: {width: 1197, height: 649}, width: 300, height: 522});
}
function setup({caption = share, existing = false, source = () => viewerId} = {}) {
    const meet = windowFor(chrome, title);
    const viewer = windowFor(viewerId);
    const banner = windowFor("chrome", caption, {resizeable: false});
    const windows = [viewer, meet];
    if (existing) windows.push(banner);
    const ws = {windowList: () => windows, windowAdded: signal(), windowRemoved: signal(),
        activeWindow: meet, clientArea: () => ({x: 0, y: 0, width: 1536, height: 828})};
    const pending = [];
    let now = 0, requests = 0;
    class QTimer {
        timeout = signal();
        start() { pending.push({at: now + this.interval, timer: this}); }
    }
    function advance(ms = 6000) {
        const end = now + ms;
        while (pending.length) {
            pending.sort((a, b) => a.at - b.at);
            if (pending[0].at > end) break;
            const {at, timer} = pending.shift();
            now = at;
            timer.timeout.emit();
        }
        now = end;
    }
    function callDBus(bus, obj, iface, method, callback) {
        assert.deepEqual([bus, obj, iface, method], ["org.local.MeetWindow", "/Meet", "org.local.MeetWindow", "Source"]);
        callback(source(++requests));
    }
    vm.runInNewContext(script, {workspace: ws, KWin: {}, Date: {now: () => now}, QTimer, callDBus});
    function add(w) { windows.push(w); ws.windowAdded.emit(w); }
    function remove(w) { windows.splice(windows.indexOf(w), 1); ws.windowRemoved.emit(w); }
    if (!existing) add(banner);
    return {ws, meet, viewer, banner, add, remove, advance, requests: () => requests};
}

{
    const s = setup();
    s.ws.activeWindow = windowFor("xdg-desktop-portal-kde");
    s.advance(3000);
    assert.equal(s.requests(), 0);
    s.ws.activeWindow = s.banner;
    s.advance();
    assert.equal(s.ws.activeWindow, s.viewer);
    assert.equal(s.meet.keepAbove, true);
    assert.equal(s.meet.maximizeMode, 0);
    assert.deepEqual({...s.meet.frameGeometry}, {x: 1016, y: 298, width: 504, height: 410});
    s.remove(s.banner);
    assert.equal(s.meet.keepAbove, false);
    assert.equal(s.meet.maximizeMode, 3);
}
{
    const s = setup({caption: "meet.google.com is sharing a window", source: n => n > 1 ? viewerId : ""});
    const rect = {x: 20, y: 12, width: 900, height: 750};
    Object.assign(s.meet, {frameGeometry: rect, maximizeMode: 0, keepAbove: true});
    s.advance();
    assert.equal(s.requests(), 2);
    assert.equal(s.ws.activeWindow, s.viewer);
    s.meet.captionNormal = "New Tab";
    s.meet.captionChanged.emit();
    assert.deepEqual({...s.meet.frameGeometry}, rect);
    assert.equal(s.meet.keepAbove, true);
}
for (const late of [false, true]) {
    const s = setup(), mini = pip();
    if (late) s.advance();
    s.add(mini);
    s.advance();
    assert.equal(s.ws.activeWindow, s.viewer);
    assert.equal(s.meet.keepAbove, false);
    assert.equal(s.meet.maximizeMode, 3);
    assert.equal(mini.keepAbove, true);
    assert.deepEqual({...mini.frameGeometry}, {x: 1220, y: 186, width: 300, height: 522});
}
for (const options of [{existing: true}, {caption: share.replace("ventana", "pantalla")},
                       {caption: share.replace("ventana", "pestaña")}, {caption: "example.org is sharing a window"}]) {
    const s = setup(options);
    s.advance();
    assert.equal(s.requests(), 0);
    assert.equal(s.ws.activeWindow, s.meet);
}
for (const source of [() => "", () => "other.app"]) {
    const s = setup({source});
    s.advance();
    assert.equal(s.ws.activeWindow, s.meet);
    assert.equal(s.meet.keepAbove, false);
    assert.ok(s.requests() <= 8);
}
{
    const s = setup(), other = windowFor(viewerId);
    s.add(other);
    for (const w of [s.viewer, other]) w.offscreenRenderingChanged.emit();
    s.advance();
    assert.equal(s.ws.activeWindow, s.meet);
    assert.equal(s.meet.keepAbove, false);
}
{
    const s = setup(), other = windowFor("other.app");
    s.add(other);
    s.ws.activeWindow = other;
    s.advance();
    assert.equal(s.ws.activeWindow, other);
    assert.equal(s.meet.keepAbove, false);
}
{
    const s = setup();
    s.remove(s.banner);
    s.advance();
    assert.equal(s.requests(), 0);
    assert.equal(s.meet.keepAbove, false);
}
console.log("OK · Meet: selección de ventana, foco, miniatura, restauración y cancelación");
