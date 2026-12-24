/*
    SPDX-FileCopyrightText: 2013 Aurélien Gâteau <agateau@kde.org>
    SPDX-FileCopyrightText: 2013-2015 Eike Hein <hein@kde.org>
    SPDX-FileCopyrightText: 2017 Ivan Cukic <ivan.cukic@kde.org>

    SPDX-License-Identifier: GPL-2.0-or-later
*/

.pragma library

// Resolve a stable favorite id for a model entry. Some entries leave
// favoriteId empty (e.g. transient runner results), so fall back to the
// url — both are accepted by the favorites model.
function resolveFavoriteId(favoriteId, url) {
    if (favoriteId !== undefined && favoriteId !== null && favoriteId !== "") {
        return favoriteId;
    }
    if (url !== undefined && url !== null && url !== "") {
        return url.toString();
    }
    return "";
}

// Precompiled module-level regexes for hot-path Start/Search model evaluation.
const _reQueryFrag = /[?#].*$/;
const _reAppScheme = /^applications:\/*/i;
const _reDesktopName = /^[A-Za-z0-9_][A-Za-z0-9_.+-]*\.desktop$/i;
const _reSafeIdent = /^[A-Za-z0-9_][A-Za-z0-9_.+-]*$/;
const _reAppDesktopPath = /(?:^|\/)applications\/([A-Za-z0-9_][A-Za-z0-9_.+-]*)\.desktop$/i;
const _reReverseDomain = /^(org|com|net|io|ai)\.[A-Za-z0-9_.+-]+$/;
const _reDirUrl = /^file:\/\/\/.+\/$/i;
const _reIconExt = /\.(svgz?|png|xpm)$/i;
const _reFolderName = /^(folder(?:[-_].*)?|inode-directory|directory|user-home|user-desktop)$/i;
const _reWinThemePath = /\/(?:icons\/windows-modern(?:-light)?|windows-modern\/native-assets\/icons(?:-light)?)\//i;
const _reBreezePath = /\/icons\/breeze(?:-dark)?\//i;
const _reExplicitUri = /^(qrc:|image:|https?:)/;
const _reSysSettingsScheme = /^systemsettings:\/*/i;
const _reKcmId = /^kcm_[a-z0-9_.-]+$/i;

function desktopIdFromApplicationUrl(value) {
    const raw = String(value || "").replace(_reQueryFrag, "");
    if (_reAppScheme.test(raw)) {
        const name = raw.replace(_reAppScheme, "").split("/").pop();
        if (_reDesktopName.test(name))
            return name.slice(0, -8);
        return _reSafeIdent.test(name) ? name : "";
    }
    const match = raw.match(_reAppDesktopPath);
    return match ? match[1] : "";
}

// KRunner service matches expose the real desktop-file URL. Display names
// are localized, non-unique, and are never a valid application identity.
function findAppByUrls(entries, urls) {
    if (!urls || !urls.length) return null;
    const identities = Array.from(urls, url => String(url)).filter(Boolean);
    const matches = entries.filter(entry => {
        const identity = String(entry.url || "");
        return identity && identities.includes(identity);
    });
    if (matches.length === 1) return matches[0];
    if (matches.length > 1) return null;

    // On NixOS and Flatpak, Kicker resolves .desktop symlinks into /nix/store
    // or /var/lib/flatpak/app while KRunner keeps /run/current-system/sw or
    // /exports/share/applications. Fall back to the canonical desktop ID only
    // for genuine application URLs, never arbitrary local files.
    const appIds = Array.from(new Set(identities.map(desktopIdFromApplicationUrl).filter(Boolean)));
    if (!appIds.length) return null;
    const idMatches = entries.filter(entry => {
        const entryId = desktopIdFromApplicationUrl(entry.url) || desktopIdFromApplicationUrl(entry.favoriteId);
        return entryId && appIds.includes(entryId);
    });
    return idMatches.length === 1 ? idMatches[0] : null;
}

const officeAliases = Object.freeze({word: "WordCraft", excel: "GridCraft", powerpoint: "DeckCraft"});
function officeAlias(query) {
    const text = query.trim().toLowerCase();
    const prefix = text.replace(/^microsoft\s+/, "").replace(/^power\s+p/, "powerp");
    // Keep the normal ranking of Power options and other power controls.
    if (prefix.length < 3 || "power".startsWith(text)) return "";
    return Object.keys(officeAliases).find(name => name.startsWith(prefix)) || "";
}

// Resolve installed apps, including AppImages without Office keywords.
// Let the runners see the original input if the application is missing.
function officeQuery(query, entries, dataHome) {
    const alias = officeAlias(query);
    if (!alias) return query;
    const text = query.trim().toLowerCase();
    const app = officeAliases[alias];
    const id = "ai.storyteller." + app.toLowerCase();
    const entry = entries.find(item => desktopApplicationId(item) === id);
    if (!entry || entry.disabled || entries.some(item => String(item.display).toLowerCase() === text))
        return query;
    const local = String(dataHome).replace(/\/$/, "") + "/applications/" + id + ".desktop";
    return text !== alias || String(entry.url) === local ? app : query;
}

// Use the selected PlasmaW11 theme before searching hicolor for app artwork.
const windowsApplicationIcons = Object.freeze({
    "ai.storyteller.wordcraft": "ai.storyteller.wordcraft",
    "ai.storyteller.gridcraft": "ai.storyteller.gridcraft",
    "ai.storyteller.deckcraft": "ai.storyteller.deckcraft",
    "com.shellyorg.shelly": "shelly",
    "org.kde.dolphin": "org.kde.dolphin",
    "org.kde.systemsettings": "preferences-system",
    "systemsettings": "preferences-system",
    "kdesystemsettings": "preferences-system",
    "org.kde.konsole": "utilities-terminal",
    "org.kde.kwrite": "org.kde.kwrite",
    "org.kde.kcalc": "org.kde.kcalc",
    "org.kde.discover": "plasmadiscover",
    "org.kde.gwenview": "org.kde.gwenview",
    "org.kde.plasma-systemmonitor": "utilities-system-monitor"
});

// Actual Icon= roles from the upstream desktop entries. Kicker can return
// a QIcon whose name is empty or has already been resolved by our global
// theme. Recover these apps' own artwork instead of showing shell glyphs.
const nativeApplicationIcons = Object.freeze({
    "org.kde.drkonqi.coredump.gui": "tools-report-bug",
    "org.kde.plasma.emojier": "preferences-desktop-emoticons",
    "org.kde.kinfocenter": "hwinfo",
    "org.kde.kmenuedit": "kmenuedit",
    "org.kde.kcharselect": "accessories-character-map",
    "org.kde.kdebugsettings": "debug-run",
    "org.kde.khelpcenter": "help-browser",
    "org.kde.kjournaldbrowser": "org.kde.kjournaldbrowser",
    "org.kde.plasma-welcome": "start-here-kde-plasma",
    "org.kde.kdeconnect.app": "kdeconnect",
    "org.kde.kdeconnect.sms": "kdeconnect",
    "org.kde.kbd-layout-viewer": "input-keyboard",
    "org.kde.kwalletmanager": "kwalletmanager",
    "org.kde.kwalletmanager5": "kwalletmanager"
});

function desktopApplicationId(entry) {
    if (!entry || entry.isParent) return "";
    for (const value of [entry.favoriteId, entry.url]) {
        const raw = String(value || "");
        const applicationUrl = _reAppScheme.test(raw);
        const name = raw.replace(_reAppScheme, "")
            .replace(_reQueryFrag, "").split("/").pop();
        if (_reDesktopName.test(name))
            return name.slice(0, -8);
        if (applicationUrl && _reSafeIdent.test(name))
            return name;
        if (_reReverseDomain.test(name) && raw === name)
            return name;
    }
    return "";
}

// Folders and application groups are navigation entries, not desktop apps.
function isFolderEntry(entry) {
    if (!entry || desktopApplicationId(entry)) return false;
    const rawUrl = String(entry.url || "").replace(_reQueryFrag, "");
    if (_reDirUrl.test(rawUrl)) return true;
    const explicit = localIconPath(entry.decoration);
    const name = namedApplicationIcon(entry.decoration)
        || (explicit ? explicit.split("/").pop().replace(_reIconExt, "") : "");
    return !!entry.isParent || _reFolderName.test(name);
}

function entryFallbackIcon(entry) {
    if (isFolderEntry(entry)) return "folder";
    const id = desktopApplicationId(entry);
    return !id && String(entry?.url || "").startsWith("file:")
        ? "text-plain" : "application-x-executable";
}

// Kicker's decoration role is the desktop entry's icon name. Resolve
// installed originals by an explicit path so the global Windows theme
// cannot replace non-core application identities. No artwork is copied,
// no icon theme is changed, and no external process is started.
const originalIconCache = new Map();
function clearApplicationIconCache() {
    originalIconCache.clear();
}

function namedApplicationIcon(source) {
    const name = typeof source === "string" ? source : source?.name;
    return typeof name === "string" && _reSafeIdent.test(name) ? name : "";
}

// QStandardPaths returns a QUrl in QML. Return an absolute local path
// so ApplicationIcon can read the artwork without a second theme lookup.
function localIconPath(value) {
    const path = String(value || "");
    if (path.startsWith("file:///")) {
        try { return decodeURIComponent(path.slice(7)); } catch (_) { return ""; }
    }
    return path.startsWith("/") ? path : "";
}

function originalApplicationIcon(id, declared, locate, dark) {
    const nativeName = Object.prototype.hasOwnProperty.call(nativeApplicationIcons, id)
        ? nativeApplicationIcons[id] : "";
    const names = Array.from(new Set([nativeName, id, id.replace(/^org\.kde\./, ""), declared].filter(name =>
        typeof name === "string" && _reSafeIdent.test(name))));
    if (!names.length) return "";
    const key = (dark ? "dark:" : "light:") + names.join("|");
    if (originalIconCache.has(key)) return originalIconCache.get(key);

    function at(directory, extensions) {
        for (const name of names) {
            for (const ext of extensions) {
                const found = localIconPath(locate(directory + "/" + name + "." + ext));
                if (found) return found;
            }
        }
        return "";
    }

    // Scalable native assets first, then raster sizes suitable for both
    // the 24/32 DIP lists and high-DPI grids. Respect XDG data directories.
    let path = at("icons/hicolor/scalable/apps", ["svg", "svgz", "png"]);
    for (const size of [64, 128, 48, 256, 32, 96, 192, 24, 22, 16, 512]) {
        if (path) break;
        path = at("icons/hicolor/" + size + "x" + size + "/apps", ["png", "svg", "svgz"]);
    }
    // Plasma Welcome declares a distribution/desktop logo in Places,
    // not a home/navigation action. Recover that exact upstream role.
    if (!path && nativeName === "start-here-kde-plasma") {
        path = at("icons/hicolor/scalable/places", ["svg", "svgz", "png"]);
        for (const size of [64, 128, 48, 256, 32, 96]) {
            if (path) break;
            path = at("icons/hicolor/" + size + "x" + size + "/places", ["png", "svg", "svgz"]);
        }
    }
    if (!path) path = at("pixmaps", ["svg", "png", "xpm"]);
    // Some KDE tools declare a stock Breeze application icon rather
    // than installing one in hicolor. Use their installed default only,
    // with the matching light/dark variant, not a bundled replacement.
    const themes = dark ? ["breeze-dark", "breeze"] : ["breeze"];
    // Search actual application artwork in both theme variants before any
    // small action glyph. A missing dark app asset must not select a dark
    // action icon while a full-size stock app asset exists in Breeze.
    const appDirectories = ["apps/48", "apps/64", "apps/32", "apps/scalable", "apps/96", "apps/128", "devices/64", "preferences/32"];
    if (nativeName === "start-here-kde-plasma")
        appDirectories.push("places/64", "places/48", "places/32", "places/scalable");
    for (const directories of [appDirectories,
            ["apps/24", "apps/22", "apps/16", "preferences/22",
                "devices/48", "devices/32", "devices/22", "places/32", "places/22", "actions/32", "actions/22", "actions/16"]]) {
        for (const theme of themes) {
            for (const directory of directories) {
                if (path) break;
                path = at("icons/" + theme + "/" + directory, ["svg", "svgz", "png"]);
            }
            if (path) break;
        }
        if (path) break;
    }
    if (!path) path = at("icons/hicolor/symbolic/apps", ["svg", "svgz"]);

    // Bound the shared cache; refresh the model on install/remove.
    if (originalIconCache.size >= 512) originalIconCache.clear();
    originalIconCache.set(key, path);
    return path;
}

function privateApplicationIcon(name, locate, contexts = ["apps", "mimetypes", "actions", "categories", "devices", "status", "places"]) {
    // Share the bounded cache and its existing model/theme invalidation.
    // Repeated grid/list delegates must not repeat seven filesystem lookups.
    const key = "private:" + contexts.join(",") + ":" + name;
    if (originalIconCache.has(key)) return originalIconCache.get(key);
    let result = "";
    for (const context of contexts) {
        result = localIconPath(locate("windows-modern/native-assets/icons/" + context + "/" + name + ".svg"));
        if (result) break;
    }
    if (originalIconCache.size >= 512) originalIconCache.clear();
    originalIconCache.set(key, result);
    return result;
}

function applicationFallbackSource(entry, locate) {
    const role = entryFallbackIcon(entry);
    return privateApplicationIcon(role, locate)
        || privateApplicationIcon("application-x-executable", locate) || role;
}

function isWindowsThemeIconPath(path) {
    return _reWinThemePath.test(path);
}

function applicationIconSource(entry, locate, dark) {
    if (!entry) return applicationFallbackSource(entry, locate);
    const id = desktopApplicationId(entry);
    const declared = entry.decoration;
    if (Object.prototype.hasOwnProperty.call(windowsApplicationIcons, id))
        return windowsApplicationIcons[id];

    // Use the Windows color folder asset, not a monochrome shell glyph.
    if (isFolderEntry(entry)) {
        const role = namedApplicationIcon(declared);
        const folderRole = role && !role.endsWith("-symbolic")
            ? role : "folder";
        return privateApplicationIcon(folderRole, locate, ["places"])
            || privateApplicationIcon("folder", locate, ["places"]) || "folder";
    }

    // An absolute app-owned path is authoritative, but an absolute path
    // to our global icon theme is still an override, not an app identity.
    const explicit = localIconPath(declared);
    const resolvedStockIcon = !!id && _reBreezePath.test(explicit);
    if (explicit && !isWindowsThemeIconPath(explicit) && !resolvedStockIcon) return explicit;
    const name = namedApplicationIcon(declared)
        || (explicit ? explicit.split("/").pop().replace(_reIconExt, "") : "");
    if (typeof declared === "string" && _reExplicitUri.test(declared))
        return declared;

    // Non-application file entries keep their real file type; prefer an
    // existing Windows MIME resource, never a generic application glyph.
    if (!id && name && String(entry.url || "").startsWith("file:")) {
        const mime = privateApplicationIcon(name.replace(/-symbolic$/, ""), locate, ["mimetypes"]);
        return mime || declared || applicationFallbackSource(entry, locate);
    }

    // The decoration role may be a QIcon already resolved through our
    // global theme. It must not bypass the lookup of an app's own artwork.
    if (id || name) {
        const native = originalApplicationIcon(id, name, locate, dark);
        if (native) return native;
    }
    if (resolvedStockIcon) return explicit;
    // Never fall back to a Windows action glyph for a non-core app.
    // For known desktop roles, failure to find the original is a genuine
    // missing-artwork case. Otherwise preserve app-provided pixmaps and
    // named icons that our theme does not override.
    if (Object.prototype.hasOwnProperty.call(nativeApplicationIcons, id)
            || (explicit && isWindowsThemeIconPath(explicit))
            || (name && privateApplicationIcon(name, locate)))
        return applicationFallbackSource(entry, locate);
    return declared || applicationFallbackSource(entry, locate);
}

// Build the full context-menu action list for an app: the app's own
// actions (Run in terminal, Uninstall, …) followed by a pin/unpin
// favorite action.  Used by both the All Apps list and search results so
// the right-click menu is identical for the same app in either place.
function buildAppActions(i18n, favoriteModel, favoriteId, url, actionList) {
    var acts = [];

    if (actionList && actionList.length > 0) {
        for (var i = 0; i < actionList.length; i++) {
            acts.push(actionList[i]);
        }
    }

    var favId = resolveFavoriteId(favoriteId, url);
    var favActions = createFavoriteActions(i18n, favoriteModel, favId);
    if (favActions) {
        if (acts.length > 0) acts.push({ "type": "separator" });
        acts = acts.concat(favActions);
    }

    return acts;
}

function createFavoriteActions(i18n, favoriteModel, favoriteId) {
    if (!favoriteModel || !favoriteModel.enabled || !favoriteId) {
        return null;
    }

    if (favoriteModel.activities === undefined
        || !favoriteModel.activities.hasOwnProperty("runningActivities")
        || favoriteModel.activities.runningActivities.length <= 1) {

        var action = {};

        if (favoriteModel.isFavorite(favoriteId)) {
            action.text = i18n("Remove from Favorites");
            action.icon = "window-unpin-symbolic";
            action.actionId = "_kicker_favorite_remove";
        } else if (favoriteModel.maxFavorites === -1
                   || favoriteModel.count < favoriteModel.maxFavorites) {
            action.text = i18n("Add to Favorites");
            action.icon = "window-pin-symbolic";
            action.actionId = "_kicker_favorite_add";
        } else {
            return null;
        }

        action.actionArgument = { favoriteModel: favoriteModel, favoriteId: favoriteId };

        return [action];
    }

    var actions = [];
    var linkedActivities = favoriteModel.linkedActivitiesFor(favoriteId);
    var activities = favoriteModel.activities.runningActivities;

    var linkedToAllActivities = linkedActivities.indexOf(":global") !== -1;

    actions.push({
        text: i18n("On All Activities"),
        checkable: true,
        actionId: linkedToAllActivities
            ? "_kicker_favorite_remove_from_activity"
            : "_kicker_favorite_set_to_activity",
        checked: linkedToAllActivities,
        actionArgument: {
            favoriteModel: favoriteModel,
            favoriteId: favoriteId,
            favoriteActivity: ""
        }
    });

    var addActivityItem = function (activityId, activityName) {
        var linkedToThisActivity = linkedActivities.indexOf(activityId) !== -1;

        actions.push({
            text: activityName,
            checkable: true,
            checked: linkedToThisActivity && !linkedToAllActivities,
            actionId: linkedToAllActivities
                ? "_kicker_favorite_set_to_activity"
                : linkedToThisActivity
                    ? "_kicker_favorite_remove_from_activity"
                    : "_kicker_favorite_add_to_activity",
            actionArgument: {
                favoriteModel: favoriteModel,
                favoriteId: favoriteId,
                favoriteActivity: activityId
            }
        });
    };

    addActivityItem(favoriteModel.activities.currentActivity,
                    i18n("On the Current Activity"));

    actions.push({ "type": "separator", "actionId": "_kicker_favorite_separator" });

    activities.forEach(function (activityId) {
        addActivityItem(activityId, favoriteModel.activityNameForId(activityId));
    });

    return [{
        text: i18n("Show in Favorites"),
        icon: "window-pin-symbolic",
        subActions: actions
    }];
}

const kcmPluginRoles = Object.freeze({
    "kcm_about-distro": "dialog-information-symbolic",
    "kcm_access": "preferences-desktop-accessibility-symbolic",
    "kcm_activities": "preferences-desktop-activities-symbolic",
    "kcm_animations": "preferences-desktop-animations-symbolic",
    "kcm_app-permissions": "preferences-security-symbolic",
    "kcm_audiocd": "media-optical-audio-symbolic",
    "kcm_autostart": "system-run-symbolic",
    "kcm_baloofile": "preferences-desktop-baloo-symbolic",
    "kcm_bluetooth": "preferences-system-bluetooth-symbolic",
    "kcm_bolt": "preferences-desktop-thunderbolt-symbolic",
    "kcm_breezedecoration": "preferences-system-windows-symbolic",
    "kcm_cddb": "media-optical-audio-symbolic",
    "kcm_cellular_network": "smartphone-symbolic",
    "kcm_clock": "preferences-system-time-symbolic",
    "kcm_colord": "preferences-desktop-color-symbolic",
    "kcm_colors": "preferences-desktop-color-symbolic",
    "kcm_componentchooser": "preferences-desktop-default-applications-symbolic",
    "kcm_cursortheme": "preferences-desktop-cursors-symbolic",
    "kcm_desktoppaths": "system-file-manager-symbolic",
    "kcm_desktoptheme": "plasma-symbolic",
    "kcm_disks": "preferences-smart-status-symbolic",
    "kcm_energyinfo": "preferences-system-power-management-symbolic",
    "kcm_feedback": "preferences-desktop-feedback-symbolic",
    "kcm_filetypes": "preferences-desktop-filetype-association-symbolic",
    "kcm_fontinst": "preferences-desktop-font-installer-symbolic",
    "kcm_fonts": "preferences-desktop-font-symbolic",
    "kcm_gamecontroller": "preferences-desktop-gaming-symbolic",
    "kcm_icons": "preferences-desktop-icons-symbolic",
    "kcm_kaccounts": "preferences-online-accounts-symbolic",
    "kcm_kamera": "camera-photo-symbolic",
    "kcm_kded": "preferences-system-session-services-symbolic",
    "kcm_keyboard": "preferences-desktop-keyboard-symbolic",
    "kcm_keys": "preferences-desktop-keyboard-shortcut-symbolic",
    "kcm_krdpserver": "preferences-system-network-remote-symbolic",
    "kcm_krunnersettings": "plasma-search-symbolic",
    "kcm_kscreen": "preferences-desktop-display-randr-symbolic",
    "kcm_kwin_effects": "preferences-desktop-effects-symbolic",
    "kcm_kwin_scripts": "preferences-system-windows-actions-symbolic",
    "kcm_kwin_virtualdesktops": "preferences-desktop-virtual-symbolic",
    "kcm_kwindecoration": "window-symbolic",
    "kcm_kwinoptions": "preferences-system-windows-actions-symbolic",
    "kcm_kwinrules": "preferences-system-windows-actions-symbolic",
    "kcm_kwintabbox": "preferences-system-tabbox-symbolic",
    "kcm_kwinxwayland": "window-symbolic",
    "kcm_landingpage": "preferences-desktop-symbolic",
    "kcm_lookandfeel": "preferences-desktop-theme-global-symbolic",
    "kcm_memory": "memory-symbolic",
    "kcm_mobile_hotspot": "network-wireless-hotspot-symbolic",
    "kcm_mobile_power": "preferences-system-power-management-symbolic",
    "kcm_mobile_wifi": "network-wireless-symbolic",
    "kcm_mobile_wired": "network-wired-symbolic",
    "kcm_mouse": "preferences-desktop-mouse-symbolic",
    "kcm_netpref": "preferences-system-network-connection-symbolic",
    "kcm_networkmanagement": "preferences-system-network-symbolic",
    "kcm_nightlight": "wm-night-light-symbolic",
    "kcm_nighttime": "lighttable-symbolic",
    "kcm_notifications": "preferences-desktop-notification-bell-symbolic",
    "kcm_pci": "hwinfo-symbolic",
    "kcm_plasmakeyboard": "input-keyboard-virtual-symbolic",
    "kcm_plasmalogin": "preferences-system-login-symbolic",
    "kcm_plasmasearch": "plasma-search-symbolic",
    "kcm_powerdevilprofilesconfig": "preferences-system-power-management-symbolic",
    "kcm_printer_manager": "preferences-devices-printer-symbolic",
    "kcm_proxy": "preferences-system-network-proxy-symbolic",
    "kcm_pulseaudio": "preferences-desktop-sound-symbolic",
    "kcm_push_notifications": "network-connect-symbolic",
    "kcm_qtquicksettings": "preferences-desktop-effects-symbolic",
    "kcm_recentfiles": "document-open-recent-symbolic",
    "kcm_regionandlang": "preferences-desktop-locale-symbolic",
    "kcm_samba": "preferences-system-network-sharing-symbolic",
    "kcm_screenlocker": "preferences-desktop-user-password-symbolic",
    "kcm_sddm": "preferences-system-login-symbolic",
    "kcm_smserver": "system-log-out-symbolic",
    "kcm_solid_actions": "drive-removable-media-symbolic",
    "kcm_soundtheme": "wm-start-music-symbolic",
    "kcm_spellchecking": "tools-check-spelling-symbolic",
    "kcm_splashscreen": "preferences-system-splash-symbolic",
    "kcm_style": "preferences-desktop-default-applications-symbolic",
    "kcm_tablet": "preferences-desktop-tablet-symbolic",
    "kcm_touchpad": "preferences-desktop-touchpad-symbolic",
    "kcm_touchscreen": "preferences-desktop-touchscreen-symbolic",
    "kcm_trash": "user-trash-symbolic",
    "kcm_updates": "system-software-update-symbolic",
    "kcm_usb": "drive-removable-media-usb-pendrive-symbolic",
    "kcm_users": "preferences-system-users-symbolic",
    "kcm_vaapi": "video-display-symbolic",
    "kcm_virtualkeyboard": "input-keyboard-virtual-symbolic",
    "kcm_vulkan": "video-display-symbolic",
    "kcm_wallpaper": "preferences-desktop-wallpaper-symbolic",
    "kcm_wayland": "window-symbolic",
    "kcm_webshortcuts": "preferences-web-browser-shortcuts-symbolic",
    "kcm_workspace": "preferences-desktop-symbolic"
});

function kcmPluginIdFromUrl(value) {
    const raw = String(value || "").trim().replace(_reQueryFrag, "");
    if (!raw)
        return "";
    if (_reSysSettingsScheme.test(raw)) {
        const seg = raw.replace(_reSysSettingsScheme, "").split("/").filter(Boolean).pop() || "";
        return seg.replace(/\.desktop$/i, "").toLowerCase();
    }
    const id = desktopIdFromApplicationUrl(raw);
    return _reKcmId.test(id) ? id.toLowerCase() : "";
}

function kcmPluginIconRole(pluginId) {
    const key = String(pluginId || "").trim().replace(/\.desktop$/i, "").toLowerCase();
    if (!key)
        return "";
    if (Object.prototype.hasOwnProperty.call(kcmPluginRoles, key))
        return kcmPluginRoles[key];
    return key.startsWith("kcm_") ? "preferences-system-symbolic" : "";
}

function searchResultGlyphRole(entry) {
    if (!entry)
        return "";
    const kcmId = kcmPluginIdFromUrl(entry.url) || kcmPluginIdFromUrl(entry.favoriteId);
    return kcmId ? kcmPluginIconRole(kcmId) : "";
}

// Precompiled jump-list match rules and O(1) menu icon role maps.
const _jumpListRules = [
    [/(private|incognito|inprivate|隐私|隐身|无痕|プライベート|시크릿|priv[éea]|приват)/, "wm-inprivate-symbolic"],
    [/(\bcommunity\b|社区|社群|论坛)/, "preferences-desktop-feedback-symbolic"],
    [/(\bfriends?\b|好友|朋友)/, "preferences-system-users-symbolic"],
    [/(profile|account|配置文件|配置方案|个人资料|账户|账号|プロファイル|프로필)/, "user-identity-symbolic"]
];
const _reRecord = /(record|screencast|录制|录像)/;
const _reRegion = /(rectangular|region|矩形|区域)/;
const _reWindow = /(window|窗口)/;
const _jumpListTailRules = [
    [/(rectangular|region|crop|矩形|区域)/, "transform-crop-symbolic"],
    [/(cursor|pointer|光标|指针)/, "preferences-desktop-cursors-symbolic"],
    [/(active\s*window|windowshot|活动窗口|当前窗口)/, "window-symbolic"],
    [/(entire\s*desktop|whole\s*desktop|fullscreenscreenshot|整个桌面|全桌面)/, "view-fullscreen-symbolic"],
    [/(fullscreen|full\s*screen|current\s*monitor|big\s*picture|当前显示器|大屏幕|全屏)/, "video-display-symbolic"],
    [/(screenshot|capture|截图|捕获|拍照)/, "camera-photo-symbolic"],
    [/(\bstore\b|\bshop\b|商店|商城)/, "applications-all-symbolic"],
    [/(\blibrary\b|游戏库|^库$|\s库$)/, "preferences-desktop-gaming-symbolic"],
    [/(\bservers?\b|服务器)/, "network-wired-symbolic"],
    [/(\bnews\b|新闻|资讯)/, "view-list-details-symbolic"],
    [/(\btab\b|new\s*tab|标签页|分页|タブ|탭)/, "tab-new-symbolic"],
    [/(setting|preferenc|configure|设置|首选项)/, "configure-symbolic"],
    [/(update|更新)/, "update-low-symbolic"]
];
const _reVirtualKbd = /(屏幕键盘|虚拟键盘|触控键盘|on-screen\s*keyboard|virtual\s*keyboard|touch\s*keyboard|화면\s*키보드|スクリーン\s*キーボード|bildschirmtastatur|clavier\s*visuel|teclado\s*en\s*pantalla)/;
const _reRecentFiles = /(最近文件|近期文件|recent\s*files)/;
const _reRenderer = /(renderer|qtquick|渲染)/;
const _reDeviceActions = /(device\s*actions|设备操作)/;

const _shellMenuRoleAliases = Object.freeze({
    "krunner": "plasma-search-symbolic", "org.kde.krunner": "plasma-search-symbolic",
    "plasma-search": "plasma-search-symbolic", "baloo": "plasma-search-symbolic",
    "dolphin": "system-file-manager-symbolic", "org.kde.dolphin": "system-file-manager-symbolic",
    "system-file-manager": "system-file-manager-symbolic",
    "konsole": "utilities-terminal-symbolic", "org.kde.konsole": "utilities-terminal-symbolic",
    "yakuake": "utilities-terminal-symbolic", "org.kde.yakuake": "utilities-terminal-symbolic",
    "terminal": "utilities-terminal-symbolic", "utilities-terminal": "utilities-terminal-symbolic",
    "systemsettings": "preferences-system-symbolic", "org.kde.systemsettings": "preferences-system-symbolic",
    "preferences-system": "preferences-system-symbolic",
    "discover": "applications-all-symbolic", "org.kde.discover": "applications-all-symbolic",
    "plasmadiscover": "applications-all-symbolic", "software-store": "applications-all-symbolic",
    "system-software-install": "applications-all-symbolic",
    "plasma-systemmonitor": "speedometer-symbolic", "org.kde.plasma-systemmonitor": "speedometer-symbolic",
    "ksysguard": "speedometer-symbolic", "utilities-system-monitor": "speedometer-symbolic",
    "gwenview": "insert-image-symbolic", "org.kde.gwenview": "insert-image-symbolic",
    "multimedia-photo-viewer": "insert-image-symbolic", "accessories-image-viewer": "insert-image-symbolic",
    "preferences-desktop-theme-global": "preferences-desktop-theme-global-symbolic",
    "preferences-desktop-theme": "preferences-desktop-theme-symbolic",
    "preferences-desktop-plasma-theme": "plasma-symbolic",
    "preferences-desktop-theme-applications": "preferences-desktop-default-applications-symbolic",
    "preferences-desktop-theme-windowdecorations": "window-symbolic",
    "xorg": "window-symbolic", "wayland": "window-symbolic",
    "view-private": "wm-inprivate-symbolic", "view-private-symbolic": "wm-inprivate-symbolic",
    "preferences-system-power-management": "preferences-system-power-management-symbolic",
    "ktip": "dialog-information-symbolic", "dialog-information": "dialog-information-symbolic",
    "redshift-status-on": "wm-night-light-symbolic",
    "lighttable": "lighttable-symbolic",
    "emblem-music-symbolic": "wm-start-music-symbolic", "emblem-music": "wm-start-music-symbolic",
    "update-low": "update-low-symbolic", "update-medium": "update-low-symbolic",
    "update-high": "update-low-symbolic", "update-none": "update-low-symbolic",
    "fcitx": "input-keyboard-symbolic", "org.fcitx.fcitx5": "input-keyboard-symbolic",
    "bookmark-remove": "window-unpin-symbolic",
    "bookmark-new": "window-pin-symbolic", "favorite": "window-pin-symbolic"
});

const _actionIdRoles = Object.freeze({
    "_kicker_favorite_remove": "window-unpin-symbolic",
    "_kicker_favorite_add": "window-pin-symbolic",
    "addToTaskManager": "window-pin-symbolic",
    "addToDesktop": "wm-add-desktop-symbolic",
    "addToPanel": "window-symbolic",
    "editApplication": "document-edit-symbolic",
    "manageApplication": "edit-delete-symbolic",
    "_kicker_forgetRecentDocuments": "wm-clear-recent-symbolic",
    "forget": "wm-forget-item-symbolic",
    "forgetAll": "edit-clear-history-symbolic",
    "_kicker_fileItem_openWith": "wm-open-with-symbolic",
    "_milou_open": "document-open-symbolic",
    "openNewWindow": "window-new-symbolic",
    "new-window": "window-new-symbolic",
    "new-tab": "tab-new-symbolic",
    "_kicker_fileItem_properties": "document-properties-symbolic",
    "hideApplication": "view-hidden-symbolic",
    "unhideSiblingApplications": "view-visible-symbolic",
    "unhideChildApplications": "view-visible-symbolic",
    "_kicker_recentDocument": ""
});

// Map Kicker/Start context-menu action identities and known KCM jump-list
// icon names to imported Windows 11 Segoe Fluent native glyph roles.
function jumpListFallbackIconRole(text, actionKey) {
    const label = String(text || "").replace(/&/g, "").trim().toLowerCase();
    const key = String(actionKey || "").trim().toLowerCase();
    const combined = key ? (key + " " + label) : label;
    if (!combined)
        return "";
    if (/^(?:quit|exit)(?:[-_]|$)/.test(key) || /^(?:quit(?:\s|$)|退出)/.test(label))
        return "application-exit-symbolic";
    for (let i = 0; i < _jumpListRules.length; ++i) {
        if (_jumpListRules[i][0].test(combined))
            return _jumpListRules[i][1];
    }
    if (_reRecord.test(combined)) {
        if (_reRegion.test(combined))
            return "media-record-symbolic";
        if (_reWindow.test(combined))
            return "preferences-desktop-animations-symbolic";
        return "camera-video-symbolic";
    }
    for (let i = 0; i < _jumpListTailRules.length; ++i) {
        if (_jumpListTailRules[i][0].test(combined))
            return _jumpListTailRules[i][1];
    }
    if (/(?:new[-_\s]*window|新建窗口|新窗口)/.test(combined))
        return "window-new-symbolic";
    return "";
}

function normalizeShellMenuIconRole(clean, actionText, storageId) {
    if (storageId) {
        const byKcm = kcmPluginIconRole(storageId);
        if (byKcm)
            return byKcm;
    }
    const label = String(actionText || "").replace(/&/g, "").trim().toLowerCase();
    if (clean === "input-keyboard" && _reVirtualKbd.test(label))
        return "input-keyboard-virtual-symbolic";
    if (clean === "preferences-system-time" && _reRecentFiles.test(label))
        return "document-open-recent-symbolic";
    if (clean === "preferences-desktop-locale" && _reRenderer.test(label))
        return "preferences-desktop-effects-symbolic";
    if (clean === "system-run" && _reDeviceActions.test(label))
        return "drive-removable-media-symbolic";
    return Object.prototype.hasOwnProperty.call(_shellMenuRoleAliases, clean)
        ? _shellMenuRoleAliases[clean] : clean;
}

function actionFallbackIconRole(action) {
    if (!action || action.type === "separator" || action.type === "title" || action.checkable)
        return "";
    const actionId = typeof action.actionId === "string" ? action.actionId : "";
    if (actionId === "_kicker_recentDocument")
        return "";
    return jumpListFallbackIconRole(action.text, actionId);
}

function actionIconRole(action) {
    if (!action || action.type === "separator" || action.type === "title")
        return "";
    if (action.checkable)
        return action.checked ? "emblem-ok-symbolic" : "";

    const actionId = typeof action.actionId === "string" ? action.actionId : "";
    if (actionId && Object.prototype.hasOwnProperty.call(_actionIdRoles, actionId))
        return _actionIdRoles[actionId];

    const rawIcon = namedApplicationIcon(action.icon)
        || (typeof action.icon === "string"
            ? action.icon
            : (typeof action.iconName === "string" ? action.iconName : ""));
    if (!rawIcon)
        return actionFallbackIconRole(action);
    const clean = rawIcon.trim().replace(/\.svg$/i, "").replace(/^.*\//, "");
    return normalizeShellMenuIconRole(clean, action.text, "");
}

function triggerAction(model, index, actionId, actionArgument) {
    if (actionId.indexOf("_kicker_favorite_") === 0) {
        handleFavoriteAction(actionId, actionArgument);
        return;
    }

    if (model && typeof model.trigger === "function") {
        return model.trigger(index, actionId, actionArgument) === true;
    }

    return false;
}

function handleFavoriteAction(actionId, actionArgument) {
    if (!actionArgument) return;

    var favoriteId = actionArgument.favoriteId;
    var favoriteModel = actionArgument.favoriteModel;

    if (favoriteModel === null || favoriteId === null) {
        return;
    }

    if (actionId === "_kicker_favorite_remove") {
        favoriteModel.removeFavorite(favoriteId);
    } else if (actionId === "_kicker_favorite_add") {
        favoriteModel.addFavorite(favoriteId);
    } else if (actionId === "_kicker_favorite_remove_from_activity") {
        favoriteModel.removeFavoriteFrom(favoriteId, actionArgument.favoriteActivity);
    } else if (actionId === "_kicker_favorite_add_to_activity") {
        favoriteModel.addFavoriteTo(favoriteId, actionArgument.favoriteActivity);
    } else if (actionId === "_kicker_favorite_set_to_activity") {
        favoriteModel.setFavoriteOn(favoriteId, actionArgument.favoriteActivity);
    }
}
