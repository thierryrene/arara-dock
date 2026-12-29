"""What the desktop and the themes folder say about the look of the dock.

At rest this is one file monitor on the themes folder and, only while following the system,
one signal of the desktop settings. Nothing is ever polled.
"""
import sys
from gi.repository import Gdk, Gio, GLib, Gtk
from .i18n import tr
from .themes import (Library, BASE, curves, faintest, hexadecimal, highlights, indicator, ink, mix,
                     plate, spotlight, system_is_dark)

INTERFACE = 'org.gnome.desktop.interface'
KEYS = ('color-scheme', 'gtk-theme')
SETTLE = 250  # ms: an editor saves in several steps


def stylesheet(rules):
    provider = Gtk.CssProvider()
    provider.load_from_data(rules.encode())
    return provider


def tone(widget, theme):
    """Give a bar or a panel the class of its mode and, when a theme has its own, its text colour."""
    context = widget.get_style_context()
    context.add_class(theme.mode)
    if theme.text != BASE[theme.mode].text:  # The stylesheet already has the usual two.
        context.add_provider(stylesheet('* { color: %s; }' % hexadecimal(theme.text)),
                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    return widget


def dress(shelf, look):
    """The bar also has classes of its own."""
    if look.theme.floating:
        shelf.get_style_context().add_class('floating')
    elif look.theme.transparency:
        shelf.get_style_context().add_class('clear')
    return tone(shelf, look.theme)


def tone_hint(entry, theme):
    """GTK reads the colour of a placeholder from a name that belongs to the desktop theme."""
    entry.get_style_context().add_provider(stylesheet(
        '@define-color placeholder_text_color %s;' % hexadecimal(
            map(round, mix(faintest(theme), theme.text, .85)))),
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)


class Appearance:
    def __init__(self, folder, changed):
        self.folder, self.changed = folder, changed
        self.library = Library(folder)
        self.desktop = self.handler = self.monitor = self.timer = self.accent = None
        self.rules = ''
        try:  # Watching a folder that does not exist would make GLib poll for it.
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.monitor = Gio.File.new_for_path(str(folder)).monitor_directory(
                Gio.FileMonitorFlags.WATCH_MOVES, None)
            self.monitor.connect('changed', self.folder_changed)
        except (OSError, GLib.Error) as exc:
            print(tr('Temas próprios não serão recarregados:'), exc, file=sys.stderr)
        self.reload()

    def reload(self):
        for problem in self.library.reload():
            print(tr('Tema {problem}').format(problem=problem), file=sys.stderr)

    def folder_changed(self, *_):
        if self.timer is not None:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(SETTLE, self.folder_settled)

    def folder_settled(self):
        self.timer = None
        if self.monitor and not self.folder.is_dir():  # GLib would poll for it to come back.
            self.monitor.cancel()
            self.monitor = None
        self.reload()
        self.changed()
        return False

    def follow(self, wanted):
        if wanted and not self.desktop:
            source = Gio.SettingsSchemaSource.get_default()
            if not source or not source.lookup(INTERFACE, True):
                return
            self.desktop = Gio.Settings.new(INTERFACE)
            self.handler = self.desktop.connect('changed', self.setting_changed)
        elif not wanted and self.desktop:
            self.desktop.disconnect(self.handler)
            self.desktop = None

    def setting_changed(self, settings, key):
        if key in KEYS:
            self.changed()

    def dark(self):
        """Reading the keys is also what makes GSettings report their changes."""
        if not self.desktop:
            return False
        keys = self.desktop.props.settings_schema.list_keys()
        scheme, name = (self.desktop.get_string(key) if key in keys else None for key in KEYS)
        return system_is_dark(scheme, name)

    def preview(self, prefs):
        """The look of preferences still being edited, without changing anything."""
        following = self.desktop is not None
        if prefs['follow_system']:
            self.follow(True)
        look = self.library.compose(prefs, self.dark())
        if not following:
            self.follow(False)
        return look

    def look(self, prefs):
        """The look of the preferences in effect, which also becomes the accent of the panels."""
        self.follow(prefs['follow_system'])
        look = self.library.compose(prefs, self.dark())
        self.paint(look, prefs['opacity'])
        return look

    def paint(self, look, opacity):
        # The bar is not as solid as the panels, so it has its own shade of the same accent.
        bar = indicator(look)
        colours = zip(('accent', 'mark', 'download', 'upload', 'core', 'bar', 'bar_ink', 'panel',
                       'spotlight'), highlights(look) + curves(look) + (
                           bar, ink(bar), look.panel.body, spotlight(look)))
        rules = ' '.join('@define-color arara_%s %s;' % (name, hexadecimal(rgb))
                         for name, rgb in colours)
        if look.theme.floating:
            rules += ' @define-color arara_plate alpha(%s, %.3f);' % (
                hexadecimal(look.theme.body), plate(look.theme, opacity))
        if rules == self.rules:
            return
        self.drop_colours()
        self.rules, self.accent = rules, stylesheet(rules)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.accent,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

    def drop_colours(self):
        if self.accent:
            Gtk.StyleContext.remove_provider_for_screen(Gdk.Screen.get_default(), self.accent)
            self.accent, self.rules = None, ''

    def close(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
        if self.monitor:
            self.monitor.cancel()
            self.monitor = None
        self.follow(False)
        self.drop_colours()
