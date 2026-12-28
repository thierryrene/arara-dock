# Security Policy

## Supported versions

There are no releases yet. Only the latest commit on `main` receives fixes.

## Reporting a vulnerability

Please report privately through
[GitHub security advisories](https://github.com/thierryrene/arara-dock/security/advisories/new).
Do not open a public issue. Do not include real browsing data or other personal information;
a minimal reproduction with made-up values is enough.

## Privacy sensitive parts

Arara Dock has no telemetry and does not capture the screen for its glass effect. Six parts
deserve attention: the first three are on by default, the last three are off by default. Only the
last two, cover art and lyrics, make outbound connections.

### Window previews

- To draw thumbnails, the dock **reads the contents of other windows**: those of the app whose
  panel is open, and only while it is open. It reads once when the panel opens, then once per
  second, and again if the list of windows changes.
- Each reading is scaled down at once. Only the small copy (at most 220x140 logical pixels) is
  kept, in memory, and it is dropped when the panel closes. Nothing is written to disk or sent
  anywhere.
- Minimized windows and windows on another workspace are not read.
- **Private browser windows appear like any other window**: X11 does not tell them apart.
  Hiding titles does not hide thumbnails.
- To turn it off: preferences, **Interação**, **Prévia das janelas no painel** (`previews` in
  the settings file).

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
- To stop recording: preferences, **Widgets**, **Rede: velocidade e consumo** (`network`). The
  file stays until you delete it, and so does uninstalling.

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
- The image host receives your IP address and the identifier of the image.

### Lyrics

- Off by default. To turn it on: preferences, **Widgets**, **Mostrar letra da música (LRCLIB)**
  (`lyrics`).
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
