<div align="center">

<img src="docs/assets/logo.svg" alt="Arara Dock logo: a scarlet macaw perched on a glass dock bar" width="140">

# Arara Dock

**A standalone dock for GNOME on X11, with your windows, music, system load and network use in one glass bar.**

[![CI](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml/badge.svg)](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Platform: GNOME on X11](https://img.shields.io/badge/platform-GNOME%20%C2%B7%20X11-4a86cf)
![Python 3.8 or later](https://img.shields.io/badge/python-3.8%2B-3776ab)
![Tests: unit, component, graphical](https://img.shields.io/badge/tests-unit%20%C2%B7%20component%20%C2%B7%20graphical-5b8c5a)

[Features](#features) • [Install](#install) • [Configure](#configure) • [Plank comparison](#compared-with-plank) • [Architecture](#architecture) • [Roadmap](#roadmap)

[Português do Brasil](README.md) • **English**

<img src="docs/arara.png" alt="Arara Dock in the Night theme: the applications grid button, six launchers, a music player, CPU and RAM rings, network speed with the data used today, this week and this month, the trash and the preferences button" width="100%">

</div>

> The pictures on this page are renders of the real GTK widgets over an illustrated background, made with the tools of the test suite. The exceptions are the one of the window highlight and the one of the dock on a side edge, captured on a nested X server with the window manager of GNOME. Track names, lyrics, browser tabs, players and process names are fictional, and the windows are illustrations. The numbers are made up too: the readings of CPU, memory, network and battery, the data totals and the counters on the icons. Most pictures show the interface in Brazilian Portuguese; the preferences and one of the bars are shown in English.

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
| Releases | The current one is 0.3.0, published on 30 December 2026. The earlier ones, 0.1.0 and 0.2.0, are from the 29th. All three are on the [releases page](https://github.com/thierryrene/arara-dock/releases), each with the [`.deb` package](#the-deb-package), the zip and the SHA-256 sums. What is still missing is in the [plan](PLANO.md) (in Portuguese); part of it has an issue in the [First public release](https://github.com/thierryrene/arara-dock/milestone/5) milestone. |
| Display server | X11 only. There is no Wayland backend, and the dock exits with a message if the session is not X11. |
| Tested on | A real session of Ubuntu 20.04 with GNOME, GTK 3.24 and Python 3.8, from the project folder, since 27 December 2026. Daily and prolonged use is still being validated. Continuous integration also runs the tests that need no display on Ubuntu 24.04 with Python 3.12, and installs the package and opens the dock for ten seconds in containers of Ubuntu 20.04, 22.04 and 24.04. The dock has not been tested yet on a GNOME session of another version or distribution. |
| Interface language | Brazilian Portuguese and [English](#language), following the session or your choice. English is new and has not been used on a real session yet. |
| Browser extension | Not published in any store. It is loaded by hand, and has been tested with a simulated browser, not with real ones. |
| Fractional scaling | Not tested. |
| Window previews | New. Checked with test windows on a nested X server, not yet with real GPU accelerated windows. They need a compositor, which GNOME always has. |
| Network widget and lyrics | New. Checked on a nested X server. Lyrics have not been tried with a real player yet, nor the totals over a full month. |
| Menu, counters, drag and drop, trash, folders, clipboard, theme files and hiding from maximized windows | New. Checked on a nested X server, with test windows. Not tried yet with real applications that publish counters, with the GNOME trash (GVfs), with drags from a file manager, with a password manager or with two physical monitors. |
| Bouncing icons, window highlight, side edges, the English interface and the Transparent theme | New. Checked only on a nested X server, with test windows and drawn backgrounds. Still to be tried: real apps, a real session with the dock on a side edge, two physical monitors, high density displays and real wallpapers. |
| Applications grid button, panels that follow the theme and less memory held after use | New in 0.2.0. Checked on a nested X server, with a stand-in for GNOME Shell in the case of the button, which has not been tried on a real session yet, on any version. After 32 hours on a real session of Ubuntu 20.04, 0.2.0 took 28 MiB (PSS) and 7 more in swap. |
| New icons for the buttons of the dock itself and tooltips that open clear of the bar | New in 0.3.0. Checked on a nested X server, on the four edges, and the icons also in the ten themes. Still to be done: daily use, over real wallpapers. |
| [Volume, brightness, Do Not Disturb and power tiles](#system-tiles), and the [icon menu](#icon-menu) that moves windows and opens recent files | In no release yet: for now, only in the project folder. Checked on a nested X server, with invented sound devices, simulated services and two simulated monitors. Still to be tried: real speakers and microphones, PipeWire, a laptop screen, a real GNOME session and two physical monitors. |
| Real session checks | Several acceptance items are [still open](PLANO.md), such as reconnecting a monitor and full screen on real displays. Some of them have an [issue](https://github.com/thierryrene/arara-dock/issues). |

## Features

### Apps and windows

- Click to open, focus or minimize. With several windows, the click opens a list to choose from.
- Pin apps by searching for a name or desktop ID, with or without accents, from the right-click menu or by [dragging them to the dock](#drag-and-drop). Drag the icons to reorder them.
- Running apps get a dot and the active app gets a dash, always on the side of the screen edge.
- Web apps installed from Chrome keep their own icon instead of being merged into the browser.
- A second click on a slow app does not open a second copy.
- Optionally, list only windows from the current workspace, or only those on the dock's monitor.

![The dock bar on its own, without a background: applications grid, launchers, music player, CPU and RAM, network, trash and preferences](docs/dock.png)

| Gesture on an icon | What happens |
| --- | --- |
| **Scroll** | Goes through the app's windows, starting with the most recently used. |
| **Middle click** | Opens one more window. An app that only accepts one may just come to the front. |
| **Right click** | Opens a menu with the app's own actions, its list of windows, [recent files and ways to move them](#icon-menu), **New window** (or **Open**), **Pin to dock** or **Unpin**, and **Close** (or **Close all**). |

The menu follows the GTK theme of the system, not the theme of the dock.

#### Icon menu

![Right-click menu of an icon, with the submenus for recent files and for moving the window](docs/icon-menu.png)

- **Move window to** (with several, as in **Move 3 windows to**) sends the app's windows to another workspace or monitor, or keeps them on **All workspaces**. Destinations only show when there is more than one.
- **On GNOME as it comes**, only the main monitor has workspaces. For windows on another monitor, the menu offers only the monitors. Tried in a nested Mutter, not in GNOME Shell.
- **Recent files** lists up to five files on this computer that the app opened, newest first. A click opens the file with it.
- **Only what the app registers** in the GTK list of recent files is there. The list is read when the menu opens, and nothing is kept. Files in network folders are left out.
- To remove the submenu, turn off **Recent files in the menu of an icon** under **Behavior**. It also does not show with recent files disabled in the system, for web apps or for terminals.

### Bouncing icons

The icon responds to what happens to the app, as in the macOS Dock:

- **When you open an app from the dock**, it bounces until the first new window appears, or for about 4.5 seconds. This applies to the click, the middle click, the menu and a file dropped on the icon.
- **When the app asks for attention**, it bounces three times. A new request makes the icon bounce again.

The dock does not change size or place during a bounce, and nothing runs once the icon has landed. To turn it off, use **Bounce launchers that open or need attention**, under **Appearance**. With animations off nothing bounces, and the marks still appear.

An app that takes longer than that to open stops bouncing before its window appears. With zoom on and the pointer on the icon, the bounce is lower.

### Attention, counters and progress

- **Amber outline on the icon:** a window of the app is asking for attention. The mark stays until you go to that window. If the dock is hidden, it appears for about three seconds, unless a full screen window is covering it.
- **Counter and progress bar:** shown when the app itself publishes them through the `LauncherEntry` interface, used for unread messages and downloads, for example. Above 99, the counter reads `99+`. The marks go away when the app takes them back or quits.

Counters are on by default. To remove them, turn off **Counters and progress on launchers** under **Behavior**. The dock only listens: it does not query any service or read your notifications.

### Drag and drop

| What you drop | Where | What happens |
| --- | --- | --- |
| An application, from the menu or the file manager | On the dock | It is pinned where it fell |
| A file | On an app's icon | It opens with that app |
| A folder | Between the icons, or on a pinned folder | It becomes a [folder on the dock](#folders-on-the-dock) |
| A file or a folder | On the trash | It goes to the [trash](#other-tiles-on-the-bar) |

Dropping a file never runs it. Terminals, interpreters and similar programs refuse whatever is dropped on them, because to them a file is code.

To arrange the pinned apps in groups, create dividing lines with **Add separator**, under **Applications**, and drag them like the icons. **Lock launchers**, under **Behavior**, prevents reordering, pinning and unpinning on the dock; files can still be opened with the apps.

### Hover panel

Rest the pointer on a running app and a panel shows **a card for each window, with the icon, the title and a live thumbnail**, without taking focus. Click a card to go to that window, click its × to [close it](#closing-windows-from-the-panel), or click the panel to use the keyboard: arrows, Enter, Delete and Esc. The window in use has its title in bold and a dot. With a panel open, moving the pointer to the next icon changes panels almost at once. Search appears with more than four windows, or whenever tabs are listed.

<img src="docs/previews-grid.png" alt="Window panel for six windows, with the search field and the count at the top: four cards show thumbnails, one shows the app icon with the word Minimizada (minimized), and one the icon with the words Em outro espaço (on another workspace). The card under the pointer is lit and has an × beside its title" width="100%">

<table>
<tr>
<td align="center" width="55%"><img src="docs/previews.png" alt="Window panel with two cards, each with the icon and the title above the thumbnail: drawings of a beach and of mountains" width="285"></td>
<td align="center" width="45%"><img src="docs/tabs.png" alt="Tab panel with a search field and twelve simulated tabs from two profiles, as a text list" width="245"></td>
</tr>
<tr>
<td align="center"><b>Live thumbnails</b><br>Updated every second while the panel is open.</td>
<td align="center"><b>Browser tabs</b><br>A text list, with the optional extension.</td>
</tr>
</table>

A card shows the app icon instead of a thumbnail when the window is minimized (**Minimized**), on another workspace (**On another workspace**) or could not be read (**No preview**). If you prefer the plain list of titles, turn off **Window previews in the panel** in the preferences. What the previews read, and for how long, is described under [Privacy](#privacy).

#### Window highlight on the screen

<img src="docs/highlight.png" alt="The dock at the top with the panel of three windows open: the card Praia is under the pointer, and the window Praia is shown whole on the screen, outlined in blue, while the other windows and the background are dimmed" width="100%">

Rest the pointer on a card, or choose it with the arrow keys, and its window is highlighted on the screen: at its real place and size, even behind others, outlined in a light shade of the accent color (light blue if the theme has none) while the rest of the screen is dimmed. No window is moved, raised or focused.

- **The highlight goes away** when the pointer leaves the cards, or when you type a search, click a card or close the panel.
- **Not highlighted:** minimized windows, those on another workspace and those almost entirely behind the panel and the bar. The screen is not dimmed for them.
- **It needs a compositor**, which GNOME always has.

To turn it off, use **Highlight the window when hovering its preview**, under **Behavior**.

#### Closing windows from the panel

Use the **×** beside the title, which appears on the card under the pointer or chosen with the keyboard. After you click the panel, the **Delete** key closes the selected window, one per key press: holding the key does not close the others. If the app asks something before closing, its question appears as usual.

#### Browser tabs in the panel

With the [optional extension](#browser-tabs-optional), the same panel lists and activates browser tabs, grouped by window and profile, and marks the ones playing sound. Tabs are always a text list, without thumbnails.

### Music, with optional lyrics

The tile shows the cover, the title and the artist. With the pointer over it, or with keyboard focus, the previous, play or pause and next buttons take the place of the text, and the tooltip tells the track. A click opens the panel, and a **middle click** on the cover plays or pauses.

With nothing playing or paused, only the square of the cover stays, dimmed. The panel then offers the open players that are stopped and can start. To hide the tile in that case, turn off **Media: keep the tile when nothing is playing** under **Widgets**.

<table>
<tr>
<td align="center" width="50%"><img src="docs/player.png" alt="Player panel with cover art, progress bar and playback controls" width="250"></td>
<td align="center" width="50%"><img src="docs/player-lyrics.png" alt="The same panel with lyrics below the controls: the current line is in bold, with the lines around it dimmed" width="250"></td>
</tr>
<tr>
<td align="center"><b>Player</b><br>Works with players that support MPRIS. Choose the source when there are several, and seek when the player allows it.</td>
<td align="center"><b>Lyrics</b><br>Off by default. Synced lyrics follow the playback position.</td>
</tr>
</table>

Lyrics come from [LRCLIB](https://lrclib.net), an open lyrics database. Turn on **Show song lyrics (LRCLIB)** under **Widgets** in the preferences. When only plain lyrics exist, the panel shows them as text you can scroll. For instrumental tracks and songs it cannot find, it shows a short note. This feature [sends track details to that site](#privacy), so read about it before turning it on.

Spotify's own lyrics are not used, because Spotify has no public API for them. There is no like button and no link to your Spotify account.

The dock reads playback information from MPRIS and never captures audio. A cover of more than 36 million pixels (6000x6000) is not shown, nor is one that takes more than 10 seconds to decode.

### System load

<div align="center"><img src="docs/monitor.png" alt="Performance panel in two columns: CPU and RAM history, swap, memory pressure and logical cores on the left; the five heaviest processes and load, uptime, temperature, disk, network and battery on the right" width="680"></div>

Rings on the dock show CPU and RAM. The panel behind them adds the last 60 samples, logical cores, swap and memory pressure (PSI).

The right column of the performance panel answers "what is slowing this machine down?":

- **Five heaviest processes**, grouped by name, so `chrome ×54` is one line. They are ordered by CPU, as a share of the whole machine, and then by memory.
- **System:** load average, uptime, CPU temperature, disk space on `/`, network speed and battery. A line is hidden when the machine does not provide it.

Two limits to keep in mind. Names are the short ones the kernel keeps, up to 15 characters. Memory is the resident memory of each process added up, so pages shared between processes count once per process and the total for a browser looks larger than it is. CPU shows a dash until there are two readings to compare, about a second after the panel opens.

Alerts are optional. They fire after three samples in a row at 95% CPU or 90% RAM, and only rearm ten points below the limit.

### Network

<img src="docs/network.png" align="right" width="330" alt="Network panel: download and upload graphs, current and peak rate, totals for today, this week and this month, the interfaces counted and the date records began">

A tile on the dock shows speed and data use, with no panel to open:

- **Speed**, on the left: download (↓) and upload (↑).
- **Data used**, on the right, in three small rows: **T** for today, **W** for this week and **M** for this month. In Portuguese, and in most of the pictures, the letters are H, S and M. Each one adds download and upload. Rest the pointer on the tile to see what the letters mean.

To fit, the tile shortens the units: `460K/s` is 460 KiB/s and `1.2G` is 1.2 GiB. The totals start at MiB, so very little traffic shows as `0M`.

Click the tile for the details:

- **The last 60 seconds** as two graphs on the same scale, with the current and peak rate.
- **Totals** for today, this week (from Monday) and this month, with download and upload apart.
- **What is counted:** the interfaces included and the date the records began.

When the machine has physical interfaces, only those are counted, so traffic through containers, bridges and VPN tunnels is not added twice.

Two options under **Widgets** change that behavior:

- **Network: units.** The default is bytes. **Bits (mb)** shows `1.6 mb/s`, in base 1000, like some GNOME top bar monitors. Divide by 8 to get bytes.
- **Network: interfaces counted.** **All (includes Docker)** counts every interface except loopback, and traffic between containers enters the sum. Changing the option does not erase the totals: counting goes on from there with the new set.

The totals are the dock's own count, not your provider's. If the dock was closed for a while, the traffic from that time is added to the current day when it opens again. That only works until the computer restarts: anything transferred between a restart and the dock opening is not counted.

The tile is on by default. To remove it, turn off **Network: speed and usage** under **Widgets**.

<br clear="both">

### Other tiles on the bar

![The bar in the Forest theme with almost every tile on: the applications grid, one icon with a counter and progress, another with the amber attention outline, five folders, the player with nothing playing, CPU and RAM, network, clock, battery, workspace, show desktop, clipboard and trash](docs/tiles.png)

Under **Widgets** you turn each tile of the bar on or off and set their order. A tile that is off is not even created: it reads nothing and has no timer.

| Tile | Default | What it does |
| --- | --- | --- |
| **GNOME applications grid** | On | Opens the [applications grid](#applications-grid) of GNOME Shell. |
| **Pinned folders** | On | Shows the [folders](#folders-on-the-dock) you pin. With none, it takes no space. |
| **Media**, **CPU and memory**, **Network** | On | Described above. |
| **Clock** | Off | Time and date. Follows changes of the clock and the time zone, and waking from suspend. |
| **Battery** | Off | Charge and state, read once a minute. Hidden on computers without a battery. |
| **Volume and microphone** | Off | Adjusts [the sound and the microphone](#volume-and-microphone). |
| **Brightness and Night Light** | Off | Adjusts [the brightness and Night Light](#brightness-and-night-light). |
| **Do Not Disturb** | Off | Turns [the notifications on the screen](#do-not-disturb) on and off. |
| **Workspaces** | Off | A number per workspace. Click to go to one, or scroll to switch. |
| **Show desktop** | Off | Hides the windows and, on the next click, brings them all back. |
| **Clipboard history** | Off | Keeps [the last texts you copied](#clipboard-history). |
| **Trash** | On | Shows whether there is anything in it, and the tooltip says how many items. |
| **Lock, suspend and power off** | Off | Opens [the session and power actions](#lock-suspend-and-power-off). |

The grid, show desktop, the history, the trash, volume, brightness, Do Not Disturb, power and the preferences have icons of their own, as large as the apps and with the same zoom under the pointer. A full trash shows papers.

Click the **Trash** to open it, or drop files from this computer on it. On right click, **Empty trash…** always asks for confirmation.

If the screen is too narrow for everything, or too short with the dock on a side edge, the list of apps shrinks first and scrolls, always with room for three. If there is still not enough room, the tiles scroll too. The preferences button always stays in sight, and so does the grid button when it is at the start of the bar.

### Applications grid

The button with nine colored squares, at the start of the bar, opens the applications grid of GNOME itself, the same one as Super+A. To move it, open the **Widgets** tab and choose **Among the widgets** under **Grid: button position**: it then follows the **Order on the bar** list, at the end of the same page. To remove it, turn off **GNOME applications grid**.

How it gets to the grid depends on the version of GNOME Shell:

| X11 session | What the click does |
| --- | --- |
| GNOME Shell 3.36 to 40 (Ubuntu 20.04) | Asks GNOME Shell for the grid directly. |
| GNOME Shell 41 or later (Ubuntu 22.04 and 24.04) | GNOME Shell refuses that request from ordinary programs. The dock then presses the shortcut you have for showing all applications. |

The click opens the overview, one step away from the grid, when the shortcut cannot be sent:

- the shortcut is disabled;
- the shortcut has no Super, Ctrl or Alt, and is not a function or media key;
- the key of the shortcut is not in the keyboard layout in use (the letters A to Z also work in layouts such as Greek and Russian);
- you are holding Shift, Ctrl, Alt or Super;
- the libXtst library, from the package `libxtst6`, which the [`.deb`](#the-deb-package) recommends, is missing.

If not even the overview opens, the dock shows a message. On other desktops, such as KDE, XFCE and Budgie, the button is not shown, and its option is disabled in the preferences.

The request to GNOME Shell was tested with a stand-in for it, and sending the shortcut with the window manager of GNOME on a nested X server. The button has not been tested yet on a real session of GNOME Shell.

### Folders on the dock

<img src="docs/folder.png" align="right" width="250" alt="Panel of the usr folder: a list of subfolders, with the Abrir pasta (open folder) button below">

Pin up to five folders with **Pin folder…**, under **Applications**, or by dragging them to the dock. A click opens a list of the contents:

- **Folders first, then files**, without hidden items and with up to 40 rows.
- **Click a subfolder** to enter it, and the back button to leave.
- **Click a file** to open it with the default application.
- **Open folder** shows everything in the file manager.

The folder is read only when you open it, and nothing watches it afterwards. If it is slow to answer, as on a network that is down, the dock keeps working while it waits.

<br clear="both">

### Clipboard history

<img src="docs/clipboard.png" align="right" width="290" alt="Clipboard panel, in Portuguese, with three copied texts, a note that the history is kept in memory only and the button that clears it">

Off by default. When on, it keeps the 15 most recent texts you copied. Click one to copy it again, or **Clear history** to empty the list.

The history is kept in memory only: it is gone when you turn the tile off or quit the dock. Images, files and texts above 64 KiB are ignored. **Passwords are left out only if the password manager marks them as such**; read what that means under [Privacy](#privacy) before turning it on.

<br clear="both">

### System tiles

![The bar with the volume, brightness, Do Not Disturb and power tiles, and their panels](docs/system.png)

All four are off by default. Turn them on under **Widgets**. They ask for nothing from time to time: they wait for signals or for your click.

#### Volume and microphone

The icon shows the level of the sound, whether it is muted and whether the microphone is muted. **Scroll** over it to change 5 points, or **middle click** to mute. A click opens a panel with volume and microphone, the choice of device when there is more than one and a shortcut to the sound settings. A volume above 100%, set elsewhere, can only go down from here.

It needs PulseAudio, or PipeWire through its PulseAudio side, and the libraries `libpulse.so.0` and `libpulse-mainloop-glib.so.0`. Without them, the tile does not show. There is no per-app volume. Tried only against a private PulseAudio server with invented devices, not on PipeWire.

#### Brightness and Night Light

The icon shows when Night Light is in use, and the tooltip tells the brightness. **Scroll** over it to change the brightness in steps of 5 points, never below 5%. A click opens the brightness, the **Night Light** switch with its schedule, **Turn off until tomorrow** and a shortcut to the display settings. Middle click does nothing.

It uses the settings services of GNOME. It only adjusts the screen that GNOME itself can adjust, such as the one of a laptop, not external monitors. Without such a screen, the tile is only Night Light, and scrolling does not change the brightness. Tried only against simulated services.

#### Do Not Disturb

A click turns the notifications that GNOME shows on the screen on or off. It is the same switch as the system's **Do Not Disturb**, and the icon follows changes made elsewhere. Scroll and middle click do nothing.

It needs the GNOME notification schema; without it, the tile does not show. If an administrator locks the option, the button is disabled.

#### Lock, suspend and power off

A click opens a panel with **Lock screen**, **Suspend**, **Log out**, **Restart** and **Power off**. Focus starts on one of the first two, which act at once. For the other three, GNOME asks for confirmation, and the dock does not ask again. Scroll and middle click do nothing.

It uses GNOME and `logind`. An action without its service does not show, and one the system does not allow is disabled. Suspend may ask for your password, depending on the system. Tried only against simulated services.

### Themes and glass

<img src="docs/assets/themes.svg" alt="Color swatches of the ten themes: Noite, Oceano, Neve, Vidro, Ameixa, Mata, Brasa, Areia, Lavanda and Transparente. The one of Transparente has no bar: it shows icons directly on a background that is half light and half dark, and the name on a dark plate" width="100%">

Ten themes. The dark ones are **Night** (*Noite*, the default), **Ocean** (*Oceano*), **Glass** (*Vidro*), **Plum** (*Ameixa*), **Forest** (*Mata*), **Ember** (*Brasa*) and **Transparent** (*Transparente*); the light ones are **Snow** (*Neve*), **Sand** (*Areia*) and **Lavender** (*Lavanda*). The names in Portuguese are the ones in the pictures and in the settings file. Each one combines with four opacity levels, four corner radii, three icon sizes and up to 150% hover zoom. Icon slots are fixed, so zooming never pushes the bar around.

The panels (performance, network, music, windows, folders, trash, clipboard, sound, screen and power) follow the chosen theme: light in the light themes, dark in the dark ones. They are always solid, in every theme and at any opacity, so their text never mixes with what is behind it.

![Arara Dock in the Glass theme over an illustrated landscape, with the applications grid button at the start of the bar](docs/vidro.png)

**Transparent** removes the body, the edge and the shadow of the bar: the icons stand right on the desktop, with only their own soft shadow. Each tile, such as music, network or the clock, has a dark plate of its own, so the text stays readable over light and dark backgrounds. Pinned folders and the buttons of the dock itself (grid, volume, brightness, Do Not Disturb, show desktop, history, trash, power and preferences) have no plate, like the apps.

![The bar in the Transparent theme over the same landscape: the applications grid and five apps float with nothing behind them, one with a counter and a progress bar; the player, CPU and RAM, network and clock each have a dark plate; the trash and the preferences button, on the right, have no plate either](docs/transparente.png)

- **The marks get a dark line around them:** this way the dot of a running app, the dash of the active one and the amber attention outline show over light and dark backgrounds.
- **Background opacity** and **Bar corners** apply to the plates. With the opacity at 65%, their real opacity is 70%; at 98%, about 90%. With the dock on a side edge, the corners of the player's plate do not change.
- **The panels** are solid, in the same near black as the plates.
- **The space reserved on the screen** is the same as with the other themes.
- **Without a compositor**, the bar has an ordinary background.

Other options apply to every theme:

- **Light or dark with the system.** With **Follow the system light or dark mode**, you choose a theme for each mode and the dock switches along with the system. In this mode, the two themes apply to every monitor. Transparent suits both modes, because it does not depend on what is behind it.
- **Accent color.** Use the one from the theme or choose blue, teal, green, orange, pink or purple. The dock lightens or darkens the color only as far as needed for it to show on the theme.

![The bar in the light theme Lavender, with almost every tile on, starting with the applications grid](docs/theme-light.png)

The system reports the mode through GNOME's `color-scheme` key. Older versions, such as 3.36, do not have it; there, the dock goes by the name of the GTK theme, such as `Yaru-dark`.

<details>
<summary><b>Make your own theme</b></summary>

A theme is a `.json` file in `~/.config/arara-dock/themes/`. It appears in the list of themes in the preferences, and the dock reads it again every time you save it. Example:

```json
{
  "version": 1,
  "name": "My theme",
  "mode": "dark",
  "body": "#252f44",
  "rim": "#111728",
  "reflection": "#a9d3ff",
  "accent": "#ffb168"
}
```

| Key | Values | If missing |
| --- | --- | --- |
| `body`, `rim`, `reflection` | `#rrggbb`: the three colors of the glass (body, edge and reflection) | Those of Night or Snow, with a warning |
| `name` | Name in the preferences, up to 32 characters | The file name |
| `mode` | `dark` or `light` | `dark` |
| `text` | `#rrggbb`: text color of the bar and the panels | Light or dark, depending on `mode` |
| `accent` | `#rrggbb`: accent color | The dock's default colors |
| `panel` | ID of another theme of the same mode, light or dark, whose colors the panels should use | The theme itself |
| `transparency` | 0 to 0.35: share of the chosen opacity that the theme takes away; with `floating`, it lowers the greatest opacity of the plates | 0 |
| `shine` | 0 to 0.4: strength of the shine | 0.12 |
| `floating` | `true` or `false`: no bar, with a plate in the color of `body` behind each tile except pinned folders and the buttons of the dock itself | `false` |

An invalid value falls back to the default and does not stop the dock from opening. Problems are written only to the terminal, so run `./arara-dock` from one while you edit.

A `panel` that is unknown or of the other mode is ignored without a warning, and the panels use the colors of the theme itself. Older files of light themes that named a dark one keep working, now with light panels.

Panels show all of `body` and `rim`, even in a theme with `floating`. If the text does not have a contrast of 4.5:1 with both, the terminal warns you and the dock adjusts the panels only: it changes the text color or uses a single background color. The bar stays as the file says. Whether a panel is light or dark depends on the colors of the theme, even if `mode` says otherwise.

</details>

The glass is real transparency drawn with Cairo. It does not blur what is behind it, because that would mean capturing the screen all the time. For daily use over light windows, prefer 90% opacity: below that, small text on the bar in Glass can lose contrast. The panels do not change with this option.

### On any edge of the screen

<img src="docs/side.png" alt="The dock as a column on the left edge, with the applications grid at the top, apps, CPU and RAM, network, trash and preferences, and the panel of three windows open beside it" width="100%">

The dock sits at the top, at the bottom, on the left or on the right. Choose it in **Position**, under **Appearance**. On the side edges it becomes a column as wide as an icon, and panels, menus and tooltips open beside it.

To fit the column, some tiles show less:

| Tile | On a side edge |
| --- | --- |
| **Media** | Only the cover. The track is in the tooltip, and the controls are in the panel. |
| **CPU and memory** | The numbers go below the rings, in their colors: CPU above, RAM below. |
| **Network** | Only the speeds. The totals are in the panel. |
| **Clock** | The time, the day of the week and the day of the month. |
| **Battery** | The charge goes below the icon. |

Whatever does not fit the height of the screen scrolls. The mouse wheel scrolls the column when the pointer is between the icons or on the other tiles, because on an icon it switches windows. On an edge that two monitors share, the dock does not reserve space.

### One profile per monitor

Theme, opacity, corners, edge, size, zoom and hiding are remembered for each physical monitor, even if it changes position in the list or becomes the primary one. There is one dock at a time, and you choose its monitor.

With **Only windows on this monitor**, under **Behavior**, the indicators, lists and previews consider only the dock's monitor. A window that spans two monitors counts on the one showing most of it.

### Stays out of the way

| Hiding mode | What happens |
| --- | --- |
| **Never** | The dock reserves its space, so maximized windows do not slide under it and stop 6 px short of the bar. The exception is when another monitor sits between the dock and the edge of the whole screen. |
| **When overlapped** | It hides when any visible window in the workspace covers it. |
| **With a maximized window** | It hides only while a maximized or full screen window would cover it on its monitor. Windows that take half of the screen do not count. It comes back when the window gets out of the way or when you move the pointer to the edge. |
| **Automatically** | It hides until you move the pointer to the middle of the chosen edge. |

Only the **Never** mode reserves space. A separate option hides the dock in full screen. Panels open 10 px away from the bar, on any edge.

### Movement

What changes on the dock travels to its new place instead of jumping there:

- **Icons and tiles** glide when an app opens or closes, when you reorder the pins or when the player tile changes size, and the bar grows or shrinks with them.
- **Panels** come from the side of the bar, or from the place of the one that has just closed, and fade away.
- **The bar** slides towards its edge as it hides. When the theme changes, the old bar fades over the new one.
- **Covers and lyrics** follow the song in the same way.

These movements are short, one to two tenths of a second, and none of them runs while the dock is at rest. To turn them all off, use **Animations and zoom**, under **Appearance**. The dock also stays still when the animations of GNOME itself are off.

### Language

![The bar in English, with every tile on, starting with the applications grid: the letters of the network totals are T, W and M, and the date is Sat 26 Dec](docs/bar-en.png)

The interface is in Brazilian Portuguese and in English. It follows the language of the session; a session in any other language gets English. To choose one, use **Language**, under **Behavior**. The change takes effect as soon as you click **Apply**, without a restart.

Dates, numbers and the letters on the network tile follow the language. The names of the apps and the parts that belong to GTK, such as the folder chooser, stay in the language of the session.

Want to help with another language? See [how to translate](CONTRIBUTING.md#translations).

## Privacy

- **No telemetry**, and no capture of the screen for the glass effect.
- **Window previews read the contents of other windows.** To draw the thumbnails, the dock reads the windows of the app whose panel is open. This happens on your computer and only while that panel is open: once when it opens, then once per second, and again if its list of windows changes. Each reading is scaled down right away. Only the small copy is kept, in memory, and it is dropped when the panel closes. Nothing is written to disk or sent anywhere.
- **The highlight reads the window at full size.** While a window is highlighted on the screen, a whole picture of it, and only of it, is kept in the memory of the X server. The window is read when the highlight starts, once per second while it lasts and again shortly after it moves or changes size. The picture is dropped as soon as the highlight ends. Nothing is written to disk or sent. The highlight is on by default and has its own switch; without the previews it does not work either.
- **Private browser windows appear in thumbnails like any other window.** X11 does not tell the dock which ones are private. Previews are on by default; to stop them, turn off **Window previews in the panel** under **Behavior**.
- **Process names only.** While the performance panel is open, the dock reads the name and the CPU and memory counters of each process, never its command line.
- **Recent files are read only for the menu.** The dock reads the GTK list when the menu of an icon opens and keeps nothing from it.
- **The volume tile captures no audio.** It reads the devices, the levels and what is muted.
- **Traffic totals stay on this computer.** The network tile saves the bytes received and sent per day in `~/.local/share/arara-dock/traffic.json`, a file only your user can read, for about 400 days. It records amounts, never sites or programs, and is never sent anywhere.
- **The clipboard history is off by default.** When on, it keeps up to 15 texts, in memory only. What a password manager marks with `x-kde-passwordManagerHint` is dropped, but **a program that does not use that mark has its password kept like any other text**, until you clear the history, turn it off or quit the dock.
- **What you drop on the dock is not trusted.** Only an application that is already installed can be pinned, and what the dropped shortcut says inside is not read. A dropped file is never run, and only local files and common remote addresses, such as `https` and `smb`, are handed to an app.
- **The trash only touches what you ask it to.** It moves to the trash what you drop on it, refuses your home folder and deletes for good only after you confirm.
- **The grid button acts only when clicked.** It talks only to the GNOME Shell of your session. When GNOME Shell refuses the request, the dock presses a single key combination, the one you have set for showing the applications.
- **Counters are data from other programs.** Any program in your session can publish them. The dock checks and limits what it receives, keeps it in memory only and never runs anything.
- **Themes are only colors, numbers and options.** A theme file contains no code.
- **Two possible outbound connections, both off by default.** Neither follows redirects, and what they return is kept in memory only. Each server also sees your IP address.
  - **Spotify covers:** the dock fetches images only from `i.scdn.co` and `i.spotifycdn.com`, which receive the image identifier.
  - **Lyrics:** while the player panel is open, the dock sends the title, artist, album and duration of the current track to `lrclib.net`, once per track. This applies to whichever player is selected, not only Spotify. Nothing is sent while the panel is closed.
- **Tabs are opt-in.** The extension sends titles, tab and window IDs, and active and audio flags, never the address field. Private tabs are left out, and Arara Dock does not store any of it.
- **Local settings.** Preferences are one file that only your user can read. The paths of pinned folders are in it too.

A window or tab title can itself be personal. Turn off **Show window and tab titles** to hide them. That does not hide the thumbnails or the highlight, which have their own switches.

## Install

**Requirements:** an X11 session with D-Bus, Python 3.8 or later, PyGObject, Cairo, GTK 3, GdkPixbuf, Wnck 3 and librsvg, for application icons in SVG. No pip packages. libXtst is optional: without it, on GNOME Shell 41 or later, the [grid button](#applications-grid) only opens the overview. The [`.deb` package](#the-deb-package) recommends `libxtst6`, which `apt` installs along with it in its default configuration; to run from the folder, install it separately if it is missing. `libpulse-mainloop-glib0` is also optional and recommended by the `.deb`: without it, the [volume](#volume-and-microphone) tile is not offered. On Ubuntu 20.04:

```sh
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 gir1.2-wnck-3.0 librsvg2-common
```

**Run it** from the project folder, without sudo:

```sh
git clone https://github.com/thierryrene/arara-dock.git
cd arara-dock
./arara-dock
```

The command is `arara-dock`, never just `arara`: that name belongs to an unrelated TeX automation tool.

Close any Plank on the same edge first. Opening Arara Dock while it is running shows its preferences. `./arara-dock --version` prints the version number.

### The `.deb` package

Download the `.deb` from the [releases page](https://github.com/thierryrene/arara-dock/releases) and, to check the file, `SHA256SUMS` too. In the downloads folder:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.3.0_all.deb
```

If you would rather build the package, run `tools/build-deb.sh` in the project folder. It needs only `dpkg-deb` and no sudo, and leaves the file in `dist/`.

The package installs the `arara-dock` command and the entry in the applications menu. On installation, the Python of your machine compiles the modules to bytecode, which saved about 45 ms per start on the development machine. They are compiled again when an upgrade of Ubuntu changes the Python version. Removing the package deletes those files too.

**What was tested:** before each release, continuous integration installs the package with `apt`, without the recommended packages, in clean containers of Ubuntu 20.04, 22.04 and 24.04, opens the dock for ten seconds on a virtual X server, upgrades it, removes it and checks that nothing is left. **What was not:** installing it on a computer with a GNOME session in use, upgrading Ubuntu itself with the package installed, and other distributions, Debian included.

The zip on the same page is the project folder, to run without installing. It does not install the requirements above, or `libxtst6` or `libpulse-mainloop-glib0`. Continuous integration builds it twice, checks that the copies are identical and computes its SHA-256 sum, but does not extract or run it.

- **If you were running the dock from the folder**, run `./integrar uninstall` there first. The old shortcuts take precedence over the packaged ones and would keep opening the dock from the folder.
- **After upgrading the package**, quit the dock and open it again: the one that is open stays on the previous version. If you use the browser extension, register the browser again to renew the copy of the bridge.
- **Before removing the package**, quit the dock and run `/usr/lib/arara-dock/integrar uninstall`. `apt` does not delete what was created in your account. The command removes the menu entry, the login entry and the browser hosts, but [keeps](#integration-with-your-account) your settings, your themes and the traffic history.

### Integration with your account

If you like the dock, integrate it with your account. The commands work in the project folder; with the package, use `/usr/lib/arara-dock/integrar` instead of `./integrar`:

| Command | Effect |
| --- | --- |
| `./integrar menu` | Adds Arara Dock to the applications menu |
| `./integrar login` | Starts it when you log in |
| `./integrar no-login` | Stops starting it at login |
| `./integrar uninstall` | Removes the menu entry, the login entry and the browser hosts |

From the project folder, the shortcuts point to it, so run the command again if you move it. With the package, they point to the installed command. Before uninstalling, remove the extension from the browser and quit the dock with **Quit Arara Dock** in the preferences. Uninstalling keeps the project folder, your settings and your themes in `~/.config/arara-dock`, and the traffic history in `~/.local/share/arara-dock`; delete them by hand if you want them gone.

## Configure

Click the button with two sliders at the end of the dock. Nothing is saved until you click **Apply**, and **Undo changes** discards pending edits. What you change on the dock itself is the exception, such as dragging, pinning or unpinning: it saves at once, and works only while the preferences are closed.

<table>
<tr>
<td width="50%"><img src="docs/settings-en.png" alt="Appearance tab with a live preview and options for monitor, theme, light or dark mode, accent color, position, size, corners and opacity; the others appear when you scroll"></td>
<td width="50%"><img src="docs/behavior-en.png" alt="Behavior tab with options for full screen, window filters, counters, icon lock, panel, previews, window highlight, titles, tabs, language and starting at login"></td>
</tr>
<tr>
<td align="center"><b>Appearance</b>, with a preview before you apply</td>
<td align="center"><b>Behavior</b>, for windows, marks and the panel</td>
</tr>
<tr>
<td width="50%"><img src="docs/widgets-en.png" alt="Widgets tab with the applications grid and the position of its button at the top, a switch for each tile of the bar and the options for covers, lyrics, alerts and network; the others appear when you scroll"></td>
<td width="50%"><img src="docs/apps-en.png" alt="Applications tab with a search field, the list of pinned apps, the Add separator button and the Pin folder button"></td>
</tr>
<tr>
<td align="center"><b>Widgets</b>, to turn tiles on and order them</td>
<td align="center"><b>Applications</b>, to pin, separate and reorder</td>
</tr>
</table>

<details>
<summary><b>Settings file reference</b></summary>

Preferences live in `~/.config/arara-dock/settings.json`, or under `$XDG_CONFIG_HOME` if you set it. Quit the dock before editing the file by hand.

| Key | Values | Default |
| --- | --- | --- |
| `theme` | `noite`, `oceano`, `neve`, `vidro`, `ameixa`, `mata`, `brasa`, `areia`, `lavanda`, `transparente`, or `user:` and the name of your theme file, without `.json` | `noite` |
| `follow_system` | true, false (light or dark theme with the system) | false |
| `theme_light`, `theme_dark` | the same values as `theme`, used with `follow_system` | `neve`, `noite` |
| `accent` | `theme` (the one of the theme), `blue`, `teal`, `green`, `orange`, `pink`, `purple` | `theme` |
| `language` | `auto` (the one of the session), `pt_BR`, `en` | `auto` |
| `edge` | `top`, `bottom`, `left`, `right` | `top` |
| `size` | 32, 42, 52 | 42 |
| `zoom` | 100, 115, 130, 150 | 130 |
| `opacity` | 65, 80, 90, 98 | 90 |
| `corners` | 4, 12, 20, 28 | 12 |
| `hide` | `none` (never), `smart` (when overlapped), `dodge` (with a maximized window), `auto` (automatically) | `none` |
| `delay` | 150, 350, 600, 1000 (ms before the hover panel) | 350 |
| `monitor` | -1 for the primary monitor, or its index | -1 |
| `previews` | true, false (window thumbnails in the panel) | true |
| `highlight` | true, false (highlights the window of the card on the screen; needs `previews`) | true |
| `bounce` | true, false (bouncing icons; needs `animations`) | true |
| `network` | true, false (network tile and traffic history) | true |
| `netunit` | `bytes`, `bits` | `bytes` |
| `netscope` | `physical` (physical interfaces only), `all` (every one except loopback) | `physical` |
| `lyrics` | true, false (lyrics from `lrclib.net` in the player panel) | false |
| `badges` | true, false (counters and progress on the icons) | true |
| `recents` | true, false (recent files in the menu of an icon) | true |
| `media_idle` | true, false (media tile with nothing playing; needs `media`) | true |
| `locked` | true, false (locks the icons and the folders) | false |
| `monitor_windows` | true, false (only windows on the dock's monitor) | false |
| `fullscreen`, `animations`, `hover`, `titles`, `media`, `metrics` | true, false | true |
| `workspace`, `tabs`, `alerts`, `remote` | true, false | false |
| `appgrid` | true, false (button of the GNOME applications grid) | true |
| `appgrid_place` | `start` (start of the bar), `order` (the place given by `widget_order`) | `start` |
| `stacks`, `trash` | true, false (folder and trash tiles) | true |
| `clock`, `battery`, `workspaces`, `desktop`, `clipboard` | true, false (the other tiles) | false |
| `volume`, `screen`, `quiet`, `power` | true, false (volume, brightness, Do Not Disturb and power) | false |
| `widget_order` | list with the order of the tiles: `appgrid`, `stacks`, `media`, `metrics`, `network`, `clock`, `battery`, `volume`, `screen`, `quiet`, `workspaces`, `desktop`, `clipboard`, `trash`, `power` | that order |
| `pins` | list of `.desktop` IDs and separators (`separator_1`, `separator_2`…); an empty list means no pinned apps | up to six GNOME favorites |
| `folders` | list of up to five absolute folder paths | empty |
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
| Screen edges | Top, bottom, left, right | Top, bottom, left, right |
| Several docks at once | No | Yes |
| Icon size | 32, 42 or 52 px | 24 to 128 px |
| Hover zoom | Up to 150% | Up to 200% |
| Hiding modes | 4, plus full screen | 6 |
| On hover | Panel with thumbnails, the window highlighted on the screen and, optionally, tabs | Tooltip |
| Right-click menu with app actions | Yes | Yes |
| Themes | 10 bundled, your own in JSON, and switching between light and dark with the system | 3 bundled |
| Music player on the dock | Built in (MPRIS), with optional lyrics | Not among the bundled docklets |
| CPU and RAM | Rings, history, cores, swap, PSI, alerts and the five heaviest processes | CPU monitor docklet |
| Network | Speed and data used per day, week and month on the dock, with graphs in the panel | Not among the bundled docklets |
| Trash, clock, battery, show desktop and clipboard history | Bundled tiles | Bundled docklets |
| Applications button | Bundled; opens the GNOME applications grid | Bundled docklet |
| Extensible with docklets | No; the fifteen tiles are part of the dock | Yes, seven bundled |
| Settings per monitor | Yes, in one dock | Through separate docks |
| Interface languages | Brazilian Portuguese and English | About 60 translations |
| License | MIT | GPL-3.0 |

Need third party docklets, several docks at once or other languages on X11? [Plank Reloaded](https://github.com/zquestz/plank-reloaded) is probably the better choice.

## Performance

Medians of three 20-second runs on 28 December 2026, with the code from before 0.2.0, in a nested X server, with closed panels and no interaction:

| Configuration | CPU (one core) | Context switches per second | RSS | PSS |
| --- | ---: | ---: | ---: | ---: |
| Default, before the newest features | 0.2% | 6 | 53.4 MiB | 24.6 MiB |
| Default | 0.3% | 6 | 53.6 MiB | 24.7 MiB |
| Default, with a player reporting a track | 0.25% | 6 | 62.2 MiB | 27.3 MiB |
| Dock on the left edge | 0.2% | 6 | 53.0 MiB | 24.4 MiB |
| Every tile on | 0.3% | 6 | 62.3 MiB | 27.5 MiB |

In this table, "the newest features" are the bouncing icons, the window highlight, the side edges and the language. The grid button, the memory changes of 0.2.0, the system tiles and the icon menu are not in it. When idle, the newest features of the table cost nothing that can be told apart from the variation between runs. The batch before them, with the menu, the counters, the trash, the folders and the theme files, had cost about 1.5 MiB of PSS.

**What works all the time, in the default configuration,** is the CPU and memory tile, the network tile and the full screen check, once per second each. The network totals come from memory, and the history is written at most once a minute.

**A bounce or a highlight costs only while it lasts.** With an icon bouncing, the dock used about 5% of one core; idle, 0.3%. With a panel of three previews open it was 0.8%, and 1.7% with a window highlighted. These figures are from before 0.2.0, when the picture of the highlight was still read into the dock.

**So do the other movements.** An app that comes to the bar or leaves it, with the player in sight, makes everything glide for 0.2 seconds, which takes 60 to 70 ms of CPU; with animations off, 5 to 8 ms. Opening and closing a panel takes close to 20 ms, against 10 to 12. These are means of 12 repetitions on the nested server, on 30 December 2026. When idle, no difference from 0.3.0 showed.

**Everything else waits for signals.** Counters, trash, themes, windows, volume, brightness and Do Not Disturb only make the dock work when something changes. Among the optional ones, the clock and the battery wake once a minute, and the clipboard history only when something is copied. With the **With a maximized window** hiding mode, the dock follows the pointer about five times per second, but only while a window covers it.

**Previews, the process list, lyrics and folders do no work while their panel is closed.** With the panels open, on the nested server, in a measurement from before 0.2.0, reading and scaling a 1366x740 window took about 5 to 9 ms (median), and a scan of roughly 490 processes about 9 to 10 ms. Each window is read once per second, and the processes too. Neither cost has been measured on a real session with large, high resolution windows.

**When a panel closes, free memory goes back to the system.** To draw the previews, the dock reads each window at full size, about 8 MiB for one of 1920x1080. Those pictures are dropped, but the C library kept the free space. The dock now returns it once when the last panel closes, and once after it first appears on the screen; none of this runs while idle. On a nested X server, on 29 December 2026, with three 1920x1080 test windows and ten uses of the panel with the highlight in a row, the memory left at the end fell from about 53 to 35 MiB (PSS, median of three runs without this change and three with it). Reading a window still took 4 to 5 ms, and no added CPU cost showed: each use of the panel took 186 to 214 ms with the change and 185 to 223 ms without it (medians of each run). The peak with the panel open stays the same, and on systems whose C library has no such call, such as those using musl, the memory is not returned.

**The player holds less memory after covers and lyrics.** Network answers are read in pieces of 64 KiB. Before, on Python 3.8, each reading set aside the largest size accepted at once: 8 MiB for a cover and 1 MiB for lyrics. A cover of more than 1024x1024 pixels in total, or in a format other than PNG and JPEG, is decoded in a separate process, which gives the memory back when it ends and has at most 10 seconds to do it. On the nested server, with simulated players, a local stand-in for the network and one run of each version, the anonymous memory of the dock at the end fell from about 46 to 39 MiB after 30 tracks with remote covers, and from 65 to 40 MiB when one cover in five was a local 3000x3000 PNG. With small local covers it stayed practically the same.

**The symbols of the interface no longer load an SVG library.** Those of the player, the panels and the preferences came from the icon theme, and GTK loaded librsvg to show them. The dock now draws them itself. On the nested server, with a player reporting a track, memory fell from 62 to 54 MiB (RSS), or from 27.9 to 25.7 MiB (PSS), in two runs of each version. An app whose icon only exists as SVG still loads the library.

**The picture of the highlighted window stays in the X server.** Before, it was read into the dock, and painting it made the Cairo library reserve 64 MiB of shared memory addresses; part of them stayed in use until the dock quit. The copy is now made in the X server itself and released when the highlight ends. It is made again once per second: on the nested server, copying a 900x600 window took about 0.5 ms (median), and the picture of a 1400x777 one takes 4.1 MiB in the X server while the highlight lasts. After five highlights in a row of that larger window, the dock was left with about 36 MiB, against 50 to 54 in 0.1.0 (PSS, two runs of each version). Part of the gain comes from giving memory back when the panel closes: with that alone, it was 41 MiB.

None of these four changes was measured on a real desktop.

**Plank is lighter in isolation.** In an old single 5-second run, idle Plank used 17.2 MiB of PSS and Arara Dock 28.8 MiB. In one 20-second reading on a real session with both open, they were in the same range: 21.9 and 22.0 MiB. That is too small a sample to name a winner.

**On the owner's desktop**, with the widgets that existed until then on and every panel closed, the last reading, 30 seconds on 28 December 2026, gave 0.33% of one CPU core and 42 MiB of memory (PSS). It is a single short sample, from before the newest features.

These figures cover the dock process only, not the compositor, GPU or battery. CPU values this low are at the limit of the counter's resolution. Hours of use have not been measured. The [technical study](docs/ESTUDO.md) (in Portuguese) has the method, every table and a memory leak found and fixed along the way.

## Architecture

Python and GTK, with no web view and no server. The core and the modules that hold the rules have no GTK dependency, so most rules are tested without a display.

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
    BUS["Counters (LauncherEntry)"] --> entries --> apps
    DROP["Dropped items"] --> pins --> apps
    FILES["Trash, folders and clipboard"] --> tiles["trashtile, stacks, clipboard"]
    PULSE["Sound server (libpulse)"] --> sound --> soundtile --> registry
    BRIGHT["GNOME (D-Bus)"] --> brightness --> screentile --> registry
    SERVICES["GNOME and logind (D-Bus)"] --> session --> powertile --> registry
    RECENT["Recent files (GTK)"] --> recents --> apps
    widgets --> registry
    tiles --> registry
    registry --> bar --> dock
    THEMES["JSON themes and system mode"] --> appearance --> dock
    apps --> bouncer --> dock
    overview --> peek --> VEIL["Highlight on the screen"]
    edges --> dock
    PO["Language catalogs"] --> i18n --> dock
    settings --> dock
    glass --> dock
    dock --> xstrut --> WM["Reserved screen space"]
```

| Module | Responsibility |
| --- | --- |
| [`core.py`](araradock/core.py) | Window matching, metrics, process list, traffic history, preferences and geometry, without GTK |
| [`dock.py`](araradock/dock.py) | Main window, position, hiding and application lifecycle |
| [`apps.py`](araradock/apps.py) | Launchers, window tracking, menu, zoom and drag |
| [`launcher.py`](araradock/launcher.py) | Decisions behind scrolling, the menu and attention requests, without GTK |
| [`entries.py`](araradock/entries.py) | Counters and progress published by apps, checked and limited |
| [`pins.py`](araradock/pins.py) | What can be dropped on the dock, separators and the order of the pins, without GTK |
| [`placement.py`](araradock/placement.py) | Which monitor each window is on, and when a maximized window sends the dock away |
| [`overview.py`](araradock/overview.py) | Hover panel: a card per window, or the text list with tabs |
| [`preview.py`](araradock/preview.py) | Reading windows through libX11: thumbnails scaled at once and the highlighted window at full size, never stored |
| [`peek.py`](araradock/peek.py), [`veil.py`](araradock/veil.py) | Highlight on the screen of the window chosen in the panel, and its geometry, without GTK |
| [`memory.py`](araradock/memory.py) | Returning to the system the memory that large pictures leave free, once when the panels close and once when the dock starts |
| [`bounce.py`](araradock/bounce.py), [`bouncer.py`](araradock/bouncer.py) | Rules of the bouncing icons, without GTK, and the animation, which exists only while an icon is in the air |
| [`edges.py`](araradock/edges.py), [`tips.py`](araradock/tips.py) | Geometry of the four edges, without GTK, and tooltips that open clear of the bar on all of them |
| [`i18n.py`](araradock/i18n.py), [`locale/`](araradock/locale) | Language of the interface and translation catalogs |
| [`registry.py`](araradock/registry.py), [`bar.py`](araradock/bar.py), [`orderlist.py`](araradock/orderlist.py) | Registry of the tiles, putting them on the bar and their order in the preferences |
| [`widgets.py`](araradock/widgets.py) | Music, performance and network widgets and their panels |
| [`appgrid.py`](araradock/appgrid.py), [`gridtile.py`](araradock/gridtile.py), [`xkeys.py`](araradock/xkeys.py) | Ways to open the GNOME applications grid, its button, and sending the shortcut through libXtst, loaded only on the click that needs it |
| [`trashbin.py`](araradock/trashbin.py), [`trashtile.py`](araradock/trashtile.py) | Counting, filling and emptying the trash, and its tile |
| [`folders.py`](araradock/folders.py), [`stacks.py`](araradock/stacks.py), [`background.py`](araradock/background.py) | Reading folders, their tiles and panel, and disk work off the interface |
| [`history.py`](araradock/history.py), [`clipboard.py`](araradock/clipboard.py) | Clipboard history in memory, and its tile |
| [`sound.py`](araradock/sound.py), [`soundtile.py`](araradock/soundtile.py) | Devices, volume and microphone through libpulse, without GTK, and their tile |
| [`brightness.py`](araradock/brightness.py), [`screentile.py`](araradock/screentile.py) | Brightness and Night Light through the services of GNOME, without GTK, and their tile |
| [`quiettile.py`](araradock/quiettile.py), [`session.py`](araradock/session.py), [`powertile.py`](araradock/powertile.py) | The Do Not Disturb tile; session and power requests, without GTK, and their tile |
| [`slider.py`](araradock/slider.py), [`gsettings.py`](araradock/gsettings.py) | Slider of the sound and screen panels, and reading of system settings that may not exist |
| [`recents.py`](araradock/recents.py) | Recent files of an application for the menu of its icon |
| [`clocktile.py`](araradock/clocktile.py), [`clockface.py`](araradock/clockface.py), [`wallclock.py`](araradock/wallclock.py), [`batterytile.py`](araradock/batterytile.py), [`workspaces.py`](araradock/workspaces.py), [`showdesktop.py`](araradock/showdesktop.py) | Clock, battery, workspaces and show desktop |
| [`media.py`](araradock/media.py), [`covers.py`](araradock/covers.py) | MPRIS players, and optional covers from the known hosts |
| [`artwork.py`](araradock/artwork.py), [`bounded.py`](araradock/bounded.py) | Decoding of covers at the size shown, in a separate process for large or unusual ones, and bounded reading of network answers |
| [`lyrics.py`](araradock/lyrics.py) | Optional lyrics from `lrclib.net`, kept in memory only |
| [`tabs.py`](araradock/tabs.py), [`browser/`](browser) | Tab queries over D-Bus, native bridge and extensions |
| [`themes.py`](araradock/themes.py), [`palettes/`](araradock/palettes), [`appearance.py`](araradock/appearance.py) | Reading and checking themes, the ten bundled ones, reloading and the system's light or dark mode |
| [`glass.py`](araradock/glass.py), [`theme.css`](araradock/theme.css) | Materials, shadows and indicators in Cairo, and GTK styles |
| [`motion.py`](araradock/motion.py), [`shelf.py`](araradock/shelf.py), [`afterimage.py`](araradock/afterimage.py) | Pace of the movements, without GTK; the bar, which takes what is on it to its new place; and the last picture of a window, which fades after it closes |
| [`icons.py`](araradock/icons.py), [`lens.py`](araradock/lens.py) | Icons of the dock itself, drawn in Cairo, and the button that shows them; sizes and pace of the zoom, without GTK |
| [`symbols.py`](araradock/symbols.py) | Symbols of the player, the panels and the preferences, drawn in Cairo |
| [`settings.py`](araradock/settings.py) | Preferences window and monitor profiles |
| [`xstrut.py`](araradock/xstrut.py) | Screen space reservation through libX11 |
| [`integrate.py`](araradock/integrate.py) | Menu, autostart, browser registration and removal |

## Tests

| Suite | Command | Needs |
| --- | --- | --- |
| Unit, 377 tests | `/usr/bin/python3 -m unittest -v` | No display |
| Extension protocol | `node tests/browser-unit.js` | Node.js |
| Components, 270 tests, about 480 seconds | `ARARA_COMPONENTS=yes ./tests/check-ui.sh` | Isolated X server |
| Graphical | `./tests/check-ui.sh` | Isolated X server, Mutter for the full run |
| Benchmark | `ARARA_ONLY=yes ARARA_BENCH=yes ./tests/check-ui.sh` | Isolated X server |

[GitHub Actions](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml) runs the unit tests, the extension protocol test and a byte compile on every pull request and every push to `main`. It also builds the `.deb` package and the zip twice each, checks that the copies are identical, [installs, upgrades and removes](#the-deb-package) the `.deb` in clean containers and keeps the packages as an artifact. The component and graphical suites run only by hand.

The component and graphical suites never touch your desktop. They use a temporary home folder, a private D-Bus and an isolated X server: `xvfb-run` if installed, then the nested server named in `ARARA_DISPLAY`, then a Xephyr window of their own. Run one at a time per display. The component suite has a limit of 800 seconds; on a slow machine, use `ARARA_TIMEOUT=1200`.

Counts are from 30 December 2026. Four checks that depend on timing have failed now and then across many runs. Two have since been fixed and the other two are being watched. One run of the component suite also stopped halfway, for no known reason. If something like this happens to you, run the suite again and tell us which in the [issues](https://github.com/thierryrene/arara-dock/issues).

`tools/build-deb.sh` builds the [`.deb` package](#the-deb-package), and `/usr/bin/python3 tools/package.py` a portable archive at `dist/arara-dock-<version>-x11.zip`. In a git clone, only files tracked by git go into them. Neither includes personal settings.

## Roadmap

The full list of open items is in the [product plan](PLANO.md) (in Portuguese). Some of them have an [issue](https://github.com/thierryrene/arara-dock/issues), in two milestones: [First public release](https://github.com/thierryrene/arara-dock/milestone/5) and [Wayland](https://github.com/thierryrene/arara-dock/milestone/6). In order of priority:

1. **Finish acceptance on real sessions:** previews of GPU accelerated windows and their cost with many large windows, several monitors, fractional scaling, light wallpapers, the Transparent theme over real wallpapers, lyrics with real players, a full month of traffic totals and long use. Among the new features, still to be tried are counters from real apps, the trash through GVfs, drags from a file manager, a password manager with the history on, the bouncing icons and the highlight with real apps, the dock on the side edges, the interface in English, the grid button on each version of GNOME Shell, the panels in the colors of the theme, the memory in real use and installing the `.deb` on a computer in use.
2. **Try the tab extension in real browsers**, including Snap packages, and then publish it.
3. **Consider other tab providers**, such as code editors, only where they can list and activate tabs reliably.

Wayland would need its own backend and is not promised. The [product plan](PLANO.md) (in Portuguese) has the open items and the history of fixes, and the [changelog](CHANGELOG.md) lists what changed. Bugs and ideas go to the [issues](https://github.com/thierryrene/arara-dock/issues/new/choose).

## Contributing

Reports from other distributions, monitors and players are especially useful, and so are [translations to other languages](CONTRIBUTING.md#translations). The [open issues](https://github.com/thierryrene/arara-dock/issues) show part of what is pending, and the [plan](PLANO.md) (in Portuguese) has the full list. Start with [CONTRIBUTING.md](CONTRIBUTING.md). For vulnerabilities, see [SECURITY.md](SECURITY.md).

## License

Arara Dock is released under the [MIT License](LICENSE).

## Acknowledgements

- [Plank](https://launchpad.net/plank), the inspiration, and [Plank Reloaded](https://github.com/zquestz/plank-reloaded), which keeps it going. Both were studied as references. Arara Dock is a new codebase, not a fork, and does not copy their code, themes or preferences.
- The GTK, PyGObject, Wnck and Cairo projects, which do the heavy lifting.
