"""Component tests of the applications button, with a stand-in for GNOME Shell on the test bus."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

from araradock import xkeys
from araradock.appgrid import shortcut
from araradock.dock import Gdk, Gtk
from araradock.glass import glyph
from .render import capture
from .shell import Shell


class AppsGrid:
    """Mixed into Components, which provides the dock and the helpers."""
    def shell(self, **answers):
        shell = Shell(**answers)
        self.addCleanup(shell.close)
        self.settled()
        return shell

    def grid(self):
        """The button, its errors kept from the screen and no key ever sent."""
        tile = self.dock.widgets['appgrid']
        tile.error = Mock()
        keys = patch('araradock.xkeys.press', return_value=False)
        self.addCleanup(keys.stop)
        return tile, keys.start()

    def click(self, tile):
        tile.clicked()
        self.until(lambda: not tile.opener.pending)

    def test_grid_button_asks_the_shell_only_when_clicked(self):
        shell = self.shell()
        self.dock.build()  # Not even a new bar asks for anything.
        tile, press = self.grid()
        self.settled()
        self.assertEqual(shell.calls, [])
        self.assertEqual(tile.get_tooltip_text(), 'Mostrar aplicativos')
        self.assertEqual(tile.get_accessible().get_name(), 'Mostrar aplicativos')
        tile.clicked()
        tile.clicked()  # A double click is one opening.
        self.until(lambda: not tile.opener.pending)
        self.assertEqual(shell.asked(), [('ShowApplications', ())])
        self.click(tile)
        self.assertEqual(shell.asked(), [('ShowApplications', ())] * 2)
        press.assert_not_called()
        tile.error.assert_not_called()

    def test_grid_button_falls_back_when_refused(self):
        shell = self.shell(grid=False)
        tile, press = self.grid()
        press.side_effect = lambda keys: setattr(shell, 'showing', True) or True
        self.click(tile)
        press.assert_called_once_with(shortcut())
        self.assertEqual(shell.asked(), [('ShowApplications', ())])
        self.assertEqual(tile.get_tooltip_text(), 'Mostrar aplicativos')
        shell.showing, shell.calls = False, []
        press.side_effect = None  # Nothing could be sent.
        self.click(tile)
        self.assertEqual(shell.asked(), [('ShowApplications', ()), ('OverviewActive', True)])
        self.assertTrue(shell.showing)
        self.assertIn('visão geral', tile.get_tooltip_text())
        self.assertTrue(tile.get_sensitive())
        tile.error.assert_not_called()

    def test_grid_button_says_why_it_cannot(self):
        self.shell(grid=False, overview=False)
        tile, _ = self.grid()
        self.click(tile)
        self.assertFalse(tile.get_sensitive())
        self.assertIn('não deixa', tile.get_tooltip_text())
        self.assertEqual(tile.get_accessible().get_description(), tile.get_tooltip_text())
        tile.error.assert_called_once_with(tile.get_tooltip_text())
        capture(self.dock, 'appgrid-refused')
        self.dock.build()  # The shell may have been updated meanwhile.
        self.assertTrue(self.dock.widgets['appgrid'].get_sensitive())

    def test_grid_button_without_a_shell(self):
        tile, press = self.grid()
        self.click(tile)
        tile.error.assert_called_once()
        self.assertIn('não respondeu', tile.error.call_args[0][0])
        self.assertTrue(tile.get_sensitive())  # It may be starting again.
        shell = self.shell(version='')  # Others own the name, without a version to tell.
        self.click(tile)
        self.assertEqual((shell.asked(), tile.get_sensitive()), ([], False))
        self.assertIn('faz parte do GNOME Shell', tile.get_tooltip_text())
        press.assert_not_called()

    def test_grid_button_after_an_odd_answer(self):
        shell = self.shell(odd=True)
        tile, _ = self.grid()
        for _ in range(2):  # The first one leaves the button alive.
            tile.error.reset_mock()
            self.click(tile)
            tile.error.assert_called_once()
        self.assertEqual(shell.calls, [('GetAll', ())] * 2)
        self.assertTrue(tile.get_sensitive())

    def test_grid_button_of_a_closed_dock(self):
        shell = self.shell(deaf=True)
        tile, _ = self.grid()
        tile.clicked()
        self.until(lambda: shell.asked())
        self.dock.build()  # With the answer still to come.
        self.assertTrue(tile.opener.closed)
        with patch('araradock.appgrid.PATIENCE', 200):
            tile, _ = self.grid()
            tile.clicked()
            self.until(lambda: not tile.opener.pending)
            self.assertEqual(shell.asked(), [('ShowApplications', ())] * 2 + [('OverviewActive', True)])
        self.assertTrue(shell.showing)

    def test_grid_button_only_where_there_is_a_grid(self):
        for desktop, shown in (('KDE', False), ('ubuntu:GNOME', True)):
            with patch.dict('os.environ', XDG_CURRENT_DESKTOP=desktop):
                self.dock.build()
                self.assertEqual('appgrid' in self.dock.widgets, shown)
                self.assertEqual(self.dock.music is not None, True)

    def test_grid_button_at_both_places(self):
        dock = self.dock
        for edge in ('top', 'bottom', 'left', 'right'):
            for place in ('start', 'order'):
                with self.subTest(edge=edge, place=place):
                    dock.saved = dict(self.prefs, edge=edge, appgrid_place=place)
                    dock.build()
                    self.settled()
                    tile, first = dock.widgets['appgrid'], dock.apps.launchers()[0]
                    axis = edge in ('left', 'right')
                    spots = [widget.translate_coordinates(dock.shelf, 0, 0)[axis]
                             for widget in (tile, first, dock.widgets['metrics'])]
                    self.assertEqual(sorted(spots), spots if place == 'start'
                                     else [spots[1], spots[0], spots[2]])
                    self.assertIs(tile.get_parent(), dock.shelf if place == 'start' else dock.tray)
                    middles = {widget.translate_coordinates(dock.shelf, 0, 0)[not axis] * 2
                               + (widget.get_allocated_height() if not axis
                                  else widget.get_allocated_width())
                               for widget in (tile, dock.widgets['trash'])}
                    self.assertEqual(len(middles), 1)  # In line with the others.

    def test_grid_button_dots_grow_beside_large_launchers(self):
        dock, sizes = self.dock, {}
        for size in (32, 42, 52):
            for place in ('start', 'order'):
                dock.saved = dict(self.prefs, size=size, appgrid_place=place)
                with patch('araradock.gridtile.glyph', wraps=glyph) as drawn:
                    dock.build()
                self.settled()
                tile = dock.widgets['appgrid']
                sizes[size, place] = drawn.call_args[0][1], tile.get_allocated_width()
        width = sizes[42, 'start'][1]
        self.assertEqual(sizes, {key: (30 if key == (52, 'start') else 24, width) for key in sizes})

    def test_grid_button_preferences_where_there_is_no_grid(self):
        dock = self.dock
        dock.saved = dict(dock.saved, appgrid_place='order')
        with patch.dict('os.environ', XDG_CURRENT_DESKTOP='KDE'):
            dock.build()
            dock.settings()
        panel = dock.panel
        self.addCleanup(panel.destroy)
        for key in ('appgrid', 'appgrid_place'):
            self.assertFalse(panel.fields[key].get_sensitive(), key)
        self.assertIn('em outros ambientes', panel.fields['appgrid'].get_tooltip_text())
        self.assertNotIn('appgrid', panel.order_list.shown())
        self.assertEqual(panel.order_list.shown()[0], 'stacks')
        with patch('araradock.settings.save') as save, patch('araradock.settings.shortcut'):
            panel.apply()  # The same file may serve a GNOME session too.
        saved = save.call_args[0][1]
        self.assertEqual((saved['appgrid'], saved['appgrid_place']), (True, 'order'))

    def test_grid_button_preferences(self):
        dock = self.dock
        dock.settings()
        panel = dock.panel
        self.addCleanup(panel.destroy)
        self.assertNotIn('appgrid', panel.order_list.shown())  # The order has no say there.
        panel.fields['appgrid_place'].set_active_id('order')
        self.assertEqual(panel.order_list.shown()[0], 'appgrid')
        panel.order_list.move('appgrid', 1)
        self.assertEqual(panel.order_list.shown()[:2], ['stacks', 'appgrid'])
        panel.discard()
        self.assertFalse(panel.apply_btn.get_sensitive())
        panel.fields['appgrid'].set_active(False)
        self.assertFalse(panel.fields['appgrid_place'].get_sensitive())
        with patch('araradock.settings.save') as save, patch('araradock.settings.shortcut'):
            panel.apply()
        self.assertFalse(save.call_args[0][1]['appgrid'])
        self.assertNotIn('appgrid', dock.widgets)

    def test_shortcut_to_keys(self):
        self.assertEqual(xkeys.keysyms('<Super>a'), [Gdk.KEY_Super_L, Gdk.KEY_a])
        self.assertEqual(xkeys.keysyms('<Primary><Alt>F2'),
                         [Gdk.KEY_Control_L, Gdk.KEY_Alt_L, Gdk.KEY_F2])
        self.assertEqual(xkeys.keysyms('<Mod4>space'), [Gdk.KEY_Super_L, Gdk.KEY_space])
        self.assertEqual(xkeys.keysyms('<Shift>F5'), [Gdk.KEY_Shift_L, Gdk.KEY_F5])
        self.assertEqual(xkeys.keysyms('XF86LaunchA'), [0x1008ff4a])
        for unusable in ('', 'disabled', '<Super>', '<Super>Above_Tab', '<Hyper>a',
                         # These would write in the application in use if nobody took them.
                         'a', 'Return', 'Delete', '<Shift>a',
                         # And these are no shortcut, or leave a lock on.
                         'Super_L', '<Super>Super_L', 'Caps_Lock', '<Super>Num_Lock',
                         '<Super>ISO_Level3_Shift'):
            self.assertIsNone(xkeys.keysyms(unusable), unusable)
        self.assertEqual(xkeys.pick(Gdk.KEY_a, [(38, 1), (24, 0)]), 24)  # The least shifted.
        self.assertIsNone(xkeys.pick(Gdk.KEY_F2, [(3, 0)]))
        self.assertEqual([xkeys.pick(ord(letter), []) for letter in 'qpalzm'],
                         [24, 33, 38, 46, 52, 58])  # Where Mutter looks for a Greek keyboard.
        for other in (Gdk.KEY_ntilde, Gdk.KEY_semicolon, Gdk.KEY_F2):
            self.assertIsNone(xkeys.pick(other, []))

    def test_shortcut_only_in_the_layout_in_use(self):
        """Mutter takes nothing from the other layouts, and the key would go to the application."""
        keys = {Gdk.KEY_Super_L: [(133, 0)], Gdk.KEY_a: [(24, 1), (38, 2)], Gdk.KEY_ntilde: [(47, 3)]}
        keymap = SimpleNamespace(  # Greek, French, US and Spanish; Super has a single layout.
            get_entries_for_keyval=lambda symbol: (True, [
                SimpleNamespace(keycode=code, group=group, level=0) for code, group in keys[symbol]]),
            translate_keyboard_state=lambda code, _, group: (
                True, 0, 0 if code == 133 else group, 0, 0))
        with patch.object(xkeys.Gdk.Keymap, 'get_for_display', return_value=keymap):
            for group, code in enumerate((38, 24, 38, 38)):
                self.assertEqual(xkeys.keycodes([Gdk.KEY_Super_L, Gdk.KEY_a], group), [133, code])
            for group, codes in enumerate((None, None, None, [133, 47])):
                self.assertEqual(xkeys.keycodes([Gdk.KEY_Super_L, Gdk.KEY_ntilde], group), codes)
        # And with the keyboard of the test: these keys are the same in any layout.
        single = [Gdk.KEY_Super_L, Gdk.KEY_F2]
        self.assertTrue(xkeys.keycodes(single, 0))
        self.assertEqual(xkeys.keycodes(single, 1), xkeys.keycodes(single, 0))

    def test_no_key_without_what_it_takes(self):
        x11, tst = Mock(), Mock()
        x11.XOpenDisplay.return_value = 1
        with patch('araradock.xkeys.load', return_value=(x11, tst)) as load, \
                patch('araradock.xkeys.state', return_value=(0, 0)) as state:
            def sent(*keys, **environment):
                tst.reset_mock()
                return xkeys.press(keys, environment), tst.XTestFakeKeyEvent.call_count
            self.assertEqual(sent('<Super>a'), (True, 4))
            first, last = xkeys.keycodes([Gdk.KEY_Super_L, Gdk.KEY_a], 0)

            def order():
                return [call[0][1:3] for call in tst.XTestFakeKeyEvent.call_args_list]
            whole = [(first, True), (last, True), (last, False), (first, False)]
            self.assertEqual(order(), whole)
            tst.XTestFakeKeyEvent.side_effect = [1, OSError('half way'), 1, 1]
            x11.XCloseDisplay.reset_mock()
            with self.assertRaises(OSError):
                sent('<Super>a')
            tst.XTestFakeKeyEvent.side_effect = None
            self.assertEqual(order(), whole)  # Both go up, whichever went down.
            x11.XCloseDisplay.assert_called_once_with(1)
            x11.XCloseDisplay.reset_mock()
            self.assertEqual(sent('nada', '<Super>a'), (True, 4))
            state.return_value = (xkeys.HARMLESS, 0)
            self.assertEqual(sent('<Super>a'), (True, 4))
            state.return_value = (Gdk.ModifierType.SHIFT_MASK, 0)  # Held by the user.
            self.assertEqual(sent('<Super>a'), (False, 0))
            state.return_value = (0, 0)
            self.assertEqual(x11.XCloseDisplay.call_count, 3)
            load.reset_mock()
            for keys, environment in (((), {}), (('nada',), {}),
                                      (('<Super>a',), {'WAYLAND_DISPLAY': 'wayland-0'}),
                                      (('<Super>a',), {'XDG_SESSION_TYPE': 'wayland'})):
                self.assertEqual(sent(*keys, **environment), (False, 0))
            load.assert_not_called()  # Not even the library.
            load.side_effect = OSError  # Not installed.
            self.assertEqual(sent('<Super>a'), (False, 0))
