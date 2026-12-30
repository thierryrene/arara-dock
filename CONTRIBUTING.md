# Contributing to Arara Dock

Thanks for helping. Arara Dock is a dock for GNOME on **X11**, written in Python with GTK 3.
There is no Wayland backend yet.

## Requirements

Everything comes from the distribution; there is nothing to install with pip. On Ubuntu:

    sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 gir1.2-wnck-3.0 librsvg2-common nodejs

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
code also has to keep working on Python 3.8. A second job builds the `.deb` and the zip
twice each and compares the copies, and a third installs, starts, upgrades and removes the `.deb` in clean
containers of Ubuntu 20.04, 22.04 and 24.04. The unit suite had 377 tests on 30 December 2026. One of them needs
`fakeroot` and two, of the covers in the player, need `python3-cairo`; each is skipped without it. CI does not
have `python3-cairo`, so run those two on your machine.

### Component and graphical suites (nested X server only)

    ARARA_COMPONENTS=yes ./tests/check-ui.sh   # GTK widgets, 270 tests, about 480 s
    ./tests/check-ui.sh                         # end-to-end smoke test, about 70 s

Four checks that depend on timing have failed now and then across many runs. Two have since been fixed: one did
not allow for GLib timers with a granularity of one second, and the other measured the memory of the X server
while Python was still freeing what earlier tests had left. One run of the component suite also
stopped halfway until its time limit, for a reason not found yet. If one fails, run the suite again, and mention it in the pull request even if it then passes.

**Never run GUI tests against your session display.** The script chooses a display in this order:

1. `xvfb-run`, if installed.
2. The nested server named in `ARARA_DISPLAY` (written as `:N`). It must not be the session
   display and must not already have a window manager.
3. A Xephyr window of its own.

To keep your own nested server running:

    Xephyr :97 -screen 1366x768 -nolisten tcp        # in another terminal
    ARARA_DISPLAY=:97 ./tests/check-ui.sh

The component suite has a limit of 800 s: on a slow machine, set `ARARA_TIMEOUT=1200`.
Run one suite at a time per display. Extra packages: `dbus` (for `dbus-run-session`),
`x11-utils`, and `xserver-xephyr` or `xvfb` with `xauth`. The graphical suite also needs `libxtst6`,
which is optional for the dock itself and only recommended by the `.deb`. With `mutter` installed that
suite also covers window management. The component tests of the volume tile start a sound server of their own, with
invented devices, and are skipped without `pulseaudio`, `pactl` (`pulseaudio-utils`) and
`libpulse-mainloop-glib0`. They never reach the sound of your session.

A crash at the end of a run, with every test passing, is a real one: something wrote to memory that was no longer
its own. Two known traps are a window of Wnck held by a mock, a closure or an error of a test after the window
closed, and a `Gtk.RecentData` filled from Python. To find the place, run the same tests with
`G_SLICE=always-malloc MALLOC_CHECK_=3 MALLOC_PERTURB_=165`.

Other switches: `ARARA_BENCH=yes` runs the benchmark (`ARARA_ONLY=yes` leaves Plank out),
`ARARA_TIMEOUT` changes the time limit in seconds (800 for the
component suite, 180 for the benchmark, 120 otherwise) and `ARARA_PREVIEW=<existing folder>` saves renders. Look at
each one before publishing it: the graphical suite shows the real interface names of your machine in
the network panel, and the component suite the real process names in the performance panel. The
panels it draws in both languages (`monitor-en.png`, `network-en.png` and the like) have the real
names as well. For the documents, take the network panel from the component suite (`network.png`) and
the performance panel from the graphical one (`monitor.png`), which fills it with invented readings and
processes: the READMEs say that every number in the pictures is made up.

### Package

    /usr/bin/python3 tools/package.py   # dist/arara-dock-<version>-x11.zip, the portable archive
    tools/build-deb.sh                  # dist/arara-dock_<version>_all.deb, with dpkg-deb and no root

Both take another output folder as an optional argument. The version number is written only in
`araradock/__init__.py`.

