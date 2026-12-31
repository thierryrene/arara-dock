"""GTK layout tests using a virtual screen, in-memory settings and no browser or player."""
import gc
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import weakref
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace
import cairo

if os.getenv('ARARA_ISOLATED') != 'yes' or os.getenv('GSETTINGS_BACKEND') != 'memory':
    raise RuntimeError('Use ARARA_COMPONENTS=yes ./tests/check-ui.sh')

from araradock import memory
from araradock.dock import Dock, Gtk, Gdk, GLib, Shelf, GAP, rect_tuple
from gi.repository import Gio, GObject, Wnck  # Versions were pinned by araradock.
from araradock.batterytile import Battery
from araradock.clocktile import Clock, until_next_minute
from araradock.showdesktop import ShowDesktop
from araradock.workspaces import Workspaces
from araradock.core import (CARD, MAX_FOLDERS, SOLO_THUMBNAIL, THUMBNAIL, Process, Traffic, bit_rate,
                            dock_width, overlaps, validate)
from araradock.widgets import column, line, popup, system_lines
from araradock.registry import KEYS
from araradock.settings import monitor_id
from araradock.folders import dropped_folders, list_folder
from araradock.history import SECRET
from araradock.stacks import FolderTile
from araradock.overview import Overview
from araradock.apps import desktop
from araradock.preview import Camera
from araradock.peek import Veil
from araradock.lyrics import MISSING, Lyrics
from araradock.glass import material, paint_icon, surface
from araradock.icons import IconButton
from araradock.appearance import Appearance
from araradock.themes import SHIPPED, contrast, highlights, indicator, progress, spotlight
from araradock.bounce import PERIOD
from .render import capture, glass_preview
from .apps_grid import AppsGrid
from .floating import Floating
from .icon_menu import IconMenu
from .languages import Languages
from .moving_icons import MovingIcons
from .moving_panels import MovingPanels
from .music_tile import MusicTile
from .own_icons import OwnIcons
from .portraits import Portraits, pixels
from .screen_tile import ScreenTiles
from .session_tiles import SessionTiles
from .side_edges import SideEdges
from .sound_tile import SoundTiles
from .themed_panels import ThemedPanels


def settle(ms=100):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


