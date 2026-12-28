<div align="center">

<img src="docs/assets/logo.svg" alt="Arara Dock logo: a scarlet macaw perched on a glass dock bar" width="140">

# Arara Dock

**A standalone dock for GNOME on X11, with your windows, music, system load and network use in one glass bar.**

*Arara* is the Brazilian Portuguese word for macaw: loud, colorful and hard to miss. This project was born in Brazil.

[![CI](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml/badge.svg)](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Platform: GNOME on X11](https://img.shields.io/badge/platform-GNOME%20%C2%B7%20X11-4a86cf)
![Python 3.8 or later](https://img.shields.io/badge/python-3.8%2B-3776ab)
![Tests: unit, component, graphical](https://img.shields.io/badge/tests-unit%20%C2%B7%20component%20%C2%B7%20graphical-5b8c5a)

[Features](#features) • [Install](#install) • [Configure](#configure) • [Plank comparison](#compared-with-plank) • [Architecture](#architecture) • [Roadmap](#roadmap)

[Português do Brasil](README.md) • **English**

<img src="docs/arara.png" alt="Arara Dock in the Noite theme: six launchers, a music player, CPU and RAM rings, network speed with the data used today, this week and this month, and the preferences button" width="100%">

</div>

> The pictures on this page are renders of the real GTK widgets over an illustrated background, made by the test suite. Track names, lyrics, browser tabs, players and process names are fictional, and the windows in the previews are test windows. The figures in the network panel are made up too. The other readings come from the machine that ran the tests, and the data totals on the bar cover only that run.

## Why it exists

Arara Dock started because [Plank](https://launchpad.net/plank), the dock that inspired it, stopped receiving updates. Plank's last release is 0.11.89, from [19 August 2019](https://raw.githubusercontent.com/ricotz/plank/master/NEWS), and the newest commit in its [GitHub repository](https://github.com/ricotz/plank/commits/master/) dates from 21 December 2023 (both checked on 28 December 2026). We found no official end-of-life notice, so read "unmaintained" as a description of that activity.

Forking was one option, and [Plank Reloaded](https://github.com/zquestz/plank-reloaded) already does that well: it is active and also targets X11. Arara Dock takes the other route, a small new codebase built around three things:

- **Finding a window or a tab** without giving up focus just because the pointer passed by.
- **Music, system load and data use at a glance**, taking no space when you turn them off.
- **Privacy**: no telemetry, no reading of browser profiles, and window previews that stay on your computer and can be turned off.

## Status

Arara Dock works and is used on a real desktop, but it is young. Know this before you install:

| Topic | Today |
| --- | --- |
| Releases | None yet. You run it from the `main` branch. What is left is in the [First public release](https://github.com/thierryrene/arara-dock/milestone/5) milestone. |
| Display server | X11 only. There is no Wayland backend, and the dock exits with a message if the session is not X11. |
| Tested on | Ubuntu 20.04 with GNOME, GTK 3.24 and Python 3.8. Continuous integration also runs the tests that need no display on Ubuntu 24.04 with Python 3.12. The dock itself is untested on other versions and distributions. |
| Interface language | Brazilian Portuguese only. Labels below are quoted as they appear, with a translation. |
| Browser extension | Not published in any store. It is loaded by hand, and has been tested with a simulated browser, not with real ones. |
| Fractional scaling | Not tested. |
| Window previews | New. Checked with test windows on a nested X server, not yet with real GPU accelerated windows. They need a compositor, which GNOME always has. |
| Network widget and lyrics | New. Checked on a nested X server. Lyrics have not been tried with a real player yet, nor the totals over a full month. |
| Real session checks | Several acceptance items are [still open](PLANO.md), such as reconnecting a monitor and full screen on real displays. They are tracked as [issues](https://github.com/thierryrene/arara-dock/issues). |

## Features

### Apps and windows

- Click to open, focus or minimize. With several windows, the click opens a list to choose from.
- Pin apps by searching for a name or desktop ID, with or without accents. Drag icons on the dock to reorder them.
- Running apps get a dot and the active app gets a dash, always on the side of the screen edge.
- Web apps installed from Chrome keep their own icon instead of being merged into the browser.
- A second click on a slow app does not open a second copy.
- Optionally, list only windows from the current workspace.

![The dock bar on its own, without a background: launchers, music player, CPU and RAM, network and preferences](docs/dock.png)

### Hover panel

Rest the pointer on a running app and a panel shows **a card for each window, with a live thumbnail and the title**, without taking focus. Click a card to go to that window, or click the panel to use the keyboard: arrows, Enter and Esc. Search appears with more than four windows, or whenever tabs are listed.

<img src="docs/previews-grid.png" alt="Window panel for six windows, with a search field: four cards show thumbnails, one shows the app icon with the word Minimizada, and one the icon with the words Em outro espaço" width="100%">

<table>
<tr>
<td align="center" width="55%"><img src="docs/previews.png" alt="Window panel with two cards, each with a thumbnail above the title; the test windows are plain red and plain blue" width="270"></td>
<td align="center" width="45%"><img src="docs/tabs.png" alt="Tab panel with a search field and twelve simulated tabs from two profiles, as a text list" width="220"></td>
</tr>
<tr>
<td align="center"><b>Live thumbnails</b><br>Updated every second while the panel is open.</td>
<td align="center"><b>Browser tabs</b><br>A text list, with the optional extension.</td>
</tr>
</table>

A card shows the app icon instead of a thumbnail when the window is minimized (**Minimizada**), on another workspace (**Em outro espaço**) or could not be read (**Sem prévia**). If you prefer the plain list of titles, turn off **Prévia das janelas no painel** (window previews in the panel) in the preferences. What the previews read, and for how long, is described under [Privacy](#privacy).

With the [optional extension](#browser-tabs-optional), the same panel lists and activates browser tabs, grouped by window and profile, and marks the ones playing sound. Tabs are always a text list, without thumbnails.

### Music, with optional lyrics

<table>
<tr>
<td align="center" width="50%"><img src="docs/player.png" alt="Player panel with cover art, progress bar and playback controls" width="220"></td>
<td align="center" width="50%"><img src="docs/player-lyrics.png" alt="The same panel with lyrics below the controls: the current test line is in bold, with the lines around it dimmed" width="220"></td>
</tr>
<tr>
<td align="center"><b>Player</b><br>Works with players that support MPRIS. Choose the source when there are several, and seek when the player allows it.</td>
<td align="center"><b>Lyrics</b><br>Off by default. Synced lyrics follow the playback position.</td>
</tr>
</table>

Lyrics come from [LRCLIB](https://lrclib.net), an open lyrics database. Turn on **Mostrar letra da música (LRCLIB)** (show song lyrics) under **Widgets** in the preferences. When only plain lyrics exist, the panel shows them as text you can scroll. For instrumental tracks and songs it cannot find, it shows a short note. This feature [sends track details to that site](#privacy), so read about it before turning it on.

Spotify's own lyrics are not used, because Spotify has no public API for them. There is no like button and no link to your Spotify account.

The dock reads playback information from MPRIS and never captures audio.

### System load

<div align="center"><img src="docs/monitor.png" alt="Performance panel in two columns: CPU and RAM history, swap, memory pressure and logical cores on the left; the five heaviest processes and load, uptime, temperature, disk, network and battery on the right" width="640"></div>

Rings on the dock show CPU and RAM. The panel behind them adds the last 60 samples, logical cores, swap and memory pressure (PSI).

The right column of the performance panel answers "what is slowing this machine down?":

- **Five heaviest processes**, grouped by name, so `chrome ×54` is one line. They are ordered by CPU, as a share of the whole machine, and then by memory.
- **System:** load average, uptime, CPU temperature, disk space on `/`, network speed and battery. A line is hidden when the machine does not provide it.

Two limits to keep in mind. Names are the short ones the kernel keeps, up to 15 characters. Memory is the resident memory of each process added up, so pages shared between processes count once per process and the total for a browser looks larger than it is. CPU shows a dash until there are two readings to compare, about a second after the panel opens.

Alerts are optional. They fire after three samples in a row at 95% CPU or 90% RAM, and only rearm ten points below the limit.

### Network

<img src="docs/network.png" align="right" width="300" alt="Network panel: download and upload graphs, current and peak rate, totals for today, this week and this month, the interfaces counted and the date records began">

A tile on the dock shows speed and data use, with no panel to open:

- **Speed**, on the left: download (↓) and upload (↑).
- **Data used**, on the right, in three small rows: **H** for today (*hoje*), **S** for this week (*semana*) and **M** for this month (*mês*). Each one adds download and upload. Rest the pointer on the tile to see what the letters mean.

To fit, the tile shortens the units: `460K/s` is 460 KiB/s and `1,2G` is 1.2 GiB. The totals start at MiB, so very little traffic shows as `0M`.

Click the tile for the details:

- **The last 60 seconds** as two graphs on the same scale, with the current and peak rate.
- **Totals** for today, this week (from Monday) and this month, with download and upload apart.
- **What is counted:** the interfaces included and the date the records began.

When the machine has physical interfaces, only those are counted, so traffic through containers, bridges and VPN tunnels is not added twice.

The totals are the dock's own count, not your provider's. If the dock was closed for a while, the traffic from that time is added to the current day when it opens again. That only works until the computer restarts: anything transferred between a restart and the dock opening is not counted.

The tile is on by default. To remove it, turn off **Rede: velocidade e consumo** (network: speed and usage) under **Widgets**.

<br clear="both">

### Themes and glass

<img src="docs/assets/themes.svg" alt="Color swatches of the five themes: Noite, Oceano, Vidro, Ameixa and Neve" width="100%">

Five themes: **Noite** (night, the default), **Oceano** (ocean), **Vidro** (glass), **Ameixa** (plum) and **Neve** (snow). Each one combines with four opacity levels, four corner radii, three icon sizes and up to 150% hover zoom. Icon slots are fixed, so zooming never pushes the bar around.

![Arara Dock in the Vidro theme over an illustrated landscape](docs/vidro.png)

The glass is real transparency drawn with Cairo. It does not blur what is behind it, because that would mean capturing the screen all the time. For daily use over light windows, prefer 90% opacity: below that, small text in Vidro can lose contrast.

### One profile per monitor

Theme, opacity, corners, edge, size, zoom and hiding are remembered for each physical monitor, even if it changes position in the list or becomes the primary one. There is one dock at a time, and you choose its monitor.

### Stays out of the way

| Hiding mode | What happens |
| --- | --- |
| **Nunca** (never) | The dock reserves its space, so maximized windows do not slide under it and stop 6 px short of the bar. The exception is when another monitor sits between the dock and the edge of the whole screen. |
| **Quando sobreposto** (when covered) | It hides when any visible window in the workspace covers it. |
| **Automaticamente** (automatic) | It hides until you move the pointer to the middle of the chosen edge. |

A separate option hides it in full screen. You can also turn all animation off. Panels open 10 px away from the bar, on either edge.

## Privacy

- **No telemetry**, and no capture of the screen for the glass effect.
- **Window previews read the contents of other windows.** To draw the thumbnails, the dock reads the windows of the app whose panel is open. This happens on your computer and only while that panel is open: once when it opens, then once per second, and again if its list of windows changes. Each reading is scaled down right away. Only the small copy is kept, in memory, and it is dropped when the panel closes. Nothing is written to disk or sent anywhere.
- **Private browser windows appear in thumbnails like any other window.** X11 does not tell the dock which ones are private. Previews are on by default; to stop them, turn off **Prévia das janelas no painel** under **Interação** (interaction).
- **Process names only.** While the performance panel is open, the dock reads the name and the CPU and memory counters of each process, never its command line.
- **Traffic totals stay on this computer.** The network tile saves the bytes received and sent per day in `~/.local/share/arara-dock/traffic.json`, a file only your user can read, for about 400 days. It records amounts, never sites or programs, and is never sent anywhere.
- **Two possible outbound connections, both off by default.** Neither follows redirects, and what they return is kept in memory only. Each server also sees your IP address.
  - **Spotify covers:** the dock fetches images only from `i.scdn.co` and `i.spotifycdn.com`, which receive the image identifier.
  - **Lyrics:** while the player panel is open, the dock sends the title, artist, album and duration of the current track to `lrclib.net`, once per track. This applies to whichever player is selected, not only Spotify. Nothing is sent while the panel is closed.
- **Tabs are opt-in.** The extension sends titles, tab and window IDs, and active and audio flags, never the address field. Private tabs are left out, and Arara Dock does not store any of it.
- **Local settings.** Preferences are one file that only your user can read.

A window or tab title can itself be personal. Turn off **Exibir títulos de janelas e guias** (show window and tab titles) to hide them. That does not hide the thumbnails, which have their own switch.

## Install

**Requirements:** an X11 session with D-Bus, Python 3.8 or later, PyGObject, Cairo, GTK 3, GdkPixbuf and Wnck 3. No pip packages. On Ubuntu 20.04:

```sh
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 gir1.2-wnck-3.0
```

**Run it** from the project folder, without sudo:

```sh
git clone https://github.com/thierryrene/arara-dock.git
cd arara-dock
./arara-dock
```

The command is `arara-dock`, never just `arara`: that name belongs to an unrelated TeX automation tool.

Close any Plank on the same edge first. Opening Arara Dock while it is running shows its preferences.

**Integrate it** with your user account, if you like it:

| Command | Effect |
| --- | --- |
| `./integrar menu` | Adds Arara Dock to the applications menu |
| `./integrar login` | Starts it when you log in |
| `./integrar no-login` | Stops starting it at login |
| `./integrar uninstall` | Removes the menu entry, autostart and browser hosts |

These shortcuts point to the current folder, so run the command again if you move it. Before uninstalling, remove the extension from the browser and quit the dock with **Encerrar Arara Dock** in the preferences. Uninstalling keeps the project folder, your settings and the traffic history in `~/.local/share/arara-dock`; delete them by hand if you want them gone.

## Configure

Click the button with two sliders at the end of the dock. Nothing is saved until you click **Aplicar** (apply), and **Desfazer alterações** discards pending edits. Reordering by drag on the dock is the exception: it saves at once.

<table>
<tr>
<td width="50%"><img src="docs/settings.png" alt="Appearance tab with a live preview and options for monitor, theme, edge, size, corners, opacity, zoom and hiding"></td>
<td width="50%"><img src="docs/apps.png" alt="Applications tab with a search field and the list of pinned apps"></td>
</tr>
<tr>
<td align="center"><b>Aparência</b> (appearance), with a preview before you apply</td>
<td align="center"><b>Aplicativos</b> (applications), to search, pin and reorder</td>
</tr>
</table>

<details>
<summary><b>Settings file reference</b></summary>

Preferences live in `~/.config/arara-dock/settings.json`, or under `$XDG_CONFIG_HOME` if you set it. Quit the dock before editing the file by hand.

| Key | Values | Default |
| --- | --- | --- |
| `theme` | `noite`, `oceano`, `vidro`, `ameixa`, `neve` | `noite` |
| `edge` | `top`, `bottom` | `top` |
| `size` | 32, 42, 52 | 42 |
| `zoom` | 100, 115, 130, 150 | 130 |
| `opacity` | 65, 80, 90, 98 | 90 |
| `corners` | 4, 12, 20, 28 | 12 |
| `hide` | `none`, `smart`, `auto` | `none` |
| `delay` | 150, 350, 600, 1000 (ms before the hover panel) | 350 |
| `monitor` | -1 for the primary monitor, or its index | -1 |
| `previews` | true, false (window thumbnails in the panel) | true |
| `network` | true, false (network tile and traffic history) | true |
| `lyrics` | true, false (lyrics from `lrclib.net` in the player panel) | false |
| `fullscreen`, `animations`, `hover`, `titles`, `media`, `metrics` | true, false | true |
| `workspace`, `tabs`, `alerts`, `remote` | true, false | false |
| `pins` | list of `.desktop` IDs; an empty list means no pinned apps | up to six GNOME favorites |
| `profiles` | per monitor values, managed by the preferences window | empty |

If the file is damaged or has unknown options, the dock still opens. It keeps what it understood, uses defaults for the rest, warns you and saves the original as `settings.json.bak`. A list of pinned apps with nothing usable in it goes back to the default pins.

The traffic history is a separate file, `~/.local/share/arara-dock/traffic.json`, or under `$XDG_DATA_HOME`. A damaged one is handled the same way: the good days are kept and the original is saved as `traffic.json.bak`.

</details>

### Browser tabs (optional)

Without the extension, the hover panel still shows windows. To list tabs in Chrome, Chromium or Firefox, load the extension from `browser/` and register the local bridge, following the [connection guide](docs/GUIAS.md) (in Portuguese). The extension asks for the tabs, native messaging and alarms permissions. Snap, Flatpak or company policies may block native messaging.

## Compared with Plank

This compares Arara Dock with the original Plank, 0.11.89 plus its 2023 commits. Plank does several things Arara Dock does not.

| | Arara Dock | Plank |
| --- | --- | --- |
| Wayland | No | No |
| Written in | Python, GTK 3 | Vala, GTK 3 |
| Screen edges | Top, bottom | Top, bottom, left, right |
| Several docks at once | No | Yes |
| Icon size | 32, 42 or 52 px | 24 to 128 px |
| Hover zoom | Up to 150% | Up to 200% |
| Hiding modes | 3, plus full screen | 6 |
| On hover | Panel with window thumbnails and, optionally, tabs | Tooltip |
| Right-click menu with app actions | No | Yes |
| Music player on the dock | Built in (MPRIS), with optional lyrics | Not among the bundled docklets |
| CPU and RAM | Rings, history, cores, swap, PSI, alerts and the five heaviest processes | CPU monitor docklet |
| Network | Speed and data used per day, week and month on the dock, with graphs in the panel | Not among the bundled docklets |
| Extensible with docklets | No | Yes, seven bundled |
| Settings per monitor | Yes, in one dock | Through separate docks |
| Interface languages | Brazilian Portuguese | About 60 translations |
| License | MIT | GPL-3.0 |

Need docklets, side edges or translations on X11? [Plank Reloaded](https://github.com/zquestz/plank-reloaded) is probably the better choice.

## Performance

Medians of three 10-second runs on 27 December 2026, in a nested X server with default settings, closed panels and no interaction:

| State | CPU (one core) | RSS | PSS |
| --- | ---: | ---: | ---: |
| Idle | 0.1% | 50.0 MiB | 22.9 MiB |
| Player reporting a track | 0.2% | 59.0 MiB | 25.7 MiB |

**Plank is lighter in isolation.** In an earlier single 5-second run, idle Plank used 17.2 MiB of PSS and Arara Dock 28.8 MiB. In one 20-second reading on a real session with both open, they were in the same range: 21.9 and 22.0 MiB. That is too small a sample to name a winner.

**Window previews, the process list, lyrics and the network tile came after these runs.** The first three do no work while their panel is closed. With the panels open, on the nested server, reading and scaling a 1366x740 window took about 5 to 9 ms (median), and a scan of roughly 490 processes about 9 to 10 ms. Each window is read once per second, and the processes too. Neither cost has been measured on a real session with large, high resolution windows.

**The network tile is the one addition that always runs.** It reads `/proc/net/dev` once per second, on the same one second beat as the other widgets, and repaints only when the text on it changes. The totals on it come from memory, not from the history file, which is written at most once a minute. On the nested server the default configuration idles at about 0.3 to 0.4% CPU and 6 voluntary context switches per second. An earlier run without the tile gave 0.2% and 5, a difference within the variation between runs.

**On the owner's desktop**, with every widget on and every panel closed, the last reading, 30 seconds on 28 December 2026, gave 0.33% of one CPU core and 42 MiB of memory (PSS). It is a single short sample.

These figures cover the dock process only, not the compositor, GPU or battery. CPU values this low are at the limit of the counter's resolution. Hours of use have not been measured. The [technical study](docs/ESTUDO.md) (in Portuguese) has the method, every table and a memory leak found and fixed along the way.

## Architecture

Python and GTK, with no web view and no server. The core has no GTK dependency, so most rules are tested without a display.

```mermaid
flowchart LR
    X11["X11 windows (Wnck)"] --> apps
    MPRIS["Players (MPRIS)"] --> media
    PIXELS["Window contents (libX11)"] --> preview --> overview
    PROC["/proc and /sys"] --> core
    core <--> HISTORY["traffic.json"]
    LRCLIB["lrclib.net (opt-in)"] --> lyrics --> widgets
    EXT["Browser extension"] --> HOST["browser/host"] --> tabs
    tabs --> overview --> apps
    media --> widgets
    core --> widgets
    apps --> dock
    widgets --> dock
    settings --> dock
    glass --> dock
    dock --> xstrut --> WM["Reserved screen space"]
```

| Module | Responsibility |
| --- | --- |
| [`core.py`](araradock/core.py) | Window matching, metrics, process list, traffic history, preferences and geometry, without GTK |
| [`dock.py`](araradock/dock.py) | Main window, position, hiding and application lifecycle |
| [`apps.py`](araradock/apps.py) | Launchers, window tracking, zoom and drag |
| [`overview.py`](araradock/overview.py) | Hover panel: a card per window, or the text list with tabs |
| [`preview.py`](araradock/preview.py) | Window thumbnails read through libX11, scaled at once and never stored |
| [`widgets.py`](araradock/widgets.py) | Music, performance and network widgets and their panels |
| [`media.py`](araradock/media.py), [`covers.py`](araradock/covers.py) | MPRIS players, and optional covers from the known hosts |
| [`lyrics.py`](araradock/lyrics.py) | Optional lyrics from `lrclib.net`, kept in memory only |
| [`tabs.py`](araradock/tabs.py), [`browser/`](browser) | Tab queries over D-Bus, native bridge and extensions |
| [`glass.py`](araradock/glass.py), [`theme.css`](araradock/theme.css) | Materials, shadow and icons in Cairo, and GTK styles |
| [`settings.py`](araradock/settings.py) | Preferences window and monitor profiles |
| [`xstrut.py`](araradock/xstrut.py) | Screen space reservation through libX11 |
| [`integrate.py`](araradock/integrate.py) | Menu, autostart, browser registration and removal |

## Tests

| Suite | Command | Needs |
| --- | --- | --- |
| Unit, 76 tests | `/usr/bin/python3 -m unittest -v` | No display |
| Extension protocol | `node tests/browser-unit.js` | Node.js |
| Components, 105 tests, about 100 seconds | `ARARA_COMPONENTS=yes ./tests/check-ui.sh` | Isolated X server |
| Graphical | `./tests/check-ui.sh` | Isolated X server, Mutter for the full run |
| Benchmark | `ARARA_ONLY=yes ARARA_BENCH=yes ./tests/check-ui.sh` | Isolated X server |

[GitHub Actions](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml) runs the unit tests, the extension protocol test and a byte compile on every pull request and every push to `main`. The suites that need an X server run only by hand.

The component and graphical suites never touch your desktop. They use a temporary home folder, a private D-Bus and an isolated X server: `xvfb-run` if installed, then the nested server named in `ARARA_DISPLAY`, then a Xephyr window of their own. Run one at a time per display.

Counts are from 28 December 2026. Three timing sensitive checks have failed once each across many runs. One has since been fixed and the other two are being watched. If one fails for you, run the suite again and tell us which in the [issues](https://github.com/thierryrene/arara-dock/issues).

`/usr/bin/python3 tools/package.py` builds a portable archive at `dist/arara-dock-x11.zip`, without personal settings.

## Roadmap

The open items are on the [issues page](https://github.com/thierryrene/arara-dock/issues), in two milestones: [First public release](https://github.com/thierryrene/arara-dock/milestone/5) and [Wayland](https://github.com/thierryrene/arara-dock/milestone/6). In order of priority:

1. **Finish acceptance on real sessions:** previews of GPU accelerated windows and their cost with many large windows, several monitors, fractional scaling, light wallpapers, lyrics with real players, a full month of traffic totals and long use.
2. **Try the tab extension in real browsers**, including Snap packages, and then publish it.
3. **Translate the interface**, which exists only in Brazilian Portuguese.
4. **Consider other tab providers**, such as code editors, only where they can list and activate tabs reliably.

Wayland would need its own backend and is not promised. The [product plan](PLANO.md) (in Portuguese) has the open items and the history of fixes, and the [changelog](CHANGELOG.md) lists what changed. Bugs and ideas go to the [issues](https://github.com/thierryrene/arara-dock/issues/new/choose).

## Contributing

Reports from other distributions, monitors and players are especially useful, and so is help translating the interface. The [open issues](https://github.com/thierryrene/arara-dock/issues) show what is pending. Start with [CONTRIBUTING.md](CONTRIBUTING.md). For vulnerabilities, see [SECURITY.md](SECURITY.md).

## License

Arara Dock is released under the [MIT License](LICENSE).

## Acknowledgements

- [Plank](https://launchpad.net/plank), the inspiration, and [Plank Reloaded](https://github.com/zquestz/plank-reloaded), which keeps it going. Both were studied as references. Arara Dock is a new codebase, not a fork, and does not copy their code, themes or preferences.
- The GTK, PyGObject, Wnck and Cairo projects, which do the heavy lifting.