In a git checkout, both pack only files that git tracks, with the content they have on disk, so run `git add`
on a new file before you build. Without git, as in the extracted zip, they go through the folder instead and
can take in stray files. If git is installed but cannot read the checkout, they stop.

The `.deb` has no bytecode inside, because it serves several Python versions. Its `postinst` compiles the
modules on the machine that installs it and its `prerm` deletes every `__pycache__`. A hook in
`/usr/share/python3/runtime.d/` compiles them again when the default Python changes. None of them may fail:
that would block an installation or a removal over a faster start.

`tools/test-deb.sh file.deb` is the installation test of CI. It adds and removes packages as root, so
run it only in a disposable container:

    docker run --rm -v "$PWD:/src:ro" ubuntu:24.04 sh -c 'sh /src/tools/test-deb.sh /src/dist/*.deb'

### Release

1. Change the version in `araradock/__init__.py`, write `docs/RELEASE-v<version>.md`, which is published as it
   is, and turn the Unreleased section of the changelog into a dated one: `## [<version>] - <YYYY-MM-DD>`. At the
   end of the file, add the link of the version and make the `[Unreleased]` link compare from it.
   Check what [SECURITY.md](SECURITY.md) and [PLANO.md](PLANO.md) say about published versions: both go into
   the zip.
2. Merge into `main` and wait for the CI of that push, including the three `install` jobs.
3. Pull `main` and run `tools/check-release.sh v<version>`. It also stops while a `TODO-<version>` mark, for
   something that version still has to settle, is left in a tracked file. Then create a lightweight
   tag on that commit and push it: `git tag v<version>` and `git push origin v<version>`.

