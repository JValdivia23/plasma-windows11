// Only react to the Chrome notification for a Meet window share.
const list = () => workspace.windowList();
const placed = new Set(), timers = new Set(), rendering = new Set(), seen = new Set();
let session = null;
function later(ms, fn) {
    const timer = new QTimer();
    timers.add(timer);
    timer.interval=ms;
    timer.singleShot=true;
    timer.timeout.connect(()=>{timers.delete(timer);fn();});
    timer.start();
}
function chrome(w) {
    return /^(google-chrome(-Profile_[0-9]+)?|chrome)$/i.test(w.resourceClass);
}
function meeting(w) {
    return chrome(w) && /^meet\b/i.test(w.captionNormal) &&
        /\b[a-z]{3}-[a-z]{4}-[a-z]{3}\b/i.test(w.captionNormal);
}
function mini(w) {
    return meeting(w) && w.minSize.width===240 && w.maxSize.width<16384 && w.resizeable;
}
function share(w) {
    return chrome(w) && !w.resizeable && /\bmeet\.google\.com\b/i.test(w.captionNormal) &&
        /\b(window|ventana)\b/i.test(w.captionNormal) && /compart|sharing/i.test(w.captionNormal);
}
function place(w,width,height) {
    const a=workspace.clientArea(KWin.MaximizeArea,w);
    if (!a.width || !a.height) return;
    const pad = list().some(share) ? 120 : 16;
    w.frameGeometry={x:Math.max(a.x,a.x+a.width-width-16), y:Math.max(a.y+8,a.y+a.height-height-pad),width,height};
}
function reset(s) {
    if (s!==session) return;
    session=null;
    if (!s.saved || !list().includes(s.meet)) return;
    const w=s.meet,r=s.saved;
    w.keepAbove=r.above;
    if (r.mode) w.setMaximize(!!(r.mode&1),!!(r.mode&2));
    else w.frameGeometry=r.rect;
}
function pop(w) {
    if (!mini(w) || placed.has(w)) return;
    placed.add(w);
    w.keepAbove=true;
    if (session && session.meet && session.meet.resourceClass===w.resourceClass) reset(session);
    later(240,()=>{
        if (placed.has(w) && mini(w) && !w.move && !w.resize) place(w,w.width,w.height);
    });
}
function compact(s) {
    if (s!==session || !meeting(s.meet) || !share(s.banner)) return;
    const w=s.meet;
    if (list().some(x=>mini(x) && x.resourceClass===w.resourceClass) ||
        w.minimized || w.fullScreen || w.move || w.resize || !w.resizeable || !w.moveable) return;
    const g=w.frameGeometry;
    s.saved={above:w.keepAbove, mode:w.maximizeMode,rect:{x:g.x,y:g.y,width:g.width,height:g.height}};
    if (s.saved.mode) w.setMaximize(false,false);
    w.keepAbove=true;
    const position=()=>{
        if (s===session && meeting(w) && !w.move && !w.resize)
            place(w,Math.max(504,w.minSize.width),Math.max(410,w.minSize.height));
    };
    later(140,position);
    later(490,position);
}
function resolve(s) {
    if (s!==session || !share(s.banner) || Date.now()-s.start>120000) return;
    const active=workspace.activeWindow;
    if (!active || /portal/i.test(active.resourceClass)) {
        later(520,()=>resolve(s));return;
    }
    callDBus("org.local.MeetWindow","/Meet","org.local.MeetWindow","Source",app=>{
        if (s!==session || !share(s.banner)) return;
        const all=list(), current=workspace.activeWindow;
        if (!app || !current || /portal/i.test(current.resourceClass)) {
            if (++s.tries<8) later(500,()=>resolve(s));
            return;
        }
        let targets=all.filter(w=>w.desktopFileName===app && (w.normalWindow || w.dialog) && !mini(w) && !share(w));
        if (targets.length>1) targets=targets.filter(w=>rendering.has(w));
        const calls=all.filter(w=>meeting(w) && !mini(w) && w!==targets[0]);
        const m=calls.includes(current) ? current : calls.length===1 ? calls[0] : null;
        if (!m || targets.length!==1) return;
        if (current!==m && current!==s.banner && current!==targets[0] && !mini(current)) return;
        s.meet=m;
        workspace.activeWindow=targets[0];
        later(480,()=>compact(s));
    });
}
function inspect(w,existing) {
    if (!chrome(w)) return;
    if (session && ((w===session.meet && !meeting(w)) || (w===session.banner && !share(w)))) reset(session);
    pop(w);
    if (!share(w) || seen.has(w)) return;
    seen.add(w);
    if (existing || session) return;
    const s={banner:w,start:Date.now(),tries:0};
    session=s;
    later(800,()=>resolve(s));
}
function watch(w,existing) {
    if (!(w.normalWindow || w.dialog)) return;
    // Preview thumbnails also request offscreen rendering. Wait for the
    // picker to close and check the actual stream before choosing a window.
    if (w.offscreenRenderingChanged) w.offscreenRenderingChanged.connect(()=>{
        if (rendering.has(w)) rendering.delete(w);else rendering.add(w);
    });
    if (!chrome(w)) return;
    inspect(w,existing);
    w.captionChanged.connect(()=>inspect(w,false));
    if (!existing) for (const ms of [150,550,1300]) later(ms,()=>{if(list().includes(w))inspect(w,false);});
}
workspace.windowRemoved.connect(w=>{
    rendering.delete(w);placed.delete(w);seen.delete(w);
    if (!session) return;
    if (session.meet===w) session=null;
    else if (session.banner===w) reset(session);
});
workspace.windowAdded.connect(w=>watch(w,false));
for(const w of list()) watch(w,true);
