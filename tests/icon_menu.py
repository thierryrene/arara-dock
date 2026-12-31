"""Component tests of what the menu of an icon does with windows and files."""
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from araradock.apps import Monitor, only_main_has_workspaces
from araradock.dock import Gdk, GLib, Gtk
from araradock.widgets import GObject
from .render import capture


def wait(ms=300):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


def turn(win, state, on):
    if state == 'fullscreen':
        win.set_fullscreen(on)
    else:
        (win.maximize if on else win.unmaximize)()
    wait()


class IconMenu:
    """Mixed into Components, which provides the dock and the helpers.

    No function or mock of a test may hold a window of Wnck, nor may an error it leaves behind:
    letting go of one after it closed corrupts the memory of the process.
    """

    def real_window(self, title, decorated=True):
        window = Gtk.Window(title=title)
        if not decorated:  # Draws its own frame, as most GNOME applications do.
            bar = Gtk.HeaderBar(show_close_button=True, title=title)
            window.set_titlebar(bar)
        window.set_default_size(300, 200)
        window.move(80, 120)
        window.show_all()
        self.addCleanup(window.destroy)
        wait(600)
        xid = window.get_window().get_xid()
        screen = self.dock.apps.screen
        return next(w for w in screen.get_windows() if w.get_xid() == xid)

    def halves(self):
        """Two monitors side by side, as far as the dock is told."""
        screen = self.dock.apps.screen
        width, height = screen.get_width(), screen.get_height()
        half = width // 2
        return [Monitor('Um', (0, 0, half, height), (0, 0, half, height - 100), True),
                Monitor('Dois', (half, 0, half, height), (half, 0, half, height - 100), False)]

    def recent_list(self, opened):
        """The sandbox's list of recent files, of (program, path), the last one added last.

        Written by hand: filling a Gtk.RecentData from Python corrupts the memory of the process.
        """
        rows = ''.join(
            '<bookmark href="{}" added="{when}" modified="{when}" visited="{when}"><info>'
            '<metadata owner="http://freedesktop.org"><bookmark:applications>'
            '<bookmark:application name="{name}" exec="&apos;{name} %u&apos;" modified="{when}" count="1"/>'
            '</bookmark:applications></metadata></info></bookmark>'.format(
                path.as_uri(), name=name,
                when='2026-01-01T%02d:%02d:%02dZ' % (n // 3600, n // 60 % 60, n % 60))
            for n, (name, path) in enumerate(opened))
        target = Path(GLib.get_user_data_dir()) / 'recently-used.xbel'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            '<?xml version="1.0" encoding="UTF-8"?><xbel version="1.0" '
            'xmlns:bookmark="http://www.freedesktop.org/standards/desktop-bookmarks">' + rows + '</xbel>')
        self.addCleanup(target.unlink)
        return target

    def two_workspaces(self):
        screen = self.dock.apps.screen
        before = len(screen.get_workspaces())
        if before < 2:
            screen.change_workspace_count(2)
            self.addCleanup(screen.change_workspace_count, before)
            wait()
        if len(screen.get_workspaces()) < 2:
            self.skipTest('this window manager keeps one workspace')

    def test_menu_moves_windows_between_workspaces(self):
        apps = self.dock.apps
        self.two_workspaces()
        win = self.real_window('Relatório')
        xids = (win.get_xid(),)
        self.assertEqual(apps.places(xids).space, 0)
        apps.move_to_space(xids, 1)
        wait()
        self.assertEqual(win.get_workspace().get_number(), 1)
        apps.keep_everywhere(xids, True)
        wait()
        self.assertEqual((apps.places(xids).pinned, apps.places(xids).space), (True, None))
        apps.move_to_space(xids, 0)  # Choosing one stops it being everywhere.
        wait()
        self.assertEqual((apps.places(xids).pinned, win.get_workspace().get_number()), (False, 0))
        apps.keep_everywhere(xids, True)
        wait()
        apps.keep_everywhere(xids, False)
        wait()
        self.assertFalse(apps.places(xids).pinned)
        apps.move_to_space(xids, 99)
        apps.move_to_space((1,), 1)  # Both gone by the time of the choice.

    def test_menu_moves_windows_between_monitors(self):
        apps = self.dock.apps
        for title, decorated in (('Com moldura', True), ('Sem moldura', False)):
            alone = SimpleNamespace(get_windows=lambda: [])  # The test dock has no application.
            with self.subTest(title), patch.object(self.dock, 'get_application', lambda: alone), \
                    patch.object(apps, 'monitor_areas', return_value=self.halves()):
                half = self.halves()[1].geometry[0]
                win = self.real_window(title, decorated)
                xids, start = (win.get_xid(),), tuple(win.get_geometry())
                self.assertEqual(apps.places(xids).monitor, 0)
                apps.move_to_monitor(xids, 1)
                wait()
                moved = tuple(win.get_geometry())
                self.assertEqual(moved[2:], start[2:])
                self.assertGreaterEqual(moved[0], half)
                for fixed in (True, False):  # Away from the main monitor, GNOME ignores workspaces.
                    with patch('araradock.apps.only_main_has_workspaces', return_value=fixed):
                        there = apps.places(xids)
                    self.assertEqual((there.monitor, bool(there.spaces)), (1, not fixed))
                apps.move_to_monitor(xids, 0)
                wait()
                self.assertEqual(tuple(win.get_geometry()), start)
                self.assertTrue(apps.places(xids).spaces)
                for state in ('maximized', 'fullscreen'):
                    turn(win, state, True)
                    with patch.object(apps, 'monitor_number', lambda *_: 0):
                        apps.move_to_monitor(xids, 1)
                    wait()
                    self.assertTrue(getattr(win, 'is_' + state)())
                    turn(win, state, False)
                    self.assertEqual(tuple(win.get_geometry())[2:], start[2:], state)
                    self.assertEqual(win.get_geometry()[0], half, state)
                    apps.move_to_monitor(xids, 0)
                    wait()
                win.minimize()
                wait()
                apps.move_to_monitor(xids, 1)
                wait()
                self.assertTrue(win.is_minimized())
                self.assertGreaterEqual(win.get_geometry()[0], half)
                apps.move_to_monitor(xids, 7)  # Unplugged meanwhile.
        self.assertFalse(only_main_has_workspaces('Openbox'))  # Whatever the settings of GNOME say.

    def listeners(self):
        """The handlers waiting for a change of the option about recent files."""
        settings, kind, found = Gtk.Settings.get_default(), GObject.SignalMatchType, []
        while found[-1:] != [0]:
            found.append(GObject.signal_handler_find(
                settings, kind.ID | kind.DETAIL | kind.UNBLOCKED,
                GObject.signal_lookup('notify', GObject.Object),
                GLib.quark_from_string('gtk-recent-files-enabled'), None, None, None))
            if found[-1]:
                GObject.signal_handler_block(settings, found[-1])  # Or it would be found again.
        for handler in found[:-1]:
            GObject.signal_handler_unblock(settings, handler)
        return found

    def test_menu_of_windows_and_files_is_drawn_and_chosen(self):
        apps = self.dock.apps
        before = self.listeners()
        apps.prefs['tabs'] = False
        folder = Path(os.environ['HOME'])
        paths = [folder / name for name in
                 ('Notas/rascunho.txt', 'Projetos/rascunho.txt', 'lista de compras.txt')]
        for path in paths:
            path.parent.mkdir(exist_ok=True)
            path.write_text('x')
        self.recent_list(('gedit', path) for path in paths)
        button = apps.get_children()[0]
        info = button.info = self.fake_entry('new-window', 'private')
        info.get_commandline.return_value = 'gedit %U'
        info.get_id.return_value = 'editor.desktop'
        info.get_name.return_value = info.get_display_name.return_value = 'Editor'
        info.get_categories.return_value = ''
        xids = tuple(self.real_window(title).get_xid() for title in ('Ata da reunião', 'Orçamento'))
        button.info = info  # New windows reload the list, which puts the real entry back.
        with patch.object(apps, 'live', lambda _: apps.find_windows(xids)), \
                patch.object(apps.screen, 'get_workspaces', return_value=[None] * 4), \
                patch.object(apps, 'monitor_areas', return_value=self.halves()):
            apps.open_menu(button, None)
        wait()
        rows = {row.get_label(): row for row in apps.menu.get_children()
                if isinstance(row, Gtk.MenuItem) and row.get_label()}
        files = rows['Arquivos recentes'].get_submenu().get_children()
        self.assertEqual(sorted(row.get_label() for row in files),
                         ['lista de compras.txt', 'rascunho.txt — Notas', 'rascunho.txt — Projetos'])
        self.assertIn('~/Notas', [row.get_tooltip_text() for row in files])
        move = rows['Mover 2 janelas para']
        moves = [row for row in move.get_submenu().get_children() if row.get_label()]
        self.assertEqual([(row.get_active(), row.get_sensitive()) for row in moves][-3:],
                         [(True, False), (False, True), (False, True)])  # Monitors, everywhere.
        capture(apps.menu.get_toplevel(), 'icon-menu')
        for name, row in (('move', move), ('recent', rows['Arquivos recentes'])):
            apps.menu.select_item(row)
            apps.menu.emit('move-current', Gtk.MenuDirectionType.CHILD)  # As the right arrow.
            wait()
            self.assertTrue(row.get_submenu().get_mapped())
            capture(row.get_submenu().get_toplevel(), 'icon-menu-' + name)
        chosen = files[0].get_tooltip_text()
        with patch.object(apps, 'open_with') as open_with:
            files[0].activate()
        self.assertTrue(open_with.call_args[0][1][0].endswith('.txt'), chosen)
        with patch.object(apps, 'keep_everywhere') as keep:
            moves[-1].activate()
        keep.assert_called_once_with(xids, True)
        apps.close_menu()
        settings = Gtk.Settings.get_default()
        self.assertEqual(self.listeners(), before)  # GTK does not see to it by itself.
        settings.set_property('gtk-recent-files-enabled', False)
        self.addCleanup(settings.reset_property, 'gtk-recent-files-enabled')
        for off in ('desktop', 'preference', 'command'):
            button.info = info
            self.assertNotIn('Arquivos recentes', [i.label for i in apps.menu_items(button)])
            settings.set_property('gtk-recent-files-enabled', True)
            apps.prefs['recents'] = off == 'preference'
            info.get_commandline.return_value = 'python3 /usr/bin/gedit %U'  # Would run the file.

    def test_menu_opens_quickly_with_a_long_list_of_files(self):
        apps = self.dock.apps
        folder = Path(os.environ['HOME'])
        paths = [folder / ('f%d' % n) for n in range(2000)]
        for path in paths:
            path.touch()
        target = self.recent_list(('p%d' % (n % 4), path) for n, path in enumerate(paths))
        button = apps.get_children()[0]
        info = button.info = self.fake_entry()
        info.get_commandline.return_value = 'p1 %U'
        info.get_id.return_value = 'p.desktop'
        info.get_name.return_value = info.get_display_name.return_value = 'P'
        info.get_categories.return_value = ''
        times = []
        for _ in range(6):
            button.info = info  # A reload of the list puts the real entry back.
            start = GLib.get_monotonic_time()
            apps.open_menu(button, None)
            times.append((GLib.get_monotonic_time() - start) / 1000)
            self.assertIn('Arquivos recentes', self.menu_labels(apps.menu))
            apps.close_menu()
            wait(50)
        print('menu with 2000 recent files, ms:', [round(t) for t in times])
