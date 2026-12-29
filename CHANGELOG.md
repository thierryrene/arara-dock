# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

The development milestones at the end were reconstructed from the project notes; their
dates are the days the work was recorded, not release dates.

## [Unreleased]

### Added

- `tools/package.py` takes an output folder, as `tools/build-deb.sh` does.

### Changed

- The name of the portable zip has the version: `arara-dock-<version>-x11.zip`, instead of
  `arara-dock-x11.zip` for every version. The folder inside is still `arara-dock`.
- Continuous integration builds the zip twice and compares the copies, as it does with the `.deb`, and its
  actions run on Node.js 24.

### Fixed

- A `.deb` or zip built in a git checkout could take in stray files of the folder, such as notes and
  editor backups. Only files tracked by git go in now. The files of 0.1.0 were built from a clean copy and are
  not affected.
- An old release run, started again after its tag was moved, could publish the old packages under that tag. It
  now stops.
- `tools/check-release.sh` with an empty argument shows how to use it.

## [0.1.0] - 2026-12-29

The first published version.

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
  every pull request and every push to `main`, and a `.deb` built twice, compared and kept as an
  artifact.
- Right click menu on the icons: the actions of the application, its windows, new window, pin or
  unpin and close. It follows the GTK theme of the system.
- The wheel over an icon goes through the windows of the application, most recent first; a middle
  click opens one more window; every preview card has a button that closes its window.
- An amber mark on applications with a window asking for attention, dialogs included. A hidden dock
  appears for a few seconds, unless a full screen window covers it.
- Counters and progress on the icons, published by the applications through
  `com.canonical.Unity.LauncherEntry` (`badges`, on by default).
- Drag and drop from other programs: an application is pinned where it falls, a file opens with the
  application it falls on and a folder is pinned as a folder.
- Separators between pinned applications, and `locked` to prevent changes on the dock.
- One registry for the tiles of the bar: each can be turned off, and then is not created, and
  reordered (`widget_order`).
- Trash tile (`trash`, on by default): empty or not, accepts dropped files, opens, and empties only
  after confirmation.
- Optional tiles, off by default: `clock`, `battery`, `workspaces` and `desktop` (show desktop).
- Up to five pinned folders (`stacks`, `folders`) that list their contents on a click. A folder is
  read only when it opens and never holds the dock while it is slow to answer.
- Optional clipboard history (`clipboard`, off by default): the 15 most recent texts, in memory
  only. Content marked by a password manager is not kept.
- Themes are data files. Ten are bundled, five of them new (Mata, Brasa, Areia, Lavanda, Transparente), and a
  `.json` file in `~/.config/arara-dock/themes/` adds one, reloaded when saved.
- A Transparent theme (`transparente`): the bar has no body, edge or shadow, and the icons keep their
  own soft shadow. Each tile except the pinned folders has a dark plate, so that its text stays readable over
  light and dark backgrounds; the preferences button has no plate either. The running, active and attention
  marks get a dark line around them. The opacity and corner preferences apply to the plates, but with the
  dock on a side edge the plate of the player keeps its own corners.
- An optional `floating` key in theme files, `false` by default, for a bar without a body, edge or
  shadow. Existing theme files are unaffected.
- `follow_system` with `theme_light` and `theme_dark`, and a choice of accent color (`accent`).
- Hiding mode "Com janela maximizada" (`hide`: `dodge`): the dock leaves only while a maximized or
  full screen window would cover it.
- `monitor_windows`: indicators, lists and previews consider only the monitor of the dock.
- Icons that bounce while an application opened from the dock has no window yet, and three times when
  one asks for attention (`bounce`, on by default). The animation exists only while an icon is in the
  air, and the bar does not change size or place.
- Highlight on the screen of the window whose preview card is pointed at or chosen with the arrow
  keys, at its real place and size, without moving, raising or focusing any window (`highlight`, on by
  default). Its full size picture is kept in memory only while the highlight lasts.
- The Delete key closes the window selected in the hover panel, one per key press.
- The dock on the left and right edges (`edge`: `left`, `right`), as a column no wider than an icon.
  Panels, menus and tooltips open beside it, some tiles have a shorter form, and what does not fit
  scrolls.
- English interface, and a `language` preference: `auto` follows the session, and any session that is
  not in Portuguese gets English. The change needs no restart. The browser extension and the menu
  entry are in both languages too.
- `tools/catalog.py` keeps the translation catalogs in step with the code, without gettext's tools. The
  unit suite fails when a catalog is out of date or a visible text is not translated.
- Network tile and panel in bits (`netunit`) and a count of every interface except loopback
  (`netscope`). The defaults did not change.
- Version number 0.1.0, `arara-dock --version` and `tools/build-deb.sh`, which builds a
  reproducible `.deb` without root.
- The installed package compiles its modules to bytecode with the Python of the machine, which saved
  about 45 ms per start on the development machine, and deletes it on upgrade and removal. It
  compiles them again when an upgrade of Ubuntu changes the default Python. A failure there does not block
  the installation.
- Continuous integration installs the `.deb` with `apt` in clean Ubuntu 20.04, 22.04 and 24.04
  containers, starts the dock on a virtual X server, upgrades it, removes it and checks that nothing is
  left.
- A tag `v*` publishes a release with the tested `.deb`, the zip and a `SHA256SUMS` file.

### Changed

- The `.deb` requires `librsvg2-common`, for the symbolic icons, and `python3-cairo` and
  `gir1.2-gdkpixbuf-2.0`, which the code imports directly.
- The performance panel has two columns.
- Maximised windows keep 6 px clear of the bar instead of touching it.
- Panels open 10 px away from the bar, on any edge.
- The main README is in Brazilian Portuguese; the English version is `README.en.md`.
- The component suite has a time limit of 360 seconds and the graphical one of 120, both up from 45.
- On a narrow screen the launchers shrink first, down to three in sight, and then the tiles scroll.
  The preferences button is always visible.
- Entries created by the `integrar` of the package point to the installed command instead of its
  private folder.

### Fixed

- With every widget on, the bar could be wider than the screen and lose its ends.
- The closed preferences window stayed in memory.
- The close button of a preview card was hard to find and never showed its tooltip. It is larger on the
  card in use, and the tooltip names the Delete key when it works.
- After closing a window from the panel, the selection goes to the card under the pointer or to its
  neighbour, not to the first one.
- The value of a disabled choice in the preferences was hard to read.
- A lyrics server could ask the dock to stay away for any length of time; one hour is now the most.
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

[Unreleased]: https://github.com/thierryrene/arara-dock/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/thierryrene/arara-dock/releases/tag/v0.1.0
