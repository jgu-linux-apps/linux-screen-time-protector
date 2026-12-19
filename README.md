# Linux Screen Time Protector (linux-screen-time-protector)

**Current version: 0.0.4 (2026-12-19).**

Simple screen time control for Ubuntu GNOME. Set a time, pick the window your
child may use, press **Start**: the window stays in front until the time is up,
then the screen locks. A parent panel in GNOME Shell, protected by a
six-digit parent PIN, lets you lock or release a window or the whole screen at
any moment.

Part of the **JGu Linux Apps** series. Created by: JGu · Supported by Claude.

![icon](data/icons/hicolor/scalable/apps/pl.jgu.LinuxScreenTimeProtector.svg)

## Features (0.0.4)

- **Countdown**: presets of 10, 15, 30, 45 and 60 minutes or your own time
  (1–240 minutes), with a progress bar. When the time is up the GNOME screen
  locks.
- **Window lock during the countdown**: the window chosen in *App lock*
  keeps the focus until the time is up. Switching to another window
  brings the locked one back at once.
  - Closing the locked window (its X button) does not end the lock: the same
    app opens again and its new window is locked. If the app cannot be opened
    again within 10 seconds, the whole screen locks.
  - The app's own window is never offered as a lock target.
- **Parent PIN** (six digits, PBKDF2-SHA256 with 600 000 iterations, 5 attempts
  then a 30-second pause). Needed to stop a running countdown, to quit the app
  while it counts down and to open the parent panel.
- **Parent panel** in GNOME Shell (**Super+Shift+P**):
  - a status card: no lock, or *Locked window: app — title*, and the screen
    state;
  - open windows as tiles with the app icon, name and window title; the chosen
    one is highlighted and ticked ✓;
  - *Lock the chosen window*, *Unlock the window*, *Lock the whole screen*,
    *Close*.
- **Top bar icon** while the app runs: the remaining time next to the icon and
  a menu with the status, *Open the app*, *Parent panel…* and *Quit*.
  Closing the window keeps the app (and the countdown) running in the top bar.
- **Aurora theme**: Aurora Light and Aurora Dark for the parent panel, switched
  with the sun / moon button in its header or in the app's *Settings*. The
  choice is stored once and the app window follows it too.
- **Light and dark app icon**: the dock and app grid icon follows the system
  light / dark style, also while the app is closed (the extension swaps it, no
  background process).
- **Polish and English**: choose *System*, *Polski* or *English* in the app's
  *Settings* (menu button in the title bar). The app, the parent panel and the
  top bar menu switch at once, without stopping a running countdown. *System*
  uses Polish when the session language is Polish, English otherwise.
- **Settings** window: language and Aurora theme.

## Screenshots

| Aurora Light | Aurora Dark |
| --- | --- |
| ![Parent panel, Aurora Light](docs/screenshots/parent-panel-light.png) | ![Parent panel, Aurora Dark](docs/screenshots/parent-panel-dark.png) |

![Parent PIN](docs/screenshots/pin-light.png) ![Parent PIN in English, Aurora Dark](docs/screenshots/pin-english.png)

![Top bar menu](docs/screenshots/panel-menu.png)

![Icons](docs/screenshots/icons.png)

## Install

Requirements: Ubuntu with GNOME Shell 51, Python 3.12+, GTK 4 and Libadwaita.

1. Download `linux-screen-time-protector_0.0.4_all.deb` from the
   [Releases](https://github.com/jgu-linux-apps/linux-screen-time-protector/releases) page.
2. Install it:

   ```bash
   sudo apt install ./linux-screen-time-protector_0.0.4_all.deb
   ```

3. Log out and log in again (GNOME Shell loads extensions at login).
4. Turn on **Linux Screen Time Protector** in the *Extensions* app.
5. Open **Linux Screen Time Protector** from the app grid and set the parent
   PIN on the first start.

## How it works

- `src/` is the app (Python, GTK 4, Libadwaita): the countdown, the window
  list and the parent PIN.
- `gnome-extension/` is the GNOME Shell extension. On Wayland only the
  compositor can keep a window in front, so the extension does the locking.
  It offers `ListWindows`, `LockWindow`, `UnlockWindow` and `GetLockState` to
  the app over D-Bus and shows the parent panel and the top bar icon.
- The parent PIN is stored hashed in
  `~/.config/linux-screen-time-protector/parent-pin.json` (folder `0700`).
- The theme and language choices are the GSettings keys `theme` (`light`,
  `dark`) and `language` (`system`, `pl`, `en`) of the extension's schema
  (`org.gnome.shell.extensions.linux-screen-time-protector`), shared by the
  app and the extension.

## Limitations

- **Not a tamper-resistant parental control system.** A user with a terminal,
  administrator rights or another account can get around it.
- The window lock keeps the focus on one window; it does not hide other
  windows or block system shortcuts that leave the session (for example
  switching users).
- Ending the app's process by force (for example `kill`) keeps the window lock
  until a parent releases it in the parent panel.
- After the screen locks, GNOME turns the extension off until you unlock, so
  the window lock is released when the screen locks.
- GNOME Shell 51 only.

## Development

- Run from the source tree: `./run.sh` (the extension must be installed).
- Build the package: `packaging/build_deb.sh` (`REVISION=2` for a rebuilt test
  package of the same version).
- Icons: `python3 tools/make_icons.py`.
- Tests in an isolated, headless GNOME Shell (own D-Bus bus and data folders,
  memory-capped): `tools/nested/run.sh OUTDIR` (parent panel, themes, icons)
  and `SCENARIO=tray tools/nested/run.sh OUTDIR` (countdown, window lock, top
  bar icon, PINs) and `SCENARIO=lang tools/nested/run.sh OUTDIR` (Settings,
  Polish / English switch during a countdown).
- Build only the release asset in `dist/`: `DIST_ONLY=1 packaging/build_deb.sh`.

## Version history

- **0.0.4** (2026-12-19): parent panel redesigned in Aurora Light / Dark with
  a theme switch, window tiles and a lock status card; *Start* locks the chosen
  window for the whole countdown; closing the locked window reopens and locks
  it again; parent PIN for stopping the countdown and quitting; top bar icon
  with the remaining time; light and dark app icons; Polish and English with
  a *Settings* window; `.deb` package.
- **0.0.3** (2026-12-15): GNOME window focus lock and parent panel.
- **0.0.2** (2026-12-15): GTK 4 timer and GNOME screen lock.

## License

Freeware, no modifications: see [LICENSE](LICENSE).
