# Plasma Windows 11

🌐 **English** · [Español](README.es.md)

A Windows 11-inspired desktop for **KDE Plasma 6.8 on Wayland**, with profiles for CachyOS and Arch Linux. Press `Win` to search for an app, `Win+E` to open Nautilus, or `Win+Z` to arrange two windows side by side.

<p align="center">
  <a href="https://github.com/JValdivia23/plasma-windows11/raw/refs/heads/main/docs/media/Plasma-Windows-11-Dark-EN-15s.mp4">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/cover-dark-en.webp">
      <img src="docs/media/demo-dark-en.webp" width="896" alt="Plasma Windows 11 in dark mode on a Surface Go 3: searching for GridCraft, previewing Budget.xlsx in Files, snapping windows side by side, and checking Power &amp; Battery.">
    </picture>
  </a>
  <br>
  <strong><a href="https://github.com/JValdivia23/plasma-windows11/raw/refs/heads/main/docs/media/Plasma-Windows-11-Dark-EN-15s.mp4">Download the video with sound</a></strong> · 15 s · 1080p · 60 fps · MP4
</p>

The animated demo uses a sample workbook, simulated battery readings, and an original blue wallpaper. New installations start with Windows 11 Dark and Bloom.

[Installation](#installation) · [Shortcuts](#shortcuts) · [Restore your desktop](#restore-your-desktop) · [Full guide](docs/guide.md)

## What changes

- **Centered Start menu and taskbar.** Search in English or Spanish, pin apps, and switch windows in Task View.
- **File previews.** Select a file and press `Space` to preview it with Sushi. Read local Word documents, Excel workbooks, and PowerPoint presentations offline. Use the arrow keys to browse the folder and `Esc` to return. [Supported formats and selection shortcuts](docs/guide.md#preview-and-select-files-in-nautilus).
- **Compact system tray.** Network, volume, and battery sit next to the clock. Click the arrow to see KDE controls at the top and Bluetooth, brightness, the clipboard, and background apps below.
- **Windows 11 Dark with Bloom.** All three profiles start in dark mode. Switch to Windows 11 Light and the panel, windows, and Bloom wallpaper switch to their light variants. Updates preserve your choice.
- **Power and battery.** On supported laptops, check battery capacity, health, power draw in watts, and estimated standby time. [How the readings are calculated](docs/guide.md#power-and-battery).
- **Store and office apps.** Shelly appears as Store when available. All three profiles include ArtCraft Launcher, WordCraft, GridCraft, and DeckCraft. Type `wor`, `exc`, or `powerp` in Start to find each editor. The launcher is pinned to the first row.

## Installation

Use your **Plasma 6.8.x Wayland** session. You need a single panel with Kickoff, Icons-only Task Manager, System Tray, and Digital Clock. Check the [required packages](docs/guide.md#install) first. The installer displays messages in Spanish.

> [!IMPORTANT]
> The installer changes your account’s panel, favorites, shortcuts, and default file manager. It saves a backup in `~/.local/state/plasma-windows11/`. Keep this folder so you can restore your desktop.

| Profile | Device | Panel | Testing |
|---|---|---:|---|
| `base` | Desktop or laptop | 46 px | Simulation |
| `surface-go3` | Microsoft Surface Go 3 with on-screen keyboard | 48 px | Tested on CachyOS with Plasma 6.8.4 |
| `huawei-d14` | Huawei MateBook D14 with a [floating Meet window](docs/guide.md#google-meet-on-the-matebook) and [file chooser recovery](docs/guide.md#file-chooser) | 44 px | Tested on CachyOS with Plasma 6.8.4 |

**1. Clone the project and preview the installation.** Replace `base` with your profile in both steps. Run the scripts as your regular user, without `sudo`.

```sh
git clone https://github.com/JValdivia23/plasma-windows11.git ~/Projects/plasma-windows11
cd ~/Projects/plasma-windows11
./install.sh --profile base --dry-run
```

**2. Review the output, apply the profile, and verify it.** `--install-deps` asks for permission to install missing packages. The installer keeps any ArtCraft apps you already have.

```sh
./install.sh --profile base --install-deps
./verify.sh
```

The first installation downloads and verifies both Bloom wallpapers (about 3 MB). To use the bundled wallpapers and skip this download, add `--wallpaper sky` to both installation commands. You can also [use a local copy of Bloom](docs/guide.md#install).

To install just ArtCraft Launcher, add `--no-artcraft-apps` to both installation commands. To skip the entire suite, use `--no-artcraft-launcher`. To skip Shelly, use `--no-shelly`. [ArtCraft downloads, updates, and options](docs/guide.md#artcraft-and-office-apps).

The profile keeps your language, keyboard layout, and display scaling. It enables natural scrolling on the touchpad. Drivers and the kernel are managed separately.

**Copy and paste with `Super` is on by default.** Capture a region with `Win+Shift+S` and press `Win+V` in Konsole. The shell gets a private temporary path. Supported chat clients receive their image attachment shortcut. The profile unbinds Klipper’s `Win+V` and requests `sudo` for the keyboard service. To keep KDE’s shortcuts, add `--no-xremap` to both commands. [Terminals, permissions, and restoration](docs/guide.md#copy-and-paste-with-xremap).

### Optional remote support

`./remote.sh` lets you help someone with their permission from one trusted computer over Tailscale. It provides SSH, SFTP and KDE desktop sharing through an SSH tunnel. The regular profile installer leaves remote support disabled. [Pairing, verification, and removal](docs/guide.md#remote-support).

### Optional icons for Files

`./icons.sh` adds Word, Excel and PowerPoint document icons and colorful places in the Nautilus sidebar. If you have Windows 11, you can import icons from your installation for use on that computer. [Requirements, import, and removal](docs/guide.md#files-icons).

### Bring back Open and Save dialogs

The `huawei-d14` profile brings KDE’s file chooser or a pending overwrite confirmation to the front when you return to the waiting application. On other computers, you can enable this with `./dialogs.sh`. [Scope, privacy, and removal](docs/guide.md#file-chooser).

### Optional microphone for video calls

On a MateBook D14 with PipeWire and WirePlumber, `./audio.sh` adds **Clear Voice (RNNoise)** with noise suppression, gain, and a peak limiter. Select it in your calling app to start processing. Your original microphone and output stay available. Install it separately without reapplying the desktop profile. [Packages, testing, and removal](docs/guide.md#microphone-for-video-calls).

## Shortcuts

| Keys | Action |
|---|---|
| `Win`, then type | Search in Start |
| `Win+C` · `Win+V` | Copy · paste. `Ctrl+C` still interrupts processes in the terminal. |
| `Win+E` | Open Files (Nautilus) |
| `Space` in Files | Open or close a preview of the selected file |
| `Ctrl+click` · `Shift+click` | Toggle individual files · select a range |
| `Ctrl+A` · `Shift+Arrow` | Select all · extend or shrink the range |
| `Ctrl+Arrow`, then `Ctrl+Space` | Move focus without losing the selection, then toggle the focused file |
| `Win+I` | Open System Settings |
| `Win+Tab` | View windows and desktops |
| `Win+Z` | Choose a window layout |
| `Win+Shift+S` | Capture a region with Spectacle |
| `Win+D`, then `Alt+F4` | Open the power menu from the desktop. Press `Esc` to close it. |

When an app has focus, `Alt+F4` closes its window. [See all shortcuts](docs/guide.md#using-the-desktop).

## Restore your desktop

Remove optional modules separately: `./icons.sh --stock` for Files icons and `./audio.sh --stock` for the microphone. Use `./dialogs.sh --stock` only for a standalone file chooser installation outside profile management.

To restore just the KDE system tray or battery indicator, run `./tray.sh --stock` or `./battery.sh --stock` in your current session. Run the same command without `--stock` to re-enable the profile’s version.

To restore **your entire previous desktop**, check the backup with `./uninstall.sh --dry-run` first. Save your work, log out of the graphical session, and run `~/Projects/plasma-windows11/uninstall.sh` from a text console using the same account. Installed packages stay in place. [Restore a specific snapshot](docs/guide.md#restore-your-desktop).

## Credits and license

This project adapts components from [KDE](https://kde.org/), [KDE-Windows-Modern](https://github.com/Jeysef/KDE-Windows-Modern), and [Windows-11-KDE-Theme](https://github.com/YohakuSama/Windows-11-KDE-Theme). The project’s own code is licensed under [GPL-3.0](LICENSE). See the [tests](docs/guide.md#tests-and-sources) and [component credits and licenses](docs/guide.md#components).
