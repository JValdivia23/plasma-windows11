# Attribution and licenses

Project maintainer: Yohaku. Project-authored theme code is distributed under [GPL-3.0](LICENSE). Existing third-party copyright notices and per-file license identifiers continue to apply. The project license does not cover proprietary Microsoft assets.

## Retained code and theme resources

| Source | Retained scope and evidence |
| --- | --- |
| [KDE Plasma Workspace](https://invent.kde.org/plasma/plasma-workspace) and [Plasma Desktop](https://invent.kde.org/plasma/plasma-desktop) | Plasma applet backends, calendar, lock screen and shared Kicker code; see individual source headers and [UPSTREAM.md](docs/UPSTREAM.md). |
| [KDE libplasma / Breeze](https://invent.kde.org/plasma/libplasma) | Shared Plasma theme graphics, including `dragger.svg`, `media-delegate.svg` and `picker.svg`, also present in libplasma v6.0.0. See the source comparison in [UPSTREAM.md](docs/UPSTREAM.md#resource-provenance). |
| [Plasma Login Manager](https://invent.kde.org/plasma/plasma-login-manager) | Optional greeter submodule and patch; `third_party/plasma-login-manager`, `platform/plasma/login/patches/`. Not required for the standard user-session theme. |
| [KDE-Rounded-Corners](https://github.com/matinlotfali/KDE-Rounded-Corners), Matin Lotfaliei | Adapted KWin effect in `modules/windowmanager/roundedcorners/`; GPL-3.0-or-later headers retained. |
| [Win7 Show Desktop](https://github.com/Zren/plasma-applet-win7showdesktop), Chris Holland and KDE contributors | `modules/showdesktop/ui/main.qml` explicitly identifies the fork and copyright holders; GPL-2.0-or-later. |
| Jeysef / [KDE-Windows-Modern](https://github.com/Jeysef/KDE-Windows-Modern) | Predecessor implementation; source headers remain in `modules/startmenu/ui/`. Other retained theme and component files also match the predecessor. |
| [Fluent-kde](https://github.com/vinceliuice/Fluent-kde), Vince Liuice; KvAdapta, Tsu Jan | The configuration template in `platform/qt/kvantum/style/Windows-modern.kvconfig.in` explicitly credits both authors. The corresponding SVG template remains part of the renderer. |
| [Kvantum](https://github.com/tsujan/Kvantum), Tsu Jan | Engine dependency and version-specific reload patch in `platform/qt/kvantum/patches/`. The engine retains its own license. |

## Historical provenance

The predecessor's attribution records Win11OS-kde, OnzeMenuKDE and menu-11-next. Those names describe historical provenance, not separately installed themes or dependencies. Existing notices are retained where applicable.

- [Win11OS-kde](https://github.com/yeyushengfan258/Win11OS-kde): recorded in the predecessor's attribution. Some Plasma templates remain shared with that repository; the original authorship of those templates is not established. Matching Windows wallpapers are Microsoft assets, not evidence of dependence on this theme.
- [menu-11-next](https://github.com/Eisteed/menu-11-next): matching Start menu code sequences remain in the current implementation; shared KDE code and direct inheritance have not been fully distinguished. Retain the historical credit.
- [OnzeMenuKDE](https://github.com/adhec/OnzeMenuKDE): recorded as an ancestor by the predecessor. No identical tracked blobs or matching seven-line code blocks in the six corresponding Start menu files examined were found. This does not establish that every derivative fragment has been removed; the project is not listed as a current component.

The icon theme is generated from the Windows resource import. Native assets, inherited controls, shared KDE graphics and historical references are distinct categories. Identical files alone neither establish authorship nor prove a runtime dependency. See [resource provenance](docs/UPSTREAM.md#resource-provenance) and [native asset documentation](docs/NATIVE_ASSETS.md).

## Bundled Fonts & Microsoft Windows 11 26H2 Assets (`native-assets/`)

Runtime assets under `native-assets/` are separate artwork/font/audio data files aggregated alongside the GPL theme software:

- **Cascadia Code & Cascadia Mono** (`native-assets/core/fonts/Cascadia*.ttf`): Copyright © Microsoft Corporation, licensed under the **SIL Open Font License, Version 1.1 (OFL-1.1)** (<https://github.com/microsoft/cascadia-code/blob/main/LICENSE>).
- **Microsoft Windows 11 26H2 System Assets** (`Segoe UI`, `Segoe UI Variable`, `Consolas`, `Segoe Fluent Icons` / `Sysbatt` glyph SVGs, `.mun` & `WindowsApps` PNG icons, `Windows-Modern-26H2` cursors, Bloom & lock-screen wallpapers, `48 kHz` `.wav` system sounds, and `user.png` default portrait): Copyright © Microsoft Corporation. All rights reserved. Governed by the **Microsoft Windows Software License Terms (EULA)** rather than GPL-3.0; Microsoft's standard Windows EULA does not grant general public redistribution permission without Microsoft's authorization (see [docs/NATIVE_ASSETS.md](docs/NATIVE_ASSETS.md) and [docs/RELEASE.md](docs/RELEASE.md)).
