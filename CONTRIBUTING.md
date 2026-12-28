# Contributing to Arara Dock

Thanks for helping. Arara Dock is a dock for GNOME on **X11**, written in Python with GTK 3.
There is no Wayland backend yet.

## Requirements

Everything comes from the distribution; there is nothing to install with pip. On Ubuntu:

    sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-wnck-3.0 nodejs

Python 3.8 or newer. Node is only needed for the browser extension test.

## Running the app

    ./arara-dock

Run it from a terminal to see diagnostics. Settings live in
`~/.config/arara-dock/settings.json`, so back that file up before experimenting.
`./integrar menu` adds a menu entry for the current folder. No `sudo` is needed.

## Tests

### Unit and protocol tests (no display needed)

    /usr/bin/python3 -m unittest -v
    node tests/browser-unit.js

These are what [CI](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml) runs on every pull request and every push to `main`, plus a byte-compile
of every module, on Ubuntu 24.04 with its own Python (3.12). Check that it passes on your pull request. The
code also has to keep working on Python 3.8. A second job builds the `.deb` twice and
compares the copies. The unit suite had 208 tests on 28 December 2026.

### Component and graphical suites (nested X server only)

    ARARA_COMPONENTS=yes ./tests/check-ui.sh   # GTK widgets, 105 tests, about 100 s
    ./tests/check-ui.sh                         # end-to-end smoke test, about 60 s

Three timing sensitive checks have failed once each across many runs. One has since been fixed:
it did not allow for GLib timers with a granularity of one second. If one fails, run the suite again, and mention it in the pull request even if it then passes.

**Never run GUI tests against your session display.** The script chooses a display in this order:

1. `xvfb-run`, if installed.
2. The nested server named in `ARARA_DISPLAY` (written as `:N`). It must not be the session
   display and must not already have a window manager.
3. A Xephyr window of its own.

To keep your own nested server running:

    Xephyr :97 -screen 1366x768 -nolisten tcp        # in another terminal
    ARARA_DISPLAY=:97 ./tests/check-ui.sh

Run one suite at a time per display. Extra packages: `dbus` (for `dbus-run-session`),
`x11-utils`, and `xserver-xephyr` or `xvfb` with `xauth`. With `mutter` installed the
graphical suite also covers window management.

Other switches: `ARARA_BENCH=yes` runs the benchmark (`ARARA_ONLY=yes` leaves Plank out),
`ARARA_TIMEOUT` changes the time limit in seconds (200 for the
component suite, 180 for the benchmark, 120 otherwise) and `ARARA_PREVIEW=<existing folder>` saves renders. Look at
each one before publishing it: the graphical suite shows the real interface names of your machine in
the network panel, and the component suite the real process names in the performance panel. For the
documents, take the network panel from the component suite and the performance panel from the
graphical one.

### Package

    /usr/bin/python3 tools/package.py   # portable archive in dist/
    tools/build-deb.sh                  # .deb in dist/, with dpkg-deb and no root

The version number is written only in `araradock/__init__.py`.

## Documentation

`README.md` is in Brazilian Portuguese and is the default page; `README.en.md` is the English
version. They mirror each other section by section, so change both in the same pull request. If you
write only one of the languages, say so and ask for help with the other.

## Code style

Follow what is already there:

- Four-space indentation, single quotes, lines of about 100 columns.
- Pure logic goes in `araradock/core.py` or another module that does not import GTK, such as
  `pins.py`, `launcher.py` or `themes.py`, and gets a unit test.
- A tile of the bar is declared once, in `araradock/registry.py`. While it is off it must not be
  created, so it cannot read anything or hold a timer.
- A bundled theme is a file in `araradock/palettes/`, with text at 4.5:1 or better.
- Comments are in English and explain why, not what.
- The interface copy is currently in Brazilian Portuguese. Keep new strings consistent
  until translation support exists.
- Do not add third-party Python dependencies.
- Do not keep Wnck window objects in closures; store XIDs and look them up again.
- Widgets must release their signal handlers and timers when destroyed.
- Anything that connects to a server stays off by default, talks only to fixed hosts and is
  described in [SECURITY.md](SECURITY.md). Today that means cover art and lyrics.
- Keep features that read personal data opt-in. Window previews, the process list and the network
  history are the exceptions: they are on by default, stay local and have a switch. Do not widen
  what they read, how long it is kept or where it goes without updating [SECURITY.md](SECURITY.md).
- Treat what comes from other programs, such as dropped items, bus signals and theme files, as
  untrusted: check it, limit it and never execute it.
- Think about the cost when idle. Work that only a panel needs runs only while it is open, and a
  signal is better than a timer.
- Never read process command lines.

## Finding something to work on

Pending work is on the [issues page](https://github.com/thierryrene/arara-dock/issues), in the milestones
[First public release](https://github.com/thierryrene/arara-dock/milestone/5) and
[Wayland](https://github.com/thierryrene/arara-dock/milestone/6).

## Reporting bugs

Use the bug report template. Include the distribution, session type, scale and monitor setup,
and for grouping problems the output of `xprop WM_CLASS`. Remove window titles, thumbnails,
process and interface names, user names and paths from logs and screenshots. Security problems go through [SECURITY.md](SECURITY.md).

## Commits and pull requests

[Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `perf:`,
`refactor:`, `test:`, `docs:`, `ci:`, `chore:`, with an optional scope such as
`fix(windows):`.

Keep a pull request to one subject, include its tests and say what you verified on a nested
server and what you saw in a real session. A bug fix needs a regression test, or a reason why
one is not possible.