class Components(AppsGrid, Floating, IconMenu, Languages, MovingIcons, MovingPanels, MusicTile,
                 OwnIcons, Portraits, ScreenTiles, SessionTiles, SideEdges, SoundTiles, ThemedPanels,
                 unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        css = Gtk.CssProvider()
        css.load_from_path('araradock/theme.css')
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        cls.icons = [key+'.desktop' for key in ('org.gnome.Nautilus', 'firefox',
                     'org.gnome.Terminal', 'org.strawberrymusicplayer.strawberry',
                     'org.gnome.Calculator', 'google-chrome') if desktop(key+'.desktop')]

    def setUp(self):
        self.prefs = validate(dict(pins=self.icons))
        mock = patch('araradock.dock.load', return_value=self.prefs)
        mock.start()
        self.addCleanup(mock.stop)
        players = patch('araradock.widgets.Players')
        players.start()
        self.addCleanup(players.stop)
        self.dock = Dock(None)
        self.addCleanup(self.dock.destroy)
        settle()

    def test_launch_guard(self):
        apps = self.dock.apps
        button = apps.get_children()[0]
        self.assertEqual(button.xids, ())
        app = Mock()
        apps.clicked(button, app, 'Teste')
        apps.clicked(button, app, 'Teste')
        self.assertEqual(app.launch.call_count, 1)
        self.assertTrue(button.get_style_context().has_class('launching'))
        rebuilt = apps.tile(desktop(button.desktop_id), [])
        self.assertTrue(rebuilt.get_style_context().has_class('launching'))
        rebuilt.destroy()
        settle(4200)
        self.assertFalse(button.get_style_context().has_class('launching'))
        app.launch.side_effect = GLib.Error('falhou')
        apps.error = Mock()
        apps.clicked(button, app, 'Teste')
        apps.clicked(button, app, 'Teste')
        self.assertEqual((app.launch.call_count, apps.error.call_count), (3, 2))
        self.assertFalse(apps.launching)

    def wheel(self, button, direction, time):
        return self.dock.apps.scroll(button, SimpleNamespace(direction=direction, time=time))

    def test_wheel_walks_the_windows(self):
        apps = self.dock.apps
        button = apps.get_children()[0]
        down, up = Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.UP
        self.assertTrue(button.get_events() & Gdk.EventMask.SCROLL_MASK)
        with patch.object(apps, 'screen') as screen, patch.object(apps, 'activate') as activate:
            screen.get_active_window.return_value = None
            self.assertFalse(self.wheel(button, down, 0))  # No windows: nothing happens.
            button.xids, apps.history = (1, 2, 3), [2, 3, 1]
            for time, direction in ((1000, down), (1020, down), (1400, down), (1800, up)):
                self.assertTrue(self.wheel(button, direction, time))
                if activate.called:
                    active = activate.call_args[0][0]
                    screen.get_active_window.return_value = SimpleNamespace(
                        get_xid=lambda xid=active: xid)
            # The second notch came too fast.
            self.assertEqual([call[0][0] for call in activate.call_args_list], [2, 3, 2])
            self.assertFalse(self.wheel(button, Gdk.ScrollDirection.LEFT, 3000))
        button.xids = ()

    def test_middle_click_opens_another(self):
        apps = self.dock.apps
        button = apps.get_children()[0]
        app = button.info = Mock()
        app.list_actions.return_value = []
        inside = SimpleNamespace(button=2, x=5, y=5)
        apps.clicked(button, app, 'Teste')
        self.assertTrue(apps.release(button, inside))  # Not held back by the launch guard.
        self.assertTrue(apps.release(button, inside))
        self.assertEqual(app.launch.call_count, 3)
        self.assertIn(button.desktop_id, apps.launching)
        self.assertFalse(apps.release(button, SimpleNamespace(button=2, x=-3, y=5)))
        self.assertFalse(apps.release(button, SimpleNamespace(button=1, x=5, y=5)))
        app.list_actions.return_value = ['new-window']
        apps.release(button, inside)
        self.assertEqual((app.launch.call_count, app.launch_action.call_args[0][0]),
                         (3, 'new-window'))
        apps.end_launch(button.desktop_id)
        app.list_actions.return_value = []
        app.launch.side_effect = GLib.Error('falhou')
        apps.error = Mock()
        apps.release(button, inside)
        apps.error.assert_called_once()
        self.assertFalse(apps.launching)

    def menu_window(self, xid, instance='firefox', active=False):
        return SimpleNamespace(
            get_xid=lambda: xid, get_name=lambda: 'Página %d' % xid, is_active=lambda: active,
            get_class_group_name=lambda: 'Google-chrome', get_class_instance_name=lambda: instance,
            get_icon=lambda: None, get_icon_is_fallback=lambda: True)

    def menu_labels(self, menu):
        return ['-' if isinstance(row, Gtk.SeparatorMenuItem) else row.get_label()
                for row in menu.get_children()]

    def fake_entry(self, *actions):
        info = Mock()
        info.list_actions.return_value = list(actions)
        info.get_action_name.side_effect = {'new-window': 'New Window', 'private': 'Anônima'}.get
        info.get_commandline.return_value, info.get_supported_types.return_value = '', []
        return info

    def test_menu_of_a_pinned_application(self):
        apps = self.dock.apps
        apps.prefs['tabs'] = False
        button = apps.get_children()[0]
        info = button.info = self.fake_entry('new-window', 'private')
        apps.open_menu(button, None)
        self.assertEqual(self.menu_labels(apps.menu), ['Anônima', '-', 'Abrir', 'Desafixar'])
        windows = [self.menu_window(1), self.menu_window(2, active=True)]
        with patch.object(apps, 'live', return_value=windows):
            apps.open_menu(button, None)
        self.assertEqual(self.menu_labels(apps.menu), [
            'Anônima', '-', 'Página 1', '● Página 2', '-', 'Nova janela', 'Desafixar', '-',
            'Fechar todas'])
        rows = {row.get_label(): row for row in apps.menu.get_children()}
        with patch.object(apps, 'activate') as activate, \
                patch.object(apps, 'close_window') as close, \
                patch.object(self.dock, 'reorder') as reorder:
            rows['Anônima'].activate()
            rows['Página 1'].activate()
            rows['Fechar todas'].activate()
            rows['Desafixar'].activate()
            rows['Nova janela'].activate()
        self.assertEqual(info.launch_action.call_args_list[0][0][0], 'private')
        self.assertEqual(info.launch_action.call_args_list[1][0][0], 'new-window')
        activate.assert_called_once_with(1)
        self.assertEqual([call[0][0] for call in close.call_args_list], [1, 2])
        reorder.assert_called_once_with(
            [key for key in self.prefs['pins'] if key != info.get_id()])
        apps.prefs['titles'] = False
        with patch.object(apps, 'live', return_value=windows[:1]):
            apps.open_menu(button, None)
        self.assertEqual(self.menu_labels(apps.menu)[2], 'Janela 1')
        apps.close_menu()
        self.assertIsNone(apps.menu)

    def test_menu_of_web_and_unpinned_applications(self):
        apps = self.dock.apps

        def kinds(window, info=None):
            tile = apps.tile(None, [window], info)
            with patch.object(apps, 'live', return_value=[window]):
                found = [item.kind for item in apps.menu_items(tile)]
            tile.destroy()
            return found

        web = self.menu_window(1, 'crx_' + 'a'*32)
        # Neither has an entry to launch or pin: only the window itself can be handled.
        for window in (web, self.menu_window(1, 'arara-other')):
            self.assertEqual(kinds(window), ['window', 'separator', 'close'])
        installed = self.fake_entry()
        installed.get_display_name.return_value = 'Conversa'
        installed.get_icon.return_value = None
        installed.get_id.return_value = 'chrome-%s-Default.desktop' % ('a'*32)
        self.assertEqual(kinds(web, installed),
                         ['window', 'separator', 'open', 'pin', 'separator', 'close'])

    def test_menu_pins_and_unpins(self):
        apps = self.dock.apps
        key = apps.get_children()[0].desktop_id
        with patch('araradock.dock.save'):
            apps.open_menu(apps.get_children()[0], None)
            next(r for r in apps.menu.get_children() if r.get_label() == 'Desafixar').activate()
        settle(200)
        self.assertNotIn(key, self.dock.saved['pins'])
        self.assertNotIn(key, [b.desktop_id for b in apps.get_children()])

    def test_menu_keeps_the_dock_and_is_released(self):
        dock, apps = self.dock, self.dock.apps
        button = apps.get_children()[0]
        dock.prefs['hide'] = 'auto'
        gone = []
        with patch.object(dock, 'get_application') as application:
            application.return_value.get_windows.return_value = []
            for _ in range(20):
                apps.open_menu(button, None)
                apps.menu.weak_ref(lambda: gone.append(True))
                apps.menu.popdown()  # As Escape or a click outside does.
                settle(20)
                self.assertIsNone(apps.menu)
            apps.open_menu(button, None)
            dock.grace = 0
            dock.visibility()
            self.assertFalse(dock.hidden)
            self.assertFalse(apps.open_list(button, True) or apps.overview)
            apps.close_menu()
            dock.grace = 0
            with patch.object(Gdk.Device, 'get_position', return_value=(None, 700, 700)):
                dock.visibility()
            self.assertTrue(dock.hidden)
        self.assertEqual(Gtk.Menu.get_for_attach_widget(button), [])
        self.assertEqual(len(gone), 20)

    def urgent_window(self, xid):
        window = SimpleNamespace(asking=False, active=False)
        window.get_xid, window.get_transient = lambda: xid, lambda: None
        window.needs_attention = lambda: window.asking
        window.is_active = lambda: window.active
        return window

    def test_urgent_window_marks_its_launcher(self):
        dock, apps = self.dock, self.dock.apps
        button = apps.get_children()[0]
        button.xids = (7,)
        window = self.urgent_window(7)

        def change(asking):
            window.asking = asking
            apps.state_changed(window, Wnck.WindowState.DEMANDS_ATTENTION, 0)
            return button.get_style_context().has_class('urgent')

        self.assertTrue(change(True))
        self.assertFalse(change(False))
        change(True)
        with patch.object(apps, 'screen') as screen:  # Focused: seen, even if it keeps asking.
            screen.get_active_window.return_value = window
            apps.focus_changed()
        self.assertFalse(button.get_style_context().has_class('urgent'))
        window.active = True
        self.assertFalse(change(True))
        window.active = False

        # A hidden dock comes back once for each request, unless a full screen window is on top.
        with patch.object(apps, 'screen') as screen, patch.object(dock, 'reveal') as reveal:
            screen.get_active_window.return_value = None
            dock.hidden = True
            self.assertTrue(change(True))
            apps.mark_urgency()
            reveal.assert_called_once_with()
            change(False)
            film = SimpleNamespace(is_fullscreen=lambda: True, get_geometry=lambda: dock.bounds)
            screen.get_active_window.return_value = film
            change(True)
            reveal.assert_called_once_with()
            change(False)
            film.get_geometry = lambda: (5000, 0, 1920, 1080)  # It covers another monitor.
            change(True)
            self.assertEqual(reveal.call_count, 2)
            reveal.reset_mock()
            reveal()
            change(False)
            # A window left out by the workspace filter has no tile to mark or announce.
            screen.get_active_window.return_value = None
            button.xids = ()
            self.assertFalse(change(True))
            reveal.assert_called_once_with()
        dock.hidden = False

    def test_a_dialog_that_asks_marks_its_application(self):
        dock, apps = self.dock, self.dock.apps
        button = apps.get_children()[0]
        button.xids = (7,)
        main, dialog, nested = (self.urgent_window(xid) for xid in (7, 8, 9))
        # As Wnck does: dialogs stay out of the task list and ask only for themselves.
        dialog.get_transient, dialog.is_skip_tasklist = lambda: main, lambda: True
        nested.get_transient, nested.is_skip_tasklist = lambda: dialog, lambda: True
        main.is_skip_tasklist = lambda: False

        def marked():
            return button.get_style_context().has_class('urgent')

        def change(window, asking):
            window.asking = asking
            apps.state_changed(window, Wnck.WindowState.DEMANDS_ATTENTION, 0)
            return marked()

        with patch.object(dock, 'signal_attention') as announce:
            for window in (dialog, nested):
                self.assertTrue(change(window, True))
                announce.assert_called_once_with()
                self.assertFalse(change(window, False))
                announce.reset_mock()
            main.active = True  # The dialog is in sight, over the window in use.
            self.assertFalse(change(dialog, True))
            main.active = False
            change(dialog, False)

            # It may also be asking from the moment it opens, and close without an answer.
            for window in (main, dialog):
                window.get_pid, window.connect = lambda: 0, lambda *_: 1
                window.disconnect = lambda handler: None
            dialog.asking = True
            with patch.object(apps, 'schedule'):
                apps.window_opened(apps.screen, dialog)
                apps.mark_urgency()
                self.assertTrue(marked())
                apps.window_closed(apps.screen, dialog)
                apps.mark_urgency()
            self.assertFalse(marked())
            self.assertTrue(change(dialog, True))
            with patch.object(apps, 'screen') as screen:
                screen.get_active_window.return_value = main
                apps.focus_changed()
            self.assertFalse(marked())

    def test_published_urgency_of_the_application_in_use(self):
        dock, apps = self.dock, self.dock.apps
        button = apps.get_children()[0]
        button.xids = (7,)
        window = self.urgent_window(7)
        uri = 'application://' + button.desktop_id

        def publish(urgent):
            dock.entries.update(':1.99', uri, {'urgent': urgent})
            settle(250)
            return button.get_style_context().has_class('urgent')

        with patch.object(dock, 'signal_attention') as announce, \
                patch.object(apps, 'screen') as screen:
            screen.get_active_window.return_value = window
            self.assertFalse(publish(True))
            screen.get_active_window.return_value = None
            apps.focus_changed()  # Seen already, although it was never taken back.
            self.assertFalse(button.get_style_context().has_class('urgent'))
            announce.assert_not_called()
            publish(False)
            self.assertTrue(publish(True))
            announce.assert_called_once_with()
            screen.get_active_window.return_value = window
            apps.focus_changed()
            self.assertFalse(button.get_style_context().has_class('urgent'))
        button.xids = ()

    def test_urgency_has_two_sources(self):
        dock, apps = self.dock, self.dock.apps
        button = apps.get_children()[0]
        button.xids = (7,)
        window = self.urgent_window(7)
        uri = 'application://' + button.desktop_id

        def marked():
            return button.get_style_context().has_class('urgent')

        def ask(asking):
            window.asking = asking
            apps.state_changed(window, Wnck.WindowState.DEMANDS_ATTENTION, 0)

        with patch.object(dock, 'signal_attention') as announce:
            dock.entries.update(':1.99', uri, {'urgent': True})
            settle(250)
            self.assertTrue(marked())
            apps.mark_urgency()
            announce.assert_called_once_with()
            ask(True)
            ask(False)  # The application still says so.
            self.assertTrue(marked())
            ask(True)
            dock.entries.update(':1.99', uri, {'urgent': False})
            settle(250)
            self.assertTrue(marked())  # So does the window manager.
            ask(False)
            self.assertFalse(marked())

    def until(self, condition, ms=8000):
        for _ in range(ms // 20):
            if condition():
                return
            settle(20)
        self.fail('condition not met')

    def frame(self, bounces):
        """One frame at that many bounces since the first one, without waiting for it."""
        clock = SimpleNamespace(get_frame_time=lambda: (1000 + bounces * PERIOD) * 1e6)
        self.dock.apps.bouncer.step(self.dock.apps, clock)

    def app_window(self, xid, name='firefox'):
        return SimpleNamespace(
            get_xid=lambda: xid, is_active=lambda: False, is_skip_tasklist=lambda: False,
            get_window_type=lambda: Wnck.WindowType.NORMAL, get_workspace=lambda: None,
            get_pid=lambda: 0, get_class_group_name=lambda: name,
            get_class_instance_name=lambda: name, get_icon=lambda: None,
            get_icon_is_fallback=lambda: True, get_name=lambda: 'Janela %d' % xid)

    def at_rest(self):
        bouncer = self.dock.apps.bouncer
        self.assertEqual((bouncer.tick, bouncer.painter, bouncer.bounces), (None, None, {}))
        self.assertEqual({tile.rise for tile in self.dock.apps.launchers()}, {None})

    def test_bounce_runs_only_while_opening(self):
        dock, apps = self.dock, self.dock.apps
        self.at_rest()
        geometry = lambda: (tuple(dock.get_size()), tuple(dock.get_position()), dock.bounds,
                            dock.strut.values, [rect_tuple(b.get_allocation())
                                                for b in apps.get_children()])
        before = geometry()
        tile = next(b for b in apps.launchers() if b.desktop_id == 'firefox.desktop')
        apps.clicked(tile, Mock(), 'Teste')
        self.assertIsNotNone(apps.bouncer.tick)
        seen = set()

        def landed():
            seen.add(tile.rise)
            self.assertEqual(geometry(), before)
            return len(seen) > 8 and max(filter(None, seen)) > 15
        self.until(landed)
        screen = Mock()
        screen.get_windows = lambda: [self.app_window(1)]
        screen.get_active_window.return_value = None
        with patch.object(apps, 'screen', screen):
            apps.reload()
            self.assertIn('firefox.desktop', apps.bouncer.bounces)  # Refreshed: it still lands.
            self.until(lambda: apps.bouncer.tick is None, 1500)
            self.at_rest()
            # One more window of a running application, which the launch guard does not cover.
            tile.info = self.fake_entry('new-window')
            apps.open_new(tile, tile.info)
            self.assertFalse(apps.launching)
            self.frame(0)
            self.frame(.5)
            self.assertGreater(tile.rise, 15)
            apps.reload()
            self.frame(1.5)
            self.assertGreater(tile.rise, 15)  # The window it had is not the one it waits for.
            screen.get_windows = lambda: [self.app_window(1), self.app_window(2)]
            apps.reload()
            self.frame(1.9)
            self.assertIsNotNone(tile.rise)
            self.frame(2.01)
            self.at_rest()
        self.assertEqual(geometry(), before)

    def test_bounce_ends_with_the_launch_guard(self):
        apps = self.dock.apps
        tile = apps.launchers()[0]
        apps.clicked(tile, Mock(), 'Teste')
        self.frame(0)
        self.frame(1.5)
        GLib.source_remove(apps.launching[tile.desktop_id])
        apps.launch_expired(tile.desktop_id)
        self.frame(1.9)
        self.assertIsNotNone(tile.rise)
        self.frame(2.01)
        self.at_rest()
        app = Mock()
        app.launch.side_effect = GLib.Error('falhou')
        apps.error = Mock()
        apps.clicked(tile, app, 'Teste')
        self.frame(0)
        self.at_rest()

    def conceal(self):
        """The dock hides by itself, away from the pointer."""
        self.dock.prefs['hide'] = 'auto'
        self.dock.grace = 0
        with patch('araradock.dock.reveal_hit', return_value=False), \
                patch.object(self.dock, 'get_application'), \
                patch.object(self.dock, 'bounds', (-900, -900, 1, 1)):
            self.dock.get_application().get_windows.return_value = []
            self.dock.visibility()
        self.assertTrue(self.dock.hidden)
        self.at_rest()

    def test_bounce_of_a_launch_goes_on_when_the_dock_returns(self):
        apps = self.dock.apps
        tile = apps.launchers()[0]
        apps.clicked(tile, Mock(), 'Teste')
        self.frame(0)
        self.frame(1.5)
        self.conceal()
        self.dock.reveal()
        self.assertIsNotNone(apps.bouncer.tick)
        self.frame(0)
        self.frame(.5)
        self.assertGreater(tile.rise, 15)
        self.conceal()
        apps.end_launch(tile.desktop_id)  # Its window appeared while nobody was looking.
        self.dock.reveal()
        self.at_rest()

    def test_bounce_of_a_menu_action_and_of_a_dropped_file(self):
        apps = self.dock.apps
        apps.error = Mock()
        tile = apps.launchers()[0]
        info = tile.info = self.fake_entry('private')
        private = SimpleNamespace(kind='action', arg='private')
        apps.run_item(None, private, tile.group_key)
        self.assertIn(tile.desktop_id, apps.launching)
        self.assertIn(tile.group_key, apps.bouncer.bounces)
        apps.end_launch(tile.desktop_id)
        self.frame(0)
        self.at_rest()
        info.launch_action.side_effect = GLib.Error('falhou')
        apps.run_item(None, private, tile.group_key)
        self.assertFalse(apps.launching)
        self.frame(0)
        self.at_rest()
        tile.xids = (7,)  # Running: its actions may well open nothing, a file does.
        info.launch_action.side_effect = None
        apps.run_item(None, private, tile.group_key)
        self.at_rest()
        info.get_categories.return_value = ''
        info.get_commandline.return_value = 'editor %U'
        info.get_supported_types.return_value = ['text/plain']
        with patch('araradock.apps.files_to_open', side_effect=lambda uris, *_: uris):
            self.assertTrue(apps.open_with(tile, ['file:///tmp/nota.txt'], 0))
            self.assertFalse(apps.launching)
            self.frame(0)
            self.frame(.5)
            self.assertGreater(tile.rise, 15)
            apps.bouncer.clear()
            info.launch_uris.side_effect = GLib.Error('falhou')
            self.assertFalse(apps.open_with(tile, ['file:///tmp/nota.txt'], 0))
        self.frame(0)
        self.at_rest()

    def test_a_higher_counter_is_a_new_request(self):
        apps, entries = self.dock.apps, self.dock.entries
        tile = apps.launchers()[0]

        def publish(**values):
            entries.update(':1.99', 'application://' + tile.desktop_id,
                           {name.replace('_', '-'): value for name, value in values.items()})
            settle(250)
            return tile.group_key in apps.bouncer.bounces

        with patch.object(self.dock, 'signal_attention') as announce, self.held():
            self.assertTrue(publish(urgent=True, count=1, count_visible=True))
            self.frame(0)
            self.frame(3.01)
            self.at_rest()
            self.assertTrue(publish(urgent=True, count=2, count_visible=True))
            self.assertEqual(announce.call_count, 2)
            self.frame(0)
            self.frame(3.01)
            self.at_rest()
            # The same request again, one message read, a progress that moves: nothing new.
            self.assertFalse(publish(urgent=True, count=2, count_visible=True))
            self.assertFalse(publish(urgent=True, count=1))
            self.assertFalse(publish(urgent=True, progress=.5, progress_visible=True))
            self.assertFalse(publish(urgent=False))
            self.assertFalse(publish(count=5))
            self.assertEqual(announce.call_count, 2)

    def test_a_higher_counter_after_a_visit_is_a_new_request(self):
        apps, entries = self.dock.apps, self.dock.entries
        tile = apps.launchers()[0]
        tile.xids = (7,)
        window = self.urgent_window(7)

        def publish(count):
            entries.update(':1.99', 'application://' + tile.desktop_id,
                           {'urgent': True, 'count': count, 'count-visible': True})
            self.until(lambda: tile.mark and tile.mark.count == str(count))
            return tile.group_key in apps.bouncer.bounces, tile.get_style_context().has_class('urgent')

        with patch.object(self.dock, 'signal_attention') as announce, self.held(), \
                patch.object(apps, 'screen') as screen:
            screen.get_active_window.return_value = None
            self.assertEqual(publish(1), (True, True))
            self.frame(0)
            self.frame(.5)
            screen.get_active_window.return_value = window
            apps.focus_changed()  # The user goes there: the icon lands and stays down.
            self.frame(1.01)
            self.at_rest()
            self.assertEqual(publish(2), (False, False))  # Read as it arrives.
            screen.get_active_window.return_value = None
            apps.focus_changed()
            self.at_rest()
            announce.assert_called_once_with()
            self.assertEqual(publish(3), (True, True))
            self.assertEqual(announce.call_count, 2)
            apps.bouncer.clear()

    def test_attention_bounces_three_times(self):
        apps = self.dock.apps
        tile = apps.launchers()[0]
        tile.xids = (7, 8)
        first, second = self.urgent_window(7), self.urgent_window(8)

        def ask(window, asking):
            window.asking = asking
            apps.state_changed(window, Wnck.WindowState.DEMANDS_ATTENTION, 0)

        ask(first, True)
        self.frame(0)
        self.frame(2.5)
        self.assertGreater(tile.rise, 15)
        apps.mark_urgency()  # The same request again changes nothing.
        self.frame(3.01)
        self.at_rest()
        self.assertTrue(tile.get_style_context().has_class('urgent'))
        ask(second, True)  # A new one while still marked.
        self.frame(0)
        self.frame(1.5)
        self.assertGreater(tile.rise, 15)
        ask(first, False)
        ask(second, False)  # Answered: down at the next landing.
        self.frame(1.9)
        self.assertIsNotNone(tile.rise)
        self.frame(2.01)
        self.at_rest()
        # The other source, and a dock that is hidden when the request arrives.
        with patch.object(self.dock, 'signal_attention'):
            self.dock.hide()
            self.dock.entries.update(':1.99', 'application://' + tile.desktop_id, {'urgent': True})
            self.until(lambda: apps.bouncer.bounces)
            self.assertIsNone(apps.bouncer.tick)
            self.dock.hidden = True
            self.dock.reveal()
            self.assertIsNotNone(apps.bouncer.tick)
            self.frame(0)
            self.frame(.5)
            self.assertGreater(tile.rise, 15)
            self.conceal()
        # Rebuilding the list repeats the mark, not the bounce.
        self.dock.build()
        self.assertTrue(self.dock.apps.launchers()[0].get_style_context().has_class('urgent'))
        self.at_rest()

    def test_bounce_of_a_destroyed_or_rebuilt_tile(self):
        dock, apps = self.dock, self.dock.apps
        tile = apps.launchers()[0]
        apps.bouncer.open(tile.group_key)
        self.frame(0)
        self.frame(.4)
        rise = tile.rise
        apps.discard(tile)
        apps.reload()  # The same application on another widget goes on from there.
        rebuilt = next(b for b in apps.launchers() if b.group_key == tile.group_key)
        self.assertIsNot(rebuilt, tile)
        self.frame(.4)  # Before the layout phase of its first frame gives it a size.
        self.assertAlmostEqual(rebuilt.rise, rise, delta=1)
        dock.prefs['pins'] = self.icons[1:]
        apps.reload()
        self.until(lambda: apps.bouncer.tick is None, 1000)
        self.at_rest()
        apps.bouncer.open(apps.launchers()[0].group_key)
        self.frame(0)
        self.frame(.5)
        dock.build()  # The whole list goes away in mid air.
        self.assertIsNone(apps.bouncer.tick)
        self.assertIsNone(apps.bouncer.painter)
        settle(200)
        self.at_rest()

    def test_bounce_of_a_tile_not_laid_out_yet(self):
        dock = self.dock
        dock.saved = dict(self.prefs, edge='bottom')
        with patch.object(dock, 'queue_draw_area', wraps=dock.queue_draw_area) as redraw:
            dock.build()
            tile = dock.apps.launchers()[1]
            with self.held():
                dock.apps.bouncer.open(tile.group_key)
            self.frame(0)
            settle(200)
        for call in redraw.call_args_list:  # GTK complains about a tile without a place.
            self.assertGreater(min(call[0][2:]), 0, call)
        self.frame(.5)
        self.window_pixels()
        rise, pins = tile.rise, [key for key in self.icons if key != tile.group_key]
        dock.apps.discard(tile)  # The application gets a new tile, somewhere else in the list.
        dock.prefs['pins'] = pins[:3] + [tile.group_key] + pins[3:]
        dock.apps.reload()
        self.frame(.5)
        rebuilt = next(b for b in dock.apps.launchers() if b.group_key == tile.group_key)
        self.assertEqual(rebuilt.rise, rise)
        settle(300)  # The launchers that changed places glide there first.
        self.assertEqual(self.window_pixels(), self.redrawn())

    def held(self):
        """Leave time to self.frame(): the frame clock runs, but moves nothing."""
        apps = self.dock.apps
        return patch.object(apps, 'add_tick_callback',
                            lambda step: Gtk.Widget.add_tick_callback(apps, lambda *_: True))

    def window_pixels(self):
        """What the window holds over and around the list; dock.draw() would hide stale pixels."""
        settle(150)
        view = self.dock.apps.get_parent()
        x = view.translate_coordinates(self.dock, 0, 0)[0]
        canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, view.get_allocated_width(),
                                    self.dock.get_size()[1])
        cr = cairo.Context(canvas)
        Gdk.cairo_set_source_window(cr, self.dock.get_window(), -x, 0)
        cr.paint()
        canvas.flush()
        return bytes(canvas.get_data())

    def redrawn(self):
        for widget in [self.dock] + [tile.image for tile in self.dock.apps.launchers()]:
            widget.queue_draw()
        return self.window_pixels()

    def test_bounce_in_a_list_too_long_for_the_screen(self):
        dock = self.dock
        for edge in ('top', 'bottom'):
            with self.subTest(edge=edge):
                dock.saved = dict(self.prefs, edge=edge)
                dock.build()
                settle(200)
                apps = dock.apps
                # The other widgets keep their width: what is left shows about three tiles.
                view = apps.get_parent()
                spare = dock.shelf.get_allocated_width() - view.get_allocated_width()
                with patch('araradock.shelf.dock_width', return_value=spare + 180):
                    dock.shelf.queue_resize()
                    settle(300)
                    scroll = view.get_parent().get_hadjustment()
                    view.get_parent().set_policy(  # Its bar fades in and out over the pixels.
                        Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
                    self.assertGreater(scroll.get_upper(), scroll.get_page_size() + 40)
                    still = self.redrawn()
                    tile = apps.launchers()[1]
                    with self.held():
                        apps.bouncer.open(tile.group_key)
                    self.frame(0)
                    self.frame(.5)
                    flying = self.window_pixels()
                    self.assertNotEqual(flying, still)
                    self.assertEqual(flying, self.redrawn())  # No copy left on the tile.
                    scroll.set_value(40)
                    settle(50)
                    self.frame(.6)
                    self.assertEqual(self.window_pixels(), self.redrawn())  # Nor where it was before.
                    scroll.set_value(0)
                    settle(50)
                    apps.bouncer.opened(tile.group_key)
                    self.frame(1.01)
                    self.at_rest()
                    self.assertEqual(self.window_pixels(), still)

    def test_bounce_is_drawn_over_the_bar_and_keeps_the_zoom(self):
        dock = self.dock

        def pixels():
            width, height = dock.get_size()
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
            dock.draw(cairo.Context(canvas))
            canvas.flush()
            return bytes(canvas.get_data()), canvas.get_stride()

        for edge in ('top', 'bottom'):
            for size, zoom in ((42, 100), (42, 130), (52, 100), (52, 130)):
                with self.subTest(edge=edge, size=size, zoom=zoom):
                    dock.saved = dict(self.prefs, edge=edge, size=size, zoom=zoom)
                    dock.build()
                    settle(200)
                    apps, still = dock.apps, pixels()
                    tile = apps.launchers()[0]
                    apps.bouncer.open(tile.group_key)
                    self.frame(0)
                    self.assertEqual(pixels(), still)  # Drawn elsewhere, on the same pixels.
                    self.frame(.5)
                    self.assertGreaterEqual(tile.rise, min(size * .5, 19) - 2 * (not dock.margin))
                    flying, stride = pixels()
                    rows = [n // stride for n in range(0, len(flying), stride)
                            if flying[n:n+stride] != still[0][n:n+stride]]
                    bar = dock.shelf.get_allocation()
                    if dock.margin:  # Past the bar, and never cut by the end of the window.
                        past = rows[-1] >= bar.y + bar.height if edge == 'top' else rows[0] < bar.y
                        self.assertTrue(past, (rows[0], rows[-1], bar.y, bar.height))
                    self.assertTrue(0 <= rows[0] and rows[-1] < dock.get_size()[1])
                    rest = tile.rise
                    apps.hovered = tile
                    apps.zoom(tile)
                    apps.stop_zoom()
                    tile.icon_size = tile.limit
                    self.frame(1.5)
                    self.assertEqual(tile.icon_size, tile.limit)
                    self.assertTrue(8 < tile.rise <= rest, tile.rise)
                    tile.icon_size = tile.rest
                    apps.bouncer.clear()
                    self.at_rest()
                    self.assertEqual(pixels(), still)

    def test_bounce_wears_every_theme_and_accent(self):
        dock = self.dock
        for key, theme in SHIPPED.items():
            for accent in ('theme', 'pink'):
                with self.subTest(theme=key, accent=accent):
                    dock.saved = dict(self.prefs, theme=key, accent=accent)
                    dock.build()
                    tile, other = dock.apps.launchers()[:2]
                    fill = progress(dock.prefs['look'])
                    with self.held():
                        dock.entries.update(':1.99', 'application://' + tile.desktop_id, {
                            'count': 12, 'count-visible': True, 'progress': .75,
                            'progress-visible': True})
                        dock.entries.update(':1.99', 'application://' + other.desktop_id,
                                            {'urgent': True})
                        self.until(lambda: tile.mark and other.group_key in dock.apps.bouncer.bounces)
                        dock.apps.bouncer.open(tile.group_key)
                    settle(150)

                    def look():
                        found = self.bar_pixels()(dock)
                        red = sum(r > 180 and g < 80 and b < 100 for r, g, b in found)
                        return found.count(fill), red
                    filled, red = look()
                    self.assertGreater(filled, 40)
                    self.assertGreater(red, 60)
                    self.frame(0)
                    self.frame(.5)
                    self.assertGreater(min(tile.rise, other.rise), 15)
                    flying = look()
                    self.assertGreater(flying[0], filled * .8)  # The bar went up in its colour,
                    self.assertGreater(flying[1], red * .8)  # and so did the counter.
                    # The ring stays on the tile, where the icon lands.
                    ring = (179, 92, 0) if theme.mode == 'light' else (255, 180, 84)
                    self.assertIn(ring, self.bar_pixels()(other))
                    dock.apps.bouncer.clear()
                    self.at_rest()
                    dock.entries.forget(':1.99')

    def test_folders_and_separators_never_bounce(self):
        dock = self.dock
        pins = self.icons[:1] + ['separator_1'] + self.icons[1:]
        dock.saved = dict(self.prefs, pins=pins, folders=['/usr', '/etc'])
        dock.build()
        settle(200)
        apps, stacks = dock.apps, dock.widgets['stacks']
        line = apps.get_children()[1]
        still = [self.bar_pixels()(widget) for widget in [line] + stacks.get_children()]
        with self.held():
            for child in apps.get_children():
                apps.bouncer.open(child.group_key)
                apps.bouncer.call(child.group_key)
        self.frame(0)
        self.frame(.5)
        self.assertEqual(set(apps.bouncer.bounces), {b.group_key for b in apps.launchers()})
        self.assertGreater(min(tile.rise for tile in apps.launchers()), 15)
        self.assertEqual([self.bar_pixels()(widget) for widget in [line] + stacks.get_children()],
                         still)
        apps.bouncer.clear()
        self.drop(line, ['file:///usr/lib'])
        for tile in stacks.get_children():
            tile.clicked()
            self.at_rest()
            tile.clicked()
        self.at_rest()

    def test_bounce_can_be_turned_off(self):
        for change in ({'bounce': False}, {'animations': False}):
            self.dock.saved = dict(self.prefs, **change)
            self.dock.build()
            apps = self.dock.apps
            tile = apps.launchers()[0]
            apps.clicked(tile, Mock(), 'Teste')
            tile.xids = (7,)
            window = self.urgent_window(7)
            window.asking = True
            apps.state_changed(window, Wnck.WindowState.DEMANDS_ATTENTION, 0)
            self.at_rest()
            for name in ('launching', 'urgent'):
                self.assertTrue(tile.get_style_context().has_class(name))
        self.dock.settings()
        fields = self.dock.panel.fields
        self.assertFalse(fields['bounce'].get_sensitive())  # Animations are off.
        fields['animations'].set_active(True)
        self.assertTrue(fields['bounce'].get_sensitive() and fields['bounce'].get_active())
        self.dock.panel.destroy()

    def test_separators_have_no_menu_or_urgency(self):
        a, b = self.icons[:2]
        self.dock.saved = dict(self.dock.saved, pins=[a, 'separator_1', b])
        self.dock.prefs['pins'] = self.dock.saved['pins']
        apps = self.dock.apps
        apps.reload()
        line = apps.get_children()[1]
        apps.mark_urgency()
        apps.focus_changed()
        self.assertFalse(line.get_style_context().has_class('urgent'))
        self.assertFalse(line.get_events() & Gdk.EventMask.SCROLL_MASK)
        self.assertEqual(Gtk.Menu.get_for_attach_widget(line), [])
        apps.run_item(None, SimpleNamespace(kind='pin', arg=None), 'separator_1')
        self.assertEqual(self.dock.saved['pins'], [a, 'separator_1', b])

    def test_locked_icons_disable_pinning_in_the_menu(self):
        apps = self.dock.apps
        apps.prefs['locked'] = True
        button = apps.get_children()[0]
        apps.open_menu(button, None)
        rows = {row.get_label(): row for row in apps.menu.get_children()}
        self.assertFalse(rows['Desafixar'].get_sensitive())
        self.assertTrue(rows['Abrir'].get_sensitive())
        with patch.object(self.dock, 'reorder') as reorder:
            apps.run_item(None, SimpleNamespace(kind='unpin', arg=None), button.group_key)
        reorder.assert_not_called()
        apps.close_menu()

    def test_window_signals(self):
        class Window(GObject.Object):
            __gsignals__ = {
                'class-changed': (GObject.SignalFlags.RUN_FIRST, None, ()),
                'name-changed': (GObject.SignalFlags.RUN_FIRST, None, ()),
                'workspace-changed': (GObject.SignalFlags.RUN_FIRST, None, ()),
                'state-changed': (GObject.SignalFlags.RUN_FIRST, None, (int, int))}

            def get_xid(self):
                return 1

            def get_pid(self):
                return 0

            instance = group = 'firefox'

            def needs_attention(self):
                return False

            def is_active(self):
                return False

            def get_class_instance_name(self):
                return self.instance

            def get_class_group_name(self):
                return self.group

        apps = self.dock.apps
        apps.prefs['workspace'] = True
        window = Window()
        apps.schedule = Mock()
        apps.watch(window)
        apps.watch(window)
        handlers = apps.watched[1][1]
        window.emit('class-changed')
        window.emit('workspace-changed')
        window.emit('state-changed', int(Wnck.WindowState.MINIMIZED), 0)
        self.assertEqual(apps.schedule.call_count, 2)
        window.emit('state-changed', int(Wnck.WindowState.SKIP_TASKLIST), 0)
        self.assertEqual(apps.schedule.call_count, 3)
        window.emit('name-changed')  # A named application: its title does not name the tile.
        self.assertEqual(apps.schedule.call_count, 3)
        window.instance = 'crx_' + 'a'*32
        window.emit('name-changed')
        window.instance = 'chrome-' + 'a'*32 + '-Profile_2'
        window.emit('name-changed')
        window.instance, window.group = None, None
        window.emit('name-changed')
        self.assertEqual(apps.schedule.call_count, 6)
        apps.destroy()
        self.assertFalse(any(window.handler_is_connected(h) for h in handlers))

    def test_web_app_is_not_the_browser(self):
        def window(instance):
            return SimpleNamespace(get_xid=lambda: 2, is_active=lambda: False,
                                   get_class_group_name=lambda: 'Google-chrome',
                                   get_class_instance_name=lambda: instance,
                                   get_icon=lambda: None, get_icon_is_fallback=lambda: True,
                                   get_name=lambda: 'Reunião')
        apps = self.dock.apps
        chrome = apps.tile(None, [window('google-chrome')])
        web = apps.tile(None, [window('crx_' + 'a'*32)])
        old = apps.tile(None, [window('chrome-' + 'a'*32 + '-Profile_2')])
        self.assertEqual((chrome.family, web.family, old.family), ('Chrome', None, None))
        self.assertEqual(web.display_name, 'Reunião')
        apps.prefs['titles'] = False
        hidden = apps.tile(None, [window('crx_' + 'a'*32)])
        self.assertEqual(hidden.display_name, 'Aplicativo web')
        self.assertEqual(hidden.get_accessible().get_name(), 'Aplicativo web')
        for tile in (chrome, web, old, hidden):
            tile.destroy()

    def test_tiles_survive_window_changes(self):
        def window(xid, name='firefox'):
            return SimpleNamespace(
                get_xid=lambda: xid, is_active=lambda: False, is_skip_tasklist=lambda: False,
                get_window_type=lambda: Wnck.WindowType.NORMAL, get_workspace=lambda: None,
                get_pid=lambda: 0, get_class_group_name=lambda: name,
                get_class_instance_name=lambda: name, get_icon=lambda: None,
                get_icon_is_fallback=lambda: True,
                get_name=lambda: 'Janela %d' % xid)

        apps = self.dock.apps
        apps.prefs['tabs'] = False
        windows = [window(1), window(2)]
        screen = Mock()
        screen.get_windows = lambda: list(windows)
        screen.get_active_window.return_value = None
        with patch.object(apps, 'screen', screen):
            apps.reload()
            tile = next(b for b in apps.get_children() if b.desktop_id == 'firefox.desktop')
            texture = tile.texture
            apps.enter(tile, SimpleNamespace(detail=Gdk.NotifyType.ANCESTOR))
            timer, size = apps.hover_timer, tile.icon_size
            self.assertIsNotNone(timer)
            windows.append(window(3, 'arara-other'))
            apps.reload()
            self.assertIs(apps.hover_timer, timer)
            self.assertIs(apps.hovered, tile)
            apps.open_list(tile, True)
            panel = apps.overview
            panel.render({'A': [(1, 1, 'Guia', True, False)]})
            windows.append(window(4))
            apps.reload()
            self.assertIn(tile, apps.get_children())
            self.assertIs(apps.overview, panel)
            self.assertEqual((panel.anchor, panel.kind), (tile, 'tab'))
            panel.render({})
            del windows[0]
            apps.reload()
            self.assertEqual([row.action for row in panel.listing.get_children()], [2, 4])
            self.assertEqual(tile.xids, (2, 4))
            self.assertIs(tile.texture, texture)
            self.assertGreaterEqual(tile.icon_size, size)
            del windows[:]
            apps.reload()
            self.assertIn(tile, apps.get_children())
            self.assertIsNone(apps.overview)
            self.assertFalse(tile.get_style_context().has_class('running'))
            self.assertTrue(tile.get_has_tooltip())

            # Removing the hovered or dragged tile leaves nothing pointing at it.
            windows.append(window(5, 'arara-other'))
            apps.reload()
            other = apps.get_children()[-1]
            apps.start_drag(other, None)
            apps.hovered, apps.moving = other, [(other, 42, 55)]
            del windows[:]
            apps.reload()
            self.assertEqual((apps.hovered, apps.drag_source, apps.dragging), (None, None, False))
            self.assertNotIn(other, [move[0] for move in apps.moving])

    def test_gap_between_icons(self):
        apps = self.dock.apps
        first, second = apps.get_children()[:2]
        event = SimpleNamespace(detail=Gdk.NotifyType.ANCESTOR)
        apps.enter(first, event)
        settle(250)
        apps.leave(first, event)
        self.assertEqual(first.icon_size, first.limit)
        apps.enter(second, event)
        self.assertIsNone(apps.unzoom_timer)
        settle(250)
        self.assertEqual(second.icon_size, second.limit)
        apps.leave(second, event)
        settle(350)
        self.assertEqual([b.icon_size for b in apps.get_children()],
                         [b.rest for b in apps.get_children()])

    def test_still_class(self):
        self.assertFalse(self.dock.apps.get_style_context().has_class('still'))
        for change in ({'zoom': 100}, {'animations': False}):
            self.dock.saved = dict(self.prefs, **change)
            self.dock.build()
            self.assertTrue(self.dock.apps.get_style_context().has_class('still'))

    def test_icon_pixels_and_indicator(self):
        checker = cairo.ImageSurface(cairo.FORMAT_ARGB32, 42, 42)
        cr = cairo.Context(checker)
        for x in range(42):
            for y in range(42):
                cr.set_source_rgb(*[(x+y) % 2]*3)
                cr.rectangle(x, y, 1, 1)
                cr.fill()
        context = SimpleNamespace(has_class=lambda name: True)
        btn = SimpleNamespace(icon_size=42, rest=42, limit=55, rest_texture=checker,
                              texture=None, xids=(1,), get_style_context=lambda: context)
        area = SimpleNamespace(get_allocated_width=lambda: 55, get_allocated_height=lambda: 63,
                               get_scale_factor=lambda: 1)
        # Bottom: icon at (6, 8) and dash on rows 58-60. Top mirrors it.
        for edge, top, dash, empty in (('bottom', 8, 59, 3), ('top', 13, 3, 59)):
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, 55, 63)
            paint_icon(area, cairo.Context(canvas), btn, (255, 255, 255), edge)
            canvas.flush()
            data, stride = bytes(canvas.get_data()), canvas.get_stride()
            pixel = lambda x, y: data[y*stride + x*4:y*stride + x*4 + 4]
            self.assertEqual({pixel(x, y) for x in range(6, 48) for y in range(top, top+42)},
                             {b'\0\0\0\xff', b'\xff\xff\xff\xff'})
            self.assertEqual(pixel(27, dash)[3], 255)
            self.assertEqual(pixel(27, empty)[3], 0)

    def test_launcher_badges_and_progress(self):
        dock = self.dock
        tile = dock.apps.get_children()[0]
        uri = 'application://' + tile.desktop_id

        def pixels(widget):
            fill = progress(dock.prefs['look'])
            width, height = widget.get_allocated_width(), widget.get_allocated_height()
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
            widget.draw(cairo.Context(canvas))
            canvas.flush()
            data = bytes(canvas.get_data())
            found = [tuple(data[i:i+3][::-1]) for i in range(0, len(data), 4) if data[i+3] > 250]
            red = sum(r > 180 and g < 80 and b < 100 for r, g, b in found)
            filled = sum(all(abs(a-b) < 8 for a, b in zip(rgb, fill)) for rgb in found)
            return red, filled

        for theme in ('noite', 'neve', 'areia'):  # The last one has an accent.
            for size in (42, 52):
                with self.subTest(theme=theme, size=size):
                    dock.saved = dict(self.prefs, theme=theme, size=size)
                    dock.build()
                    settle(250)
                    tile = dock.apps.get_children()[0]
                    plain = pixels(tile.image)
                    dock.entries.update(':1.99', uri, {'count': 12, 'count-visible': True,
                                                       'progress': .75, 'progress-visible': True})
                    settle(250)
                    self.assertEqual(tile.mark, ('12', 75, False))
                    self.assertEqual(tile.get_accessible().get_description(),
                                     'Contador: 12, Progresso: 75%')
                    red, filled = pixels(tile.image)
                    self.assertGreater(red, plain[0] + 60)
                    self.assertGreater(filled, plain[1] + 40)
                    dock.apps.enter(tile, SimpleNamespace(detail=Gdk.NotifyType.ANCESTOR))
                    settle(250)
                    self.assertGreater(pixels(tile.image)[0], red)  # The badge grows with the lens.
                    dock.apps.zoom(None)
                    dock.entries.forget(':1.99')
                    settle(250)
                    self.assertIsNone(tile.mark)
                    self.assertEqual(dock.apps.get_children()[1].mark, None)

        # The state survives a rebuild of the list; turning the preference off drops it all.
        dock.entries.update(':1.99', uri, {'urgent': True})
        dock.build()
        self.assertTrue(dock.apps.get_children()[0].mark.urgent)
        entries = dock.entries
        dock.saved = dict(self.prefs, badges=False)
        dock.build()
        self.assertIsNone(dock.entries)
        self.assertEqual((entries.subscription, entries.listener), (None, None))
        self.assertIsNone(dock.apps.get_children()[0].mark)
        dock.settings()
        self.assertFalse(dock.panel.fields['badges'].get_active())
        dock.panel.destroy()

    def test_profile_is_applied_and_never_becomes_the_default(self):
        dock = self.dock
        _, key = monitor_id(dock.get_display(), -1)
        dock.saved['profiles'] = {'-1:' + key: {'theme': 'oceano', 'edge': 'bottom'}}
        dock.update_layout()
        self.assertEqual((dock.prefs['theme'], dock.prefs['edge']), ('oceano', 'bottom'))
        self.assertEqual((dock.saved['theme'], dock.saved['edge']), ('noite', 'top'))
        with patch('araradock.dock.save') as save:
            dock.reorder(dock.prefs['pins'][::-1])
        self.assertEqual(save.call_args[0][1]['theme'], 'noite')
        dock.settings()
        self.assertEqual(dock.panel.read('theme'), 'oceano')
        dock.panel.fields['corners'].set_active_id('28')
        with patch('araradock.settings.save') as save, patch('araradock.settings.shortcut'):
            dock.panel.apply()
        written = save.call_args[0][1]
        self.assertEqual((written['theme'], written['edge'], written['corners']), ('noite', 'top', 28))
        self.assertEqual(written['profiles'][key]['theme'], 'oceano')
        self.assertIn('-1:' + key, written['profiles'])
        self.assertEqual(dock.prefs['theme'], 'oceano')

    def test_recovered_settings_are_announced(self):
        def load(path, issues):
            issues.append(path)
            return dict(self.prefs)
        with patch('araradock.dock.load', load), patch.object(Dock, 'error') as error:
            dock = Dock(None)
            self.addCleanup(dock.destroy)
        error.assert_called_once()
        self.assertIn('settings.json.bak', error.call_args[0][0])

    def test_rebuild_only_when_needed(self):
        dock = self.dock
        dock.saved['alerts'] = True
        dock.build()
        apps, metrics, history = dock.apps, dock.metrics, dock.metrics.monitor
        for _ in range(3):
            history.sample(details=False)
        samples = len(history.cpu)
        with patch.object(dock, 'build', wraps=dock.build) as build:
            for _ in range(3):
                dock.monitors_changed()
            settle(450)
            build.assert_not_called()
            dock.saved = dict(dock.saved, pins=dock.saved['pins'][::-1])
            dock.update_layout()
            build.assert_not_called()
            settle(150)
            self.assertEqual([b.desktop_id for b in apps.get_children()][:2], dock.saved['pins'][:2])
            dock.built = None  # As after a resolution or scale change.
            for _ in range(3):
                dock.monitors_changed()
            settle(450)
            build.assert_called_once_with()
        self.assertIsNot(dock.metrics, metrics)
        self.assertIs(dock.metrics.monitor, history)
        self.assertGreaterEqual(len(history.cpu), samples)
        self.assertEqual(dock.metrics.alerts, dock.alerts)

    def test_rebuild_releases_the_old_list(self):
        dock = self.dock
        apps, screen = dock.apps, dock.apps.screen
        gone = []
        apps.connect('destroy', lambda *_: gone.append(True))
        dock.build()
        self.assertTrue(gone and dock.apps is not apps)
        # A list left alive would still answer every window and icon signal.
        self.assertFalse(any(screen.handler_is_connected(h) for h in apps.handlers))

    def test_focus_and_fullscreen_are_followed(self):
        class Window(GObject.Object):
            __gsignals__ = {'state-changed': (GObject.SignalFlags.RUN_FIRST, None, (int, int))}

        dock, first, second = self.dock, Window(), Window()
        with patch.object(dock, 'wnck') as screen, patch.object(dock, 'visibility') as check:
            screen.get_active_window.return_value = first
            dock.follow_active()
            old = dock.follow_handler
            screen.get_active_window.return_value = second
            dock.follow_active()
            settle(40)
            self.assertFalse(first.handler_is_connected(old))
            check.reset_mock()
            first.emit('state-changed', 0, 0)
            settle(40)
            check.assert_not_called()
            second.emit('state-changed', 0, 0)
            settle(40)
            check.assert_called_once_with()
            dock.unfollow()

    def test_any_visible_window_covers_the_dock(self):
        dock = self.dock
        x, y, w, h = dock.bounds
        def window(kind=Wnck.WindowType.NORMAL, minimized=False, top=y):
            return SimpleNamespace(get_window_type=lambda: kind, is_minimized=lambda: minimized,
                                   get_pid=lambda: 1, is_visible_on_workspace=lambda _: True,
                                   get_geometry=lambda: (x, top, w, h))
        with patch.object(dock, 'wnck') as screen:
            for windows, covered in (([window()], True), ([window(Wnck.WindowType.DOCK)], False),
                                     ([window(minimized=True)], False),
                                     ([window(top=y + 500), window()], True)):
                screen.get_windows.return_value = windows
                self.assertEqual(dock.any_window_over_dock(), covered)

    def two_monitors(self):
        """A 1366x768 screen with the dock and a larger one to its right."""
        def monitor(*rect):
            area = Gdk.Rectangle()
            area.x, area.y, area.width, area.height = rect
            return SimpleNamespace(get_geometry=lambda: area, get_workarea=lambda: area,
                                   get_scale_factor=lambda: 1, is_primary=lambda: rect[0] == 0,
                                   get_manufacturer=lambda: 'Teste', get_model=lambda: str(rect[2]))
        screens = [monitor(0, 0, 1366, 768), monitor(1366, 0, 1920, 1080)]
        chosen = [0]
        for mock in (patch.object(self.dock, 'monitors', lambda: screens),
                     patch('araradock.dock.monitor_id',
                           lambda display, index: (screens[chosen[0]], 'Teste:0'))):
            mock.start()
            self.addCleanup(mock.stop)
        return chosen

    def placed_window(self, rect, xid=1, name='firefox', workspace=None):
        window = SimpleNamespace(rect=rect, maximized=False, fullscreen=False, minimized=False,
                                 workspace=workspace)
        window.__dict__.update(
            connect=lambda *args: 1, disconnect=lambda handler: None,
            get_geometry=lambda: window.rect, is_maximized=lambda: window.maximized,
            is_fullscreen=lambda: window.fullscreen, is_minimized=lambda: window.minimized,
            get_xid=lambda: xid, get_pid=lambda: 1, is_active=lambda: False,
            get_window_type=lambda: Wnck.WindowType.NORMAL, is_skip_tasklist=lambda: False,
            is_visible_on_workspace=lambda active: window.workspace in (None, active),
            get_workspace=lambda: window.workspace, get_class_group_name=lambda: name,
            get_class_instance_name=lambda: name, get_icon=lambda: None,
            get_icon_is_fallback=lambda: True, get_name=lambda: 'Janela %d' % xid,
            is_pinned=lambda: False, is_sticky=lambda: False)
        return window

    def test_dodges_maximised_windows_on_its_own_monitor(self):
        self.two_monitors()
        dock = self.dock
        pointer = dock.get_display().get_default_seat().get_pointer()
        pointer.warp(dock.get_screen(), 80, 400)
        home, away = (0, 0, 1366, 768), (1366, 0, 1920, 1080)
        window = self.placed_window(home)
        screen = Mock()
        screen.get_windows.return_value = [window]
        screen.get_active_window.return_value = None
        screen.get_active_workspace.return_value = 'um'

        def check(hidden):
            dock.grace = 0
            dock.visibility()
            self.assertEqual(dock.hidden, hidden)

        alone = SimpleNamespace(get_windows=lambda: [])  # The test dock has no application.
        with patch.object(dock, 'wnck', screen), patch.object(dock.apps, 'screen', screen), \
                patch.object(dock, 'get_application', lambda: alone):
            dock.prefs['hide'] = 'dodge'
            dock.watch_visibility()
            check(False)  # Large but not maximised.
            self.assertIsNone(dock.visibility_timer)  # Nothing covers: nothing runs.
            window.maximized = True
            check(True)
            self.assertIsNotNone(dock.visibility_timer)
            for name, value, back in (('maximized', False, True), ('minimized', True, False),
                                      ('rect', away, home), ('workspace', 'dois', None)):
                setattr(window, name, value)
                check(False)
                self.assertIsNone(dock.visibility_timer, name)
                setattr(window, name, back)
                check(True)
            window.maximized, window.fullscreen = False, True
            check(True)
            window.maximized, window.fullscreen = True, False
            x, _, width, _ = dock.bounds
            pointer.warp(dock.get_screen(), x + width // 2, 0)  # The screen edge.
            check(False)
            self.assertIsNotNone(dock.visibility_timer)  # To hide again when it leaves.
            pointer.warp(dock.get_screen(), 80, 400)
            check(True)
            screen.get_windows.return_value = []  # Closed.
            check(False)
            self.assertIsNone(dock.visibility_timer)
        self.assertIsNone(dock.strut.values)

    def test_dodging_dock_stays_for_menus_and_returns_for_requests(self):
        self.two_monitors()
        dock, apps = self.dock, self.dock.apps
        dock.get_display().get_default_seat().get_pointer().warp(dock.get_screen(), 80, 400)
        window = self.placed_window((0, 0, 1366, 768))
        window.maximized = True
        film = self.placed_window((1366, 0, 1920, 1080), 2, 'arara-other')
        film.fullscreen = True
        screen, alone = Mock(), SimpleNamespace(get_windows=lambda: [])
        screen.get_windows.return_value = [window, film]
        screen.get_active_window.return_value = film
        screen.get_active_workspace.return_value = 'um'

        def check(hidden):
            dock.grace = 0
            dock.visibility()
            self.assertEqual(dock.hidden, hidden)

        with patch.object(dock, 'wnck', screen), patch.object(apps, 'screen', screen), \
                patch.object(dock, 'get_application', lambda: alone):
            dock.prefs['hide'] = 'dodge'
            dock.watch_visibility()
            button = apps.launchers()[0]
            apps.open_menu(button, None)
            check(False)
            self.assertIsNotNone(dock.visibility_timer)  # What hides it once the menu closes.
            apps.close_menu()
            check(True)

            # The film plays on the other monitor: the request still brings this dock back.
            dock.signal_attention()
            self.assertFalse(dock.hidden)
            dock.visibility()  # The poll does not cut the announcement short.
            self.assertFalse(dock.hidden)
            self.assertIsNotNone(dock.visibility_timer)
            check(True)  # Its time is up.
            screen.get_active_window.return_value = window
            window.maximized, window.fullscreen = False, True
            for preference in (True, False):  # This mode dodges full screen either way.
                dock.prefs['fullscreen'] = preference
                dock.signal_attention()
                self.assertTrue(dock.hidden)
            screen.get_active_window.return_value = film  # Not focused, but still over the bar.
            dock.signal_attention()
            self.assertTrue(dock.hidden)
            window.fullscreen = False
            check(False)
            self.assertIsNone(dock.visibility_timer)

    def test_dodging_dock_leaves_no_icon_in_mid_air(self):
        self.two_monitors()
        dock, apps = self.dock, self.dock.apps
        dock.get_display().get_default_seat().get_pointer().warp(dock.get_screen(), 80, 400)
        window = self.placed_window((0, 0, 1366, 768))
        screen, alone = Mock(), SimpleNamespace(get_windows=lambda: [])
        screen.get_windows.return_value = [window]
        screen.get_active_window.return_value = None
        screen.get_active_workspace.return_value = 'um'

        def check(hidden):
            dock.grace = 0
            dock.visibility()
            self.assertEqual(dock.hidden, hidden)

        with patch.object(dock, 'wnck', screen), patch.object(apps, 'screen', screen), \
                patch.object(dock, 'get_application', lambda: alone):
            dock.prefs['hide'] = 'dodge'
            dock.watch_visibility()
            tile, other = apps.launchers()[:2]
            apps.clicked(tile, Mock(), 'Teste')
            self.frame(0)
            self.frame(.5)
            self.assertGreater(tile.rise, 15)
            window.maximized = True  # What was launched, or anything else, takes the whole screen.
            check(True)
            self.at_rest()
            window.maximized = False
            check(False)
            self.frame(0)
            self.frame(.5)
            self.assertGreater(tile.rise, 15)  # Still opening.
            apps.end_launch(tile.desktop_id)
            self.frame(1.01)
            self.at_rest()

            window.maximized, window.fullscreen = False, True
            check(True)
            dock.entries.update(':1.99', 'application://' + other.desktop_id, {'urgent': True})
            self.until(lambda: other.group_key in apps.bouncer.bounces)
            self.assertTrue(dock.hidden)
            self.assertIsNone(apps.bouncer.tick)  # Nothing runs behind a full screen window.
            window.fullscreen = False
            with self.held():
                check(False)
            self.frame(0)
            self.frame(.5)
            self.assertGreater(other.rise, 15)
            self.frame(3.01)
            self.at_rest()

    def test_launchers_keep_to_windows_on_this_monitor(self):
        chosen = self.two_monitors()
        dock = self.dock
        dock.saved = dict(dock.saved, monitor_windows=True, workspace=True)
        dock.update_layout()
        apps = dock.apps
        apps.prefs['tabs'] = False
        home, away = (100, 100, 400, 300), (1500, 100, 400, 300)
        spanning = (1266, 100, 400, 300)  # Mostly on the larger screen.
        first, second = self.placed_window(home), self.placed_window(away, 2)
        other = self.placed_window(away, 3, 'arara-other')
        screen = Mock()
        screen.get_windows.return_value = [first, second, other]
        screen.get_active_window.return_value = None
        screen.get_active_workspace.return_value = 'um'

        def shown():
            apps.reload()
            tiles = {b.desktop_id: b for b in apps.get_children()}
            return tiles['firefox.desktop'].xids, None in tiles

        with patch.object(apps, 'screen', screen):
            self.assertEqual(shown(), ((1,), False))
            tile = next(b for b in apps.get_children() if b.desktop_id == 'firefox.desktop')
            self.assertEqual(apps.live(tile), [first])
            apps.pending = None
            first.rect = (120, 100, 400, 300)
            apps.window_moved(first)
            self.assertIsNone(apps.pending)  # A move within the monitor costs no rebuild.
            first.rect = spanning
            apps.window_moved(first)
            self.assertIsNotNone(apps.pending)
            GLib.source_remove(apps.pending)
            self.assertEqual(shown(), ((), False))
            self.assertFalse(tile.get_style_context().has_class('running'))
            first.rect = home
            self.assertEqual(shown(), ((1,), False))
            first.workspace = 'dois'  # Both filters apply.
            self.assertEqual(shown(), ((), False))
            chosen[0] = 1
            self.assertEqual(shown(), ((2,), True))
            dock.prefs['monitor_windows'] = False
            second.workspace = 'dois'
            self.assertEqual(shown(), ((), True))
            second.workspace = None
            self.assertEqual(shown(), ((2,), True))

    def test_monitor_filter_reaches_menus_requests_and_separators(self):
        self.two_monitors()
        dock = self.dock
        pins = ['firefox.desktop', 'separator_1',
                *(key for key in self.icons if key != 'firefox.desktop')]
        dock.saved = dict(dock.saved, monitor_windows=True, tabs=False, pins=pins)
        dock.update_layout()
        apps = dock.apps
        near = self.placed_window((100, 100, 400, 300))
        far = self.placed_window((1500, 100, 400, 300), 2)
        asking = [False]
        far.needs_attention, far.get_transient = lambda: asking[0], lambda: None
        screen = Mock()
        screen.get_windows.return_value = [near, far]
        screen.get_active_window.return_value = None
        screen.get_active_workspace.return_value = 'um'
        screen.get_workspaces.return_value = []

        def windows():
            return [item.arg for item in apps.menu_items(apps.launchers()[0])
                    if item.kind == 'window']

        with patch.object(apps, 'screen', screen), \
                patch.object(dock, 'signal_attention') as announce:
            apps.reload()
            tile = apps.launchers()[0]
            self.assertEqual([child.group_key for child in apps.get_children()], pins)
            self.assertEqual((windows(), apps.get_children()[1].xids), ([1], ()))
            asking[0] = True
            apps.state_changed(far, Wnck.WindowState.DEMANDS_ATTENTION, 0)
            self.assertFalse(tile.get_style_context().has_class('urgent'))
            announce.assert_not_called()  # The dock over there, if any, is the one to say it.
            far.rect = near.rect
            apps.window_moved(far)
            GLib.source_remove(apps.pending)
            apps.reload()
            self.assertIs(apps.launchers()[0], tile)
            self.assertEqual(windows(), [1, 2])
            self.assertTrue(tile.get_style_context().has_class('urgent'))
            announce.assert_called_once_with()  # Still asking when it arrives here.

    def test_monitor_filter_leaves_no_icon_in_mid_air(self):
        self.two_monitors()
        dock = self.dock
        dock.saved = dict(dock.saved, monitor_windows=True, tabs=False)
        dock.update_layout()
        settle()  # Tiles without a size have no height to jump.
        apps = dock.apps
        home, far = (100, 100, 400, 300), (1500, 100, 400, 300)
        old, new = self.placed_window(far), self.placed_window(far, 2)
        near = self.placed_window(home, 3)
        guest = self.placed_window(home, 4, 'arara-other')
        for window in (old, new, near, guest):
            window.asking, window.get_transient = False, lambda: None
            window.needs_attention = lambda window=window: window.asking
        screen = Mock()
        screen.get_active_window.return_value = None
        screen.get_active_workspace.return_value = 'um'
        shown = []
        screen.get_windows.side_effect = lambda: list(shown)

        def reload(*windows):
            shown[:] = windows
            if apps.pending:
                GLib.source_remove(apps.pending)
            apps.reload()

        with patch.object(apps, 'screen', screen), patch.object(dock, 'signal_attention'), \
                self.held():
            reload(old)
            tile = next(b for b in apps.launchers() if b.group_key == 'firefox.desktop')
            apps.clicked(tile, Mock(), 'Teste')
            self.frame(0)
            self.frame(.5)
            reload(old)  # The window it has over there is not the one it waits for.
            self.assertIn(tile.desktop_id, apps.launching)
            shown.append(new)
            apps.window_opened(screen, new)
            name, new.get_class_group_name = new.get_class_group_name, lambda: ''
            new.get_class_instance_name = lambda: ''
            reload(old, new)  # Some set their class only later.
            self.assertIn(tile.desktop_id, apps.launching)
            new.get_class_group_name = new.get_class_instance_name = name
            reload(old, new)
            self.assertFalse(apps.launching or apps.arrived)
            self.assertFalse(tile.get_style_context().has_class('launching'))
            self.assertFalse(tile.xids)
            self.assertIsNotNone(tile.rise)  # It lands before it stops.
            self.frame(1.01)
            self.at_rest()

            # A request that leaves for the other monitor is no longer this dock's.
            reload(near)
            near.asking = True
            apps.state_changed(near, Wnck.WindowState.DEMANDS_ATTENTION, 0)
            self.frame(0)
            self.frame(.5)
            self.assertGreater(tile.rise, 15)
            near.rect = far
            reload(near)
            self.frame(1.01)
            self.at_rest()

            # Neither is an unpinned application, whose tile goes away with its window.
            guest.asking = True
            apps.window_opened(screen, guest)
            reload(guest)
            tile = next(b for b in apps.launchers() if b.desktop_id is None)
            self.assertIn(tile.group_key, apps.bouncer.bounces)
            self.frame(0)
            self.frame(.5)
            guest.rect = far
            reload(guest)
            self.assertNotIn(tile, apps.launchers())
            self.frame(.6)
            self.at_rest()

    def test_hide_and_monitor_filter_preferences(self):
        dock = self.dock
        dock.settings()
        panel = dock.panel
        grid = panel.fields['monitor_windows'].get_parent()
        rows = {key: grid.child_get_property(field, 'top-attach')
                for key, field in panel.fields.items() if field.get_parent() is grid}
        self.assertEqual(sorted(rows, key=rows.get)[:5],
                         ['fullscreen', 'workspace', 'monitor_windows', 'badges', 'locked'])
        panel.fields['monitor_windows'].set_active(True)
        panel.fields['hide'].set_active_id('dodge')
        with patch('araradock.settings.save') as save:
            panel.apply()
        saved = save.call_args[0][1]
        self.assertEqual((saved['monitor_windows'], saved['hide']), (True, 'dodge'))
        self.assertIsNotNone(dock.watch)
        self.assertIsNone(dock.strut.values)
        dock.saved = dict(dock.saved, hide='none', profiles={})
        dock.update_layout()
        self.assertIsNone(dock.watch)

    def test_shadow_margin_is_not_part_of_the_bar(self):
        dock = self.dock
        with patch.object(dock, 'input_shape_combine_region') as shape:
            dock.place(dock, dock.get_allocation())
        bar, region = dock.shelf.get_allocation(), shape.call_args[0][0].get_extents()
        self.assertEqual((region.x, region.y, region.width, region.height),
                         (bar.x, bar.y, bar.width, bar.height))
        self.assertEqual((bar.x, bar.y), (dock.margin, dock.margin))
        self.assertEqual(dock.bounds[2:], (bar.width, bar.height))
        self.assertEqual(dock.get_allocation().width, bar.width + 2*dock.margin)

    def test_strut_follows_hide_mode_and_monitor_changes(self):
        dock = self.dock
        if dock.strut.values is None:
            self.skipTest('sem espaço reservado neste servidor')
        area, bounds = dock.workarea(), dock.bounds
        with patch.object(dock, 'build', wraps=dock.build) as build:
            dock.monitors_changed()  # Only the work area differs: keep the strut.
            self.assertIsNotNone(dock.strut.values)
            settle(450)
            build.assert_not_called()
        dock.signature = None  # As after a monitor change.
        dock.monitors_changed()
        self.assertIsNone(dock.strut.values)
        settle(450)
        self.assertIsNotNone(dock.strut.values)
        self.assertEqual((dock.bounds, dock.workarea().y), (bounds, area.y))
        dock.saved = dict(dock.saved, hide='smart')
        dock.update_layout()
        settle()
        self.assertIsNone(dock.strut.values)

    def test_strut_reads_the_work_area_again_on_another_edge(self):
        dock = self.dock
        if dock.strut.values is None:
            self.skipTest('sem espaço reservado neste servidor')
        key = rect_tuple(dock.get_display().get_monitor(0).get_geometry())
        stale = dock.base[key]
        stale.height -= 100  # As if a panel that has since quit still held the bottom.
        dock.base[key] = stale
        dock.saved = dict(dock.saved, edge='bottom')
        dock.update_layout()
        self.assertIsNone(dock.strut.values)
        settle(1500)
        self.assertIsNotNone(dock.strut.values)
        area = dock.base[key]
        self.assertEqual(dock.bounds[1] + dock.bounds[3] + GAP, area.y + area.height)
        self.assertNotEqual(area.height, stale.height)

    def fake_player(self, name='Demo', title='Maré de verão', elapsed=54):
        return SimpleNamespace(name=name, status='Playing', changed=0,
            track=(title, 'Arara Sessions', '', 192), allowed=lambda key: True,
            sync_position=Mock(), can_seek=lambda: True, elapsed=lambda: elapsed)

    def test_panels_toggle_on_second_click(self):
        metrics, music = self.dock.metrics, self.dock.music
        metrics.clicked()
        settle()
        metrics.clicked()
        settle(250)
        self.assertEqual((metrics.pop, metrics.detail), (None, []))
        metrics.clicked()
        settle(1500)
        self.assertTrue(metrics.pop and metrics.detail)
        self.assertIn('%', metrics.detail[1][2].get_text())
        metrics.pop.destroy()
        music.registry.players = {'demo': self.fake_player()}
        music.refresh()
        music.anchor.clicked()
        settle()
        self.assertIsNotNone(music.pop)
        music.anchor.clicked()
        settle()
        self.assertIsNone(music.pop)

    def test_folder_stack_opens_navigates_and_reads_only_then(self):
        dock = self.dock
        self.assertFalse(dock.widgets['stacks'].get_visible())  # Nothing pinned: no gap either.
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'sub').mkdir()
            (Path(folder) / 'sub' / 'dentro.txt').touch()
            (Path(folder) / 'a.txt').touch()
            (Path(folder) / '.oculto').touch()
            dock.saved = dict(self.prefs, folders=[folder])
            with patch('araradock.stacks.list_folder') as listing:
                dock.build()
                settle()
                listing.assert_not_called()
            tile, = dock.widgets['stacks'].get_children()
            tile.clicked()
            settle(250)
            panel = tile.pop

            def names():
                return [row.item.name for row in panel.listing.get_children()]

            self.assertEqual(names(), ['sub', 'a.txt'])
            self.assertFalse(panel.back.get_visible())
            panel.listing.get_row_at_index(0).activate()
            settle()
            self.assertEqual(names(), ['dentro.txt'])
            self.assertTrue(panel.back.get_visible())
            panel.back.clicked()
            settle()
            self.assertEqual(names(), ['sub', 'a.txt'])
            with patch('araradock.stacks.open_path') as launch:
                panel.listing.get_row_at_index(1).activate()
                launch.assert_called_once_with(os.path.join(folder, 'a.txt'))
            self.assertIsNone(tile.pop)
            tile.clicked()
            settle()
            with patch('araradock.stacks.open_path', side_effect=GLib.Error('sem programa')):
                tile.error = tile.pop.error = Mock()
                tile.pop.open_folder.clicked()
                tile.error.assert_called_once_with('sem programa')
            tile.clicked()
            settle()
            tile.clicked()  # The second click closes.
            self.assertIsNone(tile.pop)
        tile.clicked()  # The folder is gone now.
        settle()
        self.assertEqual(tile.pop.listing.get_children(), [])
        self.assertIn('não existe', tile.pop.note.get_text())
        self.assertTrue(tile.pop.open_folder.get_visible())
        tile.pop.destroy()

    def test_a_folder_that_does_not_answer_never_holds_the_dock(self):
        dock = self.dock
        dock.saved = dict(self.prefs, folders=['/usr'])
        dock.build()
        settle()
        tile, = dock.widgets['stacks'].get_children()
        gate = threading.Event()
        self.addCleanup(gate.set)

        def hang(path):  # As a mount whose server is gone.
            gate.wait(20)
            return list_folder(path)

        with patch('araradock.stacks.list_folder', hang):
            start = time.monotonic()
            tile.clicked()
            self.assertLess(time.monotonic() - start, 2)
            panel = tile.pop
            self.assertEqual(panel.note.get_text(), 'Lendo a pasta…')
            tile.clicked()  # Given up: the late answer finds nobody.
            tile.clicked()
            second = tile.pop
            gate.set()
            settle(300)
        self.assertEqual(panel.listing.get_children(), [])
        self.assertIn('bin', [row.item.name for row in second.listing.get_children()])
        self.assertFalse(second.note.get_visible())
        second.destroy()

        gate.clear()
        with patch('araradock.stacks.dropped_folders',
                   lambda uris: gate.wait(20) and dropped_folders(uris)), \
                patch('araradock.dock.save'):
            start = time.monotonic()
            self.assertTrue(dock.apps.receive_uris(dock.apps, 0, ['file:///etc'], 0))
            self.assertLess(time.monotonic() - start, 2)
            self.assertEqual(dock.saved['folders'], ['/usr'])
            gate.set()
            settle(300)
        self.assertEqual(dock.saved['folders'], ['/usr', '/etc'])

    def test_folders_with_the_same_name_can_be_told_apart(self):
        with tempfile.TemporaryDirectory() as root:
            paths = [os.path.join(root, *parts) for parts in (('a', 'docs'), ('b', 'docs'), ('c',))]
            for path in paths:
                os.makedirs(path)
            stacks = self.dock.widgets['stacks']
            stacks.render(paths)

            def names():
                return [tile.get_accessible().get_name() for tile in stacks.get_children()]

            self.assertEqual([tile.get_tooltip_text() for tile in stacks.get_children()], paths)
            self.assertEqual(names(), ['Pasta docs em ' + os.path.dirname(paths[0]),
                                       'Pasta docs em ' + os.path.dirname(paths[1]), 'Pasta c'])
            stacks.render(paths[1:])
            self.assertEqual(names(), ['Pasta docs', 'Pasta c'])

    def test_folder_panel_keeps_its_width(self):
        with tempfile.TemporaryDirectory() as root:
            os.mkdir(os.path.join(root, 'subpasta com nome comprido demais para o cabeçalho'))
            stacks = self.dock.widgets['stacks']
            stacks.render([root])
            settle()
            tile, = stacks.get_children()
            tile.clicked()
            settle(200)
            width = tile.pop.get_allocated_width()
            tile.pop.listing.get_row_at_index(0).activate()
            settle(200)
            self.assertTrue(tile.pop.back.get_visible())
            self.assertEqual(tile.pop.get_allocated_width(), width)
            tile.pop.destroy()

    def test_folders_are_pinned_in_the_preferences(self):
        dock = self.dock
        dock.settings()
        folders = dock.panel.folders
        self.assertTrue(folders.pin('/usr/share/'))
        self.assertFalse(folders.pin('/usr/share'))  # Already there.
        self.assertFalse(folders.pin(None))  # A place that is not a local folder.
        folders.choose()  # The dialog, closed without choosing.
        chooser, = [w for w in Gtk.Window.list_toplevels()
                    if isinstance(w, Gtk.FileChooserDialog)]
        chooser.response(Gtk.ResponseType.CANCEL)
        self.assertEqual(folders.paths, ['/usr/share'])
        self.assertTrue(folders.pin('/usr'))
        folders.move(1, -1)
        self.assertEqual(folders.paths, ['/usr', '/usr/share'])
        self.assertTrue(dock.panel.apply_btn.get_sensitive())
        dock.panel.discard()
        self.assertEqual(folders.paths, [])
        self.assertFalse(dock.panel.apply_btn.get_sensitive())
        for i in range(8):
            folders.pin('/usr/%d' % i)
        self.assertEqual(len(folders.paths), 5)
        self.assertFalse(folders.pin_button.get_sensitive())
        with patch('araradock.settings.save') as save:
            dock.panel.apply()
        self.assertEqual(save.call_args[0][1]['folders'], ['/usr/%d' % i for i in range(5)])
        settle()
        self.assertEqual(len(dock.widgets['stacks'].get_children()), 5)
        dock.settings()
        dock.panel.fields['stacks'].set_active(False)  # The list has no effect while off.
        self.assertFalse(dock.panel.folders.get_sensitive())
        dock.panel.destroy()

    def test_folders_dropped_on_the_dock_are_pinned(self):
        dock = self.dock
        with tempfile.TemporaryDirectory() as root:
            paths = [os.path.join(root, name) for name in ('a', 'b ç', 'c', 'd', 'e', 'f')]
            for path in paths:
                os.mkdir(path)
            loose = Path(root) / 'texto.txt'
            loose.touch()
            uris = [Path(path).as_uri() for path in paths]
            dock.saved = dict(self.prefs, pins=self.icons + ['separator_1'])
            dock.build()
            settle()
            apps, stacks = dock.apps, dock.widgets['stacks']
            launcher = apps.launchers()[0]
            divider = next(w for w in apps.get_children() if w.group_key == 'separator_1')
            self.assertFalse(self.drop(apps, [loose.as_uri()]))
            self.assertFalse(stacks.get_visible())
            self.assertTrue(self.drop(apps, [loose.as_uri(), uris[0], uris[0]]))
            self.assertEqual(dock.saved['folders'], paths[:1])
            self.assertTrue(stacks.get_visible())
            self.assertTrue(self.drop(divider, [uris[1]]))
            with patch.object(apps, 'open_with', return_value=True) as opened:
                self.assertTrue(self.drop(launcher, [uris[2]]))  # The launcher opens it instead.
            opened.assert_called_once_with(launcher, [uris[2]], 0)
            self.assertEqual(dock.saved['folders'], paths[:2])
            self.assertEqual(dock.saved['pins'], self.icons + ['separator_1'])

            def fall(tile, x, info, data=None, uris=()):
                with patch('araradock.dock.save'):
                    stacks.received(tile, None, x, 0, SimpleNamespace(
                        get_data=lambda: data, get_uris=lambda: list(uris)), info, 0)
                settle()

            first, second = tiles = stacks.get_children()
            fall(first, 0, 0, data=paths[1].encode())
            self.assertEqual(dock.saved['folders'], paths[1::-1])
            self.assertEqual(stacks.get_children(), tiles[::-1])  # Moved, not rebuilt.
            fall(first, 0, 0, data=b'/nao/fixada')
            fall(second, 0, 1, uris=[uris[2]])  # On its left half: in front of it.
            fall(second, second.get_allocated_width(), 1, uris=[uris[3], loose.as_uri()])
            expected = [paths[i] for i in (2, 1, 3, 0)]
            self.assertEqual(dock.saved['folders'], expected)
            stacks.error = Mock()
            self.assertFalse(self.drop(apps, uris[4:]))  # Two more would be one too many.
            stacks.error.assert_called_once()
            self.assertEqual(dock.saved['folders'], expected)
            with patch.object(dock, 'build') as build:
                dock.saved = dict(dock.saved, folders=paths[:2])
                dock.update_layout()
                build.assert_not_called()  # As light as a change of the other pins.
            self.assertEqual([tile.path for tile in stacks.get_children()], paths[:2])

            dock.saved = dict(dock.saved, locked=True)
            dock.update_layout()
            settle()
            stacks = dock.widgets['stacks']
            tile = stacks.get_children()[0]
            self.assertIsNone(tile.drag_source_get_target_list())
            self.assertIsNone(tile.drag_dest_get_target_list())
            self.assertFalse(self.drop(dock.apps, [uris[4]]))
            self.assertFalse(stacks.pin([paths[4]]))
            tile.clicked()  # Still opens.
            self.assertIsNotNone(tile.pop)
            tile.pop.destroy()
            dock.saved = dict(dock.saved, locked=False, stacks=False)
            dock.update_layout()
            settle()
            self.assertNotIn('stacks', dock.widgets)
            self.assertFalse(self.drop(dock.apps, [uris[4]]))
            self.assertEqual(dock.saved['folders'], paths[:2])  # Kept for when they are back.

    def test_stack_and_clipboard_panels_follow_the_theme(self):
        dock = self.dock
        bodies = []
        for theme in ('noite', 'mata'):
            dock.saved = dict(self.prefs, theme=theme, folders=['/usr'], clipboard=True)
            dock.build()
            dock.clipboard.history.add('texto')
            settle()
            for tile in (dock.widgets['stacks'].get_children()[0], dock.widgets['clipboard']):
                tile.clicked()
                settle(150)
                panel = tile.pop
                row = panel.listing.get_row_at_index(0)
                panel.listing.select_row(row)
                settle(300)  # The desktop theme fades the selection in.
                colour = row.get_style_context().get_background_color(row.get_state_flags())
                self.assertEqual(tuple(round(n * 255) for n in (colour.red, colour.green, colour.blue)),
                                 highlights(dock.prefs['look'])[0])
                width, height = panel.get_allocated_width(), panel.get_allocated_height()
                canvas = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
                panel.draw(cairo.Context(canvas))
                canvas.flush()
                # In the padding: only the body.
                at = height // 2 * canvas.get_stride() + (panel.margin + 8) * 4
                bodies.append(bytes(canvas.get_data())[at:at+3])
                capture(panel, '%s-%s' % (type(panel).__name__, theme))
                panel.destroy()
        self.assertNotEqual(bodies[0], bodies[2])
        self.assertNotEqual(bodies[1], bodies[3])

    def copy_elsewhere(self, text, *targets):
        """Another program takes the clipboard."""
        owner = subprocess.Popen(
            [sys.executable, 'tests/clipboard_owner.py', text] + list(targets or ['UTF8_STRING']),
            stdout=subprocess.PIPE, universal_newlines=True)
        self.addCleanup(owner.stdout.close)
        self.addCleanup(owner.wait)
        self.addCleanup(owner.kill)
        self.assertEqual(owner.stdout.readline(), 'ready\n')
        settle(250)

    def test_clipboard_off_creates_nothing(self):
        dock = self.dock
        with patch('araradock.clipboard.Watch') as watch:
            dock.build()
            settle()
        watch.assert_not_called()
        self.assertIsNone(dock.clipboard)
        self.assertNotIn('clipboard', dock.widgets)

    def test_clipboard_history_and_privacy(self):
        dock = self.dock
        dock.saved = dict(self.prefs, clipboard=True)
        dock.build()
        watch = dock.clipboard
        history = watch.history
        settle()  # The request for change notifications has to reach the server.
        self.copy_elsewhere('primeiro')
        self.copy_elsewhere('segundo')
        self.copy_elsewhere('minha senha', 'UTF8_STRING', SECRET)
        self.copy_elsewhere('/home/x/foto.png', 'UTF8_STRING', 'text/uri-list')
        self.copy_elsewhere('legenda', 'UTF8_STRING', 'image/png')
        self.copy_elsewhere('x' * 70000)
        self.assertEqual(history.entries, ['segundo', 'primeiro'])
        self.copy_elsewhere('minha senha')  # Offered again, this time without the mark.
        self.assertEqual(history.entries, ['segundo', 'primeiro'])
        dock.build()  # A rebuild keeps the watcher and its history.
        self.assertIs(dock.clipboard, watch)
        settle()
        tile = dock.widgets['clipboard']
        tile.clicked()
        settle(250)
        panel = tile.pop

        def rows():
            return [row.text for row in panel.listing.get_children()]

        self.assertEqual(rows(), ['segundo', 'primeiro'])
        self.copy_elsewhere('terceiro')
        if tile.pop is None:  # Another program taking focus may close the panel.
            tile.clicked()
            settle(250)
            panel = tile.pop
        self.assertEqual(rows(), ['terceiro', 'segundo', 'primeiro'])
        panel.listing.get_row_at_index(2).activate()
        settle(300)
        self.assertIsNone(tile.pop)
        self.assertEqual(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text(), 'primeiro')
        self.assertEqual(history.entries, ['primeiro', 'terceiro', 'segundo'])
        tile.clicked()
        settle()
        tile.pop.clear.clicked()
        self.assertEqual(history.entries, [])
        self.assertTrue(tile.pop.empty.get_visible())
        self.assertFalse(tile.pop.clear.get_sensitive())
        tile.pop.destroy()
        self.assertEqual(watch.listeners, [])
        self.copy_elsewhere('quarto')
        handler = watch.handler
        dock.saved = dict(self.prefs, clipboard=False)
        dock.build()
        self.assertIsNone(dock.clipboard)
        self.assertEqual((history.entries, watch.handler), ([], None))
        self.assertFalse(watch.clipboard.handler_is_connected(handler))
        self.copy_elsewhere('depois de desligado')
        self.assertEqual(history.entries, [])

    def test_a_copy_too_long_to_keep_is_not_even_transferred(self):
        dock = self.dock
        dock.saved = dict(self.prefs, clipboard=True)
        dock.build()
        settle()
        watch = dock.clipboard
        with patch.object(watch.history, 'add', wraps=watch.history.add) as add, \
                patch.object(watch.history, 'refuse', wraps=watch.history.refuse) as refuse:
            self.copy_elsewhere('5000000*x', 'UTF8_STRING', 'LENGTH')
            self.copy_elsewhere('5000000*x', 'UTF8_STRING', 'LENGTH', SECRET)
            add.assert_not_called()
            refuse.assert_not_called()
            self.copy_elsewhere('curto', 'UTF8_STRING', 'LENGTH')
            self.copy_elsewhere('senha', 'UTF8_STRING', 'LENGTH', SECRET)
            add.assert_called_once_with('curto')
            refuse.assert_called_once_with('senha')
        self.assertEqual(watch.history.entries, ['curto'])

    def test_clipboard_rows_tell_similar_texts_apart(self):
        dock = self.dock
        dock.saved = dict(self.prefs, clipboard=True)
        dock.build()
        link = 'https://example.org/relatorios/2026/dezembro/vendas/'
        for text in (link + 'a', link + 'b', 'x' * 5000):
            dock.clipboard.history.add(text)
        settle()
        tile = dock.widgets['clipboard']
        tile.clicked()
        rows = tile.pop.listing.get_children()
        self.assertEqual([row.get_tooltip_text() for row in rows],
                         ['x' * 500, link + 'b', link + 'a'])
        names = [row.get_accessible().get_name() for row in rows]
        self.assertEqual((names[1], len(names[0])), (link + 'b', 64))
        tile.pop.destroy()

    def test_clipboard_preference(self):
        dock = self.dock
        dock.settings()
        field = dock.panel.fields['clipboard']
        self.assertFalse(field.get_active())
        field.set_active(True)
        self.assertTrue(dock.panel.apply_btn.get_sensitive())
        with patch('araradock.settings.save'):
            dock.panel.apply()
        settle()
        self.assertIsNotNone(dock.clipboard)

    def test_performance_panel_lists_processes_and_system(self):
        class Fake:
            cpu, ram, cores = [50], [40], {0: 50, 1: 10}
            used = total = 2**20
            swap = pressure = None
            processes = [Process('navegador', 23, 12.34, 3 * 2**30),
                         Process('um (nome) comprido demais para caber na coluna', 1, None, 2**20)]
            load, uptime, temperature = (.5, 1, 1.5), 90061, 54.4
            storage, network = (100 * 2**30, 400 * 2**30, 280 * 2**30), (2048, 10)
            battery = (80, 'Charging')

            def sample(self, details=True):
                pass

            def open_details(self):
                pass

        fake = self.dock.usage_history = Fake()
        self.dock.build()
        metrics = self.dock.metrics
        metrics.clicked()
        settle()

        def rows():
            return [[label.get_text() for label in row] for row in metrics.processes]

        def lines():
            return [value.get_text() if value.get_visible() else None for _, value in metrics.system]

        self.assertEqual(rows()[:2], [['navegador ×23', '12.3%', '3.0 GiB'],
                                      [fake.processes[1].name, '—', '1 MiB']])
        self.assertEqual(rows()[2:], [['', '', '']] * 3)
        self.assertEqual(lines(), ['0.50 · 1.00 · 1.50  (2 núcleos)', '1 d 1 h 1 min', '54 °C',
                                   '100 de 400 GiB  ·  280 livres', '↓ 2 KiB/s   ↑ 10 B/s',
                                   '80% · carregando'])
        width = metrics.pop.get_allocated_width()
        fake.processes = [Process('x' * 15, 100, 100, 999 * 2**30)] * 5
        fake.load = fake.temperature = fake.network = fake.battery = None
        metrics.refresh()
        settle()
        self.assertEqual(metrics.pop.get_allocated_width(), width)
        self.assertEqual([line is None for line in lines()], [True, False, True, False, True, True])
        self.assertEqual([title.get_visible() for title, _ in metrics.system],
                         [value.get_visible() for _, value in metrics.system])
        metrics.pop.destroy()

    def fake_traffic(self, **prefs):
        """A real Traffic over a folder of counters that the test moves by hand.

        docker0 is a virtual interface carrying as much as the physical one.
        """
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        (root / 'proc/net').mkdir(parents=True)
        (root / 'sys/class/net/enp3s0/device').mkdir(parents=True)
        now = [0]

        def feed(received, sent):
            now[0] += 1
            (root / 'proc/net/dev').write_text(''.join(
                f'{name}: {received} 0 0 0 0 0 0 0 {sent}\n' for name in ('enp3s0', 'docker0')))

        feed(0, 0)
        traffic = Traffic(root / 'traffic.json', root / 'proc', root / 'sys',
                          clock=lambda: now[0], today=lambda: date(2026, 12, 30))
        traffic.days = {'2026-12-01': (3 * 2**30, 2**30), '2026-12-28': (2**20, 0)}
        traffic.since = '2026-12-01'
        self.dock.traffic = traffic
        self.dock.saved = dict(self.prefs, **prefs)
        self.dock.build()
        network = self.dock.network
        GLib.source_remove(network.timer)  # The test decides when a second passes.
        network.timer = GLib.timeout_add_seconds(60, lambda: True)

        def tick(received, sent):
            feed(received, sent)
            network.tick()
            settle(30)

        return network, tick

    def test_network_tile_keeps_its_width(self):
        network, tick = self.fake_traffic()
        texts = lambda: [label.get_text() for label in network.compact]
        self.assertEqual(texts(), ['—', '—'])
        settle()
        seen, total = [], 0
        for rate in (0, 900, 1023, 1023 * 2**10, 99 * 2**20 + 900000, 1023 * 2**20, 3 * 2**30):
            total += rate
            tick(total, total)
            rect = network.get_allocation()
            seen.append((rect.x, rect.width, self.dock.shelf.get_preferred_width()))
            for label in network.compact:
                self.assertLessEqual(len(label.get_text()), 6, label.get_text())
                self.assertFalse(label.get_layout().is_ellipsized(), label.get_text())
        self.assertEqual(seen, seen[:1] * len(seen))
        self.assertEqual(texts(), ['3,0G/s'] * 2)
        with patch.object(Gtk.Label, 'set_text') as changed:
            network.refresh()
            changed.assert_not_called()
        heights = network.get_allocated_height(), self.dock.metrics.get_allocated_height()
        self.assertLessEqual(abs(heights[0] - heights[1]), 2, heights)

    def test_network_tile_shows_totals(self):
        network, tick = self.fake_traffic()
        texts = lambda: [label.get_text() for label in network.period_totals]
        self.assertEqual(texts(), ['0M', '1M', '4,0G'])
        self.assertEqual(network.get_tooltip_text(), 'H hoje, S semana, M mês: download + upload '
                                                     'desde o início dos registros')
        tick(3 * 2**20, 2**20)
        self.assertEqual(texts(), ['4M', '5M', '4,0G'])
        tick(3 * 2**20 + 100, 2**20 + 100)
        settle()
        # The same traffic again: bytes are counted, no text changes and nothing is laid out.
        with patch.object(Gtk.Label, 'set_text') as changed:
            before = network.traffic.totals()[0]
            tick(3 * 2**20 + 200, 2**20 + 200)
            self.assertNotEqual(network.traffic.totals()[0], before)
            changed.assert_not_called()
        width = network.get_allocated_width(), self.dock.shelf.get_preferred_width()
        for size in (999 * 2**20, 999 * 2**30, 999 * 2**40):
            network.traffic.days = {'2026-12-30': (size, 0)}
            network.refresh()
            network.traffic.rate = (size / 2**10, size)  # Widest units in both rows.
            for label in network.compact:
                label.set_text('999M/s')
            settle()
            self.assertEqual((network.get_allocated_width(),
                              self.dock.shelf.get_preferred_width()), width, texts())
            self.assertLessEqual(network.face.get_preferred_width()[1],
                                 network.room.get_preferred_width()[1])
            for label in network.compact + network.period_totals:
                self.assertFalse(label.get_layout().is_ellipsized(), label.get_text())

    def test_network_tile_in_bits(self):
        network, tick = self.fake_traffic(netunit='bits')
        rates = lambda: [label.get_text() for label in network.compact]
        totals = lambda: [label.get_text() for label in network.period_totals]
        self.assertEqual(rates(), ['—', '—'])
        self.assertEqual(totals(), ['0.00 b', '8.39 mb', '34.37 gb'])
        settle()
        width = network.get_allocated_width()
        tick(200_000, 187_500)
        self.assertEqual(rates(), ['1.6 mb/s', '1.5 mb/s'])
        settle()
        capture(self.dock, 'network-bits')
        self.assertIn('divida por 8', network.get_tooltip_text())
        # Each row reads number, unit, arrow.
        for label, arrow in zip(network.compact, ('↓', '↑')):
            row = label.get_parent().get_parent()
            self.assertEqual(row.get_children()[1].get_text(), arrow)
        seen = []
        for size in (0, 10**5, 10**9, 10**12):  # Up to terabytes, written in gb.
            network.traffic.days = {'2026-12-30': (size, 0)}
            network.refresh()
            network.traffic.rate = (size / 10**3, 124_990)
            network.compact[0].set_text(bit_rate(network.traffic.rate[0]))
            network.compact[1].set_text('999.9 mb/s')
            settle()
            seen.append((network.get_allocated_width(), self.dock.shelf.get_preferred_width()))
            for label in network.compact + network.period_totals:
                self.assertFalse(label.get_layout().is_ellipsized(), label.get_text())
                self.assertGreaterEqual(label.get_allocated_width(),
                                        label.get_layout().get_pixel_size()[0], label.get_text())
        self.assertEqual(seen, seen[:1] * len(seen))
        self.assertEqual(seen[0][0], width)
        self.assertEqual(network.get_allocated_height(), self.dock.metrics.get_allocated_height())
        network.refresh()
        with patch.object(Gtk.Label, 'set_text') as changed:
            network.refresh()
            changed.assert_not_called()

    def test_network_panel_in_bits(self):
        network, tick = self.fake_traffic(netunit='bits', netscope='all')
        network.clicked()
        settle()
        tick(200_000, 187_500)
        rows = lambda cells: [[label.get_text() for label in row] for row in cells]
        self.assertEqual(rows(network.now), [['3.2 mb/s', '3.2 mb/s'], ['3.0 mb/s', '3.0 mb/s']])
        self.assertEqual(rows(network.totals)[0], ['3.20 mb', '3.00 mb', '6.20 mb'])
        self.assertEqual(network.ceiling.get_text(), 'Topo dos gráficos: 3.2 mb/s')
        texts = [child.get_text() for child in network.since.get_parent().get_children()
                 if isinstance(child, Gtk.Label)]
        self.assertIn('Valores em bits (base 1000): divida por 8 para obter bytes.', texts)
        self.assertIn('Modo: todas, exceto loopback (inclui Docker)', texts)
        self.assertEqual(network.interfaces.get_text(), 'Interfaces contadas: docker0, enp3s0')
        self.assertFalse(any(label.get_layout().is_ellipsized()
                             for row in network.now + network.totals for label in row))
        capture(network.pop, 'network-bits-panel')
        network.pop.destroy()
        self.dock.metrics.clicked()  # The network line of this panel follows the same style.
        settle()
        self.dock.usage_history.network = (200_000, 0)
        self.assertIn('↓ 1.6 mb/s', system_lines(self.dock.usage_history,
                                                 self.dock.metrics.rate_text)[4])
        self.dock.metrics.pop.destroy()

    def test_network_preferences_switch_while_running(self):
        network, tick = self.fake_traffic()
        dock, traffic = self.dock, self.dock.traffic
        tick(1000, 1000)
        today = traffic.totals()[0]
        self.assertEqual(today, (1000, 1000))

        def apply(**choice):
            dock.settings()
            for key, value in choice.items():
                dock.panel.fields[key].set_active_id(value)
            with patch('araradock.settings.save'):
                dock.panel.apply()
            network = dock.network
            GLib.source_remove(network.timer)
            network.timer = GLib.timeout_add_seconds(60, lambda: True)
            settle()
            return network

        network = apply(netunit='bits', netscope='all')
        self.assertIsNone(network.room)
        self.assertTrue(dock.usage_history.every)
        self.assertEqual(traffic.interfaces, ('docker0', 'enp3s0'))
        self.assertEqual(traffic.totals()[0], today)  # A new baseline, not a jump.
        self.assertEqual([label.get_text() for label in network.compact], ['—', '—'])
        self.assertEqual(network.period_totals[0].get_text(), '16.00 kb')

        network = apply(netunit='bytes', netscope='physical')
        self.assertIsNotNone(network.room)
        self.assertFalse(dock.usage_history.every)
        self.assertEqual(traffic.interfaces, ('enp3s0',))
        self.assertEqual(traffic.totals()[0], today)

    def rates_only_width(self):
        """Width of the network tile as it was before the totals: an arrow and ten digits."""
        tile = Gtk.Button()
        for name in ('tile', 'usage', 'network'):
            tile.get_style_context().add_class(name)
        row = Gtk.Box(spacing=4)
        arrow, value = Gtk.Label(label='↓'), Gtk.Label(width_chars=10, max_width_chars=10)
        arrow.get_style_context().add_class('download')
        value.get_style_context().add_class('number')
        row.add(arrow)
        row.add(value)
        tile.add(row)
        self.dock.shelf.add(tile)
        tile.show_all()
        width = tile.get_preferred_width()[1]
        tile.destroy()
        return width

    def test_network_panel_shows_speed_and_totals(self):
        network, tick = self.fake_traffic()
        network.clicked()
        settle()
        tick(5 * 2**20, 2048)
        tick(5 * 2**20 + 2048, 2048)

        def rows(cells):
            return [[label.get_text() for label in row] for row in cells]

        self.assertEqual(rows(network.now), [['2 KiB/s', '5.0 MiB/s'], ['0 B/s', '2 KiB/s']])
        self.assertEqual(rows(network.totals), [['5 MiB', '2 KiB', '5 MiB'],
                                                ['6 MiB', '2 KiB', '6 MiB'],
                                                ['3.0 GiB', '1.0 GiB', '4.0 GiB']])
        self.assertEqual(network.interfaces.get_text(), 'Interfaces contadas: enp3s0')
        self.assertIn('Modo: somente interfaces físicas',
                      [child.get_text() for child in network.since.get_parent().get_children()
                       if isinstance(child, Gtk.Label)])
        self.assertEqual(network.since.get_text(), 'Registros desde 01/12/2026')
        self.assertFalse(any(label.get_layout().is_ellipsized()
                             for row in network.now + network.totals for label in row))
        capture(network.pop, 'network')
        network.clicked()
        settle(250)
        self.assertEqual((network.pop, network.detail), (None, False))
        network.clicked()
        settle()
        self.assertIsNotNone(network.pop)
        network.pop.destroy()

    def test_network_preference(self):
        dock = self.dock
        self.assertIsNotNone(dock.network)
        traffic = dock.traffic
        dock.saved = dict(self.prefs, network=False)
        with patch.object(traffic, 'save') as save:
            dock.build()
            save.assert_called_once_with()
        self.assertIsNone(dock.network)
        with patch.object(traffic, 'sample') as sample:
            settle(1300)
            sample.assert_not_called()
        dock.traffic = None
        dock.build()
        self.assertIsNone(dock.traffic)  # Off from the start: not even the file is read.
        dock.settings()
        self.assertFalse(dock.panel.fields['network'].get_active())
        dock.panel.fields['network'].set_active(True)
        self.assertTrue(dock.panel.apply_btn.get_sensitive())
        dock.panel.destroy()

    def switch(self, on, **changes):
        folders = ['/usr', '/usr/bin', '/usr/lib', '/usr/share', '/etc']  # As many as fit.
        self.dock.saved = dict(self.prefs, folders=folders, **{key: on for key in KEYS})
        self.dock.saved.update(changes)
        self.dock.build()
        settle()

    def test_widgets_off_release_everything(self):
        dock = self.dock
        self.switch(True)
        widgets = dict(dock.widgets)
        self.assertEqual(set(widgets), set(KEYS))
        watch, tiles = dock.clipboard, widgets['stacks'].get_children()
        copied, watch_handler = watch.clipboard, watch.handler
        watch.history.add('texto')
        sources = [widgets[key].timer for key in ('metrics', 'network', 'battery')]
        sources.append(widgets['clock'].alarm.source)
        screen, handlers = widgets['workspaces'].screen, list(widgets['workspaces'].handlers)
        monitor = widgets['trash'].monitor
        widgets['trash'].changed()
        sources.append(widgets['trash'].pending)
        gone = set()
        for tile in tiles:
            tile.connect('destroy', lambda w: gone.add(w.path))
        for key, widget in widgets.items():
            widget.connect('destroy', lambda _, k=key: gone.add(k))
        context = GLib.main_context_default()
        with patch.object(widgets['media'].registry, 'close') as close:
            self.switch(False)
        close.assert_called_once_with()
        self.assertEqual((gone, dock.widgets), (set(widgets) | {t.path for t in tiles}, {}))
        self.assertIsNone(dock.clipboard)
        self.assertEqual(watch.history.entries, [])
        self.assertFalse(copied.handler_is_connected(watch_handler))
        self.assertEqual((dock.music, dock.metrics, dock.network), (None, None, None))
        for source in sources:
            self.assertIsNone(context.find_source_by_id(source))
        self.assertFalse(any(screen.handler_is_connected(h) for h in handlers))
        self.assertTrue(monitor.is_cancelled())
        self.assertTrue(widgets['volume'].sound.closed)
        self.assertEqual((widgets['screen'].screen.listeners, widgets['quiet'].handlers), ([], []))
        # Off from the start: not even constructed.
        with patch('araradock.trashtile.TrashTile') as trash, \
                patch('araradock.sound.Sound') as sound, \
                patch('araradock.brightness.Screen') as adjusted, \
                patch('araradock.clocktile.Clock') as clock, \
                patch('araradock.stacks.Stacks') as stacks, \
                patch('araradock.clipboard.Watch') as watch:
            self.switch(False)
        stacks.assert_not_called()
        watch.assert_not_called()
        trash.assert_not_called()
        clock.assert_not_called()
        sound.assert_not_called()
        adjusted.assert_not_called()

    def test_widget_order_and_separators(self):
        dock = self.dock

        def bar():
            names = {widget: key for key, widget in dock.widgets.items()}
            _, strip, *rest = [child for child in dock.shelf.get_children()
                               if names.get(child) != 'appgrid']  # Before the launchers.
            return [names.get(child, '|') for child in dock.tray.get_children() + rest[:-1]
                    if child.get_visible() and (strip.get_visible() or child in rest)]

        dock.music.registry.players = {'demo': self.fake_player()}
        dock.music.refresh()
        self.assertEqual(bar(), ['media', '|', 'metrics', 'network', 'trash', '|'])
        dock.saved = dict(self.prefs, folders=['/usr'], clipboard=True)
        dock.build()  # Folders sit with the launchers, unseparated, as the idle media tile does.
        self.assertEqual(bar(),
                         ['stacks', 'media', '|', 'metrics', 'network', 'clipboard', 'trash', '|'])
        dock.saved = dict(dock.saved, widget_order=['clipboard', 'metrics', 'stacks',
                                                       'network', 'trash'])
        dock.update_layout()
        self.assertEqual(bar(), ['|', 'clipboard', 'metrics', '|', 'stacks', '|', 'network',
                                 'trash', '|'])
        dock.saved = dict(self.prefs, widget_order=['trash', 'media', 'network', 'metrics'])
        dock.update_layout()
        dock.music.registry.players = {'demo': self.fake_player()}
        dock.music.refresh()
        self.assertEqual(bar(), ['|', 'trash', '|', 'media', '|', 'network', 'metrics', '|'])
        dock.music.registry.players = {}
        dock.music.refresh()  # No player: its square stays where it was.
        self.assertEqual(bar(), ['|', 'trash', '|', 'media', '|', 'network', 'metrics', '|'])
        dock.saved = dict(dock.saved, media_idle=False)
        dock.update_layout()  # And without it, no doubled separator where it was.
        self.assertEqual(bar(), ['|', 'trash', 'network', 'metrics', '|'])

    def test_widget_preferences(self):
        dock = self.dock
        dock.settings()
        panel = dock.panel
        self.assertEqual(panel.order_list.shown(),
                         ['stacks', 'media', 'metrics', 'network', 'trash'])
        panel.fields['clock'].set_active(True)
        self.assertEqual(panel.order_list.shown()[-2:], ['clock', 'trash'])
        panel.order_list.move('trash', -1)
        self.assertEqual(panel.order_list.shown()[-2:], ['trash', 'clock'])
        panel.discard()
        self.assertFalse(panel.apply_btn.get_sensitive())
        panel.order_list.move('trash', -1)
        self.assertTrue(panel.apply_btn.get_sensitive())
        with patch('araradock.settings.save') as save, patch('araradock.settings.shortcut'):
            panel.apply()
        order = save.call_args[0][1]['widget_order']
        self.assertLess(order.index('trash'), order.index('network'))
        self.assertEqual(list(dock.widgets), ['appgrid', 'stacks', 'media', 'metrics', 'trash', 'network'])

    def test_trash_states_and_drop(self):
        folder = tempfile.TemporaryDirectory(dir=os.environ['HOME'])
        self.addCleanup(folder.cleanup)
        tile, error = self.dock.widgets['trash'], Mock()
        tile.error = error

        def state():
            settle(700)
            return tile.count, tile.get_tooltip_text()

        def drawn():
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, tile.image.get_allocated_width(),
                                        tile.image.get_allocated_height())
            tile.image.draw(cairo.Context(canvas))
            canvas.flush()
            return bytes(canvas.get_data())

        self.assertEqual(state(), (0, 'Lixeira vazia'))
        empty = drawn()
        self.assertTrue(any(empty))
        files = [Path(folder.name) / name for name in ('um', 'dois')]
        for path in files:
            path.write_text('x')
        tile.drop([files[0].as_uri()])
        self.assertEqual(state(), (1, 'Lixeira: 1 item'))
        full = drawn()
        self.assertNotEqual(full, empty)
        self.assertFalse(files[0].exists())
        # A change made by someone else reaches the tile through the monitor.
        Gio.File.new_for_path(str(files[1])).trash(None)
        with patch.object(tile.image, 'queue_draw') as redraw:
            self.assertEqual(state(), (2, 'Lixeira: 2 itens'))
            redraw.assert_not_called()  # It looks the same.
        error.assert_not_called()
        tile.drop(['https://example.org/a'])
        settle(300)
        error.assert_called_once()
        with patch.object(tile.trash, 'add') as add, \
                patch('araradock.trashtile.Gtk.drag_get_source_widget', return_value=tile):
            tile.received(tile, None, 0, 0, Mock(), 0, 0)  # Dragged from the dock itself.
            add.assert_not_called()
        self.assertEqual(tile.trash.empty(), [])  # The sandbox trash.
        self.assertEqual(state()[0], 0)
        self.assertEqual(drawn(), empty)

    def test_trash_failures_are_always_shown(self):
        tile, area = self.dock.widgets['trash'], self.dock.workarea()

        def dialog():
            settle(300)
            found, = [w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.MessageDialog)]
            return found

        # One name that is not UTF-8 must not hide the failures it is shown with.
        tile.drop(['file:///nonexistent/caf%E9.txt', 'file:///nonexistent/b.txt'])
        shown = dialog()
        self.assertIn('b.txt', shown.get_property('text'))
        shown.destroy()
        address = 'data:image/png;base64,' + 'QmFzZTY0' * 40000
        for fail in (lambda: tile.drop([address] * 3), lambda: self.dock.error(address),
                     lambda: self.dock.error('ruim ' + chr(0xDCE9))):
            fail()
            shown = dialog()
            self.assertLess(shown.get_allocated_height(), area.height)
            self.assertLess(shown.get_allocated_width(), area.width)
            shown.destroy()

    def test_emptying_asks_first(self):
        tile = self.dock.widgets['trash']
        with patch.object(tile.trash, 'empty', return_value=[]) as empty:
            for answer in (Gtk.ResponseType.CANCEL, Gtk.ResponseType.DELETE_EVENT, None):
                tile.confirm_empty()
                dialog = tile.dialog
                tile.confirm_empty()
                self.assertIs(tile.dialog, dialog)
                settle()
                empty.assert_not_called()
                if answer is not None:
                    dialog.response(answer)
                    settle()
                    self.assertIsNone(tile.dialog)
            empty.assert_not_called()
            tile.dialog.response(Gtk.ResponseType.ACCEPT)
            settle(300)
            empty.assert_called_once_with()
            tile.menu()
            self.assertFalse(tile.pop.get_child().get_children()[1].get_sensitive())
            tile.menu()
            tile.confirm_empty()
            dialog, gone = tile.dialog, []
            dialog.connect('destroy', lambda *_: gone.append(True))
            self.switch(False)  # A rebuild takes the question with it.
            self.assertEqual(gone, [True])
            empty.assert_called_once_with()

    def test_clock_text_and_alignment(self):
        now = [datetime(2026, 3, 7, 9, 5, 42, 500000)]
        self.assertEqual(until_next_minute(now[0]), 17520)
        self.assertEqual(until_next_minute(now[0].replace(second=0, microsecond=0)), 60020)
        with patch('araradock.clocktile.Alarm') as alarm, \
                patch('araradock.clocktile.time.time', return_value=1000), \
                patch('araradock.clocktile.time.tzset') as zone:
            clock = Clock(lambda: now[0])
            alarm.assert_called_once_with(clock.tick)
            self.assertEqual((clock.time.get_text(), clock.date.get_text()), ('09:05', 'sáb 07/03'))
            self.assertEqual(clock.get_tooltip_text(), '07/03/2026')
            alarm.return_value.set.assert_called_once_with(1017.52)
            now[0] = datetime(2026, 3, 7, 9, 6, 0, 20000)
            clock.tick()  # Set again for the next turn.
            self.assertEqual(clock.time.get_text(), '09:06')
            self.assertEqual(alarm.return_value.set.call_args[0][0], 1060)
            self.assertEqual(zone.call_count, 2)  # The time zone may have changed since.
            clock.destroy()
            alarm.return_value.close.assert_called_once_with()

    def test_battery_tile(self):
        with tempfile.TemporaryDirectory() as folder:
            tile = Battery(Path(folder))
            self.addCleanup(tile.destroy)
            settle(200)
            tile.show_all()
            self.assertFalse(tile.get_visible())  # No battery.
            supply = Path(folder) / 'class/power_supply/BAT0'
            supply.mkdir(parents=True)
            for name, value in (('type', 'Battery'), ('capacity', '8'), ('status', 'Charging')):
                (supply / name).write_text(value)
            tile.tick()
            settle(200)
            self.assertTrue(tile.get_visible())
            self.assertEqual(tile.label.get_text(), '8%')
            self.assertEqual(tile.shown, (8, 'Charging'))
            self.assertEqual(tile.get_tooltip_text(), 'Bateria: 8% · carregando')

    def test_show_desktop_and_workspaces(self):
        screen = Mock()
        screen.get_showing_desktop.return_value = False
        button = ShowDesktop(self.prefs, screen)
        button.clicked()
        screen.toggle_showing_desktop.assert_called_once_with(True)
        button.destroy()

        spaces = [Mock(**{'get_name.return_value': 'Espaço %d' % n, 'get_number.return_value': n})
                  for n in range(3)]
        screen = Mock()
        screen.get_workspaces.return_value = spaces
        screen.get_active_workspace.return_value = spaces[1]
        tile = Workspaces(screen)
        self.addCleanup(tile.destroy)

        def current():
            return [c.get_style_context().has_class('current') for c in tile.cells]

        self.assertEqual(current(), [False, True, False])
        screen.get_active_workspace.return_value = spaces[2]
        tile.mark()
        self.assertEqual(current(), [False, False, True])
        tile.cells[0].clicked()
        spaces[0].activate.assert_called_once()
        tile.scrolled(tile, SimpleNamespace(direction=Gdk.ScrollDirection.UP))
        spaces[1].activate.assert_called_once()
        self.assertFalse(tile.scrolled(tile, SimpleNamespace(direction=Gdk.ScrollDirection.DOWN)))
        screen.get_workspaces.return_value = spaces[:2]
        tile.reload()
        self.assertEqual(len(tile.cells), 2)

    def test_every_widget_fits_the_width_budget(self):
        dock = self.dock
        dock.music.registry.players = {'demo': self.fake_player()}
        dock.music.refresh()
        settle()
        self.assertIsNotNone(dock.network)
        self.assertIn('trash', dock.widgets)  # On by default, so part of the budget.
        for size in (36, 42, 52):  # 36 is not offered, but crowded docks shrink icons.
            for edge in ('top', 'bottom'):
                with self.subTest(size=size, edge=edge):
                    dock.saved = dict(self.prefs, size=size, edge=edge,
                                      theme='vidro' if edge == 'bottom' else 'noite')
                    dock.build()
                    dock.music.registry.players = {'demo': self.fake_player()}
                    dock.music.refresh()
                    settle(20)
                    network = dock.network
                    self.assertLessEqual(dock.shelf.get_preferred_width()[1],
                                         dock_width(dock.workarea().width))
                    # The totals took no width from the dock and no height from the band.
                    self.assertEqual(network.get_preferred_width()[1], self.rates_only_width())
                    narrow = network.get_preferred_width()[1]
                    dock.saved = dict(dock.saved, netunit='bits', netscope='all')
                    dock.build()
                    dock.music.registry.players = {'demo': self.fake_player()}
                    dock.music.refresh()
                    settle(20)
                    wide = dock.network
                    wide.compact[0].set_text('999.9 mb/s')
                    settle(20)
                    print(f'network tile at {size}px {edge}: bytes {narrow}px, '
                          f'bits {wide.get_preferred_width()[1]}px; shelf '
                          f'{dock.shelf.get_preferred_width()[1]} of '
                          f'{dock_width(dock.workarea().width)}px')
                    self.assertLessEqual(dock.shelf.get_preferred_width()[1],
                                         dock_width(dock.workarea().width))
                    self.assertEqual(wide.get_allocated_height(),
                                     dock.metrics.get_allocated_height())
                    for label in wide.compact + wide.period_totals:
                        self.assertFalse(label.get_layout().is_ellipsized(), label.get_text())
                    dock.saved = dict(dock.saved, netunit='bytes', netscope='physical')
                    dock.build()
                    settle(20)
                    network = dock.network
                    self.assertEqual(network.get_allocated_height(),
                                     dock.metrics.get_allocated_height())
                    for label in network.compact + network.period_totals:
                        self.assertFalse(label.get_layout().is_ellipsized(), label.get_text())
        # Optional tiles included, with separators and a long list of pins: the list shrinks.
        self.switch(True)
        dock.saved = dict(dock.saved, size=52, netunit='bits',  # The wider style.
                          pins=self.icons + ['separator_1', 'separator_2'])
        dock.build()
        settle(200)
        self.assertEqual(set(dock.widgets), set(KEYS))
        self.assertEqual(len(dock.widgets['stacks'].get_children()), MAX_FOLDERS)
        print('every widget at 52px: shelf at least', dock.shelf.get_preferred_width()[0], 'of',
              dock_width(dock.workarea().width))
        budget = dock_width(dock.workarea().width) + 2 * dock.margin  # The shadow is outside.
        self.assertLessEqual(dock.shelf.get_preferred_width()[0], budget)
        self.assertLessEqual(dock.shelf.get_preferred_width()[1], budget)

    def test_everything_at_once_stays_on_a_narrow_screen(self):
        dock = self.dock
        screen = Mock()
        screen.get_workspaces.return_value = [
            Mock(**{'get_name.return_value': str(n), 'get_number.return_value': n})
            for n in range(12)]
        screen.get_active_workspace.return_value = screen.get_workspaces()[0]
        real = dock.workarea()

        def workarea():
            area = Gdk.Rectangle()
            area.x, area.y, area.height, area.width = 0, real.y, real.height, width
            return area

        def right(widget):
            return widget.translate_coordinates(dock.shelf, 0, 0)[0] + widget.get_allocated_width()

        with patch('araradock.workspaces.Workspaces',
                   lambda **options: Workspaces(screen, **options)), \
                patch.object(dock, 'workarea', workarea):
            for width in (1366, 1280, 1080):
                for size, unit in ((42, 'bytes'), (52, 'bits')):
                    with self.subTest(width=width, size=size):
                        self.switch(True, size=size, netunit=unit)
                        dock.music.registry.players = {'demo': self.fake_player()}
                        dock.music.refresh()
                        settle(200)
                        capture(dock, 'crowded-%d-%d' % (width, size))
                        self.assertLessEqual(dock.bounds[2], dock_width(width))
                        self.assertGreaterEqual(dock.bounds[0], 0)
                        grid, launchers, strip, _, config = dock.shelf.get_children()
                        self.assertIs(grid, dock.widgets['appgrid'])  # Never out of sight.
                        self.assertLessEqual(right(config), dock.shelf.get_allocated_width())
                        self.assertGreaterEqual(launchers.get_allocated_width(), dock.apps.room(3))
                        # What does not fit is reached with the wheel, the trash at the end.
                        place, trash = strip.get_hadjustment(), dock.widgets['trash']
                        self.assertGreater(place.get_upper(), place.get_page_size())
                        for _ in range(40):
                            self.assertTrue(strip.turn(strip, SimpleNamespace(
                                direction=Gdk.ScrollDirection.DOWN)))
                        settle(50)
                        self.assertLessEqual(right(trash), right(strip))
            width = 1600
            dock.saved = dict(self.prefs)
            dock.build()
            settle()
            strip = dock.shelf.get_children()[2]
            self.assertFalse(strip.turn(strip, SimpleNamespace(
                direction=Gdk.ScrollDirection.DOWN)))  # Everything is in sight already.
            self.assertEqual(strip.get_allocated_width(), dock.tray.get_preferred_width()[1])
            dock.saved = dict(self.prefs, **{key: False for key in KEYS})
            dock.build()
            self.assertFalse(dock.shelf.get_children()[1].get_visible())  # Nor a gap.

    def test_closing_the_dock_releases_the_widgets(self):
        dock, gone = self.dock, set()
        for key, widget in dock.widgets.items():
            widget.connect('destroy', lambda _, k=key: gone.add(k))
        dock.destroy()
        self.assertEqual(gone, set(dock.widgets))

    def test_tracks_and_values_do_not_resize_the_shelf(self):
        dock = self.dock
        music, metrics = dock.music, dock.metrics
        widths = []
        for title in ('A', 'Uma faixa com um título muito comprido mesmo, sem fim algum'):
            music.registry.players = {'demo': self.fake_player(title=title)}
            music.refresh()
            settle()
            widths.append((music.get_preferred_width(), dock.shelf.get_preferred_width()))
        self.assertEqual(widths[0], widths[1])
        GLib.source_remove(metrics.timer)
        metrics.timer = GLib.timeout_add_seconds(60, lambda: True)
        seen = []
        for value in (None, 0, 7.4, 88, 100):
            for series, _ in metrics.compact:
                series.append(value)
            metrics.refresh()
            settle()
            rect = metrics.get_allocation()
            seen.append((rect.x, rect.width, metrics.get_preferred_width()))
            expected = '—' if value is None else f'{round(value)}%'
            self.assertEqual([label.get_text() for _, label in metrics.compact], [expected]*2)
        self.assertEqual(seen, seen[:1] * len(seen))

    def test_widget_tiles_share_a_band(self):
        dock = self.dock
        dock.saved = dict(self.prefs, theme='vidro')
        dock.build()
        dock.music.registry.players = {'demo': self.fake_player()}
        dock.music.refresh()
        settle(200)
        heights = dock.metrics.get_allocated_height(), dock.music.get_allocated_height()
        self.assertLessEqual(abs(heights[0] - heights[1]), 2, heights)

    def test_player_panel_is_stable(self):
        music, player = self.dock.music, self.fake_player()
        music.registry.players = {'demo': player}
        music.refresh()
        music.expand()
        self.addCleanup(lambda: music.pop and music.pop.destroy())
        settle()
        self.assertEqual(music.full_buttons['PlayPause'].icon_name, 'pause')
        image = music.full_buttons['PlayPause'].get_child()
        with patch.object(music.source, 'remove_all', wraps=music.source.remove_all) as cleared:
            music.refresh()
            music.refresh()
            cleared.assert_not_called()
            self.assertIs(music.full_buttons['PlayPause'].get_child(), image)
            fraction = music.bar.get_fraction()
            self.assertAlmostEqual(fraction, 54 / 192)
            player.elapsed = lambda: None  # Position still on its way.
            music.refresh()
            self.assertTrue(music.bar.get_visible() and music.time.get_visible())
            self.assertEqual(music.bar.get_fraction(), fraction)
            player.track = ('Outra', 'Arara Sessions', '', 200)
            music.refresh()
            self.assertEqual((music.bar.get_fraction(), music.time.get_text()), (0, '—  /  3:20'))
            music.registry.players['other'] = self.fake_player('Outro')
            music.refresh()
            cleared.assert_called_once_with()
        settle()
        self.assertTrue(music.source.get_visible())
        capture(music.pop, 'player-sources')

    def test_lyrics_follow_the_player(self):
        music, player = self.dock.music, self.fake_player(elapsed=13)
        now, asked = [13], []
        player.elapsed = lambda: now[0]
        player.song = lambda: (player.track[0], 'Arara Sessions', 'Demo', 192)
        music.registry.players = {'demo': player}
        music.refresh()
        answers = {'Mar': Lyrics('synced', tuple((10 * n, f'verso {n} ' + 'longo ' * (8 * (n == 2)))
                                                 for n in range(8))),
                   'Sem': MISSING,
                   'Lis': Lyrics('plain', text='linha\n' * 60)}

        def fake(path):
            asked.append(path)
            return next(value for key, value in answers.items() if 'track_name=' + key in path)

        music.fetch_lyrics = fake

        def shown():
            return [label.get_text().split(' longo')[0].strip() for label in music.lyric_lines]

        def size():
            return music.pop.get_allocated_width(), music.pop.get_allocated_height()

        music.expand()  # The preference is off by default.
        settle()
        self.assertEqual((asked, music.lyrics, music.lyrics_loader), ([], False, None))
        without = size()
        music.pop.destroy()

        music.lyrics = True
        self.assertEqual(asked, [])  # Nothing while the panel is closed.
        music.expand()
        self.addCleanup(lambda: music.pop and music.pop.destroy())
        settle(300)
        self.assertEqual(shown(), ['', 'verso 0', 'verso 1', 'verso 2', 'verso 3'])
        self.assertEqual(size()[0], without[0])
        first = size()
        capture(music.pop, 'player-lyrics')
        now[0] = 71  # A seek forward, then back, on the one second tick.
        settle(2100)  # Second-granularity timers may take almost two seconds to fire.
        self.assertEqual(shown(), ['verso 5', 'verso 6', 'verso 7', '', ''])
        now[0] = 25
        music.progress()
        settle()
        self.assertEqual(shown()[2], 'verso 2')
        self.assertEqual(size(), first)
        capture(music.pop, 'player-lyrics-long')
        now[0] = None  # Position on its way: keep the line.
        music.progress()
        self.assertEqual(shown()[2], 'verso 2')

        for title, expected in [('Sem letra', 'Letra não encontrada'), ('Lisa', None)]:
            player.track = (title, 'Arara Sessions', '', 192)
            music.refresh()
            settle(300)
            if expected:
                self.assertEqual(shown(), ['', '', expected, '', ''])
            else:
                self.assertEqual(music.lyrics_box.get_visible_child_name(), 'plain')
                adjustment = music.lyrics_scroll.get_vadjustment()
                self.assertGreater(adjustment.get_upper(), adjustment.get_page_size())
                capture(music.pop, 'player-lyrics-plain')
            self.assertEqual(size(), first)
        music.pop.destroy()
        for title in ('Lisa', 'Sem letra'):  # Both remembered, the missing one too.
            player.track = (title, 'Arara Sessions', '', 192)
            music.expand()
            settle()
            music.pop.destroy()
        self.assertEqual(len(asked), 3)

    def test_width(self):
        # Compare the same shelf with and without a secondary widget.
        bar = Shelf(850)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        scroll.set_propagate_natural_width(True)
        icons = Gtk.DrawingArea()
        icons.set_size_request(700, 40)
        scroll.add(icons)
        bar.add(scroll)
        extra = Gtk.DrawingArea()
        extra.set_size_request(360, 40)
        bar.add(extra)
        bar.show_all()
        self.assertEqual(bar.get_preferred_width()[1], 826)
        extra.hide()
        self.assertEqual(bar.get_preferred_width()[1], 700)
        bar.destroy()

    def test_preferences(self):
        self.dock.settings()
        settings = self.dock.panel
        self.assertFalse(settings.apply_btn.get_sensitive())
        for value in (4, 20, 28):
            settings.fields['corners'].set_active_id(str(value))
            self.assertEqual(self.dock.prefs['corners'], 12)
            self.assertTrue(settings.reset.get_sensitive())
            settle(40)
        settings.discard()
        self.assertEqual(settings.read('corners'), 12)
        self.assertFalse(settings.apply_btn.get_sensitive())
        settings.fields['theme'].set_active_id('oceano')
        settings.fields['edge'].set_active_id('bottom')
        settings.fields['size'].set_active_id('52')
        settle(250)
        capture(settings, 'settings')
        for page in ['behavior', 'widgets', 'apps']:
            settings.stack.set_visible_child_name(page)
            settle(600)  # Past the crossfade, or the previous page shows in the capture.
            capture(settings, page)
        settings.destroy()
        self.assertEqual(self.dock.prefs['theme'], 'noite')

    def test_closed_preferences_are_released(self):
        dock = self.dock
        dock.saved = dict(self.prefs, folders=['/usr', '/etc'])
        dock.build()
        gone = []
        for _ in range(3):
            dock.settings()
            settle()
            weakref.finalize(dock.panel, gone.append, True)
            dock.panel.destroy()
        settle()
        gc.collect()
        self.assertEqual(len(gone), 3)

    def test_disabled_choices_can_still_be_read(self):
        self.dock.settings()
        panel = self.dock.panel
        settle(300)
        for key, limit in (('theme', 7), ('theme_light', 3), ('theme_dark', 3)):
            combo = panel.fields[key]
            self.assertEqual(combo.get_sensitive(), key == 'theme')
            width, height = combo.get_allocated_width(), combo.get_allocated_height()
            canvas = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
            cr = cairo.Context(canvas)
            cr.set_source_rgb(1, 1, 1)
            cr.paint()
            combo.draw(cr)
            canvas.flush()
            data, stride = bytes(canvas.get_data()), canvas.get_stride()
            found = Counter(tuple(data[y*stride + x*4:y*stride + x*4 + 3][::-1])
                            for y in range(height) for x in range(width * 2 // 3))  # No arrow.
            ground = found.most_common(1)[0][0]
            seen = max(contrast(rgb, ground) for rgb in found)
            self.assertGreater(seen, limit, key)
        panel.destroy()

    def test_preference_rows_never_share_a_cell(self):
        self.dock.settings()
        pending, grids = [self.dock.panel], []
        while pending:
            widget = pending.pop()
            if isinstance(widget, Gtk.Grid):
                grids.append(widget)
            if isinstance(widget, Gtk.Container):
                pending.extend(widget.get_children())
        self.assertGreaterEqual(len(grids), 3)
        for grid in grids:
            taken = []
            for child in grid.get_children():
                left, top, width, height = (grid.child_get_property(child, name) for name in
                                            ('left-attach', 'top-attach', 'width', 'height'))
                taken += [(x, y) for x in range(left, left + width) for y in range(top, top + height)]
            self.assertEqual(len(taken), len(set(taken)))
        self.dock.panel.destroy()

    def follow_themes(self):
        """A dock of its own themes folder, so tests never share files."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dock.themes.close()
        self.dock.themes = Appearance(Path(folder.name), self.dock.appearance_changed)
        return Path(folder.name)

    def bar(self):
        settle(600)  # Past the debounce of the folder monitor.
        context = self.dock.shelf.get_style_context()
        return self.dock.prefs['look'].theme, context.has_class('light'), context

    def test_theme_files_are_reloaded_while_running(self):
        folder = self.follow_themes()
        data = dict(name='Teste', body='#101010', rim='#000000', reflection='#ffffff')
        (folder / 'meu.json').write_text(json.dumps(data))
        self.dock.saved = dict(self.prefs, theme='user:meu')
        self.dock.settings()  # The list in an open window follows the folder too.
        theme, light, _ = self.bar()
        self.assertEqual((theme.id, theme.body, light), ('user:meu', (16, 16, 16), False))
        panel = self.dock.panel
        (folder / 'novo.tmp').write_text(json.dumps(dict(
            data, mode='light', body='#f0f0f0', rim='#e0e0e0', text='#220000')))
        (folder / 'novo.tmp').rename(folder / 'meu.json')  # How editors save.
        theme, light, context = self.bar()
        self.assertEqual((theme.body, light), ((240, 240, 240), True))
        colour = context.get_color(Gtk.StateFlags.NORMAL)
        self.assertEqual((round(colour.red * 255), colour.green, colour.blue), (34, 0, 0))
        self.assertEqual(panel.fields['theme'].get_active_text(), 'Teste · seu')
        (folder / 'meu.json').write_text('{')  # Half written: keep what worked.
        with patch('sys.stderr'):
            self.assertEqual(self.bar()[0].body, (240, 240, 240))
        (folder / 'meu.json').unlink()
        self.assertEqual(self.bar()[0].id, 'noite')
        self.assertEqual(self.dock.saved['theme'], 'user:meu')
        self.assertEqual(panel.read('theme'), 'user:meu')
        self.assertFalse(panel.apply_btn.get_sensitive())
        panel.destroy()

    def test_preferences_open_whatever_the_theme_files_are_called(self):
        folder = self.follow_themes()
        dock = self.dock
        dock.settings()
        usual = dock.panel.get_preferred_width()[0]
        latin = os.fsencode(str(folder)) + b'/caf\xe9.json'  # As old archives name files.
        with patch('sys.stderr'):
            with open(latin, 'w') as theme:
                json.dump(dict(body='#101010', rim='#000000', reflection='#ffffff'), theme)
            settle(600)  # It arrives while the window is open.
            self.assertEqual(dock.panel.read('theme'), 'noite')
            dock.panel.destroy()
            dock.saved = dict(self.prefs, theme_dark='user:' + 'w' * 60)
            dock.settings()
        self.assertEqual(dock.panel.read('theme_dark'), 'user:' + 'w' * 60)
        self.assertLessEqual(dock.panel.get_preferred_width()[0], max(usual, 574))
        dock.panel.destroy()

    def test_follows_the_system(self):
        desktop_settings = Gio.Settings.new('org.gnome.desktop.interface')
        self.addCleanup(desktop_settings.reset, 'gtk-theme')
        desktop_settings.set_string('gtk-theme', 'Adwaita')
        self.assertIsNone(self.dock.themes.desktop)  # Off: nothing is connected.
        self.dock.saved = dict(self.prefs, follow_system=True, theme_light='areia',
                               theme_dark='mata')
        self.dock.build()
        self.assertEqual(self.bar()[0].id, 'areia')
        desktop_settings.set_string('gtk-theme', 'Adwaita-dark')
        self.assertEqual(self.bar()[0].id, 'mata')
        desktop_settings.set_string('gtk-theme', 'Yaru')
        theme, light, _ = self.bar()
        self.assertEqual((theme.id, light), ('areia', True))
        self.dock.saved = dict(self.dock.saved, follow_system=False)
        self.dock.update_layout()
        self.assertIsNone(self.dock.themes.desktop)
        self.assertEqual(self.bar()[0].id, 'noite')

    def test_accent(self):
        def accent(name='arara_accent'):
            found, colour = self.dock.shelf.get_style_context().lookup_color(name)
            self.assertTrue(found)
            return tuple(round(n * 255) for n in (colour.red, colour.green, colour.blue))

        def mark():
            """The indicator colour the launchers are really painted with."""
            with patch('araradock.apps.paint_icon', return_value=False) as paint:
                self.dock.build()
                settle()
            return paint.call_args[0][3]

        self.assertEqual((accent(), mark()), ((167, 207, 255), (255, 255, 255)))
        self.dock.settings()
        panel = self.dock.panel
        panel.fields['accent'].set_active_id('orange')
        with patch('araradock.settings.save'), patch('araradock.settings.shortcut'):
            panel.apply()
        settle()
        self.assertEqual((accent(), mark()), ((255, 164, 82), (255, 164, 82)))
        self.dock.saved = dict(self.prefs, theme='mata')  # The theme's own accent.
        self.dock.update_layout()
        settle()
        self.assertEqual(accent(), (138, 226, 159))
        self.dock.saved = dict(self.prefs, theme='lavanda')  # A light bar and light panels.
        self.dock.update_layout()
        settle()
        look = self.dock.prefs['look']
        self.assertEqual((accent('arara_bar'), accent()), (indicator(look), highlights(look)[0]))
        self.assertEqual(accent('arara_panel'), look.theme.body)
        self.assertEqual(accent('arara_spotlight'), spotlight(look))
        self.assertNotEqual(accent('arara_spotlight'), accent())  # That one is over a dimmed screen.
        box, dot = column(), line('●', 'accent')  # What marks the active window in the panels.
        box.add(dot)
        panel = popup(self.dock.shelf, box)
        self.addCleanup(panel.destroy)
        settle()
        colour = dot.get_style_context().get_color(dot.get_state_flags())
        self.assertEqual(tuple(round(n * 255) for n in (colour.red, colour.green, colour.blue)),
                         accent('arara_mark'))

    def test_every_tile_shows_on_every_theme(self):
        """The real bar over the worst backdrop: texts, symbols and the icons of the dock itself."""
        dock = self.dock
        self.switch(True)
        pins = self.icons[:1] + ['separator_1'] + self.icons[1:]
        for key, theme in SHIPPED.items():
            with self.subTest(theme=key):
                # Without animations the urgent mark skips its flash and is steady at once.
                dock.saved = dict(dock.saved, theme=key, pins=pins, animations=False)
                dock.build()
                tile, other = dock.apps.launchers()[:2]
                dock.entries.update(':1.99', 'application://' + tile.desktop_id, {
                    'count': 12, 'count-visible': True, 'progress': .75, 'progress-visible': True})
                dock.entries.update(':1.99', 'application://' + other.desktop_id, {'urgent': True})
                settle(250)
                dock.widgets['battery'].present((55, 'Discharging'))
                settle(50)
                pixels = self.bar_pixels()
                tiles = dict(dock.widgets, preferences=dock.shelf.get_children()[-1])
                for name, ratio in (('clock', 4.5), ('battery', 3), ('trash', 3), ('desktop', 3),
                                    ('clipboard', 3), ('appgrid', 3), ('preferences', 3)):
                    widget = tiles[name]
                    found, wide = pixels(widget), widget.get_allocated_width()
                    # The bar, at the ends of the tile: an icon may have more of a colour of its own.
                    ground = Counter(found[:wide] + found[-wide:]).most_common(1)[0][0]
                    seen = {rgb: contrast(rgb, ground) for rgb in set(found)}
                    self.assertGreaterEqual(max(seen.values()), ratio, name)
                    if isinstance(widget, IconButton):
                        share = sum(seen[rgb] >= 2 for rgb in found) / dock.prefs['size']**2
                        self.assertGreater(share, .12, name)
                look = dock.prefs['look']
                current = next(cell for cell in dock.widgets['workspaces'].cells
                               if cell.get_style_context().has_class('current'))
                found = Counter(pixels(current))
                mark = found.most_common(1)[0][0]
                self.assertEqual(mark, indicator(look))
                self.assertGreaterEqual(max(contrast(rgb, mark) for rgb in found), 4.5)
                self.assertIn(progress(look), pixels(tile.image))
                self.assertTrue(other.get_style_context().has_class('urgent'))
                ring = (179, 92, 0) if theme.mode == 'light' else (255, 180, 84)
                self.assertIn(ring, pixels(other))
                capture(dock, 'theme-' + key)
                dock.entries.forget(':1.99')

    def bar_pixels(self):
        """A reader of the RGB pixels under a widget, with the bar over the opposite of its text."""
        dock = self.dock
        width, height = dock.get_allocated_width(), dock.get_allocated_height()
        canvas = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
        cr = cairo.Context(canvas)
        cr.set_source_rgb(*[dock.prefs['look'].theme.mode == 'dark'] * 3)
        cr.paint()
        dock.draw(cr)
        canvas.flush()
        data, stride = bytes(canvas.get_data()), canvas.get_stride()

        def read(widget):
            left, top = widget.translate_coordinates(dock, 0, 0)
            return [tuple(data[at:at+3][::-1])
                    for y in range(top, top + widget.get_allocated_height())
                    for at in range(y*stride + left*4,
                                    y*stride + (left + widget.get_allocated_width())*4, 4)]
        return read

    def test_follow_system_controls(self):
        self.dock.settings()
        panel = self.dock.panel
        fields = panel.fields
        states = lambda: [fields[k].get_sensitive() for k in ('theme', 'theme_light', 'theme_dark')]
        self.assertEqual(states(), [True, False, False])
        fields['follow_system'].set_active(True)
        self.assertEqual(states(), [False, True, True])
        self.assertIn(panel.look().theme.id, ('neve', 'noite'))
        self.assertIsNone(self.dock.themes.desktop)  # A draft connects nothing.
        panel.destroy()

    def test_monitor_drafts(self):
        _, key = monitor_id(self.dock.get_display(), 0)
        self.dock.saved['profiles'] = {'0:' + key: {'theme': 'oceano'}}
        self.dock.settings()
        panel = self.dock.panel
        monitor = panel.fields['monitor']
        monitor.set_active_id('0')
        self.assertEqual(panel.read('theme'), 'oceano')
        monitor.set_active_id('-1')
        self.assertFalse(panel.apply_btn.get_sensitive())
        panel.fields['corners'].set_active_id('28')
        monitor.set_active_id('0')  # The same screen, so the same draft.
        self.assertEqual(panel.read('corners'), 28)
        monitor.set_active_id('-1')
        self.assertTrue(panel.apply_btn.get_sensitive())
        panel.discard()
        self.assertFalse(panel.apply_btn.get_sensitive())
        self.assertEqual(panel.profiles, {'0:' + key: {'theme': 'oceano'}})
        panel.destroy()

    def test_drafts_of_two_monitors_stay_apart(self):
        real = monitor_id

        def two_screens(display, index):  # The test server has a single monitor.
            return real(display, index)[0], 'Test:A' if index < 0 else 'Test:B'

        self.dock.saved['monitor'] = -1
        with patch('araradock.settings.monitor_id', two_screens), patch('araradock.settings.save') as save:
            self.dock.settings()
            panel = self.dock.panel
            monitor = panel.fields['monitor']
            panel.fields['corners'].set_active_id('28')
            monitor.set_active_id('0')
            self.assertEqual(panel.read('corners'), 12)
            panel.fields['corners'].set_active_id('4')
            monitor.set_active_id('-1')
            self.assertEqual(panel.read('corners'), 28)
            panel.apply()
            profiles = save.call_args[0][1]['profiles']
        self.assertEqual((profiles['Test:A']['corners'], profiles['Test:B']['corners']), (28, 4))

    def test_dependent_rows_and_escape(self):
        self.dock.settings()
        panel = self.dock.panel
        label = next(w for w in panel.fields['remote'].get_parent().get_children()
                     if isinstance(w, Gtk.Label) and w.get_mnemonic_widget() is panel.fields['remote'])
        self.assertTrue(label.get_sensitive())
        panel.fields['media'].set_active(False)
        self.assertFalse(label.get_sensitive())
        self.assertTrue(panel.reset.get_style_context().has_class('secondary'))
        self.assertFalse(panel.reset.get_style_context().has_class('quit'))
        escape = SimpleNamespace(keyval=Gdk.KEY_Escape)
        panel.search.set_text('fire')
        self.assertTrue(panel.key(panel, escape))
        self.assertEqual(panel.search.get_text(), '')
        self.assertFalse(panel.key(panel, escape))  # A pending edit keeps the window.
        self.assertIs(self.dock.panel, panel)
        panel.discard()
        self.assertTrue(panel.key(panel, escape))
        self.assertIsNone(self.dock.panel)

    def test_disconnected_monitor_creates_no_profile(self):
        dock = self.dock
        _, key = monitor_id(dock.get_display(), 5)
        dock.saved['monitor'] = 5
        for profiles in ({}, {key: {'theme': 'oceano'}}):
            dock.saved = dict(dock.saved, profiles=profiles, corners=12)
            dock.settings()
            dock.panel.fields['corners'].set_active_id('28')
            with patch('araradock.settings.save') as save, patch('araradock.settings.shortcut'):
                dock.panel.apply()
            written = save.call_args[0][1]
            self.assertEqual(written['corners'], 28)
            self.assertEqual(set(written['profiles']), set(profiles))
            self.assertEqual(dock.prefs['corners'], 28)

    def test_failed_save_leaves_login_alone(self):
        dock = self.dock
        dock.settings()
        panel = dock.panel
        panel.fields['login'].set_active(True)
        with patch('araradock.settings.save', side_effect=OSError('cheio')), \
                patch('araradock.settings.shortcut') as link, patch.object(dock, 'error') as error:
            panel.apply()
        link.assert_not_called()
        error.assert_called_once_with('cheio')
        self.assertIs(dock.panel, panel)
        with patch('araradock.settings.save'), patch.object(dock, 'error') as error, \
                patch('araradock.settings.shortcut', side_effect=ValueError('atalho alheio')):
            panel.apply()
        error.assert_called_once_with('atalho alheio')
        self.assertIsNone(dock.panel)

    def test_search_and_discard(self):
        self.dock.settings()
        panel = self.dock.panel
        first = panel.pins[0]
        panel.move_pin(0, 0)
        panel.search.set_text(first)
        panel.pin_first(panel.search)
        self.assertEqual(panel.pins[-1], first)
        self.assertEqual(panel.pins.count(first), 1)
        panel.pin(first)
        self.assertEqual(panel.pins.count(first), 1)
        panel.discard()
        self.assertEqual(panel.pins, self.icons)
        self.assertFalse(panel.apply_btn.get_sensitive())
        panel.destroy()

    def drop(self, widget, uris, x=0):
        """A drop of URIs on a tile or on the list, as GTK would deliver it."""
        with patch('araradock.dock.save'):
            done = self.dock.apps.receive_uris(widget, x, uris, 0)
        settle(150)
        return done

    def app_uri(self, key):
        return Path(desktop(key).get_filename()).as_uri()

    def shown(self):
        return [child.group_key for child in self.dock.apps.get_children()]

    def test_drop_pins_at_the_position(self):
        self.dock.saved['pins'] = self.dock.prefs['pins'] = self.icons[1:]
        apps = self.dock.apps
        apps.reload()
        first, new = apps.get_children()[0], self.icons[0]
        self.assertTrue(self.drop(first, [self.app_uri(new)], 1))
        self.assertEqual(self.dock.saved['pins'], self.icons)
        self.assertEqual(self.shown()[:len(self.icons)], self.icons)
        # Past the middle of a tile means after it; past the last one, the end of the pins.
        self.assertTrue(self.drop(first, [self.app_uri(new)], first.get_allocated_width()))
        self.assertEqual(self.dock.saved['pins'][:2], [self.icons[1], new])
        self.assertTrue(self.drop(apps, ['application://' + new], 10000))
        self.assertEqual(self.dock.saved['pins'][-1], new)
        self.assertTrue(self.drop(apps, [self.app_uri(new)], 0))
        self.assertEqual(self.dock.saved['pins'], self.icons)
        before = list(self.dock.saved['pins'])
        for uris in (['application://nao-instalado.desktop'], ['file:///etc/passwd'], []):
            self.assertFalse(self.drop(apps, uris))
        self.assertEqual(self.dock.saved['pins'], before)

    def test_dropping_several_applications_on_one_of_them(self):
        new, a, b = self.icons[:3]
        apps = self.dock.apps
        for target, x, pins in ((a, 0, [a, new, b]), (b, 0, [a, new, b]),
                                (a, 10000, [a, new, b]), (b, 10000, [b, a, new])):
            with self.subTest(target=target, x=x):
                self.dock.saved['pins'] = self.dock.prefs['pins'] = [a, b]
                apps.reload()
                tile = next(t for t in apps.launchers() if t.group_key == target)
                self.assertTrue(self.drop(tile, [self.app_uri(a), self.app_uri(new)], x))
                self.assertEqual(self.dock.saved['pins'], pins)
        self.dock.saved['pins'] = self.dock.prefs['pins'] = [a, b]
        apps.reload()
        self.assertTrue(self.drop(apps, [self.app_uri(a), self.app_uri(new)], 0))
        self.assertEqual(self.dock.saved['pins'], [a, new, b])
        self.assertFalse(self.drop(apps, [self.app_uri(a), self.app_uri(new)], 0))  # As it is.

    def test_drop_opens_files_with_the_launcher(self):
        tile = self.dock.apps.get_children()[0]
        app = Mock()
        app.get_commandline.return_value = 'editor %F'
        app.get_supported_types.return_value = []
        app.get_categories.return_value = 'Utility;'
        app.supports_uris.return_value = False
        app.supports_files.return_value = True
        tile.info = app
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / 'instalar.sh'
            script.write_text('#!/bin/sh\n')
            script.chmod(0o755)
            uris = [script.as_uri(), 'javascript:alert(1)', 'https://example.com/']
            self.assertTrue(self.drop(tile, uris))
            # The script goes to the application as a document; nothing else gets through.
            self.assertEqual(app.launch_uris.call_args[0][0], [script.as_uri()])
            app.launch.assert_not_called()
            self.assertTrue(tile.get_style_context().has_class('launching'))
            app.launch_uris.reset_mock()
            app.get_commandline.return_value = 'python3 %f'
            self.assertFalse(self.drop(tile, uris))
            app.get_commandline.return_value = 'editor'
            app.supports_files.return_value = False
            self.assertFalse(self.drop(tile, uris))
            app.launch_uris.assert_not_called()
            self.assertFalse(self.drop(self.dock.apps, [script.as_uri()]))  # No launcher there.

    def test_locked_icons(self):
        self.dock.saved = dict(self.dock.saved, locked=True)
        self.dock.update_layout()
        apps = self.dock.apps
        first, second = apps.get_children()[:2]
        self.assertIsNone(first.drag_source_get_target_list())
        pins = list(self.dock.saved['pins'])
        self.assertFalse(self.drop(apps, [self.app_uri(pins[-1])], 0))
        self.assertFalse(self.drop(first, ['application://' + pins[-1]], 0))
        self.assertFalse(apps.receive_pin(first, 0, second.group_key))
        self.assertEqual(self.dock.saved['pins'], pins)
        self.assertEqual(apps.drag_action(first, 'application/x-arara-pin', Gdk.DragAction.MOVE), 0)
        # Files may still be opened.
        self.assertEqual(apps.drag_action(first, 'text/uri-list', Gdk.DragAction.COPY),
                         Gdk.DragAction.COPY)
        self.assertEqual(apps.drag_action(first, 'text/uri-list', Gdk.DragAction.MOVE), 0)

    def test_separators_through_reorder_and_rebuild(self):
        a, b = self.icons[:2]
        self.dock.saved['pins'] = self.dock.prefs['pins'] = [a, b]
        self.dock.apps.reload()
        self.dock.settings()
        panel = self.dock.panel
        panel.add_separator()
        panel.add_separator()
        panel.move_pin(2, -1)
        self.assertEqual(panel.pins, [a, 'separator_1', b, 'separator_2'])
        self.assertTrue(panel.apply_btn.get_sensitive())
        panel.move_pin(3, 0)
        with patch('araradock.settings.save'), patch('araradock.settings.shortcut'):
            panel.apply()
        settle(200)
        apps = self.dock.apps
        self.assertEqual(self.shown()[:3], [a, 'separator_1', b])
        line = apps.get_children()[1]
        self.assertNotIn(line, apps.launchers())
        self.assertLess(line.get_allocated_width(), 12)
        apps.zoom(apps.launchers()[0])
        apps.focus_changed()
        apps.refresh_icons()
        with patch('araradock.dock.save'):
            self.assertTrue(apps.receive_pin(apps.get_children()[0], 0, 'separator_1'))
        settle(200)
        self.assertEqual(self.shown()[:3], ['separator_1', a, b])
        self.assertIs(apps.get_children()[0], line)  # moved, not rebuilt
        self.dock.build()
        settle()
        self.assertEqual(self.shown()[:3], ['separator_1', a, b])

    def test_counters_skip_separators(self):
        a, b = self.icons[:2]
        self.dock.saved = dict(self.dock.saved, pins=[a, 'separator_1', b])
        self.dock.prefs['pins'] = self.dock.saved['pins']
        self.dock.apps.reload()
        line = self.dock.apps.get_children()[1]
        self.dock.entries.update(':1.99', 'application://' + b, {'count': 3, 'count-visible': True})
        settle(250)
        self.dock.apps.reload()
        self.assertEqual([tile.mark for tile in self.dock.apps.launchers()][:2],
                         [None, ('3', None, False)])
        self.assertFalse(hasattr(line, 'mark'))

    def test_selection(self):
        button = self.dock.apps.get_children()[0]
        button.display_name = 'Firefox · Simulação'
        view = Overview(self.dock.apps, button, True)
        self.addCleanup(view.destroy)
        titles = ['Projeto Arara', 'Agenda da semana', 'Sessão de música', 'Documentação',
                  'Planejamento', 'Painel de métricas']
        rows = [(i//3, i, name, i % 3 == 0, i == 2) for i, name in enumerate(titles)]
        view.render({'A':rows, 'B':rows})
        settle()
        capture(view, 'tabs')
        view.listing.select_row(view.listing.get_row_at_index(7))
        before = view.listing.get_selected_row().action
        view.render({'A':rows[1:], 'B':rows})
        settle()
        self.assertEqual(view.listing.get_selected_row().action, before)
        view.search.set_text('música')
        settle(250)
        self.assertEqual(view.count.get_text(), '2 de 11 guias')
        view.search.set_text('sem correspondência')
        settle(250)
        self.assertIsNone(view.listing.get_selected_row())
        self.assertTrue(view.empty.get_visible())

    def test_material_cache(self):
        width, height = 300, 66
        prefs = dict(self.prefs, theme='vidro')
        widget, box = Mock(), Mock()
        box.get_allocated_width.return_value = width
        box.get_allocated_height.return_value = height
        box.get_scale_factor.return_value = 1
        box.get_screen.return_value.is_composited.return_value = True
        box.body.side_effect = lambda: (0, 0, width, box.get_allocated_height())
        surface(widget, prefs)
        handlers = dict(call.args for call in widget.connect.call_args_list)

        def image(paint):
            target = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, box.get_allocated_height())
            paint(cairo.Context(target))
            target.flush()
            return bytes(target.get_data())

        def cached():
            return image(lambda cr: handlers['draw'](box, cr))

        def direct():
            return image(lambda cr: material(
                cr, width, box.get_allocated_height(), 'vidro', prefs['opacity'],
                box.get_screen().is_composited(), corners=prefs['corners']))

        with patch('araradock.glass.material', wraps=material) as renders:
            self.assertEqual(cached(), direct())
            self.assertEqual(cached(), direct())
            self.assertEqual(renders.call_count, 1)
            box.get_screen.return_value.is_composited.return_value = False
            self.assertEqual(cached(), direct())
            box.get_allocated_height.return_value = 70
            self.assertEqual(cached(), direct())
            prefs['corners'] = 28
            self.assertEqual(cached(), direct())
            self.assertEqual(renders.call_count, 4)
            handlers['destroy'](widget)
            cached()
            self.assertEqual(renders.call_count, 5)

    def test_partial_tabs_and_panel_focus(self):
        apps = self.dock.apps
        button = apps.get_children()[0]
        button.display_name, button.family = 'Firefox · Simulação', 'Firefox'
        windows = [Mock(**{'get_xid.return_value': xid, 'get_name.return_value': 'Privado',
                           'is_active.return_value': False}) for xid in (11, 12)]
        with patch.object(apps, 'live', return_value=windows):
            view = Overview(apps, button, True)
            self.addCleanup(view.destroy)
            self.assertFalse(view.get_accept_focus())
            self.assertFalse(view.search.get_visible())
            view.emit('button-press-event', Gdk.Event.new(Gdk.EventType.BUTTON_PRESS))
            self.assertFalse(view.passive)
            self.assertTrue(view.get_accept_focus())
            self.assertIs(view.get_focus(), view.listing.get_selected_row())
            view.render({'A': [(1, 2, 'Guia', True, False)]})
            self.assertEqual([record[-1] for record in view.records], [('A', 1, 2), 11, 12])
            self.assertEqual([record[1] for record in view.records],
                             ['Guia', 'Ir para a janela 1', 'Ir para a janela 2'])
            self.assertEqual([record[0] for record in view.records], ['J1', '', ''])
            self.assertEqual(view.count.get_text(), '1 guia')
            view.search.set_text('janela')
            view.filter_rows()
            self.assertEqual(view.count.get_text(), '0 de 1 guia')
            view.search.set_text('')
            view.render({'A': [(1, 2, 'Guia', True, False), (3, 4, 'Outra', False, False)]})
            self.assertEqual(len(view.records), 2)

    def fake_windows(self, count):
        def window(n):
            return SimpleNamespace(
                get_xid=lambda: n, get_name=lambda: 'Documento %d' % n, get_pid=lambda: 0,
                is_active=lambda: n == 2, is_minimized=lambda: n == 3,
                get_workspace=lambda: 'outro' if n == 4 else None,
                get_screen=lambda: SimpleNamespace(get_active_workspace=lambda: 'este'))
        return [window(n) for n in range(1, count+1)]

    def thumbnail(self, *_):
        shot = cairo.ImageSurface(cairo.FORMAT_ARGB32, 210, 132)
        cr = cairo.Context(shot)
        cr.set_source_rgb(.85, .9, .96)
        cr.paint()
        cr.set_source_rgb(.2, .42, .7)
        cr.rectangle(0, 0, 210, 20)
        cr.fill()
        return shot

    def test_preview_cards(self):
        apps = self.dock.apps
        button = apps.get_children()[0]
        button.display_name = 'Arquivos'
        with patch.object(apps, 'live', return_value=self.fake_windows(6)), \
                patch('araradock.preview.Camera.capture', side_effect=self.thumbnail) as camera:
            view = Overview(apps, button, False)
            self.addCleanup(view.destroy)
            settle(300)
            cards = view.cards.get_children()
            self.assertIs(view.listing, view.cards)
            self.assertEqual([card.action for card in cards], [1, 2, 3, 4, 5, 6])
            self.assertEqual(view.columns, 4)
            self.assertEqual(cards[4].get_allocation().x, cards[0].get_allocation().x)
            self.assertEqual(cards[3].get_allocation().y, cards[0].get_allocation().y)
            self.assertTrue(view.search.get_visible())
            self.assertFalse(view.name.get_visible())  # One row: the search and the count.
            self.assertEqual(view.search.get_allocation().y, view.count.get_allocation().y
                             + (view.count.get_allocation().height
                                - view.search.get_allocation().height) // 2)
            self.assertEqual(view.count.get_text(), '6 janelas')
            self.assertEqual((cards[0].area.get_allocated_width(),
                              cards[0].area.get_allocated_height()), THUMBNAIL)
            self.assertEqual({card.get_allocated_width() for card in cards}, {CARD})
            self.assertEqual([card.note for card in cards],
                             [None, None, 'Minimizada', 'Em outro espaço', None, None])
            self.assertEqual([bool(card.shot) for card in cards],
                             [True, True, False, False, True, True])
            self.assertEqual(sorted(call.args[0] for call in camera.call_args_list), [1, 2, 5, 6])
            capture(view, 'previews-grid')

            def press(key):
                view.key(view, SimpleNamespace(keyval=key))
                return view.listing.get_selected_row().action
            view.listing.select_row(cards[0])
            cards[0].grab_focus()
            self.assertEqual(press(Gdk.KEY_Right), 2)
            self.assertEqual(press(Gdk.KEY_Down), 6)
            self.assertEqual(press(Gdk.KEY_Down), 6)  # No row below.
            self.assertEqual(press(Gdk.KEY_Up), 2)
            self.assertEqual(press(Gdk.KEY_Left), 1)
            self.assertEqual(press(Gdk.KEY_Left), 6)

            view.search.set_text('documento 5')
            settle(250)
            self.assertEqual(view.count.get_text(), '1 de 6 janelas')
            self.assertEqual(view.listing.get_selected_row().action, 5)
            with patch.object(apps, 'activate') as activate:
                press_enter = SimpleNamespace(keyval=Gdk.KEY_Return)
                view.key(view, press_enter)
            activate.assert_called_once_with(5)
            self.assertEqual((view.capture_timer, view.capture_idle, view.shots), (None, None, {}))

    def test_what_is_always_in_sight_needs_no_themed_icon(self):
        """The first symbolic icon, an SVG, makes GTK load a library of 8 MiB that then stays."""
        apps, dock = self.dock.apps, self.dock

        def images(widget):
            found = [widget] if isinstance(widget, Gtk.Image) and widget.get_mapped() else []
            if isinstance(widget, Gtk.Container):
                widget.forall(lambda child: found.extend(images(child)))
            return found

        dock.music.registry.players = {'demo': self.fake_player()}
        dock.music.refresh()
        settle()
        self.assertTrue(dock.music.get_mapped())
        self.assertEqual(images(dock.shelf), [])
        with patch.object(apps, 'live', return_value=self.fake_windows(2)), \
                patch('araradock.preview.Camera.capture', side_effect=self.thumbnail):
            view = Overview(apps, apps.get_children()[0], True)
            self.addCleanup(view.destroy)
            settle(200)
            self.assertEqual(len(view.cards.get_children()), 2)
            self.assertEqual(images(view), [])

    def test_preview_cards_without_a_header(self):
        apps = self.dock.apps
        button = apps.get_children()[0]
        for count, frame in ((1, SOLO_THUMBNAIL), (3, THUMBNAIL)):
            with patch.object(apps, 'live', return_value=self.fake_windows(count)), \
                    patch('araradock.preview.Camera.capture', side_effect=self.thumbnail):
                view = Overview(apps, button, True)
                self.addCleanup(view.destroy)
                settle(300)
                self.assertFalse(view.head.get_visible())
                card = view.cards.get_children()[0]
                self.assertEqual((card.area.get_allocated_width(),
                                  card.area.get_allocated_height()), frame)
                view.destroy()

    def test_preview_card_close_button(self):
        apps = self.dock.apps
        button = apps.get_children()[0]
        windows = self.fake_windows(3)
        button.xids = (1, 2, 3)

        def shut(card):
            found = []

            def walk(widget):
                if widget.get_style_context().has_class('shut'):
                    found.append(widget)
                elif isinstance(widget, Gtk.Container):
                    widget.foreach(walk)
            walk(card)
            return found[0]

        with patch.object(apps, 'live', return_value=windows), \
                patch('araradock.preview.Camera.capture', side_effect=self.thumbnail):
            apps.overview = view = Overview(apps, button, True)
            self.addCleanup(view.destroy)
            settle(300)
            card = view.cards.get_children()[1]
            self.assertEqual(shut(card).get_accessible().get_name(), 'Fechar janela')
            self.assertTrue(shut(card).get_has_tooltip())
            view.listing.select_row(card)
            self.assertEqual(view.close_hint(card), 'Fechar janela')  # Another app has the keys.
            self.assertTrue(all(shut(c).get_mapped() for c in view.cards.get_children()))
            settle(200)  # The fade.

            def opacity(widget):
                context = widget.get_style_context()
                return context.get_property('opacity', context.get_state())
            # In sight on the chosen card only, but in place on all of them. In a panel that the
            # pointer has only opened, nothing is chosen yet.
            self.assertEqual([opacity(shut(c)) for c in view.cards], [0, 0, 0])
            view.box.get_style_context().remove_class('passive')
            settle(200)
            self.assertEqual([opacity(shut(c)) for c in view.cards], [0, 1, 0])
            view.box.get_style_context().add_class('passive')
            with patch.object(apps, 'close_window') as close, \
                    patch.object(apps, 'activate') as activate:
                shut(card).clicked()
                close.assert_called_once_with(2)
                self.assertEqual([view.close_hint(c) for c in view.cards],
                                 ['Fechar janela', 'Fechar janela (Delete)', 'Fechar janela'])
                # Enter goes to the button that has the keyboard, not to the selected window.
                shut(card).grab_focus()
                for key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                    self.assertFalse(view.key(view, SimpleNamespace(keyval=key)))
                activate.assert_not_called()
                view.activate_focus()  # What GTK then does with the key.
                settle(400)  # The button shows itself pressed for a moment first.
                self.assertEqual(close.call_count, 2)
            self.assertFalse(view.passive)  # It stays open although it is about to shrink.
            del windows[1]  # What the window-closed signal leads to.
            view.render(view.groups)
            self.assertEqual([c.action for c in view.cards.get_children()], [1, 3])

    def test_preview_refresh_stops_with_the_panel(self):
        apps = self.dock.apps
        button = apps.get_children()[0]
        with patch.object(apps, 'live', return_value=self.fake_windows(2)), \
                patch('araradock.preview.Camera.capture', side_effect=self.thumbnail) as camera:
            view = Overview(apps, button, True)
            self.addCleanup(view.destroy)
            settle(300)
            self.assertEqual(camera.call_count, 2)
            settle(1100)
            self.assertEqual(camera.call_count, 4)
            view.key(view, SimpleNamespace(keyval=Gdk.KEY_Escape))
            settle(1200)
            self.assertEqual(camera.call_count, 4)

    def test_memory_is_released_once_after_the_panels(self):
        apps = self.dock.apps
        button = apps.get_children()[0]
        settle(300)  # What setUp left to do.
        with patch.object(apps, 'live', return_value=self.fake_windows(2)), \
                patch('araradock.preview.Camera.capture', side_effect=self.thumbnail), \
                patch('araradock.memory.trim') as trim:
            view = Overview(apps, button, True)
            settle(1300)
            trim.assert_not_called()  # Nor while it is open and reads the windows again.
            view.destroy()
            trim.assert_not_called()  # Closing does not wait for it.
            settle(200)
            trim.assert_called_once_with(0)
            for _ in range(3):
                Overview(apps, button, True).destroy()
            settle(200)
            self.assertEqual(trim.call_count, 2)
            closing, following = (Overview(apps, button, True) for _ in range(2))
            closing.destroy()
            settle(200)
            self.assertEqual(trim.call_count, 2)  # The pointer went on to another icon.
            following.destroy()
            settle(200)
            self.assertEqual(trim.call_count, 3)
            settle(1500)
            self.assertEqual(trim.call_count, 3)  # Idle.
            self.assertIsNone(memory.pending)

    def test_memory_is_released_after_the_first_frame(self):
        settle(300)
        with patch('araradock.memory.trim') as trim:
            dock = Dock(None)
            self.addCleanup(dock.destroy)
            trim.assert_not_called()
            settle(500)
            trim.assert_called_once_with(0)
            dock.queue_draw()
            settle(300)
            trim.assert_called_once_with(0)

    def watched_windows(self, count, **states):
        """Windows that can be watched for changes, as the ones of Wnck are."""
        owner = Mock()
        owner.get_active_workspace.return_value = None
        windows = []
        for n in range(1, count + 1):
            window = Mock(**{'get_xid.return_value': n, 'get_name.return_value': 'Documento %d' % n,
                             'get_pid.return_value': 0, 'is_active.return_value': False,
                             'is_minimized.return_value': n == states.get('minimized'),
                             'get_workspace.return_value': None,
                             'get_screen.return_value': owner,
                             'get_geometry.return_value': (300, 400, 500, 300)})
            windows.append(window)
        return windows

    def peeking(self, windows, passive=True, place=(300, 400, 500, 300)):
        """An open panel over simulated windows, and the calls that read one at full size."""
        apps = self.dock.apps
        self.until(lambda: not apps.pending)
        button = apps.get_children()[0]
        button.xids = tuple(window.get_xid() for window in windows)
        # They are not in the bar: reading its list again would close their panel.
        listing = patch.object(apps, 'schedule', lambda *_: None)
        listing.start()
        self.addCleanup(listing.stop)
        self.dock.get_display().get_default_seat().get_pointer().warp(
            self.dock.get_screen(), 5, 1000)  # The real pointer must not take part.

        def picture(_):
            return cairo.ImageSurface(cairo.FORMAT_ARGB32, place[2], place[3]), place
        for target in (patch.object(apps, 'live', side_effect=lambda _: windows),
                       patch('araradock.preview.Camera.capture', side_effect=self.thumbnail)):
            target.start()
            self.addCleanup(target.stop)
        portraits = patch('araradock.preview.Camera.portrait', side_effect=picture)
        calls = portraits.start()
        self.addCleanup(portraits.stop)
        apps.overview = view = Overview(apps, button, passive)
        self.addCleanup(view.destroy)
        self.until(lambda: view.cards.get_children()
                   and view.cards.get_children()[-1].get_allocated_width() > 100
                   and not view.arrival.running)  # It looks for the real pointer on its way.
        settle(150)
        return view, calls

    def aim(self, view, number, dx=.5, dy=.5):
        """What the pointer reports over a card; dx and dy are fractions of its size."""
        card = view.cards.get_children()[number]
        _, left, top = view.get_window().get_origin()
        x, y = card.translate_coordinates(view, 0, 0)
        view.point(view.cards, SimpleNamespace(
            x_root=left + x + card.get_allocated_width() * dx,
            y_root=top + y + card.get_allocated_height() * dy))

    def put(self, view, number, dx):
        """The real pointer over a card."""
        card = view.cards.get_children()[number]
        _, left, top = view.get_window().get_origin()
        x, y = card.translate_coordinates(view, 0, 0)
        self.dock.get_display().get_default_seat().get_pointer().warp(
            self.dock.get_screen(), left + x + int(card.get_allocated_width() * dx),
            top + y + card.get_allocated_height() // 2)

    def agreed(self, view):
        """The window whose card is really under the pointer, marked, selected and shown."""
        pointer = self.dock.get_display().get_default_seat().get_pointer()
        card = view.card_under(*pointer.get_position()[1:])
        marked = [c for c in view.cards if c.get_state_flags() & Gtk.StateFlags.PRELIGHT]
        return (card and marked == [card] and card.is_selected() and view.peek.veil
                and card.action == view.peek.target and card.action)

    def assertQuiet(self, view):
        peek = view.peek
        self.assertEqual((peek.veil, peek.timer, peek.refresher, peek.handlers),
                         (None, None, None, []))
        # One that was there fades, and then the picture of the window goes with it.
        self.until(lambda: not [w for w in Gtk.Window.list_toplevels() if isinstance(w, Veil)], 1000)

    def test_highlight_starts_switches_and_ends(self):
        view, portrait = self.peeking(self.watched_windows(3))
        peek = view.peek
        self.assertQuiet(view)  # Opening the panel highlights nothing.
        began = time.monotonic()
        self.aim(view, 0)
        self.assertIsNone(peek.veil)
        self.until(lambda: peek.veil)
        self.assertGreaterEqual(time.monotonic() - began, .24)
        portrait.assert_called_once_with(1)
        veil, shot = peek.veil, peek.veil.shot
        self.assertEqual(veil.get_window_type(), Gtk.WindowType.POPUP)
        self.assertFalse(veil.get_accept_focus() or veil.is_active() or view.is_active())
        self.assertFalse(view.get_accept_focus())
        self.assertEqual(veil.place, (300, 400, 500, 300))
        bar, panel = view.spared()
        for rect, _ in (bar, panel):
            middle = rect[0] + rect[2] / 2, rect[1] + rect[3] / 2, 1, 1
            self.assertFalse(any(overlaps(row, middle) for row in veil.shape))
        settle(100)
        capture(veil, 'peek')

        self.aim(view, 0, dx=1.004)  # The gap next to a card still belongs to it.
        self.assertEqual((peek.target, peek.timer), (1, None))
        self.aim(view, 1)
        self.assertIs(peek.veil, veil)  # No blink on the way to the next card.
        self.until(lambda: portrait.call_count == 2)
        self.assertEqual((portrait.call_args[0], peek.target), ((2,), 2))
        self.assertIs(peek.veil, veil)
        self.assertEqual(view.cards.get_selected_row().action, 2)  # What Enter would open.
        with self.assertRaises(cairo.Error):  # The picture shown before holds no pixels.
            cairo.Context(shot)
        shot = veil.shot
        self.aim(view, 1, dy=3)
        self.assertQuiet(view)
        with self.assertRaises(cairo.Error):
            cairo.Context(shot)
        settle(400)
        self.assertEqual(portrait.call_count, 2)
        self.assertQuiet(view)

    def test_highlight_needs_a_pause_on_the_card(self):
        view, portrait = self.peeking(self.watched_windows(3))
        for number in (0, 1, 2):
            self.aim(view, number)
        self.aim(view, 2, dy=3)
        self.assertQuiet(view)
        settle(400)
        portrait.assert_not_called()

    def test_highlight_ends_with_the_panel(self):
        def escape(view):
            view.key(view, SimpleNamespace(keyval=Gdk.KEY_Escape))

        def click(view):
            view.cards.emit('child-activated', view.cards.get_selected_row())

        with patch.object(self.dock.apps, 'activate') as activate:
            for leave in (escape, click, lambda view: view.destroy()):
                view, _ = self.peeking(self.watched_windows(2))
                self.aim(view, 1)
                self.until(lambda: view.peek.veil)
                leave(view)
                self.assertQuiet(view)
                self.assertIsNone(self.dock.apps.overview)
            activate.assert_called_once_with(2)
            view, portrait = self.peeking(self.watched_windows(2))
            self.aim(view, 1)
            escape(view)  # Before the highlight had started.
            self.assertQuiet(view)
            settle(350)
            portrait.assert_not_called()

    def test_highlight_is_read_once_per_second(self):
        view, portrait = self.peeking(self.watched_windows(2))
        self.aim(view, 0)
        self.until(lambda: view.peek.veil)
        began = time.monotonic()
        self.assertEqual(portrait.call_count, 1)
        self.until(lambda: portrait.call_count == 3)
        self.assertGreaterEqual(time.monotonic() - began, 1.8)
        portrait.side_effect = lambda _: None  # The window has nothing to give any more.
        self.until(lambda: not view.peek.veil)
        self.assertQuiet(view)

    def test_highlight_follows_what_happens_to_the_window(self):
        windows = self.watched_windows(3, minimized=3)
        view, portrait = self.peeking(windows)
        peek = view.peek

        def handler(source, signal):
            return next(call[0][1] for call in reversed(source.connect.call_args_list)
                        if call[0][0] == signal)
        self.aim(view, 0)
        self.until(lambda: peek.veil)
        windows[0].get_geometry.return_value = (300, 400, 700, 300)
        handler(windows[0], 'geometry-changed')(windows[0])
        self.assertIsNone(peek.veil)  # Gone at once, and back when the window has settled.
        self.until(lambda: peek.veil)
        self.assertEqual(portrait.call_count, 2)
        windows[0].is_minimized.return_value = True
        handler(windows[0], 'state-changed')(windows[0])
        self.assertQuiet(view)
        self.aim(view, 1)
        self.until(lambda: peek.veil)
        handler(windows[1].get_screen(), 'window-closed')(None, windows[1])
        self.assertQuiet(view)
        self.aim(view, 0, dy=3)
        self.aim(view, 1)
        self.until(lambda: peek.veil)
        del windows[1]
        view.render(view.groups)
        self.assertQuiet(view)
        self.aim(view, 1)  # Minimized: it has no place on the screen.
        self.until(lambda: peek.timer is None)
        self.assertQuiet(view)
        self.assertEqual(portrait.call_count, 4)

    def test_highlight_with_the_keyboard(self):
        view, portrait = self.peeking(self.watched_windows(3), passive=False)
        view.listing.select_row(view.cards.get_children()[0])
        settle(300)
        self.assertQuiet(view)

        def press(key):
            return view.key(view, SimpleNamespace(keyval=key))
        press(Gdk.KEY_Right)
        self.until(lambda: view.peek.veil)
        portrait.assert_called_once_with(2)
        with patch.object(self.dock.apps, 'close_window') as close:
            self.assertTrue(press(Gdk.KEY_Delete))
            close.assert_called_once_with(2)
        self.assertQuiet(view)  # A question about unsaved work must not be under it.
        self.assertTrue(view.get_visible())
        view.cards.get_children()[1].grab_focus()
        self.aim(view, 2)  # The keyboard follows the pointer: Enter opens what is shown.
        self.assertIs(view.get_focus(), view.cards.get_children()[2])
        self.assertIs(view.listing.get_selected_row(), view.cards.get_children()[2])

    def test_delete_closes_one_window_per_press(self):
        windows = self.watched_windows(4)
        view, _ = self.peeking(windows, passive=False)

        def press(key=Gdk.KEY_Delete):
            return view.key(view, SimpleNamespace(keyval=key))
        view.listing.select_row(view.cards.get_children()[0])
        press(Gdk.KEY_Right)
        press(Gdk.KEY_Right)
        self.until(lambda: view.peek.veil)
        with patch.object(self.dock.apps, 'close_window') as close:
            for _ in range(3):  # Held down, the key repeats.
                self.assertTrue(press())
            close.assert_called_once_with(3)
            del windows[2]
            view.render(view.groups)
            # The one that took its place, not the first, and shown before the next press.
            self.assertEqual(view.listing.get_selected_row().action, 4)
            self.until(lambda: view.peek.veil)
            self.assertEqual(view.peek.target, 4)
            self.assertTrue(press())
            close.assert_called_once_with(3)
            view.release(view, SimpleNamespace(keyval=Gdk.KEY_Right))
            press()
            close.assert_called_once_with(3)
            view.release(view, SimpleNamespace(keyval=Gdk.KEY_Delete))
            press()
            self.assertEqual([call[0] for call in close.call_args_list], [(3,), (4,)])
        del windows[2]
        view.render(view.groups)
        self.assertEqual(view.listing.get_selected_row().action, 2)  # It was the last one.

    def test_delete_that_erases_the_search_closes_nothing(self):
        view, _ = self.peeking(self.watched_windows(6), passive=False)

        def press():
            return view.key(view, SimpleNamespace(keyval=Gdk.KEY_Delete))
        with patch.object(self.dock.apps, 'close_window') as close:
            view.search.set_text('d')
            view.search.grab_focus()
            self.assertFalse(press())  # Left to the entry.
            view.search.set_text('')
            self.assertTrue(press())
            close.assert_not_called()
            view.release(view, SimpleNamespace(keyval=Gdk.KEY_Delete))
            press()
            close.assert_called_once_with(1)

    def test_highlight_ends_with_a_search(self):
        view, _ = self.peeking(self.watched_windows(6), passive=False)
        self.aim(view, 3)
        self.until(lambda: view.peek.veil)
        view.search.set_text('documento')  # Finds them all, so Enter opens the first one.
        self.until(lambda: not view.peek.veil)
        self.assertEqual(view.listing.get_selected_row().action, 1)
        self.assertQuiet(view)

    def test_highlight_follows_the_cards_under_a_still_pointer(self):
        windows = self.watched_windows(5)
        added = windows.pop()
        view, _ = self.peeking(windows)
        self.put(view, 2, .3)
        self.until(lambda: self.agreed(view) == 3)
        with patch.object(self.dock.apps, 'close_window'):
            view.close_window(3)
        settle(400)
        self.assertQuiet(view)  # It may be asking a question, and the pointer has not moved.
        del windows[2]
        view.render(view.groups)
        self.assertEqual(view.listing.get_selected_row().action, 4)
        self.until(lambda: self.agreed(view) == 2)  # The panel shrank towards its middle.
        self.put(view, 1, .8)
        self.until(lambda: self.agreed(view))
        windows.append(added)
        view.render(view.groups)
        self.until(lambda: self.agreed(view) == 4)
        view.key(view, SimpleNamespace(keyval=Gdk.KEY_Left))
        self.assertEqual(view.peek.target, 2)
        del windows[-1]
        view.render(view.groups)
        settle(400)
        # Chosen with the keyboard, it stays.
        self.assertEqual((view.peek.target, view.listing.get_selected_row().action), (2, 2))

    def test_highlight_follows_the_cards_the_wheel_moves(self):
        view, _ = self.peeking(self.watched_windows(24))
        self.put(view, 0, .5)
        self.until(lambda: self.agreed(view) == 1)
        slide = view.scroll.get_vadjustment()
        slide.set_value(slide.get_upper())
        self.until(lambda: (self.agreed(view) or 0) > view.columns)

    def test_highlight_keeps_a_bouncing_icon_in_sight(self):
        def margin():
            """What the veil's window holds past the bar, beside the panel or short of it."""
            settle(150)
            veil, (x, y, width, height) = view.peek.veil, dock.bounds
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, 8)
            top = y + height if dock.prefs['edge'] == 'top' else y - 8
            cr = cairo.Context(canvas)
            Gdk.cairo_set_source_window(cr, veil.get_window(), veil.area[0] - x, veil.area[1] - top)
            cr.paint()
            canvas.flush()
            return bytes(canvas.get_data())

        dock = self.dock
        for edge in ('top', 'bottom'):
            with self.subTest(edge=edge):
                dock.saved = dict(self.prefs, edge=edge)
                dock.build()
                settle(200)
                bouncer, tile = dock.apps.bouncer, dock.apps.launchers()[1]
                view, _ = self.peeking(self.watched_windows(2))
                self.assertIsNone(bouncer.echo)
                self.aim(view, 0)
                self.until(lambda: view.peek.veil and view.peek.veil.get_mapped())
                still = margin()
                with self.held():
                    bouncer.open(tile.group_key)
                self.frame(0)
                self.frame(.5)
                flying = margin()
                self.assertNotEqual(flying, still)
                self.frame(.7)
                moved = margin()
                self.assertNotEqual(moved, flying)
                view.peek.veil.queue_draw()
                self.assertEqual(moved, margin())  # Nothing left where it was before.
                bouncer.opened(tile.group_key)
                self.frame(1.01)
                self.at_rest()
                self.assertEqual(margin(), still)
                with self.held():
                    bouncer.open(tile.group_key)
                self.frame(0)
                self.frame(.5)
                view.destroy()  # The bounce goes on without the highlight.
                self.assertQuiet(view)
                self.assertIsNone(bouncer.echo)
                self.frame(.7)
                self.assertGreater(tile.rise, 5)
                bouncer.clear()

    def test_highlight_and_bounce_preferences(self):
        self.dock.settings()
        panel = self.dock.panel
        fields = panel.fields
        for source, target, other in (('previews', 'highlight', 'bounce'),
                                      ('animations', 'bounce', 'highlight')):
            self.assertTrue(fields[target].get_sensitive() and fields[target].get_active())
            fields[source].set_active(False)
            self.assertFalse(fields[target].get_sensitive())
            self.assertTrue(fields[other].get_sensitive())
            self.assertTrue(panel.read(target))  # Kept for when it is available again.
            fields[source].set_active(True)
        fields['highlight'].set_active(False)
        fields['bounce'].set_active(False)
        self.assertEqual((panel.read('highlight'), panel.read('bounce')), (False, False))
        self.assertTrue(panel.apply_btn.get_sensitive())
        panel.discard()
        self.assertTrue(panel.read('highlight') and panel.read('bounce'))
        panel.destroy()

    def test_highlight_off(self):
        self.dock.apps.prefs['highlight'] = False
        view, portrait = self.peeking(self.watched_windows(2))
        self.aim(view, 1)
        view.key(view, SimpleNamespace(keyval=Gdk.KEY_Right))
        settle(400)
        portrait.assert_not_called()
        self.assertQuiet(view)

    def test_highlight_needs_the_window_on_this_workspace(self):
        windows = self.watched_windows(2)
        windows[0].get_screen().get_active_workspace.return_value = 'este'
        view, portrait = self.peeking(windows)
        for signalled in (True, False):
            windows[0].get_workspace.return_value = 'este'
            # It comes back on the same card, with no other visited in between.
            self.aim(view, 0, dx=.4 + .1 * signalled)
            self.until(lambda: view.peek.veil)
            windows[0].get_workspace.return_value = 'outro'
            if signalled:
                next(call[0][1] for call in reversed(windows[0].connect.call_args_list)
                     if call[0][0] == 'workspace-changed')(windows[0])
                self.assertQuiet(view)
            self.until(lambda: not view.peek.veil, 1500)
            self.assertQuiet(view)
            reads = portrait.call_count
            self.aim(view, 0, dx=.6 + .1 * signalled)
            self.until(lambda: view.peek.timer is None)
            self.assertQuiet(view)
            self.assertEqual(portrait.call_count, reads)

    def test_window_behind_the_panel_is_not_highlighted(self):
        view, portrait = self.peeking(self.watched_windows(2))
        (x, y, width, height), _ = view.spared()[1]
        hidden = x + 20, y + 20, width - 40, height - 18  # Two pixels of it are in sight.

        def picture(xid):
            place = hidden if xid == 1 else (x, y, width, height * 2)
            return cairo.ImageSurface(cairo.FORMAT_ARGB32, place[2], place[3]), place
        portrait.side_effect = picture
        self.aim(view, 0)
        self.until(lambda: view.peek.timer is None)
        self.assertQuiet(view)  # The whole screen would be dimmed and nothing shown.
        began = time.monotonic()
        self.aim(view, 0, dx=.6)
        self.until(lambda: portrait.call_count == 2)
        self.assertGreaterEqual(time.monotonic() - began, .9)  # Not at every step of the pointer.
        self.aim(view, 1)
        self.until(lambda: view.peek.veil)
        self.aim(view, 0)
        self.until(lambda: not view.peek.veil)
        self.assertQuiet(view)

    def test_highlight_covers_the_monitors_of_the_window(self):
        left, right = (0, 0, 700, 600), (700, 0, 600, 500)
        with patch('araradock.peek.monitors', return_value=[left, right]):
            for place, screens, box in (
                    ((750, 200, 200, 100), [right], right),
                    ((650, 200, 200, 100), [left, right], (0, 0, 1300, 600)),
                    ((100, 200, 200, 100), [left], left)):
                view, _ = self.peeking(self.watched_windows(2), place=place)
                self.aim(view, 0)
                self.until(lambda: view.peek.veil and view.peek.veil.get_mapped())
                veil = view.peek.veil
                self.assertEqual((veil.screens, veil.area), (screens, box))
                settle(100)
                origin = veil.get_window().get_origin()[1:]
                self.assertEqual((*origin, *veil.get_size()), box)
                view.destroy()
            view, _ = self.peeking(self.watched_windows(2), place=(100, 700, 200, 100))
            self.aim(view, 0)
            self.until(lambda: view.peek.timer is None)
            self.assertQuiet(view)  # On no monitor at all.

    def test_portrait_is_the_window_where_it_is(self):
        def paint(widget, cr):
            cr.set_source_rgb(0, 1, 0)
            cr.paint()
            return True
        window = Gtk.Window(title='Cor sólida')
        self.addCleanup(window.destroy)
        window.set_default_size(500, 300)
        window.set_app_paintable(True)
        window.connect('draw', paint)
        window.move(200, 250)
        window.show_all()
        settle(500)
        xid = window.get_window().get_xid()
        shot, (x, y, width, height) = Camera().portrait(xid)
        frame = window.get_window().get_frame_extents()
        _, left, top = window.get_window().get_origin()
        self.assertEqual((shot.get_width(), shot.get_height()), (width, height))
        self.assertTrue(frame.x <= x <= left and frame.y <= y <= top)
        self.assertEqual((x + width >= left + 500, y + height >= top + 300), (True, True))

        data = pixels(shot)

        def pixel(px, py):
            at = ((py - y) * width + px - x) * 4
            blue, green, red, alpha = data[at:at + 4]
            return red, green, blue, alpha
        for px, py in ((left, top), (left + 499, top + 299), (left + 250, top + 150)):
            self.assertEqual(pixel(px, py), (0, 255, 0, 255))
        if os.environ.get('ARARA_WM') == 'yes':  # The title bar comes along.
            self.assertGreater(top - y, 10)
            self.assertEqual(pixel(left + 100, top - 5)[3], 255)
        window.destroy()
        settle(300)
        self.assertIsNone(Camera().portrait(xid))

    def test_previews_off_is_the_text_list(self):
        apps = self.dock.apps
        apps.prefs['previews'] = False
        button = apps.get_children()[0]
        with patch.object(apps, 'live', return_value=self.fake_windows(2)), \
                patch('araradock.preview.Camera.capture') as camera:
            view = Overview(apps, button, True)
            self.addCleanup(view.destroy)
            settle(200)
            self.assertIs(view.listing, view.text_list)
            self.assertFalse(view.cards.get_visible() or view.cards.get_children())
            self.assertIsNone(view.capture_timer)
            camera.assert_not_called()

    def test_camera(self):
        def paint(widget, cr):
            cr.set_source_rgb(0, 1, 0)
            cr.paint()
            return True

        def centre(shot):
            data = bytes(shot.get_data())
            at = shot.get_height()//2 * shot.get_stride() + shot.get_width()//2 * 4
            return data[at+2], data[at+1], data[at]

        camera = Camera()
        window = Gtk.Window(title='Cor sólida')
        self.addCleanup(window.destroy)
        window.set_default_size(900, 500)
        window.set_app_paintable(True)
        window.connect('draw', paint)
        window.show_all()
        settle(500)
        xid = window.get_window().get_xid()
        shot = camera.capture(xid, 220, 140)
        self.assertEqual(centre(shot), (0, 255, 0))
        self.assertEqual((shot.get_width(), shot.get_height()), (220, 122))
        window.resize(300, 600)  # The size must be read again, not remembered.
        settle(500)
        shot = camera.capture(xid, 220, 140)
        self.assertEqual((shot.get_width(), shot.get_height()), (70, 140))
        window.move(1300, 500)  # Partly off the screen.
        settle(500)
        self.assertEqual(centre(camera.capture(xid, 220, 140)), (0, 255, 0))
        window.destroy()
        settle(300)
        self.assertIsNone(camera.capture(xid, 220, 140))
        self.assertIsNone(camera.capture(0x1234567, 220, 140))

    def test_square_corners(self):
        def radius():
            child = self.dock.apps.get_children()[0]
            return child.get_style_context().get_property('border-radius', Gtk.StateFlags.NORMAL)
        self.assertEqual(radius(), 7)
        self.dock.saved = dict(self.prefs, corners=4)
        self.dock.build()
        settle()
        self.assertEqual(radius(), 3)

    def test_a_rebuild_leaves_no_catalogue_behind(self):
        catalogue = weakref.ref(self.dock.apps.catalog()[1])
        self.addCleanup(gc.enable)
        gc.disable()  # Freed with the list of applications, not when the collector comes by.
        self.dock.build()
        self.assertIsNone(catalogue())

    def test_materials(self):
        for theme in ['noite', 'vidro']:
            dock = self.dock
            if theme == 'vidro':
                dock.saved = dict(self.prefs, theme=theme, opacity=80, edge='bottom')
                dock.build()
            music = dock.music
            player = SimpleNamespace(name='Demo', status='Playing', changed=0,
                track=('Maré de verão','Arara Sessions','',192), allowed=lambda key:key!='Previous',
                sync_position=Mock(), can_seek=lambda:True, elapsed=lambda:54)
            music.registry.players = {'demo':player}
            music.refresh()
            settle(1750)
            glass_preview(dock, 'vidro.png' if theme=='vidro' else 'arara.png')
            if theme == 'noite':
                capture(dock, 'dock')
                music.expand()
                settle()
                capture(music.pop, 'player')
                music.pop.destroy()
                dock.metrics.expand()
                settle(1200)
                pop = dock.metrics.usage.get_toplevel()
                capture(pop, 'monitor')
                pop.destroy()
