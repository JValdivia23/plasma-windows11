// SPDX-License-Identifier: GPL-3.0-or-later
.pragma library

// Windows groups alphabetic views by the first visible letter. Accented
// Latin letters share their base section; numbers and symbols use #.
// Keep native-script headings for other alphabets (no guessed pinyin).
function sectionForName(name) {
    const value = String(name || "").trim();
    if (!value.length) return "#";
    const letter = Array.from(value)[0];
    const base = letter.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    if (/^[A-Za-z]$/.test(base)) return base.toUpperCase();
    if (letter.toLowerCase() !== letter.toUpperCase()) return letter.toUpperCase();
    if (/^[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]$/.test(letter)) return letter;
    return "#";
}

// Kicker's native group role uses ICU for Chinese pinyin (when available)
// and locale-aware grouping for Japanese/Korean. Keep that authoritative
// result rather than transliterating Han characters with an invented table.
function sectionForEntry(entry) {
    const nativeGroup = String(entry.group || "").trim();
    return nativeGroup ? sectionForName(nativeGroup) : sectionForName(entry.display || entry.name);
}

// A heading belongs to the first visual row in each section. Grid rows
// never borrow cells from another letter, even when the last row is short.
// The source row is preserved for activation and context menu actions.
function buildRows(entries, columns, alphabetical, descending = false) {
    columns = Math.max(1, Math.floor(columns));
    const groups = [];
    const byLabel = Object.create(null);
    for (const entry of entries) {
        const label = alphabetical ? sectionForEntry(entry) : "";
        let group = byLabel[label];
        if (!group) {
            group = { label: label, entries: [] };
            groups.push(group);
            byLabel[label] = group;
        }
        group.entries.push(entry);
    }
    // Kicker supplies locale-aware group labels, but the display-name
    // proxy can interleave Latin and localized names. Order the groups
    // independently, preserving the source-row order inside each group.
    if (alphabetical) {
        groups.sort((a, b) => {
            const order = a.label === "#" ? (b.label === "#" ? 0 : -1)
                : b.label === "#" ? 1 : a.label.localeCompare(b.label);
            return descending ? -order : order;
        });
    }
    const rows = [];
    for (const group of groups) {
        for (let offset = 0; offset < group.entries.length; offset += columns) {
            rows.push({
                heading: offset === 0 ? group.label : "",
                entries: group.entries.slice(offset, offset + columns)
            });
        }
    }
    return rows;
}

function locate(rows, sourceIndex) {
    for (let r = 0; r < rows.length; ++r) {
        const c = rows[r].entries.findIndex(entry => entry.index === sourceIndex);
        if (c >= 0) return {row: r, column: c};
    }
    return {row: -1, column: -1};
}

function verticalNeighbor(rows, sourceIndex, direction) {
    if (!rows.length) return -1;
    const pos = locate(rows, sourceIndex);
    if (pos.row < 0) return rows[0].entries[0].index;
    const row = Math.max(0, Math.min(rows.length - 1, pos.row + direction));
    return rows[row].entries[Math.min(pos.column, rows[row].entries.length - 1)].index;
}

function horizontalNeighbor(rows, sourceIndex, direction) {
    if (!rows.length) return -1;
    const pos = locate(rows, sourceIndex);
    if (pos.row < 0) return rows[0].entries[0].index;
    const entries = rows[pos.row].entries;
    const column = pos.column + direction;
    if (column >= 0 && column < entries.length) return entries[column].index;
    const row = pos.row + direction;
    if (row < 0 || row >= rows.length) return sourceIndex;
    const next = rows[row].entries;
    return next[direction < 0 ? next.length - 1 : 0].index;
}

// Keep index generation next to the existing locale-aware section model.
function letterIndex(rows) {
    const available = Object.create(null);
    for (const row of rows) {
        if (row.heading && row.entries.length && available[row.heading] === undefined)
            available[row.heading] = row.entries[0].index;
    }
    const standard = ["#"].concat("ABCDEFGHIJKLMNOPQRSTUVWXYZ".split(""));
    const extra = Object.keys(available).filter(label => standard.indexOf(label) === -1)
        .sort((a, b) => a.localeCompare(b));
    const result = [{label: "recent", icon: "clock-symbolic", available: false, sourceIndex: -1},
        {label: "&", available: false, sourceIndex: -1}];
    for (const label of standard) {
        const found = available[label] !== undefined;
        result.push({label: label, available: found, sourceIndex: found ? available[label] : -1});
    }
    result.push({label: "world", icon: "preferences-desktop-locale-symbolic", available: extra.length > 0,
        sourceIndex: extra.length ? available[extra[0]] : -1});
    for (const label of extra)
        result.push({label: label, available: true, sourceIndex: available[label]});
    return result;
}
