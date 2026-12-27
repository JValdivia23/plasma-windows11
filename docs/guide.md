# Plasma Windows 11 guide

🌐 **English** · [Español](guia.md)

[Overview and video](../README.md) · [Install](#install) · [Shortcuts](#using-the-desktop) · [Files](#preview-and-select-files-in-nautilus) · [System tray](#compact-system-tray) · [Power](#power-and-battery) · [Restore your desktop](#restore-your-desktop)

Plasma Windows 11 is a desktop profile for **CachyOS or Arch Linux with KDE Plasma 6.8 and Wayland**. It was tested on a Surface Go 3 LTE with Plasma 6.8.4, Qt 6.12.1, and Nautilus 51.2. It uses KDE’s panel, task manager, system tray, clock, and session dialog. The installer adds Start and Task View to your user account.

## Switch between light and dark modes

New installations of `base`, `surface-go3`, and `huawei-d14` start with **Windows 11 Dark** and the dark **Bloom** wallpaper. When you switch to **Windows 11 Light**, Plasma automatically uses the light version of the same wallpaper.

1. Press **Win+I** and open **Quick Settings**.
2. Choose **Windows 11 Light** or **Windows 11 Dark** and click **Apply**. KDE also offers **Automatic** to switch modes on its day and night schedule. The installer preserves your existing automatic switching preference.
3. You can also open **Global Theme** from this page. Select either preview and apply **Appearance settings**. Leave **Desktop and window layout** unchecked. Choosing the Breeze layout that Plasma offers can replace your custom taskbar.

The global theme coordinates colors, icons, Aurorae window decorations, the panel, Start, and apps that follow the desktop color preference. Changing only **Colors** can leave window frames in the other mode. In **Wallpaper**, choose **Windows 11 Bloom** or **Windows Modern Sky** and leave **Switch dynamic wallpapers** set to **Based on whether the Plasma style is light or dark**.

## Using the desktop

| Keys | Action |
|---|---|
| `Win`, then type | Search in Start. Try “File Explorer”, “Settings”, “Snipping Tool”, “Notepad”, or “Task Manager”. |
| `Win`, then type `wor`, `exc`, or `powerp` | Find WordCraft, GridCraft, or DeckCraft. If the app is missing, you’ll see an option to install it through ArtCraft Launcher. |
| `Win+C` · `Win+V` | Copy · paste with [xremap](#copy-and-paste-with-xremap), enabled by default. |
| `Win+E` · `Win+1` · `Win+2` | Open Nautilus · activate Files · activate the default browser. |
| `Win+3` | Open Store (Shelly) if it’s integrated and you’ve kept Plasma’s number shortcuts. |
| `Win+I` · `Win+R` · `Win+S` | Open System Settings · run a command in KRunner · search with KRunner. |
| `Win+Tab` · `Alt+Tab` | Open Overview · switch windows. |
| `Win+←/→` · `Win+Z` | Snap to one side · choose a window layout. |
| `Win+↑` · `Win+↓` | Maximize · restore, then minimize. If the window takes up half the screen, use the arrows to snap it to a corner. |
| `Win+Shift+↓` | Restore the window. |
| `Win+Shift+S` · `Win+Shift+R` | Select a region to copy · record a region with Spectacle. |
| `Ctrl+Shift+Esc` | Open the Processes page in Plasma System Monitor. |
| `Alt+F4` | Close the active window using the app’s usual behavior. |
| `Win+D`, then `Alt+F4` | Open KDE’s power and session menu from the desktop. Press `Esc` to cancel. |
| `Ctrl+Alt+Del` | Open KDE’s session options if you’ve kept the default shortcuts. |

KDE calls the `Win` key `Meta`. It’s also known as `Super`. To pin or unpin an app, use its context menu in Start or on the taskbar. Click the far right of the taskbar to show the desktop. The profile keeps the native shortcuts for locking the screen, switching display outputs, and changing desktops.

### Copy and paste with xremap

All three profiles enable `Win+C` and `Win+V` by default on physical keyboards. The first upgrade from an older release also enables them: those releases stored the same state for skipping xremap and explicitly disabling it. To keep KDE’s shortcuts, add `--no-xremap` to both commands. This release remembers your choice. Use `--xremap` to turn the shortcuts back on.

```sh
./install.sh --profile base --dry-run
./install.sh --profile base --install-deps
./verify.sh
```

**Paste a screenshot.** Press `Win+Shift+S`, select a region, and return to Konsole. Press and release `Win+V`. The image stays on the clipboard.

- **Local shell** (Bash, Zsh, Fish, Dash, Ksh, Nushell, or `sh`): the terminal receives the path to a private copy without pressing Enter. Supported formats are PNG, JPEG, WebP, and GIF up to 64 MiB. Files in `$XDG_RUNTIME_DIR/plasma-w11-paste/` have mode `0600` and disappear when the service stops. Copy them elsewhere before logging out if you need to keep them.
- **Codex, Claude Code, and OpenCode:** the client receives `Ctrl+V` to attach the image directly. The client must support this shortcut on Linux. You decide when to send the message.
- **Text and files:** these take priority and use the terminal’s normal paste shortcut, `Ctrl+Shift+V`.

Konsole reports the foreground process of the active tab. Other terminals need a single identifiable foreground process group. Image paste is skipped for unknown programs, ambiguous sessions, focus changes, SSH, and tmux. Embedded terminals follow their editor’s shortcuts.

**You can still press `Ctrl+C` to interrupt a process.** When you press `Win+C`, xremap avoids sending `Ctrl+C` even if it doesn’t recognize the app. The [rules](../desktop/xremap/clipboard.toml) use the active window’s class as reported by KWin (`resourceClass`). Only these two exact key combinations are remapped:

| Active window | `Win+C` sends | `Win+V` sends |
|---|---|---|
| Konsole, Yakuake, Ghostty, and recognized VTE terminals such as GNOME Terminal, GNOME Console, Ptyxis, and Tilix | `Ctrl+Insert` | Paste based on clipboard contents and foreground program |
| kitty, Alacritty, WezTerm, and foot | `Ctrl+Shift+C` | Paste based on clipboard contents and foreground program |
| Nautilus, editors, browsers, and other windows with a class | `Ctrl+Insert` | `Ctrl+V` |
| No window class or no connection to the Plasma bridge | `Win+C` | `Win+V` |

`Ctrl+Insert` is an alternate copy shortcut in KDE and Nautilus. Some apps only support `Ctrl+C`. KWin identifies the whole window, so a terminal embedded in an editor or browser receives that window’s shortcuts. If you’ve customized your terminal shortcuts, check that `Ctrl+Shift+C` is bound to Copy before using it with important processes.

With xremap enabled, the installer removes only `Win+V` from Klipper’s clipboard history shortcuts. Open the history from **System Tray → Clipboard**. To disable the integration, run `./install.sh --profile base --no-xremap` with your profile and options. Klipper gets `Win+V` back if it previously owned it and the shortcut is still free. Changing only xremap keeps the panel and favorites intact.

**Installation and permissions.** You need systemd, `acl`, and an xremap build with the KDE and Socket modules. The installer checks `/usr/bin/xremap` if present. Otherwise, `--install-deps` downloads [xremap full 0.15.21](https://github.com/xremap/xremap/releases/tag/v0.15.21) for `x86_64` or `aarch64`, verifies the ZIP size and the SHA-256 checksums of both the ZIP and the executable, and installs the binary in `/usr/local/lib/plasma-w11-xremap-0.15.21`. Your personal xremap configuration stays intact. The installer stops if another instance is running or a shortcut conflicts.

- Installing or removing `plasma-w11-xremap.service` requires `sudo`. The service reads physical keyboards and sends events through `/dev/uinput`. It starts with the selected account’s systemd user manager, even when you log in at a text console. It supports one account per machine. The service’s temporary account gets access to the `input` group and temporary permission to use `/dev/uinput`. Your account’s group memberships stay the same.
- `plasma-w11-xremap-bridge.service` starts under your account in Plasma Wayland and reports the active window through a restricted local socket. Both processes disable window logging and command execution from rules. The service uses `/etc/plasma-w11-xremap.toml`.
- `plasma-w11-terminal-paste.service` uses `python-pywayland`, `plasma-wayland-protocols`, `pkgconf`, and `wl-clipboard`. The profile reserves `Ctrl+Alt+Shift+Insert` to signal a terminal paste to KWin. This user service checks the clipboard on paste and confirms focus before sending keys. The keyboard service never receives clipboard contents.

**Test with a physical keyboard in Plasma.** Copy and paste a short piece of text in KWrite. In Konsole, run `sleep 60`, select some visible text, and press `Win+C`. Repeat without a selection. The process should keep running both times. Press the physical `Ctrl+C` keys to stop it. Check that `Win+V` pastes the text, releasing `Win` after copying or pasting leaves Start closed, and pressing `Win` alone still opens Start. Repeat after logging back in. To troubleshoot, check `systemctl status plasma-w11-xremap.service` and `systemctl --user status plasma-w11-xremap-bridge.service`.

Restarting the keyboard service during a session recreates the socket directory. Run `systemctl --user restart plasma-w11-xremap-bridge.service` to reconnect the bridge.

### Preview and select files in Nautilus

Press `Win+E` to open **Files** (Nautilus). Select a file and press `Space` to preview it with [GNOME Sushi](https://gitlab.gnome.org/GNOME/sushi). Use `←` and `→` in grid view or `↑` and `↓` in list view to move to another file. Press `Space` or `Esc` to close the preview. If you select multiple files, Sushi shows the first one. When you’re typing a name or path, the space bar inserts a space.

**Word, Excel, and PowerPoint.** Previews show the last saved version of the local file. Scroll or use the buttons next to the page counter to change pages. The viewer’s Open button and a double-click in Files both open the original in its default app. If a file type has no association, choose an editor from **Open With**.

| Files | Converter | Preview |
|---|---|---|
| `.docx`, `.doc` | `wordcraft-cli` | Document pages. |
| `.xlsx`, `.xls` | `gridcraft-cli` | Visible worksheets in print order. A sheet can span several pages. |
| `.pptx`, `.ppt` | `deckcraft-cli` | One static page per slide. |

| In list or grid view | Action |
|---|---|
| `Ctrl+A` | Select all in both English and Spanish. |
| `Ctrl+click` | Add or remove one file without changing the rest of the selection. |
| `Shift+click` or `Shift+Arrow` | Select a range from the starting point. |
| `Shift+Home` or `Shift+End` | Extend the selection to the first or last item. |
| `Ctrl+Arrow` | Move focus between files without changing the selection. |
| `Ctrl+Space` | Select or deselect the focused file. |
| `Ctrl+Shift+click` or `Ctrl+Shift+Arrow` | Extend a range from a selected file while keeping other groups selected. |
| `Ctrl+Shift+A` · `Ctrl+Shift+I` | Clear the selection · invert it. |

**Example:** To select the first and third files, click the first file, hold `Ctrl`, press `→` twice in grid view, and press `Space` before releasing `Ctrl`. Press `Ctrl+Space` again to deselect just the third file.

All three profiles include `sushi` with `--install-deps`. If you already use Nautilus, you can add just the viewer with `sudo pacman -S --needed sushi`. If Files was open and `Space` doesn’t respond, wait for transfers to finish and reopen the app. Nautilus and GTK handle selection shortcuts. `./verify.sh` checks the Sushi interface without opening documents and warns if KDE has reserved any of the shortcuts it checks.

The Sushi plugin keeps its original path, `~/.local/share/sushi/plugins-1/plasma-w11-wordcraft.js`, so you can update or restore the previous viewer. At startup, it checks for `bwrap`, `prlimit`, and each converter in `/usr/bin`. If a tool is missing, Sushi keeps its usual viewers for the affected formats. `./verify.sh` lists the available converters. If you’ve just installed one or updated the plugin, close the preview and wait about 15 seconds for Sushi to reload its viewers.

Each converter runs inside Bubblewrap with networking disabled and read-only access to the document. Sushi displays an unnamed temporary PDF and releases it when you close the preview or switch files. Conversion has a 15-second time limit. Protected, damaged, or very large files may fail to preview. Available fonts and complex elements can affect the layout. Charts and some formatting may be missing from `.xls` files. All six formats work without LibreOffice.

Tests covered text files, PDFs, PNG images, and all six office formats with Nautilus 51.2, Sushi 51.3, and the ArtCraft packages listed below. Samples included a workbook with two visible sheets and one hidden sheet, and presentations with eight slides. Support for other formats depends on the available codecs and viewers.

### Compact system tray

From left to right: **arrow, Wi-Fi network, volume, battery, time and date, Show Desktop**. Plasma displays the indicators available on your device. KDE’s camera, microphone, and screen-sharing indicators may appear temporarily next to the arrow.

Click the arrow to open **Status and Notifications**:

- **At the top**, you’ll find Notifications, Input Method, Weather, Disks & Devices, Display Configuration, and KDE Connect when available.
- **Below the divider**, **More controls and apps** includes Bluetooth, Brightness and Color, Clipboard, and app icons such as ArtCraft Launcher and Cachy-Update. New apps that use the system tray appear here.

To close the popup, click outside it, press `Esc`, or click the arrow again. To leave it open when switching windows, click the **Keep Open** pin. The compact tray starts unpinned, including on the first update from an older version. Later updates respect your choice.

Tap or click a control to open it. Press and hold or right-click to see its actions. You can also use the arrow keys and `Enter`. Both sections scroll together. The list adapts to the components you have enabled.

If the profile is already installed, preview the update with `./tray.sh --dry-run` and apply it in your current session with `./tray.sh`. Run `./tray.sh --stock` to restore Plasma’s layout, visibility preferences, and previous pin setting. Profile updates preserve your choice of tray. You can manage the expanded battery indicator separately.

The per-user component `org.plasmaw11.tray` arranges the views and reuses the native tray’s controls, menus, and colors. It relies on the internal structure of horizontal panels in Plasma 6.8. If that structure changes and the component can’t recognize the views, it keeps KDE’s layout. Check the result with `./verify.sh` after updating Plasma.

### Natural scrolling

In all three profiles, content follows your fingers when you swipe with two fingers on the touchpad. KDE stores **NaturalScroll** as the touchpad default. The installer enables it on supported devices where it was off, using the device type reported by KWin and each touchpad’s stable identifier. Mouse wheel, touchscreen, and scroll speed settings stay the same.

`./verify.sh` checks both the saved setting and the one KWin applies. If the direction reverses, connect the touchpad and rerun the installation command with the same profile and options. If only scrolling changed, the installer fixes it in the current session and leaves the Plasma panel and favorites intact. On the Surface, the device is called **Microsoft Surface Keyboard Touchpad**.

### App store

All three profiles use [Shelly](https://www.seafoam-labs.org/shelly-alpm/) as **Store** if it’s installed or available in your `pacman` repositories. The blue Windows 11 shopping bag appears in Start and as the third pin on the taskbar, after Nautilus and the browser. Search for `Shelly`, `Tienda`, `Store`, or `Microsoft Store`. **Software Center** in the Start context menu also opens Shelly.

The store offers Linux software. A local customization of the package’s `com.shellyorg.shelly.desktop` launcher works with both PlasmaW11 variants and preserves the launcher’s actions and links. If `~/.config/shelly/settings.json` doesn’t exist yet, the profile suggests the recommendations page, package grid, and system color mode on supported versions. It respects existing preferences, security prompts, and package sources. The profile doesn’t enable the AUR or Flatpak.

Shelly replaces Discover in the profile’s favorites. CachyOS Package Installer and Discover stay available if already installed. To require Shelly, add `--shelly` to the installation command. To skip or remove the integration, run the installer with your profile and `--no-shelly`. The taskbar returns to two pins, and Discover returns to Start if available. The Shelly package stays installed. Running the installer again without either option restores automatic detection.

### ArtCraft and office apps

All three profiles include **ArtCraft Launcher**, **WordCraft**, **GridCraft**, and **DeckCraft**. Only the launcher is pinned to the first row of Start. Use it to browse the catalog and manage apps and updates. The profile installer checks each app separately and preserves existing installations, including local shortcuts created by ArtCraft.

| `./install.sh` option | Result |
|---|---|
| No ArtCraft options | Installs the launcher and any of the three editors that are missing. This also applies when upgrading profiles that predate this option. |
| `--no-artcraft-apps` | Installs only the launcher and remembers this choice on subsequent runs. |
| `--artcraft-apps` | Requests all three editors again after a minimal installation. |
| `--no-artcraft-launcher` | Skips the entire suite and removes the suggestions and pin added by the profile. |

Use your chosen option with both `--dry-run` and `--install-deps`. All of these options leave installed apps in place. If you want only some of the editors, use `--no-artcraft-apps` and select the ones you need in the launcher.

Search for an editor in **Start → All** or **KRunner** (`Win+S`). If it’s missing, search suggestions offer to open the catalog:

| Search | If the app is missing | Icon | Use |
|---|---|---|---|
| `wor` → Word | Install WordCraft | Blue W | Documents |
| `exc` → Excel | Install GridCraft | Green X | Spreadsheets |
| `powerp` → PowerPoint | Install DeckCraft | Orange P | Presentations |

Suggestions start after three letters. For `pow`, `powe`, and `power`, power controls take priority. Once you type `powerp` or `power p`, Start prioritizes DeckCraft, even if you stop at `powerpoin`. Software center results such as LibreOffice stay available. KRunner keeps the order of its favorite plugins.

Select the suggestion to open **ArtCraft Launcher**. In the catalog, press `Ctrl+K`, search for the name shown in the result, and click **Install** if you want the app. Searching or selecting a result alone won’t install anything. The suggestion disappears once you install the app and returns if you remove it.

The KRunner plugin starts on demand when you type the beginning of one of the three names. It also recognizes the `Microsoft` prefix and `Power Point` with a space. Suggestions disappear if you continue with another word, a phrase, or a filename such as `excel.xlsx`. The plugin checks user and system launchers in local XDG paths without accessing the network. It exits after 20 seconds of inactivity. The **Apps** filter in Start shows installed apps only.

The icons appear in Start and on the taskbar when you open or pin each app. The app IDs are `ai.storyteller.wordcraft`, `ai.storyteller.gridcraft`, and `ai.storyteller.deckcraft`. Plasma recognizes new installations without rerunning the profile. App names, file associations, executables, and the internal ArtCraft catalog stay intact. The profile creates shortcuts only for installed apps. To see the original icons, switch **Icons** to **Breeze** in System Settings.

The native Arch packages include `Word`, `Excel`, and `PowerPoint` as KDE search terms. The Windows Modern Start menu also recognizes partial names in local AppImage shortcuts created by ArtCraft. If an AppImage lacks those keywords in Kickoff or KRunner, search by the app’s own name.

**Packages and downloads.** If the launcher is missing, the installer checks your configured repositories first. For missing apps and, if needed, the launcher, `--install-deps` downloads the official packages for `x86_64` or `aarch64`: [ArtCraft Launcher 0.21.2](https://github.com/storytold/craft-launcher/releases/tag/v0.21.2), [WordCraft 0.22.0](https://github.com/storytold/wordcraft/releases/tag/v0.22.0), [GridCraft 0.20.0](https://github.com/storytold/gridcraft/releases/tag/v0.20.0), and [DeckCraft 0.20.0](https://github.com/storytold/deckcraft/releases/tag/v0.20.0). Together, the four packages total about 271 MB on `x86_64` or 263 MB on `aarch64`.

The installer checks the size and SHA-256 checksum of each download against the values in `src/artcraft.py`. Only then does it ask you to confirm the batch installation with `sudo pacman -U --needed`. It respects the `pacman` signature policy. The profile adds no repositories and never forces a version change. If it finds executables without a valid launcher, it stops so you can review the installation.

### Google Meet on the MateBook

The `huawei-d14` profile enables `meetWindow`. In Google Chrome, join a meeting, choose **Share → Window**, and confirm the window in the Chrome and KDE pickers. KWin brings the selected window to the front and keeps the call visible on the right. If Chrome opens a picture-in-picture window, KWin positions it there. Otherwise KWin shrinks the meeting window and restores its size and stacking order when you stop sharing or switch tabs.

Automatic focus requires Chrome’s **window** sharing notification in English or Spanish, a single active KWin capture, and an identifiable target. If several windows remain plausible, select the window manually. Tab and full-screen sharing do not trigger this automation. Tested with Chrome 159, Plasma 6.8.4 on Wayland, and Gwenview.

`./install.sh --profile huawei-d14 --install-deps` includes `pipewire` and preserves pinned Chrome profile shortcuts. Install Chrome separately. The `org.local.MeetWindow` user service queries `pw-dump` on demand and returns only the application ID to KWin. It does not log titles or meeting content. `./verify.sh` checks the files, the active and persistent `meet-window` script, and the D-Bus response without starting a presentation.

The installer recognizes an existing standalone installation when all four files match. It takes a snapshot before adopting them. A different or incomplete installation requires manual review. [Restoring](#restore-your-desktop) a Meet-only update recovers the previous files and the `meet-windowEnabled` key while preserving other KWin settings and favorites.

### Power and battery

All three profiles (`base`, `surface-go3`, and `huawei-d14`) include the expanded battery indicator. The installer enables it automatically on laptops with an internal battery, PowerDevil 6.8, UPower, and the KDE battery indicator active. Devices without an internal battery keep the KDE indicator.

Click the battery icon in the system tray to open **Power & Battery**. You keep KDE’s power profiles, battery percentage, remaining runtime or charging time, notifications, and controls for screen locking and sleep. Labels and tooltips follow Plasma’s language. Numbers follow the regional format, for example `2.3 W` in Mexico and `2,3 W` in Spain. If you change the language in KDE, log back in to apply it. The translation is included.

| English | Spanish | Reading |
|---|---|---|
| **Battery Size** | **Capacidad** | Usable energy at full charge, in Wh. UPower adds up the internal batteries. |
| **Battery Health** | **Estado de salud de la batería** | Each battery’s current full capacity as a percentage of its original design capacity. |
| **Discharging** / **Charging** | **Descargando** / **Cargando** | Power flowing out of or into the batteries, in W. If charging stops, KDE shows the status next to the percentage. |
| **Idle Power** | **En reposo** | Average power draw during the most recent idle or locked period while the device was awake and unplugged. The widget calculates it when you return or the device starts to suspend, using two readings at least a minute apart. |
| **Deep Sleep** | **Consumo en suspensión** | Average power draw in W during the last qualifying suspend period, including `s2idle`. Hover to see energy used in Wh and the duration. |
| **Standby** | **Autonomía en espera** | Estimated time the device can stay suspended, based on the remaining charge and the **Deep Sleep** reading. |

**Deep Sleep** and **Standby** require at least five minutes of suspend time on battery power, with valid readings before and after. Closing the lid counts if the device suspends. The name “Deep Sleep” follows Omarchy terminology. It includes `s2idle` and makes no claim about the processor’s sleep state. The widget uses logind suspend and resume signals and UPower readings, which can lag by a few seconds.

Average power draw equals energy lost (Wh) divided by elapsed time (hours). Estimated standby time equals remaining energy divided by the measured power draw during sleep. A dash (**—**) indicates missing data. Each new valid sample replaces the previous one. Samples expire after seven days or when full charge capacity changes.

The `org.plasmaw11.battery` indicator preserves your tray visibility and percentage preferences. UPower, logind, and screen lock signals update the readings. The indicator never requests a suspend, screen lock, or wake-up alarm.

To update **only the battery indicator** on a profile that already includes the global themes, run `./battery.sh --dry-run`, `./battery.sh`, and `./verify.sh`. To restore KDE’s indicator while keeping the rest of your desktop, run `./battery.sh --stock`. The expanded indicator’s files stay installed but inactive. Run `./battery.sh` to enable it again. When you disable an indicator, Plasma deletes its samples. The backup retains the previous configuration.

## Install

Use the account of the person who will use the device, in their unlocked graphical session. You need a single Plasma panel with Kickoff, Icons-only Task Manager, System Tray, and Digital Clock, plus standard XDG paths, a default browser, and an initialized KDE profile. The installer stops if it detects multiple panels, a Plasma version outside the 6.8 series, symlinks in destination paths, or keyboard shortcuts that conflict with the profile.

Arch requirements: `plasma-desktop`, `plasma-workspace`, `kwin`, `aurorae`, `breeze-icons`, `plasma5support`, `kglobalacceld`, `qt6-tools` (`qdbus6`), `kconfig`, `kservice`, `python`, `python-gobject`, `gdk-pixbuf2`, `librsvg`, `glib2`, `xdg-utils`, `xdg-user-dirs`, `spectacle`, `plasma-systemmonitor`, a `systemd` user manager, and `procps-ng`. Check package compatibility first. The installer displays messages in Spanish and doesn’t upgrade the system.

```sh
cd ~/Projects/plasma-windows11
./install.sh --profile surface-go3 --dry-run
./install.sh --profile surface-go3 --install-deps
./verify.sh
```

`--dry-run` checks the session, panel, and shortcuts without writing the profile or downloading files. If packages are missing, it lists them and stops. `--install-deps` requests `sudo` for missing packages: `nautilus`, `gvfs-smb`, `sushi`, the [ArtCraft suite](#artcraft-and-office-apps), `bubblewrap` and `util-linux` for office previews, and `shelly` where applicable. It uses `pacman -S --needed` for configured repositories. The [keyboard dependencies](#copy-and-paste-with-xremap) are included by default; `--no-xremap` skips them. The installer never builds AUR packages. If Shelly is absent from both the system and those repositories, automatic detection keeps Discover in Start when available. Run the scripts without `sudo`.

**Wallpapers.** Bloom is the default on a new installation. The installer downloads Microsoft’s light and dark variants (3840 × 2400, about 3 MB total) from [this revision](https://github.com/YohakuSama/Windows-11-KDE-Theme/tree/7346ccb71523d27f2166623589d8a82e250d5c6b/native-assets/core/wallpapers/Windows-modern) for local use. It verifies both SHA-256 checksums before changing your desktop and reuses verified copies on subsequent runs. It generates previews locally from the wallpaper and icons without capturing your desktop.

- `--wallpaper sky` selects the bundled Sky wallpapers and skips the Bloom download.
- `--bloom-dir /path/to/folder` uses local copies of the original images named `light.jpg` and `dark.jpg`.
- If you already use Sky, updates keep it. To switch to Bloom, add `--wallpaper bloom` to both installation commands. You can combine it with `--bloom-dir`.

| Profile | Taskbar | Details |
|---|---:|---|
| `base` | 46 logical px | Common settings and the installed apps it detects. |
| `surface-go3` | 48 px | Adds Surface Camera if present, checks the on-screen keyboard, and preserves touch settings. |
| `huawei-d14` | 44 px | Tested on the MateBook D14 with CachyOS and Plasma 6.8.4. |

For the MateBook, copy the project directory and replace `surface-go3` with `huawei-d14` in both commands. Leave configuration files, backups, drivers, and display IDs on their original machine.

### Options and maintenance

- Repeating the command with the same files and profile checks the current state and avoids duplicate panels, widgets, and backups. When only the installer defaults change, a successful check preserves your desktop and latest backup. `--reapply` reapplies managed settings and respects KDE’s current light or dark mode. Omitting `--wallpaper` keeps the wallpaper selected during the last installation.
- The two packages in `~/.local/share/plasma/look-and-feel/` are `org.plasmaw11.light.desktop` and `org.plasmaw11.dark.desktop`. You can also activate them with `plasma-apply-lookandfeel -a org.plasmaw11.dark.desktop` or its light equivalent. KDE System Settings uses the same previews and wallpapers. Both variants share components, so avoid removing a theme together with its dependencies from the gallery.
- Plasma 6.8 can re-enable the Breeze splash screen when you switch global themes. If you had disabled it, the profile adds `plasma-w11-ksplash.path` to your graphical session. When either variant is applied with `Theme=None`, a one-shot task keeps `Engine=none` without a dedicated background process. If you later prefer a different splash screen, select it in **Splash Screen** and rerun the installer to use it in both variants.
- `./install.sh --profile surface-go3 --native` uses Kickoff with the profile’s panel and shortcuts. Run the installer without `--native` to return to the Windows Modern Start menu.
- Start categories can take a few seconds to load the first time. QML changes to a component that’s already loaded appear the next time you log in to Plasma. The installer never logs you out, shuts down, or restarts the device.
- Local app entries keep the system actions and add English and Spanish search terms. Only Shelly’s display name changes. After updating these apps, rerun the installer to pick up changes to their `.desktop` files. Review any manual edits first.
- Dolphin stays available. `inode/directory`, the `org.freedesktop.FileManager1` D-Bus service, locations in Start, and the first taskbar pin point to Nautilus. Apps with an embedded file browser or direct calls to another program can open their own dialogs.
- GTK/libadwaita apps and some other programs draw their own window controls. The profile preserves your language, installed fonts, keyboard layout, display settings, network, drivers, boot configuration, and login settings. Plasma modules remain available in the system tray.

## Remote support

Unattended access allows someone to read and change the user's files, use their terminal and control their desktop. Agree on permissions and revocation first. The local screen remains visible. The computer must be powered on, online and awake. SSH is available after boot with networking; desktop sharing requires a logged-in Plasma session and access to KDE Wallet. Sleep and screen locking stay unchanged.

1. Use a personal Tailscale network with two-factor authentication. Connect both devices with the same account. Limit network grants to the support client and TCP 2222 on the destination. Avoid sharing devices and check both device expiration dates in the admin console. Leave the **Tailscale SSH** server off: this module uses OpenSSH with an additional key. Leave router ports closed.
2. Install `tailscale openssh freerdp` on the Linux client and `tailscale openssh krdp` on the Plasma 6.8 Wayland machine. Enable `tailscaled.service` at boot. For a new network, run `sudo tailscale up --accept-dns=false --accept-routes=false --shields-up` on both devices. Sign in through your browser. Keep incoming connections blocked during pairing and review other services.
3. On the client generate a **new** key with `ssh-keygen -t ed25519 -a 64 -f ~/.ssh/support_ed25519` and choose a passphrase. Transfer **only** the `.pub` file to the Plasma host using a trusted channel. Compare the `ssh-keygen -lf` fingerprint on both ends. Keep pairing files, addresses and credentials out of the repository.
4. In a local Plasma session with no other SSH or KRDP servers, substitute your support computer's exact Tailscale hostname for `CLIENT`. These commands install a systemd socket and a loopback restriction for KRDP, using `sudo` for system files.

```sh
./remote.sh --peer CLIENT --key /path/to/support_ed25519.pub --dry-run
./remote.sh --peer CLIENT --key /path/to/support_ed25519.pub
```

5. Only after confirming the loopback restriction, open **System Settings → Security & Privacy → Remote Desktop**. Create a `soporte` user with a separate password, retain KDE's generated certificate, disable system password login and exclusive mode. Enable the server and autostart. Confirm the sharing permission if prompted by KDE. Once you have verified the restrictive policy from step 1, run `sudo tailscale set --shields-up=false` on the Plasma host only and check `./remote.sh --check`.
6. Configure an SSH alias before general rules on the client. Substitute the Tailscale IPv4 address of the Plasma host and the Linux login for `PRIVATE_IP` and `USER`. Check the host fingerprint with `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the Plasma host's local screen. Use `ssh -o StrictHostKeyChecking=ask help-pc` once and accept only an exact match.

```sshconfig
Host help-pc
    HostName PRIVATE_IP
    User USER
    Port 2222
    IdentityFile ~/.ssh/support_ed25519
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    PasswordAuthentication no
    ForwardAgent no
```

Use `ssh help-pc`, `sftp help-pc` or, from a copy of the project on the client, `./remote.sh --desktop help-pc`. Enter the `soporte` password in the terminal. For a different name, use `--rdp-user NAME`. The viewer checks the KDE certificate through SSH and closes the tunnel on exit. Clipboard and disk sharing are disabled. Also test from a different network and after logging back in. Check `tailscale status`, `./remote.sh --check` and KDE Wallet if necessary. Review and repeat pairing if either Tailscale address changes.

**Revoke.** Run `sudo tailscale down` on the Plasma host to disconnect. Remove lost clients in the Tailscale admin console. Close existing sessions, then run `./remote.sh --stock --dry-run` and `./remote.sh --stock` locally. This disables KRDP and removes the dedicated SSH configuration, the authorized public key and the KRDP loopback restriction. Delete the support user in KDE if no longer needed. Enabling KRDP again without the module can expose it on other interfaces. Packages, Tailscale and SSH host keys remain. This module is managed separately from `./uninstall.sh`.

## Files icons

With the `PlasmaW11` theme active, install `nautilus-python` and run `./icons.sh` in your session. This uses the theme's SVGs for Word, Excel and PowerPoint files. The extension adds color to bookmarks, personal folders, Trash and internal disks, preserving missing-bookmark warnings, eject buttons, associations, thumbnails and Space previews.

**Optional local import.** If you have permission, you can use icons from your own Windows 11 installation. This step requires `python-pefile` and `python-pillow`. With Windows already mounted read-only, substitute your Windows root for `/mnt/Windows`:

```sh
./icons.sh --windows /mnt/Windows --dry-run
./icons.sh --windows /mnt/Windows
./icons.sh --check
```

The importer reads resources from `Windows/SystemResources`, Office16 and Google Drive for desktop without running Windows programs. Resource IDs were checked on the MateBook and may differ in other versions. Missing editors fall back to their ArtCraft icons. When available, the Drive logo is used for `~/Google Drive`. Supported formats are DOC, DOCX, DOCM, XLS, XLSX, XLSM, PPT, PPTX and PPTM. Files with their own thumbnails can display those in place of icons.

PNGs stay in `~/.local/share/plasma-w11-icons/`. The extension `~/.local/share/nautilus-python/extensions/plasma-w11-icons.py` enables them only inside Nautilus. The repository distributes no Windows, Office or Drive resources. You can unmount Windows after import. `./icons.sh` updates the extension while keeping imported icons. `./icons.sh --check` verifies installed files; `./icons.sh --stock` removes the module and stops if it detects local edits.

Finish transfers before quitting Files with `nautilus -q`. Reopen it with `Win+E`. Check the sidebar and both views after Nautilus upgrades: the sidebar uses internal widgets from version 51. `python3 -B tests/icons_gtk.py` tests icon lookup and simulated rows with GTK 4.

## File chooser

A Save As dialog hidden behind a document can make the application appear frozen. This module brings the pending file chooser or its overwrite confirmation to the front when you return to the application. You can switch to other applications as usual. You decide whether to save, overwrite, or cancel.

**MateBook D14.** `./install.sh --profile huawei-d14 --install-deps` enables `fileDialogs` and includes `xdg-desktop-portal` and `xdg-desktop-portal-kde`. `./verify.sh` checks the files, user service, automatic startup, and KWin script without opening documents.

If all four files of a standalone installation match, the profile takes a snapshot and leaves the running service in place. A partial or modified installation requires review. Switching profiles removes the managed integration. [Restoring](#restore-your-desktop) a file chooser update recovers the previous files and preserves favorites when only the chooser changed. A previous standalone installation will be available again at login.

**Other profiles.** For a standalone installation, run `./dialogs.sh` in Plasma Wayland without sudo. It requires both portal packages, `python-gobject`, `qdbus6`, and user systemd. Use `./dialogs.sh --dry-run` to preview the operation, `./dialogs.sh --check` to check the module, and `./dialogs.sh --stock` to remove a standalone installation.

The `plasma-w11-file-dialogs.service` user service loads a KWin script. D-Bus filters portal calls to `OpenFile`, `SaveFile`, and `SaveFiles`. The service checks the request identifier and process IDs. It expires the identifier after five seconds and never logs filenames, titles, or selections.

The rule works across applications. It acts only on an unparented KDE portal chooser with a single identifiable requesting window. Application-specific dialogs and ambiguous requests keep their usual behavior. In those cases, use `Alt+Tab` to find the waiting dialog.

## Microphone for video calls

On a MateBook D14 running CachyOS, open Konsole in the account used for calls. This module is independent of all three desktop profiles. It requires Python, user systemd, standard XDG paths, and a working session with `pipewire`, `pipewire-audio`, and `wireplumber`. Keep `pipewire-pulse` if your apps use it. With up-to-date Arch repositories, install just the two LADSPA plugins:

```sh
cd ~/Projects/plasma-windows11
sudo pacman -S --needed noise-suppression-for-voice swh-plugins
./audio.sh --list
./audio.sh --dry-run --lang en
./audio.sh --lang en
./audio.sh --check
```

`*` marks the default input if it is a physical device. The first installation uses this input. If there’s no star or you want the internal microphone instead of a headset, add `--source NAME` to both preview and installation. Copy the exact name from `--list`, such as `alsa_input.…`. The filter waits for that device if you disconnect it. To switch devices, rerun `./audio.sh --source NAME`. You can also select the headset’s original microphone directly in the app. Omitted options keep their previous settings.

Choose **Clear Voice (RNNoise)** as the input in your calling app. `--lang es` labels it **Voz clara (RNNoise)**. The initial language follows the session. Keep your usual output. Disable the app’s noise suppression and automatic gain if possible. With speakers, keep the app’s echo cancellation enabled: this filter processes only the microphone. If the app requires another filter, compare with the physical input too.

**Test on the Huawei.** With the speaker’s permission, use the app’s input meter or a test call. Keep the same distance and volume settings. Compare a few seconds of silence with a fan running, a quiet phrase, and a loud one on both inputs. Listen for quieter pauses, clear beginnings of words, and undistorted loud speech. For more gain try `./audio.sh --gain-db 9`; for less, `./audio.sh --gain-db 3` (choices: 0, 3, 6, 9, and 12). Adjust settings between calls. The limiter cannot repair distortion at the microphone. Avoid boosting the volume above 100% after the filter.

`./audio.sh --check` verifies the files, autostart, process, and connection to the chosen input. Look for `running` during testing and `idle` or `suspended` after closing all consumers, including input meters. Check your headset and repeat verification after logging out and back in. For troubleshooting, see `./audio.sh --list` and `journalctl --user -u plasma-w11-voice.service -n 20`. To recover the connection after a server failure, rerun `./audio.sh`.

**Operation and removal.** `plasma-w11-voice.service` runs a PipeWire client at graphical login. A passive link feeds mono 48 kHz audio through RNNoise with voice gating off, then SWH’s lookahead limiter (initial gain +6 dB, ceiling −2 dBFS). The script leaves defaults, volumes, and the server unchanged. Audio processing is local. Select the physical microphone again in the app and run `./audio.sh --stock` to stop the service and remove its three files under `~/.local/share/`: `plasma-windows11/voice.conf`, `systemd/user/plasma-w11-voice.service`, and `systemd/user/graphical-session.target.d/plasma-w11-voice.conf`. Packages stay installed. The script stops if it detects local edits. `./uninstall.sh` and `./restore.sh` manage the desktop separately.

**Optional isolated test.** With `espeak-ng` and both plugins, run `python3 -B tests/audio_pipewire.py`. It uses a temporary server, policy-only WirePlumber, and synthetic Spanish speech. It measures RMS for noise alone (uniform noise and a 120 Hz hum), speech with noise, and clean speech, plus the peak with loud speech and CPU usage of the filter process. It checks idle behavior and reconnection without physical devices. Stationary noise measured in pauses does not measure residual noise during speech. Acoustics, D14 power use, and call quality need testing on the laptop.

## Restore your desktop

When the installer applies changes, it records the affected user files, whether each file existed, SHA-256 checksums, global app favorites, the Plasma layout, and a package inventory. Snapshots live in `~/.local/state/plasma-windows11/snapshots/`. The `active.json` file identifies the original and most recent snapshots. **Keep this folder.** The profile can change files shared with other settings, including `kwinrc`, `kdeglobals`, `ksplashrc`, settings under `kdedefaults/`, GTK bookmarks, and `mimeapps.list`. Restoring a snapshot replaces those files in full and restores global favorites. The script first backs up the state it’s about to replace.

1. Check the backup from your current session: `./uninstall.sh --dry-run`.
2. Save your work and log out of the graphical session. At the login screen, switch to a text console, for example with `Ctrl+Alt+F3`, and log in with the same account.
3. To return to the state before the first installation, run:

   ```sh
   cd ~/Projects/plasma-windows11
   ./uninstall.sh
   ```

   `./restore.sh` undoes only the most recent profile change. `./restore.sh --snapshot ID` restores a specific snapshot in the active chain. Use the snapshot’s directory name as the ID and add `--dry-run` to check it first. `./restore.sh --original` is equivalent to `./uninstall.sh`. If Plasma, KWin, KActivities, or KGlobalAccel is still running, the script stops to prevent those processes from overwriting the changes. Updates limited to the system tray, battery, scrolling, office previews, or ArtCraft search preserve global favorites. Restoring the tray restores the entire Plasma layout file. To change just the tray view in a running session, use `./tray.sh --stock`. In `~/.config/kcminputrc`, the script restores only the `NaturalScroll` keys in the groups it changed, preserving other input preferences.
4. Log out of the console and return to the login screen. After signing in, check the panel, favorites, and shortcuts.

If the xremap setting changes, the restore script requests `sudo` to remove or reactivate the keyboard service. An update limited to xremap preserves favorites. Disabling the feature or uninstalling the profile removes the profile’s units and rules. The executable stays available so you can restore a snapshot without downloading it again.

Restoring keeps the project, backups, and installed packages, including Nautilus, GVfs, Sushi, Shelly, ArtCraft Launcher, and the apps you chose in ArtCraft. If you or Shelly changed the initial settings file, the restore script keeps those preferences. It restores only the global app favorites rows in KActivities. Other activities and history stay in the database. If installation is interrupted, fix the problem and repeat the command or use the original backup.

## Tests and sources

```sh
python3 -B -m unittest discover -s tests
node tests/menu.js
node tests/energy.js
node tests/meet.js
```

The Python tests use temporary files and a temporary database. They cover light and dark mode detection, selection contrast, Bloom integrity, previews, switching indicators, and restoring previous versions. The Node tests check Start menu sizing and centering and test power calculations with simulated data. `./verify.sh` checks both themes, the active variant, adaptive wallpaper, session, panel, battery where applicable, Nautilus, installed files, KWin, and shortcuts. It runs without downloading files. Physical keyboard, touch, and rotation tests are separate.

The xremap tests cover per-app rules, Klipper, temporary files, paste behavior by program, downloads, upgrades, and restoration with simulated services. `./verify.sh` also checks the executable, rules, units, socket, KWin scripts, and that KDE has released `Win+V`. In Konsole on a virtual Plasma 6.8.4 Wayland desktop, a Spectacle screenshot pasted as a path in Bash and appeared as an unsent attachment in OpenCode 2.6.7. Codex and Claude Code were simulated. Physical keyboard testing is pending.

With Sushi 51 in a graphical session, `gjs -m tests/office.js` tests the plugin without opening windows. It generates a DOCX, XLSX, and PPTX according to the converters available, checks the pages and the integrity of the originals, and removes the samples. It also accepts paths to test documents as arguments. It checks that the plugin rejects remote locations and leaves formats without a converter available to other viewers. The plugin uses extension API 1 and Sushi 51’s internal PDF module. Rerun the test after updating Sushi.

On the Surface Go 3, natural scrolling on the Type Cover was checked before and after reloading the KWin and libinput configuration. Tests with an isolated KConfig setup cover reconnection, distinguishing a mouse from a touchpad, and restoring per-device settings.

Store tests cover Shelly detection, search, the icon, pins, launcher actions, and restoring after preferences have changed. On the Surface, `Win+3` opened `shelly 3.4.3-1`, and a search for “tienda” worked with the desktop set to English.

ArtCraft tests cover full and minimal installations, package integrity, pinning the launcher, and restoring the previous viewer. They include all eight combinations of installed editors on both architectures, D-Bus activation with a simulated launcher, and category headings when changing queries. Isolated sessions were used to check Milou results in English and Spanish, the Wayland windows of all four apps, and icon resolution in the Plasma 6.8.4 task manager. The Surface upgrade was tested with the launcher and WordCraft already installed.

The translation test checks battery labels and tooltips for `es_ES`, `es_MX`, `es_CO`, `es_PE`, and `es_AR`. When Qt Quick Test and the Plasma 6.8 modules are available, Python also loads the QML component offscreen with regional formats for Spain and Mexico. It uses `localedef` in a temporary directory and simulated data, without connecting to the session or the actual battery.

System tray tests check ordering, state changes, keyboard access, scrolling with many apps, simulated privacy indicators, and restoring KDE’s views. Qt Quick Test runs the isolated view in English and Spanish and checks that clicking outside, clicking the arrow, and pressing `Esc` close the popup. To regenerate the translation, run `msgfmt --check-format -o desktop/tray-es.mo desktop/tray-es.po`.

### Components

- The three SVGs in `assets/icons/PlasmaW11/apps/ai.storyteller.*.svg` adapt `ms-word.svg`, `ms-excel.svg`, and `ms-powerpoint.svg` from [Win11-icon-theme by yeyushengfan258](https://github.com/yeyushengfan258/Win11-icon-theme/tree/a5b460a407da143b32f19a503d7fcebb3edf2371/src/apps/scalable) ([GPL-3.0](../LICENSE)). The adaptations simplify paths and gradients and replace raster shadows with vectors. Trademarks belong to their respective owners. The apps are from [ArtCraft](https://getartcraft.com/apps). This project distributes neither Microsoft Office nor ArtCraft binaries.
- [Microsoft Store logo dark.svg](https://commons.wikimedia.org/wiki/File:Microsoft_Store_logo_dark.svg) by Microsoft is listed as `PD-textlogo` on Wikimedia Commons. `assets/store.svg` adapts the vector artwork and margins for Plasma. Microsoft owns the trademarks. The shortcut opens [Shelly](https://github.com/Seafoam-Labs/Shelly-ALPM). There is no affiliation with Microsoft or access to its commercial catalog.
- [KDE PowerDevil 6.8.4](https://github.com/KDE/powerdevil/tree/v6.8.4/applets/batterymonitor): a local variant of the power indicator with additional readings. [Changes, credits, and LGPL-2.0-or-later license](../vendor/licenses/powerdevil/README.md). It uses private Plasma 6.8 QML modules. Check compatibility when switching release series.
- [Jeysef / KDE-Windows-Modern 1.3.0](https://github.com/Jeysef/KDE-Windows-Modern/tree/e211171add1422fee8b7c160a74742cad5197c93): color schemes, two wallpapers, selected icons, Aurorae, and a reference for the panel. Complementary colors were adjusted for the session dialog. See [credits and licenses for icons and photos](../assets/Jeysef.md).
- [YohakuSama / Windows-11-KDE-Theme 2.0.0](https://github.com/YohakuSama/Windows-11-KDE-Theme/tree/7346ccb71523d27f2166623589d8a82e250d5c6b): Start, Task View, Spanish translations, Snap Keys, and Snap Layouts. Reference Arch package SHA-256: `551c56dd9605cbf179eca1c4f4351c9927a99b847e9ab6d861b1f91d0abb57ee`. Locations and the context menu were adapted for Nautilus, and symbols for Breeze. [Attributions](../vendor/licenses/windows-11-kde-theme/ATTRIBUTION.md) and [license](../vendor/licenses/windows-11-kde-theme/LICENSE).
- The [English dark mode demo](media/Plasma-Windows-11-Dark-EN-15s.mp4) animates a Surface Go 3 running the profile. The blue silk wallpaper, animation, and instrumental score are original. The workbook and battery readings are sample data. The English README uses an animated preview and a still frame for readers who prefer reduced motion.
- The [Spanish video](media/Surface-Go-3-Plasma-15s.mp4) recreates the first profile release (`58ad985`) with original animation and music and photos by Ace Visuals Co and Mahmoud Ramadan. Both videos use KDE Breeze and Firefox icons and the Manrope and Noto Sans typefaces. The English edition also shows the ArtCraft launcher icon and the Store and office icons credited above.
- The project’s own code is licensed under GPL-3.0. Included components and media retain their respective licenses. Microsoft’s Bloom images have their own terms. The repository excludes both the originals and their previews. It also excludes system-wide installers, third-party native plugins, and fonts. Avoid combining this installation with other themes that use the same widget or script IDs.
