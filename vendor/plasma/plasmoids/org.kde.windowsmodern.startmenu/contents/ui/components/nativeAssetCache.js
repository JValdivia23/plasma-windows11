// SPDX-License-Identifier: GPL-3.0-or-later
.pragma library

const _pathCache = new Map();
const _roleCache = new Map();
const _validRoleRe = /^[A-Za-z0-9_.+-]+$/;
const _defaultContexts = ["status", "actions", "devices", "apps", "emblems", "categories", "places"];

const _fallbackRoles = Object.freeze({
    "audio-volume-disabled": "audio-volume-muted-symbolic",
    "audio-volume-disabled-symbolic": "audio-volume-muted-symbolic",
    "battery-profile-balanced": "speedometer-symbolic",
    "battery-profile-balanced-symbolic": "speedometer-symbolic",
    "wm-cast-symbolic": "video-display-symbolic",
    "system-suspend-inhibited": "system-suspend-uninhibited-symbolic",
    "system-suspend-inhibited-symbolic": "system-suspend-uninhibited-symbolic"
});

function locateCached(relative, locateFn) {
    if (!relative) return "";
    if (_pathCache.has(relative)) return _pathCache.get(relative);
    const found = String(locateFn(relative) || "");
    if (_pathCache.size >= 512) _pathCache.clear();
    _pathCache.set(relative, found);
    return found;
}

function resolveDirectRole(role, locateFn, contexts, baseDir) {
    role = String(role || "");
    if (!role || !_validRoleRe.test(role)) return "";
    const ctxList = contexts || _defaultContexts;
    const prefix = baseDir || "windows-modern/native-assets/icons/";
    const key = prefix + "|" + ctxList.join(",") + "|" + role;
    if (_roleCache.has(key)) return _roleCache.get(key);
    const names = role.endsWith("-symbolic") ? [role, role.slice(0, -9)]
        : [role + "-symbolic", role];
    let resolved = "";
    outer: for (let i = 0; i < names.length; ++i) {
        const name = names[i];
        for (let j = 0; j < ctxList.length; ++j) {
            const file = locateCached(prefix + ctxList[j] + "/" + name + ".svg", locateFn);
            if (file.length > 0) {
                resolved = file;
                break outer;
            }
        }
    }
    if (_roleCache.size >= 512) _roleCache.clear();
    _roleCache.set(key, resolved);
    return resolved;
}

function resolveRole(role, locateFn, contexts, baseDir) {
    const direct = resolveDirectRole(role, locateFn, contexts, baseDir);
    if (direct.length > 0) return direct;
    const alt = _fallbackRoles[String(role || "")] || "";
    return alt.length > 0 ? resolveDirectRole(alt, locateFn, contexts, baseDir) : "";
}

// KDE QSvgRenderer / Kirigami optical calibration for SegoeIcons.ttf (unitsPerEm = 2048):
// DirectWrite centers FontIcon glyphs by their per-glyph advanceWidth (often 1920 -> center 960 =
// 0.46875em) and font ascent baseline, whereas SVG viewBox="0 0 2048 2048" centers at 1024 (0.5em).
// In addition, full-bleed 1.000em vertical glyphs (Bluetooth, USB, Night Light, Clipboard, etc.)
// lack internal bearings compared with 0.62..0.84em pictograms (Wi-Fi, Volume, Battery, Energy Saver).
const _neutralOptical = Object.freeze({ scale: 1.0, dx: 0.0, dy: 0.0 });
const _wifiArcRe = /^network-wireless(?:-(?:connected-)?[0-9]+(?:-(?:locked|limited))?)?$/;

