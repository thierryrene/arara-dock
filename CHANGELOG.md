# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

No version has been released yet. The milestones below were reconstructed from the
project notes; their dates are the days the work was recorded, not release dates.

## [Unreleased]

### Added

- Window previews: the hover panel shows a card per window, with a live thumbnail and the
  title. Minimized windows, windows on another workspace and windows that cannot be read show
  a placeholder. Browser tabs keep the text list.
- A `previews` preference, on by default, to go back to the text list. Thumbnails are read
  locally and only while the panel is open; nothing is written to disk or sent anywhere.
- The five heaviest processes in the performance panel, grouped by name, with CPU as a share
  of the whole machine and memory. Command lines are never read.
- A system block in the same panel: load, uptime, CPU temperature, disk, network and battery,
  each hidden when the machine does not provide it.
- A network tile with download and upload speed and the data used today, this week and this month
  (rows H, S and M, explained in its tooltip), without opening the panel. The totals did not make
  the tile any larger. On by default (`network`).
- A network panel with 60 second graphs, current and peak rate, and the same totals split into
  download and upload. Only physical interfaces are counted when there are any.
- A traffic history of about 400 days in `~/.local/share/arara-dock/traffic.json`, readable only
  by its owner and never sent anywhere.
- Optional lyrics in the player panel (`lyrics`, off by default). While the panel is open, the
  title, artist, album and duration of the track are sent to `lrclib.net`, once per track.
  Synced lyrics follow the playback position. Answers are kept in memory only.
- Continuous integration on GitHub Actions: unit tests, browser protocol test and byte compile on
  every pull request and every push to `main`.

### Changed

- The performance panel has two columns.
- Maximised windows keep 6 px clear of the bar instead of touching it.
- Panels open 10 px away from the bar, on either edge.
- The main README is in Brazilian Portuguese; the English version is `README.en.md`.
- The component suite has a time limit of 90 seconds instead of 45.

### Fixed

- A saved list of pinned apps with nothing usable in it left the dock without launchers on
  newer Python versions; it now falls back to the default pins. Found by the first CI run.

## Development milestones

### Fixes from real-session use - 2026-12-28

#### Fixed

- Chrome web apps created by older Chrome versions (`chrome-<id>-Profile_N`) were grouped
  under the pinned browser icon.
- A window without an icon of its own showed a blurry 32 px placeholder.
- Every preference change left the previous launcher list alive, so memory and CPU use
  grew with each adjustment.

### Code review - 2026-12-27

#### Added

- Screen space reservation for maximised windows while the dock never hides.
- A drop shadow around the bar; clicks on it pass through to the window behind.
- An index of installed applications, so unpinned apps show their own name and icon.
- Recovery of invalid settings key by key, with a `.bak` copy of the original file.
- Per-monitor profiles keyed by the physical monitor; older profiles are still read.
- Test suites that run on a nested X server, with guards against using the session display.

#### Changed

- Launcher tiles are updated in place when windows change.
- The glass material is cached, media discovery is filtered on the bus and the dock is
  rebuilt only when something visible changes.
- The Glass theme is denser, to keep text readable over light backgrounds.
- The running indicator sits on the screen-edge side of the icon.
- Search in preferences ignores accents and ranks names that start with the term first.

#### Fixed

- Chrome web apps were grouped with the browser and listed its tabs.
- Unpinned apps appeared under their raw window class; class and workspace changes were ignored.
- A second click on a slow application started another copy.
- Window changes rebuilt the icons, dropping zoom and hover panel and able to block dragging.
- Focus and fullscreen changes waited for a timer; smart hide only saw the active window.
- Progress bar flicker, dock width changes, player selector resets and lost metric history.
- Windows from browser profiles without the extension disappeared from the panel.
- Invalid settings could stop the dock from starting.
- Uninstall stopped at the first registration it did not own.

#### Security

- The browser extensions no longer send a page address when it is used as the tab title.

### Corner radius options - 2026-12-26

#### Added

- Corner radius choice (4, 12, 20 or 28 px) per monitor, with preview.
- On-demand application search with icons, and discarding of pending preference changes.

#### Changed

- Default corner radius reduced to 12 px, with smaller radii on covers and controls.
- The bar takes its width from the visible widgets instead of a fixed reservation.

#### Fixed

- The hover panel lost its selection when tabs were refreshed.
- A monitor profile could inherit unapplied edits from another monitor.

### Glass redesign - 2026-12-26

#### Added

- Translucent glass surface drawn locally with GTK and Cairo, without screen capture.
- Progressive zoom driven by the frame clock and redesigned CPU/RAM rings.

#### Changed

- Detailed system statistics are read only while their panel is open.

#### Fixed

- The expanded player progress bar stayed empty until the first periodic update.

### Prototype - 2026-12-25

#### Added

- Independent GTK 3 dock for X11: pinned applications, window grouping and switching.
- Hover panel with window list; optional Chrome, Chromium and Firefox extensions for tabs.
- MPRIS media widget with seeking and player selection; CPU/RAM monitor with alerts.
- Themes, per-monitor settings, drag to reorder, auto and smart hide, reproducible package.

#### Fixed

- Start-up crash when a favourite application was no longer installed.
- Panels opening outside the screen.
- The window chooser closing as soon as focus changed.
- A native crash caused by keeping references to closed windows.