The tag starts the [release workflow](https://github.com/thierryrene/arara-dock/blob/main/.github/workflows/release.yml).
It repeats the tests, builds the `.deb` and the zip, installs the `.deb` in the containers, checks that the
tag still points at the commit of the run and publishes those same files with a `SHA256SUMS`. The zip is not
installed or run.

If a step fails, nothing is published, but the tag stays on GitHub. What to do depends on the cause:

- **Something outside the project**, such as the network, a container image or a runner: open the run and choose
  *Re-run failed jobs*. A rerun always uses the commit of the original push.
- **Something in the project:** a rerun cannot pick up a fix. Cancel the run if it is still going, delete the tag
  with `git push origin --delete v<version>` and `git tag -d v<version>`, merge the fix into `main`, wait for CI
  and go back to step 3. Do not rerun the old run afterwards: it stops without publishing, because the tag
  points at another commit.

If the last job was interrupted, look for a draft on the releases page, which only maintainers see, and delete
it before trying again. Once a version is published, do not move its tag or use its number again: publish a
fix as the next version.

## Translations

The strings in the code are in Brazilian Portuguese. English comes from a gettext catalog in
`araradock/locale/en/LC_MESSAGES/`. No gettext tools are needed: `tools/catalog.py` reads the code and
writes the `.po` and the `.mo`.

### Adding or changing a string

1. Write it in Brazilian Portuguese inside one of the functions of `araradock/i18n.py`:
   - `tr('Texto')` for text shown now. Fill in what varies afterwards, with named placeholders:
     `tr('Fixar {name}').format(name=name)`. Never pass an f-string.
   - `trn('{count} janela', '{count} janelas', count).format(count=count)` for a number of things.
   - `later('Texto')` in a table made on import, and `tr()` where it is shown.
2. Run `tools/catalog.py`, fill in the empty `msgstr` lines of
   `araradock/locale/en/LC_MESSAGES/arara-dock.po` and run it again.
3. Commit the `.po` and the `.mo` together with the code.

The unit suite fails when a catalog is out of date or incomplete, when the placeholders of a
translation do not match, and when a visible text skips these functions. `tools/catalog.py --check`
does the first of these on its own.

### Adding a language

1. Create `araradock/locale/<code>/LC_MESSAGES/arara-dock.po` with the header of the English one and
   its `Language:` line changed.
2. Run `tools/catalog.py`, translate every `msgstr` and run it again.
3. Add the code to `LANGUAGES` in `araradock/i18n.py`, with the name the language gives itself. It then
   appears in the preferences and is chosen for the sessions that use it.
4. For the browser extension, add `_locales/<code>/messages.json` to `browser/chrome` and
   `browser/firefox`.
5. Run the component suite. Its tests in `tests/languages.py` build the bar, the panels and the
   preferences in each language of `SAMPLE` and check that nothing is cut: add yours there.

The tool handles languages with two plural forms, as in Portuguese and English. One with another
number of forms needs a change in `tools/catalog.py` first. The names of the months in short dates are
in the catalog too. You do not have to speak Portuguese: the English catalog shows each string beside
its translation.

## Documentation

`README.md` is in Brazilian Portuguese and is the default page; `README.en.md` is the English
version. They mirror each other section by section, so change both in the same pull request. If you
write only one of the languages, say so and ask for help with the other.

## Code style

Follow what is already there:

- Four-space indentation, single quotes, lines of about 100 columns.
- Pure logic goes in `araradock/core.py` or another module that does not import GTK, such as
  `pins.py`, `launcher.py`, `edges.py` or `themes.py`, and gets a unit test.
- A tile of the bar is declared once, in `araradock/registry.py`. While it is off it must not be
  created, so it cannot read anything or hold a timer.
- The bar can be on any of the four edges. Work out positions with `araradock/edges.py`, and give a tile
  a form that is no wider than an icon for the side edges.
- A bundled theme is a file in `araradock/palettes/`, with text at 4.5:1 or better on the bar and everywhere
  between `body` and `rim`, because the panels use its colors and show both. The unit suite checks this.
  What a panel draws must read in every bundled theme, text at 4.5:1 and symbols at 3:1, and take its colors
  from the theme: `tests/themed_panels.py`, in the component suite, measures each panel, so add a new one there.
- Comments are in English and explain why, not what.
- Interface copy is written in Brazilian Portuguese and translated into English in the same change;
  see [Translations](#translations).
- Do not add third-party Python dependencies.
- Do not keep Wnck window objects in closures; store XIDs and look them up again.
- Widgets must release their signal handlers and timers when destroyed.
- Anything that connects to a server stays off by default, talks only to fixed hosts and is
  described in [SECURITY.md](SECURITY.md). Today that means cover art and lyrics.
- Keep features that read personal data opt-in. Window previews with their highlight, the process list
  and the network history are the exceptions: they are on by default, stay local and have a switch. Do not widen
  what they read, how long it is kept or where it goes without updating [SECURITY.md](SECURITY.md).
- Treat what comes from other programs, such as dropped items, bus signals and theme files, as
  untrusted: check it, limit it and never execute it.
- Think about the cost when idle. Work that only a panel needs runs only while it is open, and a
  signal is better than a timer. An animation holds the frame clock only while something moves.
- Never read process command lines.
- Only `araradock/xkeys.py` sends keys, one combination on a click of the applications grid button. Do not
  widen what it sends or when without updating [SECURITY.md](SECURITY.md).

## Finding something to work on

The full list of pending work is in [PLANO.md](PLANO.md), in Portuguese. Part of it is on the
[issues page](https://github.com/thierryrene/arara-dock/issues), in the milestones
[First public release](https://github.com/thierryrene/arara-dock/milestone/5) and
[Wayland](https://github.com/thierryrene/arara-dock/milestone/6).

## Reporting bugs

Use the bug report template. Include the version (`arara-dock --version`, or `./arara-dock --version` in the
project folder), the distribution, session type, scale and monitor setup, and for grouping problems the
output of `xprop WM_CLASS`. Remove window titles, thumbnails, process and interface names, user names and
paths from logs and screenshots. Security problems go through [SECURITY.md](SECURITY.md).

## Commits and pull requests

[Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `perf:`,
`refactor:`, `test:`, `docs:`, `ci:`, `chore:`, with an optional scope such as
`fix(windows):`.

Keep a pull request to one subject, include its tests and say what you verified on a nested
server and what you saw in a real session. A bug fix needs a regression test, or a reason why
one is not possible.