const _opticalTable = Object.freeze({
    "list-add": Object.freeze({ scale: 1.0, dx: 0.03125, dy: 0.03125 }),
    "list-remove": Object.freeze({ scale: 1.0, dx: 0.03125, dy: 0.03125 }),
    "wm-energy-saver": Object.freeze({ scale: 1.14, dx: 0.03125, dy: 0.03125 }),
    "system-suspend-hibernate": Object.freeze({ scale: 0.94, dx: 0.03125, dy: 0.03125 }),
    "wm-ime-zh": Object.freeze({ scale: 0.96, dx: 0.03125, dy: 0.03125 }),
    "wm-ime-en": Object.freeze({ scale: 0.96, dx: 0.03125, dy: 0.0 }),
    "wm-ime-hans": Object.freeze({ scale: 0.96, dx: 0.03125, dy: 0.0 }),
    "wm-ime-hant": Object.freeze({ scale: 0.96, dx: 0.03125, dy: 0.0 }),
    "wm-ime-hiragana": Object.freeze({ scale: 0.96, dx: 0.03125, dy: 0.0 }),
    "wm-ime-ko": Object.freeze({ scale: 0.96, dx: 0.0, dy: 0.03125 }),
    "wm-ime-ja": Object.freeze({ scale: 1.02, dx: 0.0, dy: -0.03125 }),
    "network-bluetooth": Object.freeze({ scale: 0.85, dx: 0.03125, dy: 0.0 }),
    "device-notifier": Object.freeze({ scale: 0.85, dx: 0.0, dy: 0.0 }),
    "audio-input-microphone": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "audio-input-microphone-muted": Object.freeze({ scale: 0.86, dx: -0.015, dy: 0.0 }),
    "microphone-sensitivity-muted": Object.freeze({ scale: 0.86, dx: -0.015, dy: 0.0 }),
    "applications-multimedia": Object.freeze({ scale: 0.86, dx: -0.03125, dy: 0.0 }),
    "input-mouse-click-left": Object.freeze({ scale: 0.86, dx: 0.03125, dy: 0.0 }),
    "edit-paste": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "im-user": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "brightness-high": Object.freeze({ scale: 0.88, dx: 0.0, dy: 0.0 }),
    "camera-web": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "camera-off": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "document-print": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "disk-quota": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "kate": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "preferences-desktop-display": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "input-keyboard-virtual": Object.freeze({ scale: 0.86, dx: 0.0, dy: -0.02 }),
    "plasmavault": Object.freeze({ scale: 0.96, dx: 0.0, dy: 0.0 }),
    "kdeconnect": Object.freeze({ scale: 0.98, dx: 0.0, dy: 0.0 }),
    "weather-clear": Object.freeze({ scale: 0.88, dx: 0.0, dy: 0.0 }),
    "system-software-update": Object.freeze({ scale: 0.86, dx: 0.0, dy: 0.0 }),
    "network-wired": Object.freeze({ scale: 0.88, dx: 0.0, dy: 0.0 }),
    "network-unavailable": Object.freeze({ scale: 0.88, dx: 0.0, dy: 0.0 }),
    "network-wireless-off": Object.freeze({ scale: 0.94, dx: 0.0, dy: -0.045 }),
    "network-wireless-hotspot": Object.freeze({ scale: 0.95, dx: 0.03125, dy: -0.05 }),
    "wm-night-light": Object.freeze({ scale: 0.90, dx: -0.035, dy: 0.0 }),
    "system-suspend": Object.freeze({ scale: 0.90, dx: -0.035, dy: 0.0 }),
    "audio-volume-muted": Object.freeze({ scale: 1.0, dx: 0.03125, dy: 0.0 }),
    "input-touchpad": Object.freeze({ scale: 1.0, dx: 0.03125, dy: 0.0 }),
    "input-keyboard": Object.freeze({ scale: 0.88, dx: 0.0, dy: 0.02 }),
    "input-keyboard-brightness": Object.freeze({ scale: 1.06, dx: 0.03125, dy: 0.0625 }),
    "keyboard-brightness": Object.freeze({ scale: 1.06, dx: 0.03125, dy: 0.0625 }),
    "system-run": Object.freeze({ scale: 0.96, dx: -0.03125, dy: -0.03125 }),
    "wm-cast": Object.freeze({ scale: 1.0, dx: 0.0, dy: 0.03125 }),
    "speedometer": Object.freeze({ scale: 1.0, dx: 0.0, dy: 0.03125 }),
    "computer": Object.freeze({ scale: 1.0, dx: 0.0, dy: -0.03125 })
});
const _wifiArcOptical = Object.freeze({ scale: 1.0, dx: 0.0, dy: 0.023 });

function normalizeGlyphKey(roleOrPath) {
    let s = String(roleOrPath || "");
    if (!s) return "";
    const slash = s.lastIndexOf("/");
    if (slash !== -1) s = s.slice(slash + 1);
    if (s.endsWith(".svg")) s = s.slice(0, -4);
    if (s.endsWith("-symbolic")) s = s.slice(0, -9);
    return s;
}

function glyphOpticalMetrics(roleOrPath) {
    const key = normalizeGlyphKey(roleOrPath);
    if (!key) return _neutralOptical;
    const hit = _opticalTable[key];
    if (hit) return hit;
    if (_wifiArcRe.test(key)) return _wifiArcOptical;
    return _neutralOptical;
}
