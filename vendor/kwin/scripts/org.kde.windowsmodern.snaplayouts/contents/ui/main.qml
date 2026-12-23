/*
    Windows 11 Snap Layouts. Drag a window towards the top edge: a bar of
    layouts slides in at the top centre. Hover a cell to preview where the
    window goes, release to snap it there. Releasing anywhere else leaves
    KWin's own behaviour (e.g. maximize at the top edge) alone.

    KWin keeps the pointer during a move, so the bar gets no hover events:
    the hovered cell is worked out from the cursor on every move step.

    SPDX-FileCopyrightText: 2026 Jeysef
    SPDX-License-Identifier: GPL-3.0-or-later
*/
import QtQuick
import org.kde.kwin

import "layouts.js" as Layouts

Item {
    id: root

    // How close to the top of the screen the pointer must come.
    readonly property int triggerDistance: 48

    property var movingWindow: null
    property var target: null // { layout, cell, rect } while a cell is hovered
    property var captionWindow: null
    property rect captionGeometry: Qt.rect(0, 0, 0, 0)
    property int assistLayoutIndex: -1
    property rect assistWorkArea: Qt.rect(0, 0, 0, 0)
    property var assistFilledCells: []
    property var assistSnappedEntries: []
    property int assistTargetCell: -1
    property rect assistTargetRect: Qt.rect(0, 0, 0, 0)

    property var trackedHandlers: []

    function untrack(win) {
        for (let i = trackedHandlers.length - 1; i >= 0; --i) {
            const entry = trackedHandlers[i];
            if (!win || entry.win === win) {
                try {
                    if (entry.win) {
                        entry.win.interactiveMoveResizeStarted.disconnect(entry.onStart);
                        entry.win.interactiveMoveResizeStepped.disconnect(entry.onStep);
                        entry.win.interactiveMoveResizeFinished.disconnect(entry.onFinish);
                    }
                } catch (e) {}
                trackedHandlers.splice(i, 1);
            }
        }
    }

    function track(win) {
        if (!win || !win.normalWindow) {
            return;
        }
        for (let i = 0; i < trackedHandlers.length; ++i) {
            if (trackedHandlers[i].win === win)
                return;
        }
        const onStart = () => {
            if (typeof root === "undefined" || !root) return;
            root.hideSnapAssist();
            root.hideCaptionPicker();
            captionRequest.win = null;
            root.clearPendingSnap();
            root.cancelDrag();
            if (win.move && root.canSnap(win))
                root.movingWindow = win;
        };
        const onStep = () => {
            if (typeof root === "undefined" || !root) return;
            if (root.movingWindow === win) {
                root.update(win);
            }
        };
        const onFinish = () => {
            if (typeof root === "undefined" || !root) return;
            if (root.movingWindow === win) {
                root.finish(win);
            }
        };
        win.interactiveMoveResizeStarted.connect(onStart);
        win.interactiveMoveResizeStepped.connect(onStep);
        win.interactiveMoveResizeFinished.connect(onFinish);
        trackedHandlers.push({ win: win, onStart: onStart, onStep: onStep, onFinish: onFinish });
    }

    function resetPicker() {
        if (target) Workspace.hideOutline();
        target = null;
        bar.visible = false;
    }

    function cancelDrag() {
        movingWindow = null;
        resetPicker();
    }

    function sameRect(a, b) {
        return a && b && a.x === b.x && a.y === b.y && a.width === b.width && a.height === b.height;
    }

    function canSnap(win) {
        return win && !win.deleted && win.normalWindow && win.resizeable && win.moveable
            && !win.fullScreen && !win.minimized;
    }

    function update(win) {
        if (!canSnap(win) || win !== Workspace.activeWindow) {
            cancelDrag();
            return;
        }
        bar.minimumWindowSize = win.minSize;
        bar.maximumWindowSize = win.maxSize;
        const cursor = Workspace.cursorPos;
        const output = Workspace.screenAt(cursor);
        if (!output) {
            resetPicker();
            return;
        }
        const screen = Workspace.clientArea(KWin.FullScreenArea, output, Workspace.currentDesktop);
        const area = Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop);
        // The cursor can cross outputs before KWin changes the window's
        // assigned output. Never keep a target on the previous monitor.
        if (bar.visible && (!sameRect(bar.screenGeometry, screen) || !sameRect(bar.workArea, area)))
            resetPicker();
        const nearTop = cursor.y >= screen.y && cursor.y - screen.y <= triggerDistance
            && cursor.x >= screen.x && cursor.x < screen.x + screen.width;
        if (!bar.visible && !nearTop) return;
        if (!bar.visible) bar.showOn(screen, area);
        if (!bar.visible) return;
        if (!Layouts.hasFittingCell(area, win.minSize, win.maxSize)) {
            resetPicker();
            return;
        }
        const hit = bar.cellAt(cursor.x, cursor.y);
        if (hit) {
            const rect = Layouts.cellRect(bar.workArea, Layouts.layouts[hit.layout][hit.cell]);
            if (!target || target.layout !== hit.layout || target.cell !== hit.cell) {
                target = { layout: hit.layout, cell: hit.cell, rect: rect };
                Workspace.showOutline(Qt.rect(rect.x, rect.y, rect.width, rect.height));
            }
        } else {
            if (target) {
                Workspace.hideOutline();
            }
            target = null;
            // Leave the bar once the pointer is well below it.
            if (cursor.y > bar.y + bar.height + triggerDistance) {
                bar.visible = false;
            }
        }
    }

    function finish(win) {
        const cursor = Workspace.cursorPos;
        const hit = bar.visible ? bar.cellAt(cursor.x, cursor.y) : null;
        const output = Workspace.screenAt(cursor);
        const chosen = target && hit && hit.layout === target.layout && hit.cell === target.cell
            && output && sameRect(bar.workArea, Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop))
            ? target : null;
        const area = bar.workArea;
        cancelDrag();
        if (!chosen || !canSnap(win) || win !== Workspace.activeWindow
            || !fitsWindow(win, chosen.rect)) return;
        // After KWin has handled the release (it may maximize at the top edge).
        // Keep the actual target output's work area, even for a drag.
        root.hideSnapAssist();
        snapTimer.win = win;
        snapTimer.rect = chosen.rect;
        snapTimer.workArea = area;
        snapTimer.captionFrame = null;
        snapTimer.layoutIndex = chosen.layout;
        snapTimer.cellIndex = chosen.cell;
        snapTimer.restart();
    }

    // The application cannot position Wayland toplevels. Its optional
    // Konsole plugin only requests a short-lived anchor. KWin retains the
    // target window, presents the picker and applies the chosen geometry.
    function captionCandidate(win) {
        if (!canSnap(win) || !win.active || win !== Workspace.activeWindow
            || win.move || win.resize || win.pid <= 0)
            return false;
        // noBorder is a decoration policy, not a reliable Wayland CSD
        // indicator. Require the actual client and frame to coincide.
        const g = win.frameGeometry;
        const client = win.clientGeometry;
        if (!client || Math.abs(g.x - client.x) > 2 || Math.abs(g.y - client.y) > 2
            || Math.abs(g.width - client.width) > 2 || Math.abs(g.height - client.height) > 2)
            return false;
        const name = String(win.resourceClass).toLowerCase();
        const desktop = String(win.desktopFileName).toLowerCase();
        return name === "konsole" || name === "org.kde.konsole"
            || desktop === "org.kde.konsole" || desktop === "windowsmodern-konsole";
    }

    function hideCaptionPicker() {
        captionWindow = null;
        captionGeometry = Qt.rect(0, 0, 0, 0);
        if (captionPicker.visible)
            captionPicker.visible = false;
        captionPicker.keyboardMode = false;
    }

    function fitsWindow(win, rect) {
        return Layouts.fitsSize(rect, win.minSize, win.maxSize);
    }

    function presentOnCurrentDesktop(win) {
        return Boolean(win)
            && (!win.desktops || !win.desktops.length
                || win.desktops.indexOf(Workspace.currentDesktop) !== -1);
    }

    function canSnapAssistCandidate(win, rect) {
        return Boolean(win && !win.deleted && win.normalWindow && !win.skipSwitcher
            && win.resizeable && win.moveable && !win.fullScreen
            && !win.move && !win.resize
            && presentOnCurrentDesktop(win) && fitsWindow(win, rect));
    }

    function assistWindows() {
        return assistSnappedEntries.map(entry => entry.win);
    }

    function hideSnapAssist() {
        assistLayoutIndex = -1;
        assistWorkArea = Qt.rect(0, 0, 0, 0);
        assistFilledCells = [];
        assistSnappedEntries = [];
        assistTargetCell = -1;
        assistTargetRect = Qt.rect(0, 0, 0, 0);
        assistPicker.hideAssist();
    }

    function occupiedLayoutState(area, layoutIndex, excludedWindows) {
        const layout = Layouts.layouts[layoutIndex];
        const rects = [];
        const windows = [];
        if (!layout) {
            return { rects: rects, windows: windows };
        }
        const cellRects = layout.map(c => Layouts.cellRect(area, c));
        for (let i = 0; i < Workspace.windows.length; ++i) {
            const w = Workspace.windows[i];
            if (!canSnap(w) || !presentOnCurrentDesktop(w) || excludedWindows.indexOf(w) >= 0) {
                continue;
            }
            if (cellRects.some(cr => Layouts.sameCellGeometry(w.frameGeometry, cr, 4))) {
                rects.push(w.frameGeometry);
                windows.push(w);
            }
        }
        return { rects: rects, windows: windows };
    }

    function advanceSnapAssist() {
        if (assistLayoutIndex < 0 || assistWorkArea.width <= 0 || assistWorkArea.height <= 0) {
            hideSnapAssist();
            return;
        }
        const output = Workspace.screenAt(Qt.point(
            assistWorkArea.x + assistWorkArea.width / 2,
            assistWorkArea.y + assistWorkArea.height / 2));
        if (!output || !sameRect(assistWorkArea, Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop))) {
            hideSnapAssist();
            return;
        }
        const used = assistWindows();
        const occupied = occupiedLayoutState(assistWorkArea, assistLayoutIndex, used);
        const openCells = Layouts.remainingLayoutCells(
            assistWorkArea, assistLayoutIndex, assistFilledCells, occupied.rects, 4);
        for (let i = 0; i < openCells.length; ++i) {
            const slot = openCells[i];
            const candidates = [];
            for (let wIdx = 0; wIdx < Workspace.windows.length; ++wIdx) {
                const candidate = Workspace.windows[wIdx];
                if (used.indexOf(candidate) >= 0 || occupied.windows.indexOf(candidate) >= 0) {
                    continue;
                }
                if (canSnapAssistCandidate(candidate, slot.rect)) {
                    candidates.push(candidate);
                }
            }
            candidates.sort((a, b) => (b.stackingOrder ?? 0) - (a.stackingOrder ?? 0));
            if (candidates.length > 0 && assistPicker.showForZone(slot.rect, candidates)) {
                assistTargetCell = slot.cell;
                assistTargetRect = slot.rect;
                return;
            }
        }
        hideSnapAssist();
    }

    function startSnapAssist(window, area, layoutIndex, cellIndex, placedRect) {
        if (layoutIndex < 0 || cellIndex < 0 || !Layouts.layouts[layoutIndex]) {
            hideSnapAssist();
            return;
        }
        assistLayoutIndex = layoutIndex;
        assistWorkArea = Qt.rect(area.x, area.y, area.width, area.height);
        assistFilledCells = [cellIndex];
        assistSnappedEntries = [{
            win: window,
            rect: Qt.rect(placedRect.x, placedRect.y, placedRect.width, placedRect.height)
        }];
        advanceSnapAssist();
    }

    function chooseAssistWindow(candidate) {
        if (!assistPicker.visible || assistLayoutIndex < 0 || assistTargetCell < 0
            || !canSnapAssistCandidate(candidate, assistTargetRect)) {
            advanceSnapAssist();
            return;
        }
        const output = Workspace.screenAt(Qt.point(
            assistWorkArea.x + assistWorkArea.width / 2,
            assistWorkArea.y + assistWorkArea.height / 2));
        if (!output || !sameRect(assistWorkArea, Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop))) {
            hideSnapAssist();
            return;
        }
        if (candidate.tile && !candidate.tile.unmanage(candidate)) {
            advanceSnapAssist();
            return;
        }
        if (candidate.minimized) {
            candidate.minimized = false;
        }
        if (typeof candidate.setMaximize === "function") {
            candidate.setMaximize(false, false);
        }
        const targetCell = assistTargetCell;
        const targetRect = Qt.rect(
            assistTargetRect.x, assistTargetRect.y,
            assistTargetRect.width, assistTargetRect.height);
        candidate.frameGeometry = targetRect;
        assistFilledCells = assistFilledCells.concat([targetCell]);
        assistSnappedEntries = assistSnappedEntries.concat([{ win: candidate, rect: targetRect }]);
        Workspace.activeWindow = candidate;
        advanceSnapAssist();
    }

    function clearPendingSnap() {
        snapTimer.stop();
        snapTimer.win = null;
        snapTimer.rect = null;
        snapTimer.workArea = null;
        snapTimer.captionFrame = null;
        snapTimer.keyboard = false;
        snapTimer.layoutIndex = -1;
        snapTimer.cellIndex = -1;
    }

    function keyboardCandidate(win) {
        const active = Workspace.activeWindow;
        return canSnap(win) && !win.move && !win.resize && presentOnCurrentDesktop(win)
            && (active === win || (captionPicker.keyboardMode && (!active || !active.normalWindow)));
    }

    function showKeyboardPicker() {
        if (captionPicker.visible && captionPicker.keyboardMode) {
            hideCaptionPicker();
            return;
        }
        const win = Workspace.activeWindow;
        if (movingWindow || !keyboardCandidate(win))
            return;
        const frame = win.frameGeometry;
        const output = Workspace.screenAt(Qt.point(frame.x + frame.width / 2, frame.y + frame.height / 2));
        if (!output)
            return;
        hideSnapAssist();
        hideCaptionPicker();
        clearPendingSnap();
        captionRequest.win = null;
        const screen = Workspace.clientArea(KWin.FullScreenArea, output, Workspace.currentDesktop);
        const area = Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop);
        const anchor = Qt.rect(Math.max(screen.x, Math.min(screen.x + screen.width - 1,
            frame.x + frame.width - 1)), Math.max(screen.y, Math.min(frame.y, screen.y + screen.height - 1)), 1, 0);
        captionWindow = win;
        captionGeometry = Qt.rect(frame.x, frame.y, frame.width, frame.height);
        if (!captionPicker.showFor(screen, area, anchor, win.minSize, win.maxSize, true))
            hideCaptionPicker();
    }

    function requestCaptionPicker() {
        const win = Workspace.activeWindow;
        if (captionPicker.keyboardMode || captionRequest.pending || movingWindow || !captionCandidate(win))
            return;
        captionRequest.win = win;
        captionRequest.pending = true;
        captionRequest.service = "org.kde.windowsmodern.KonsoleChrome.p" + win.pid;
        captionRequest.call();
    }

    function showCaptionPicker(win, reply) {
        if (captionPicker.keyboardMode || !captionCandidate(win) || movingWindow || !reply || reply.length !== 1 || !reply[0])
            return;
        let anchor;
        try {
            anchor = JSON.parse(String(reply[0]));
        } catch (error) {
            return;
        }
        const g = win.frameGeometry;
        if (!anchor || ![anchor.x, anchor.y, anchor.width, anchor.height,
                         anchor.windowWidth, anchor.windowHeight].every(Number.isFinite)
            || anchor.x < 0 || anchor.y < 0 || anchor.width < 20 || anchor.width > 100
            || anchor.height < 20 || anchor.height > 100
            || anchor.x + anchor.width > anchor.windowWidth
            || anchor.y + anchor.height > anchor.windowHeight
            || Math.abs(anchor.windowWidth - g.width) > 2
            || Math.abs(anchor.windowHeight - g.height) > 2)
            return;
        const rect = Qt.rect(win.clientGeometry.x + anchor.x, win.clientGeometry.y + anchor.y,
            anchor.width, anchor.height);
        const cursor = Workspace.cursorPos;
        if (cursor.x < rect.x - 2 || cursor.x > rect.x + rect.width + 2
            || cursor.y < rect.y - 2 || cursor.y > rect.y + rect.height + 2)
            return;
        const output = Workspace.screenAt(Qt.point(rect.x + rect.width / 2, rect.y + rect.height / 2));
        if (!output)
            return;
        hideSnapAssist();
        hideCaptionPicker();
        const screen = Workspace.clientArea(KWin.FullScreenArea, output, Workspace.currentDesktop);
        const area = Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop);
        if (captionPicker.showFor(screen, area, rect, win.minSize, win.maxSize)) {
            captionWindow = win;
            captionGeometry = Qt.rect(g.x, g.y, g.width, g.height);
        }
    }

    ShortcutHandler {
        name: "Windows Modern: Show Snap Layouts"
        text: typeof i18nd === "function"
            ? i18nd("plasma_applet_org.kde.windowsmodern.startmenu", "Windows Modern: Show Snap Layouts")
            : qsTr("Windows Modern: Show Snap Layouts")
        onActivated: root.showKeyboardPicker()
    }

    DBusCall {
        id: captionRequest
        property var win: null
        property bool pending: false
        path: "/KonsoleChrome"
        dbusInterface: "org.kde.windowsmodern.KonsoleChrome"
        method: "takeAnchor"
        onFinished: returnValue => {
            const requested = win;
            win = null;
            pending = false;
            root.showCaptionPicker(requested, returnValue);
        }
        onFailed: {
            win = null;
            pending = false;
        }
    }

    CaptionSnapPicker {
        id: captionPicker
        onDismissed: root.hideCaptionPicker()
        onCellChosen: (layout, cell) => {
            const win = root.captionWindow;
            const area = workArea;
            const frame = root.captionGeometry;
            const keyboard = keyboardMode;
            const valid = keyboard ? root.keyboardCandidate(win) : root.captionCandidate(win);
            root.hideCaptionPicker();
            if (!valid || !root.sameRect(frame, win.frameGeometry)
                || !Layouts.layouts[layout] || !Layouts.layouts[layout][cell])
                return;
            const output = Workspace.screenAt(Qt.point(area.x + area.width / 2, area.y + area.height / 2));
            if (!output || !root.sameRect(area, Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop)))
                return;
            const rect = Layouts.cellRect(area, Layouts.layouts[layout][cell]);
            if (!root.fitsWindow(win, rect))
                return;
            root.hideSnapAssist();
            if (keyboard && Workspace.activeWindow !== win) {
                if (Workspace.activeWindow && Workspace.activeWindow.normalWindow)
                    return;
                Workspace.activeWindow = win;
            }
            snapTimer.win = win;
            snapTimer.rect = rect;
            snapTimer.workArea = area;
            snapTimer.captionFrame = frame;
            snapTimer.keyboard = keyboard;
            snapTimer.layoutIndex = layout;
            snapTimer.cellIndex = cell;
            snapTimer.restart();
        }
    }

    Timer {
        interval: 90
        repeat: true
        running: captionPicker.visible
        onTriggered: {
            const win = root.captionWindow;
            if (!(captionPicker.keyboardMode ? root.keyboardCandidate(win) : root.captionCandidate(win))
                || !root.sameRect(root.captionGeometry, win.frameGeometry)
                || (!captionPicker.keyboardMode && !captionPicker.containsPointer(Workspace.cursorPos))) {
                root.hideCaptionPicker();
                return;
            }
            // A panel strut can change without a screen-added/removed signal.
            const area = captionPicker.workArea;
            const output = Workspace.screenAt(Qt.point(area.x + area.width / 2, area.y + area.height / 2));
            if (!output || !root.sameRect(area, Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop))) {
                root.hideCaptionPicker();
                return;
            }
            captionPicker.minimumWindowSize = win.minSize;
            captionPicker.maximumWindowSize = win.maxSize;
            if (!Layouts.hasFittingCell(area, win.minSize, win.maxSize))
                root.hideCaptionPicker();
        }
    }

    Timer {
        id: snapTimer
        property var win: null
        property var rect: null
        property var workArea: null
        property var captionFrame: null
        property bool keyboard: false
        property int layoutIndex: -1
        property int cellIndex: -1
        interval: 50
        onTriggered: {
            const window = win;
            const geometry = rect;
            const area = workArea;
            const frame = captionFrame;
            const fromKeyboard = keyboard;
            const chosenLayout = layoutIndex;
            const chosenCell = cellIndex;
            root.clearPendingSnap();
            if (!root.canSnap(window) || window !== Workspace.activeWindow
                || window.move || window.resize || !geometry || !area
                || !root.fitsWindow(window, geometry))
                return;
            // Both input paths must reject changed output/work-area geometry.
            // The caption path additionally requires the original frame.
            if (frame && ((!fromKeyboard && !root.captionCandidate(window)) || !root.sameRect(frame, window.frameGeometry)))
                return;
            const output = Workspace.screenAt(Qt.point(area.x + area.width / 2, area.y + area.height / 2));
            if (!output || !root.sameRect(area, Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop)))
                return;
            // Remove a native quick-tile request before explicit placement.
            if (window.tile && !window.tile.unmanage(window))
                return;
            if (typeof window.setMaximize === "function")
                window.setMaximize(false, false);
            window.frameGeometry = Qt.rect(geometry.x, geometry.y, geometry.width, geometry.height);
            root.startSnapAssist(window, area, chosenLayout, chosenCell, geometry);
        }
    }

    SnapAssistPicker {
        id: assistPicker
        onWindowChosen: win => root.chooseAssistWindow(win)
        onDismissed: root.hideSnapAssist()
    }

    Timer {
        interval: 150
        repeat: true
        running: assistPicker.visible
        onTriggered: {
            const output = Workspace.screenAt(Qt.point(
                root.assistWorkArea.x + root.assistWorkArea.width / 2,
                root.assistWorkArea.y + root.assistWorkArea.height / 2));
            if (!output || !root.sameRect(root.assistWorkArea,
                    Workspace.clientArea(KWin.MaximizeArea, output, Workspace.currentDesktop))) {
                root.hideSnapAssist();
                return;
            }
            for (let i = 0; i < root.assistSnappedEntries.length; ++i) {
                const entry = root.assistSnappedEntries[i];
                if (!root.canSnap(entry.win) || !root.presentOnCurrentDesktop(entry.win)
                    || !Layouts.sameCellGeometry(entry.win.frameGeometry, entry.rect, 8)) {
                    root.hideSnapAssist();
                    return;
                }
            }
        }
    }

    SnapBar {
        id: bar
        hovered: root.target
    }

    Component.onCompleted: {
        Workspace.windows.forEach(track);
    }

    Component.onDestruction: {
        untrack(null);
    }

    Connections {
        target: Workspace
        function onWindowAdded(win) {
            root.track(win);
        }
        function onWindowRemoved(win) {
            root.untrack(win);
            if (root.assistWindows().indexOf(win) >= 0)
                root.hideSnapAssist();
            else if (assistPicker.visible && assistPicker.candidates.indexOf(win) >= 0)
                root.advanceSnapAssist();
            if (root.captionWindow === win)
                root.hideCaptionPicker();
            if (captionRequest.win === win)
                captionRequest.win = null;
            if (root.movingWindow === win)
                root.cancelDrag();
            if (snapTimer.win === win)
                root.clearPendingSnap();
        }
        function onWindowActivated(win) {
            if (assistPicker.visible && win && win.normalWindow && root.assistWindows().indexOf(win) < 0)
                root.hideSnapAssist();
            if (root.movingWindow && root.movingWindow !== win)
                root.cancelDrag();
            if (snapTimer.win && snapTimer.win !== win)
                root.clearPendingSnap();
            if (root.captionWindow && root.captionWindow !== win
                && (!captionPicker.keyboardMode || (win && win.normalWindow)))
                root.hideCaptionPicker();
            if (captionRequest.win && captionRequest.win !== win)
                captionRequest.win = null;
        }
        function onCurrentDesktopChanged() {
            root.hideSnapAssist();
            root.clearPendingSnap();
            root.cancelDrag();
            root.hideCaptionPicker();
            captionRequest.win = null;
        }
        function onScreensChanged() {
            root.hideSnapAssist();
            root.hideCaptionPicker();
            captionRequest.win = null;
            root.cancelDrag();
            root.clearPendingSnap();
        }
    }
}
