# Security Policy

## Supported versions

Only the latest version on the [releases page](https://github.com/thierryrene/arara-dock/releases) and the
latest commit on `main` are supported. A fix goes into `main` and reaches users in a new release; older
releases are not changed.

## Reporting a vulnerability

Please report privately through
[GitHub security advisories](https://github.com/thierryrene/arara-dock/security/advisories/new).
Do not describe the problem in a public issue. If that form is not available, open an
[issue](https://github.com/thierryrene/arara-dock/issues) that says only that you found a security problem,
with no details, and ask for a private channel.

Do not include real browsing data or other personal information; a minimal reproduction with made-up
values is enough.

## Privacy sensitive parts

Arara Dock has no telemetry and does not capture the screen for its glass effect. The parts below
deserve attention. Active by default: window previews and the window highlight, the process list, the
traffic history, counters from applications, dropped items, recent files in the menu of an icon, the trash,
the applications grid button, and pinned folders and theme files when you add them. Off by default: the
clipboard history, the tiles of sound, screen, notifications and power, the browser tab bridge, cover art and
lyrics. Only the last two make outbound connections.

With animations on, a panel that closes or is arranged again fades for a tenth of a second. Meanwhile the X server
keeps a picture of it, with the thumbnails, names or texts it showed, and releases it right after.

### Window previews

- To draw thumbnails, the dock **reads the contents of other windows**: those of the app whose
  panel is open, and only while it is open. It reads once when the panel opens, then once per
  second, and again if the list of windows changes.
- Each reading is scaled down at once. Only the small copy (at most 224x140 logical pixels, or 288x180
  when the app has a single window) is kept, in memory, and it is dropped when the panel closes. Nothing
  is written to disk or sent anywhere.
- Minimized windows and windows on another workspace are not read.
- **While a card is highlighted, a copy of its window at full size is kept in the memory of the X
  server**, title bar included, and only of that window. The highlight does not bring its pixels into the
  dock. It is read when the highlight starts, once per second while it lasts and again shortly after the
  window moves or changes size. Each reading replaces the one before, and the last one is released when the
  highlight has faded, a tenth of a second after it ends or the panel closes.
- The layer that shows the highlight receives no clicks, keyboard or focus. Whoever sees your screen
  sees the whole window, even if it was behind others.
- **Private browser windows appear like any other window**: X11 does not tell them apart.
  Hiding titles does not hide thumbnails.
- To turn the highlight off: preferences, **Behavior** (**Interação**), **Highlight the window when
  hovering its preview** (**Destacar a janela na tela ao passar pelo cartão**, `highlight`).
- To turn both off: **Window previews in the panel** (**Prévia das janelas no painel**, `previews`)
  on the same page.

X11 lets any program in the session read other windows. The dock uses that access; it does not
offer it, or the thumbnails, to other programs.

### Process list

- Read only while the performance panel is open, once per second, from `/proc/<pid>/stat`: the
  process name (up to 15 characters) and its CPU and memory counters. **Command lines are never
  read**, because they can contain file names and secrets.
- Shown in the panel and kept in memory only while it is open. A screenshot of the panel shows
  which programs you run.

### Network traffic history

- While the network tile is on, the dock reads the byte counters of the network interfaces once
  per second, from `/proc/net/dev`. It does not see addresses, sites, programs or packet contents.
- Totals are written to `~/.local/share/arara-dock/traffic.json` (or under `$XDG_DATA_HOME`): bytes
  received and sent per day for about 400 recorded days, the date records began, the last counter
  of each interface by name, and the identifier the kernel gives the current boot.
- Only your user can read the file, and it is **never sent anywhere**. If it is damaged, a copy
  is kept beside it as `traffic.json.bak`.
- The totals for today, this week and this month are always visible on the dock while the tile is on,
  so they also appear in screenshots and shared screens.
- A history of daily volumes can show when the computer was in use. The panel also shows interface
  names, so check a screenshot before sharing it.
- With **All (includes Docker)** (**Todas (inclui Docker)**, `netscope`), virtual interfaces are
  counted too, and their names appear in the panel and in the file.
- To stop recording: preferences, **Widgets**, **Network: speed and usage** (**Rede: velocidade e
  consumo**, `network`). The file stays until you delete it: uninstalling does not remove it either.

### Counters and progress from applications

- The dock listens to the `com.canonical.Unity.LauncherEntry` signal on the session bus. **Any
  program in your session can send it**, for any application, so a counter on an icon is not proof
  of who published it.
- Every value is checked. The dock keeps at most 128 applications, at most 16 per sender, and redraws
  an icon at most once every 200 ms. What a program published goes away when it leaves the bus.
- Kept in memory only, never executed and never logged. The dock does not read notifications.
- To turn it off: preferences, **Behavior** (**Interação**), **Counters and progress on launchers**
  (**Contadores e progresso nos ícones**, `badges`).

### Dropped items

- What is dropped on the dock is untrusted text: any program can start a drag with any address. At
  most 64 items are read, and addresses that are too long or have control characters are ignored.
- Only an application that is **already installed** can be pinned. Its identifier is taken from the
  name of the dropped item; what the file says inside is never read or run.
- The dock never executes a dropped file. It hands over only local files and `http`, `https`, `ftp`,
  `ftps`, `sftp`, `smb`, `dav` and `davs` addresses, and only to the application they were dropped on.
- Terminals, shells, interpreters and similar runners receive nothing. An application that declares
  that it opens programs receives only files that do not look like one. This is a filter by name,
  permission and first bytes, not a sandbox: what an application does with a document is up to it.
- **Lock launchers** (**Travar ícones**, `locked`) prevents pinning and reordering; files can still be
  opened.

### Recent files in the menu of an icon

- When you open the menu of an icon, the dock reads the list of recent files that GTK applications share
  (`~/.local/share/recently-used.xbel`), and lets go of it at once. The menu shows up to five files that the
  list says this application opened: their names, and their folders in the tooltip. Nothing is written, kept
  or sent anywhere.
- With the file history of GNOME turned off, the list is not read. Entries marked as private are skipped.
- Files on network folders are neither shown nor looked for. The others are offered only if they still exist.
- An application receives a file under the same rules as the dropped ones.
- Whoever sees your screen while that menu is open sees the names.
- To turn it off: preferences, **Behavior** (**Interação**), **Recent files in the menu of an icon**
  (**Arquivos recentes no menu do ícone**, `recents`).

### Trash

- The tile moves to the trash what you drop on it. Your home folder, the folders above it and
  addresses that are not local files are refused.
- Emptying deletes for good, and only after you confirm in a dialog whose default answer is to
  cancel. Links are deleted, not followed, and a trash folder that is itself a link is not emptied.
- It reads how many items the trash has. Nothing is sent, and names appear only in error messages.
- To turn it off: preferences, **Widgets**, **Trash** (**Lixeira**, `trash`).

### Applications grid button

- Nothing runs until you click it. The dock then talks only to the name `org.gnome.Shell` on the session
  bus, with fixed calls. It reads the properties of that interface, of which it uses the version and
  whether the overview is open, calls `ShowApplications`, and may set `OverviewActive` to true. No text from
  outside the dock goes into these calls, an answer of an unexpected type is treated as a failure, and
  `Eval` is never used.
- From GNOME Shell 41 on, `ShowApplications` is refused to ordinary programs. The dock does not pretend to
  be an allowed one and never asks you to turn on the unsafe mode of the shell.
- When it is refused, or when the shell answers that it does not have that call, and the overview is not
  already open, the dock **presses one key combination** in your own X session, through the XTEST extension:
  the one set in GNOME for showing all applications (`toggle-application-view`), read at that moment. It is
  sent at most once per click, never while Shift, Ctrl, Alt or Super is held and never on Wayland, and every
  key is released at once. The dock checks which modifier keys are down, and does not read what you type in
  other programs.
- Only a combination with Super, Ctrl or Alt, or a function or media key, is sent: never a letter, Enter or
  Delete on its own, and never a lock key. The key is looked up in the keyboard layout in use, as the window
  manager of GNOME does, so that it is one the window manager takes.
- If another program holds the keyboard at that moment, such as a virtual machine or a remote desktop, that
  program may receive the combination instead of GNOME Shell.
- The libXtst library is optional; the `.deb` recommends it (`libxtst6`). It is loaded only on the click that
  needs it, over a connection to the X server that is closed right after. Without it no key is sent, and the
  click opens the overview instead.
- To turn it off: preferences, **Widgets**, **GNOME applications grid** (**Grade de aplicativos do GNOME**,
  `appgrid`).

### Sound, screen, notifications and power

- Four tiles, off by default (`volume`, `screen`, `quiet`, `power`). A tile that is off is not even loaded.
  Each one asks the services of your own session to do what the settings of the system also do, and only when
  you act on it. Any program in your session can already make the same requests.
- **Volume and microphone**: the dock stays connected to the sound server and reads the names, levels and state
  of the devices. It opens no recording and no playback, so it hears nothing. The panel shows the names of the
  devices: check a screenshot before sharing it.
- **Brightness and Night Light** and **Do Not Disturb** use the settings service of GNOME and two of its keys,
  `night-light-enabled` and `show-banners`. The dock does not read notifications.
- **Lock, suspend and power off**: nothing is asked before you open the panel. GNOME asks for confirmation
  before it logs out, restarts or powers off, and the dock has no way around that. Suspending goes to
  `systemd-logind`, which may ask for a password.

### Pinned folders

- A pinned folder is read when you open its panel, and its names stay in memory only while the panel
  is open. The files are not read; their icons are guessed from the names.
- Opening a file hands it to your default application for it.
- The paths of the pinned folders are written to `settings.json`, which only your user can read.

### Theme files

- Files ending in `.json` in `~/.config/arara-dock/themes/` are read when the dock starts and when the
  folder changes: at most 64 files of up to 64 KiB. They hold colors, numbers, a name and
  a few options. Nothing in them is executed, and only valid colors reach the style sheet.
- Problems are printed to the terminal with the name of the file.

### Clipboard history

- Off by default. To turn it on: preferences, **Widgets**, **Clipboard history** (**Histórico da área
  de transferência**, `clipboard`). While it is off, the dock does not watch the clipboard.
- While it is on, the 15 most recent texts are kept **in memory only**, never on disk. They are
  dropped by **Clear history** (**Limpar histórico**), by turning the tile off and by quitting the dock.
- Images, copied files and texts above 64 KiB are not kept. The size is asked for first when the
  program that copied offers it; otherwise a large text passes through the memory of the dock once.
- Content marked with `x-kde-passwordManagerHint` is not kept. The dock reads it once to store a
  salted digest, in memory, so that it is recognized if a clipboard manager offers it again unmarked.
- **A program that does not set that mark has its passwords kept like any other text.** Anyone who
  can see your screen can open the panel. Leave the tile off if that is a concern.
- The selection made with the mouse (the X11 primary selection) is not watched.

### Browser tab bridge (native messaging)

- Off until you install the extension, register its host and enable it in preferences.
- The `tabs` permission lets an extension read titles **and URLs**. The extension sends only
  titles, window and tab identifiers and active/audible/private flags. URL fields are not sent,
  and a title that is just the page address is blanked.
- Private windows are excluded. Titles are not written to disk. A title can itself contain
  personal information.
- The host is registered per user and per extension, accepts requests only from the D-Bus
  owner of the dock's name and limits message sizes.

The boundary is your user session: the session bus does not protect you from other programs
already running as the same user.

### Cover art download

- Off by default.
- Only HTTPS image URLs on `i.scdn.co` and `i.spotifycdn.com` are fetched, without
  following redirects, up to 8 MiB, JPEG or PNG only. Images stay in memory.
- An image that declares more than 36 million pixels is refused before it is decoded. One with more than
  1024x1024 pixels in total is decoded in a separate process, for at most 10 seconds, and only the reduced
  copy, at most 400x400, comes back to the dock. The same process decodes local covers that are neither PNG
  nor JPEG, whatever their size, because such files can hold a larger image than they declare. It receives
  the image through a pipe or an open file, and the dock itself writes nothing to disk. For a local cover in
  some formats, such as XPM, the GdkPixbuf library uses a temporary file that only your user can read. It is
  deleted when the decoding ends, but can stay behind if the process is stopped at the time limit.
- The image host receives your IP address and the identifier of the image.

### Lyrics

- Off by default. To turn it on: preferences, **Widgets**, **Show song lyrics (LRCLIB)** (**Mostrar
  letra da música (LRCLIB)**, `lyrics`).
- While it is on **and the player panel is open**, the title, artist, album and duration of the
  current track are sent over HTTPS to `lrclib.net`, and to no other host. Redirects are not
  followed. The server also receives your IP address and a generic client name, `Arara Dock`.
- This applies to whichever player is selected. A browser that reports a video as media has its
  title and artist sent too.
- Each track is asked for once. The last 32 answers are remembered, in memory only; after a
  failure, the track is asked for again the next time the panel opens. Answers over 1 MiB are
  discarded.
- LRCLIB is an independent service. What it keeps about requests is outside this project's control.

Reports of ways around any of these limits are welcome.
