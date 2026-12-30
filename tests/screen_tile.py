"""Component tests of the brightness and night light tile, with a settings daemon of its own.

The fake owns the daemon's names on the private bus of the tests, and GSettings is in memory.
"""
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch
from gi.repository import Gio, GLib

from araradock.brightness import COLOR, KEY, POWER, SCHEMA
from araradock.dock import Gdk, Gtk
from .render import capture

PROPERTIES = {POWER: {'Brightness': 'i'},
              COLOR: {'NightLightActive': 'b', 'DisabledUntilTomorrow': 'b'}}
UP, DOWN = (SimpleNamespace(direction=way) for way in (Gdk.ScrollDirection.UP,
                                                       Gdk.ScrollDirection.DOWN))


def pause(ms=200):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


class Daemon:
    """gnome-settings-daemon, or the two objects of it that the tile knows.

    hold: keep the writes unanswered until release(). fail: refuse them.
    """
    def __init__(self, brightness=60, active=False):
        assert os.environ.get('ARARA_ISOLATED') == 'yes'
        self.values = {'Brightness': GLib.Variant('i', brightness),
                       'NightLightActive': GLib.Variant('b', active),
                       'DisabledUntilTomorrow': GLib.Variant('b', False)}
        self.writes, self.held, self.hold, self.fail = [], [], False, False
        self.bus = Gio.DBusConnection.new_for_address_sync(
            os.environ['DBUS_SESSION_BUS_ADDRESS'],
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
            | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        self.owners = []
        for (name, path, interface), properties in PROPERTIES.items():
            xml = ''.join(f'<property name="{key}" type="{kind}" access="readwrite"/>'
                          for key, kind in properties.items())
            info = Gio.DBusNodeInfo.new_for_xml(
                f'<node><interface name="{interface}">{xml}</interface></node>')
            # With nothing to get nor set a property, GDBus hands these calls to the method.
            self.bus.register_object(path, info.interfaces[0], self.called, None, None)
            self.owners.append(Gio.bus_own_name_on_connection(
                self.bus, name, Gio.BusNameOwnerFlags.NONE, None, None))

    def called(self, bus, sender, path, interface, method, arguments, invocation):
        if method == 'GetAll':
            asked = arguments.unpack()[0]
            names = next(p for key, p in PROPERTIES.items() if key[2] == asked)
            invocation.return_value(GLib.Variant('(a{sv})',
                                                 ({name: self.values[name] for name in names},)))
            return
        asked, name = (arguments.get_child_value(n).get_string() for n in (0, 1))
        value = arguments.get_child_value(2).get_variant()
        self.writes.append((name, value.unpack()))
        self.held.append((invocation, path, asked, name, value))
        if not self.hold:
            self.release()

    def release(self):
        held, self.held = self.held, []
        for invocation, path, interface, name, value in held:
            if self.fail:
                invocation.return_dbus_error('org.freedesktop.DBus.Error.Failed', 'recusado')
            else:
                invocation.return_value(None)
                self.change(name, value.unpack())

    def change(self, name, value):
        """As a key of the keyboard or another program would."""
        for (_, path, interface), properties in PROPERTIES.items():
            if name in properties:
                self.values[name] = GLib.Variant(properties[name], value)
                self.bus.emit_signal(None, path, 'org.freedesktop.DBus.Properties',
                                     'PropertiesChanged', GLib.Variant(
                                         '(sa{sv}as)', (interface, {name: self.values[name]}, [])))

    def close(self):
        for owner in self.owners:
            Gio.bus_unown_name(owner)
        self.bus.close_sync(None)


# A panel in a process of its own: here some other test may have loaded the SVG library.
LOADS = '''
from gi.repository import GLib
from araradock.widgets import Gtk, Gdk
from araradock.core import validate
from araradock.screentile import ScreenPanel
from araradock.brightness import Screen

css = Gtk.CssProvider()
css.load_from_path('araradock/theme.css')
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 600)

class Bar(Gtk.Window):
    prefs, bounds, margin = validate({}), (0, 500, 200, 50), 0
    def workarea(self):
        area = Gdk.Rectangle()
        area.width, area.height = 800, 600
        return area

def pause():
    loop = GLib.MainLoop()
    GLib.timeout_add(300, loop.quit)
    loop.run()

bar, anchor = Bar(), Gtk.Button()
bar.add(anchor)
bar.show_all()
ScreenPanel.dismiss_if_inactive = lambda panel: False  # Nobody gives the focus here.
panel = ScreenPanel(anchor, Screen(), print)
pause()
panel.switch.set_active(True)
pause()
panel.switch.set_active(False)
pause()
with open('/proc/self/maps') as maps:
    loaded = maps.read()
print(panel.switch.get_mapped(), 'libgtk-3' in loaded, 'rsvg' in loaded)
'''


class ScreenTiles:
    """Mixed into Components, which provides the dock and the helpers."""
    def night_settings(self):
        settings = Gio.Settings.new(SCHEMA)

        def forget():
            for key in (KEY, 'night-light-schedule-automatic', 'night-light-schedule-from',
                        'night-light-schedule-to'):
                settings.reset(key)

        forget()
        self.addCleanup(forget)
        return settings

    def daemon(self, **values):
        daemon = Daemon(**values)
        self.addCleanup(daemon.close)
        pause()
        return daemon

    def screen_tile(self, **changes):
        self.dock.saved = dict(self.prefs, screen=True, **changes)
        self.dock.build()
        pause()
        tile = self.dock.widgets['screen']
        tile.error = Mock()
        return tile

    def screen_panel(self, tile):
        tile.clicked()
        pause()
        return tile.pop

    def test_screen_reads_and_follows(self):
        self.night_settings()
        daemon = self.daemon(brightness=60)
        tile = self.screen_tile()
        self.assertEqual(tile.get_tooltip_text(), 'Brilho: 60%')
        self.assertEqual(tile.get_accessible().get_name(), 'Brilho: 60%')
        self.assertFalse(tile.warm)
        daemon.change('Brightness', 35)
        daemon.change('NightLightActive', True)
        pause()
        self.assertEqual(tile.get_tooltip_text(), 'Brilho: 35% · Luz Noturna em uso')
        self.assertTrue(tile.warm)
        daemon.change('DisabledUntilTomorrow', True)
        pause()
        self.assertEqual((tile.warm, tile.get_tooltip_text()), (False, 'Brilho: 35%'))
        self.assertEqual(daemon.writes, [])

    def test_screen_wheel(self):
        daemon = self.daemon(brightness=93)
        tile = self.screen_tile()
        self.assertTrue(tile.get_events() & Gdk.EventMask.SCROLL_MASK)
        for event, level in ((UP, 98), (UP, 100), (UP, 100), (DOWN, 95)):
            self.assertTrue(tile.scrolled(tile, event))
            pause()
            self.assertEqual(tile.get_tooltip_text(), f'Brilho: {level}%')
        self.assertEqual(daemon.writes, [('Brightness', 98), ('Brightness', 100), ('Brightness', 95)])
        daemon.change('Brightness', 7)
        pause()
        for _ in range(2):
            tile.scrolled(tile, DOWN)
            pause()
        self.assertEqual(daemon.writes[3:], [('Brightness', 5)])
        sideways = SimpleNamespace(direction=Gdk.ScrollDirection.LEFT)
        self.assertFalse(tile.scrolled(tile, sideways))

    def test_screen_slow_and_failed_writes(self):
        daemon = self.daemon(brightness=60)
        tile = self.screen_tile()
        panel = self.screen_panel(tile)
        daemon.hold = True
        for _ in range(4):
            tile.scrolled(tile, DOWN)
        pause()
        # One at a time, and what is shown is where the screen is going.
        self.assertEqual(daemon.writes, [('Brightness', 55)])
        self.assertEqual((tile.get_tooltip_text(), panel.slider.level), ('Brilho: 40%', 40))
        daemon.change('Brightness', 55)  # The echo of the first does not move anything back.
        pause()
        self.assertEqual(panel.slider.level, 40)
        daemon.release()
        pause()
        self.assertEqual(daemon.writes, [('Brightness', 55), ('Brightness', 40)])
        daemon.fail = True
        daemon.release()
        pause()
        self.assertEqual((tile.get_tooltip_text(), panel.slider.level), ('Brilho: 55%', 55))
        tile.error.assert_not_called()

    def test_screen_slider(self):
        daemon = self.daemon(brightness=60)
        tile = self.screen_tile()
        panel = self.screen_panel(tile)
        self.assertEqual(daemon.writes, [])  # Opening changes nothing.
        self.assertEqual(panel.slider.scale.get_adjustment().get_lower(), 5)
        self.assertEqual((panel.slider.level, panel.slider.number.get_text()), (60, '60%'))
        panel.slider.scale.set_value(30)
        pause()
        panel.slider.scale.set_value(0)
        pause()
        self.assertEqual(daemon.writes, [('Brightness', 30), ('Brightness', 5)])
        panel.slider.hold(None, None, True)
        daemon.change('Brightness', 80)
        pause()
        self.assertEqual(panel.slider.scale.get_value(), 5)
        panel.slider.hold(None, None, False)  # Let go without having moved it.
        self.assertEqual((panel.slider.level, panel.slider.scale.get_value()), (80, 80))
        daemon.change('Brightness', 0)  # A key of the keyboard can go further than the tile.
        pause()
        self.assertEqual((panel.slider.number.get_text(), panel.slider.scale.get_value()), ('0%', 5))
        self.assertEqual(len(daemon.writes), 2)

    def test_screen_service_comes_late_and_goes(self):
        tile = self.screen_tile()
        self.assertEqual(tile.get_tooltip_text(), 'Tela')
        self.assertFalse(tile.scrolled(tile, UP))  # Left to the bar.
        panel = self.screen_panel(tile)
        self.assertEqual((panel.slider.get_visible(), panel.fixed.get_visible()), (False, True))
        self.assertFalse(panel.pause.get_visible())
        daemon = Daemon(brightness=45, active=True)
        pause(400)
        self.assertEqual(tile.get_tooltip_text(), 'Brilho: 45% · Luz Noturna em uso')
        self.assertEqual((panel.slider.get_visible(), panel.fixed.get_visible()), (True, False))
        self.assertTrue(panel.pause.get_visible())
        daemon.close()
        pause(400)
        self.assertEqual((tile.get_tooltip_text(), tile.warm), ('Tela', None))
        self.assertEqual((panel.slider.get_visible(), panel.fixed.get_visible()), (False, True))
        self.daemon(brightness=20)
        pause()
        self.assertEqual((tile.get_tooltip_text(), panel.slider.level), ('Brilho: 20%', 20))

    def test_screen_without_adjustable_brightness(self):
        daemon = self.daemon(brightness=-1)
        tile = self.screen_tile()
        self.assertEqual(tile.get_tooltip_text(), 'Tela')
        self.assertFalse(tile.scrolled(tile, UP))
        panel = self.screen_panel(tile)
        self.assertEqual((panel.slider.get_visible(), panel.fixed.get_visible()), (False, True))
        self.assertEqual(daemon.writes, [])

    def test_screen_night_light(self):
        settings = self.night_settings()
        daemon = self.daemon(active=True)
        tile = self.screen_tile()
        panel = self.screen_panel(tile)
        self.assertEqual(panel.switch.get_accessible().get_name(), 'Luz Noturna')
        self.assertEqual(panel.schedule.get_text(), 'Do pôr ao nascer do sol')
        settings.set_boolean('night-light-schedule-automatic', False)
        settings.set_double('night-light-schedule-from', 19.5)
        settings.set_double('night-light-schedule-to', 7)
        pause()
        self.assertEqual(panel.schedule.get_text(), 'Das 19:30 às 07:00')
        self.assertFalse(panel.switch.get_active())
        panel.switch.set_active(True)
        self.assertTrue(settings.get_boolean(KEY))
        settings.set_boolean(KEY, False)
        pause()
        self.assertFalse(panel.switch.get_active())
        settings.set_boolean(KEY, True)
        pause()
        self.assertTrue(panel.pause.get_visible())
        panel.pause.clicked()
        pause()
        self.assertEqual(daemon.writes, [('DisabledUntilTomorrow', True)])
        self.assertEqual((panel.pause.get_visible(), tile.warm), (False, False))
        self.assertEqual(panel.schedule.get_text(), 'Desligada até amanhã')
        switch = panel.switch  # Still referenced once its panel is gone.
        panel.destroy()
        settings.set_boolean(KEY, False)
        pause()
        self.assertTrue(switch.get_active())

    def test_screen_panel(self):
        tile = self.screen_tile()
        panel = self.screen_panel(tile)
        self.assertEqual(panel.more.get_label(), 'Configurações de tela')
        entry = Mock()
        with patch.object(Gio.DesktopAppInfo, 'new', return_value=entry):
            tile.clicked()  # A second click closes it.
            self.assertIsNone(tile.pop)
            panel = self.screen_panel(tile)
        panel.more.clicked()
        entry.launch.assert_called_once()
        self.assertIsNone(tile.pop)
        with patch.object(Gio.DesktopAppInfo, 'new', side_effect=TypeError):
            self.assertIsNone(self.screen_panel(tile).more)
        tile.pop.destroy()
        self.assertEqual(len(tile.screen.listeners), 1)

    def test_screen_offered(self):
        from pathlib import Path
        from araradock.screentile import offered
        nothing = Path(os.environ['HOME']) / 'sem-backlight'
        self.assertTrue(offered(nothing))  # The night light of this machine's schema.
        with patch('araradock.screentile.stored', return_value=None):
            self.assertFalse(offered(nothing))
            self.assertTrue(offered(Path('araradock')))

    def test_screen_closes_with_a_write_pending(self):
        daemon = self.daemon(brightness=60)
        tile = self.screen_tile()
        self.screen_panel(tile)
        screen = tile.screen
        daemon.hold = True
        tile.scrolled(tile, UP)
        tile.scrolled(tile, UP)
        pause()
        with patch.object(screen, 'written') as written:
            self.dock.saved = dict(self.prefs, screen=False)
            self.dock.build()
            pause()
            daemon.release()
            daemon.change('Brightness', 10)
            pause()
        written.assert_not_called()
        self.assertEqual(daemon.writes, [('Brightness', 65)])
        self.assertEqual((screen.listeners, screen.handler, screen.power.proxy, screen.color.proxy),
                         ([], None, None, None))
        self.assertIsNone(tile.pop)

    def test_screen_is_still_at_rest(self):
        self.night_settings()
        self.daemon(active=True)
        tile = self.screen_tile()
        calls = []

        def seen(frame, event, _):
            name = os.path.basename(frame.f_code.co_filename)
            if event == 'call' and name in ('brightness.py', 'screentile.py'):
                calls.append(frame.f_code.co_name)

        for panel in (False, True):
            if panel:
                self.screen_panel(tile)
            pause(1500)  # Let what opening moves come to its end.
            sys.setprofile(seen)
            try:
                pause(5000)
            finally:
                sys.setprofile(None)
            self.assertEqual(calls, [], 'panel open' if panel else 'tile alone')

    def test_screen_switch_loads_no_svg_library(self):
        result = subprocess.run([sys.executable, '-c', LOADS], capture_output=True, text=True,
                                timeout=60)
        self.assertEqual(result.stdout.strip(), 'True True False', result.stderr)

    def test_screen_pictures(self):
        settings = self.night_settings()
        settings.set_boolean(KEY, True)
        daemon = self.daemon(brightness=60)
        for theme in ('noite', 'neve'):
            tile = self.screen_tile(theme=theme, animations=False)
            for name, active, level in (('day', False, 60), ('night', True, 60),
                                        ('fixed', True, -1)):
                daemon.change('NightLightActive', active)
                daemon.change('Brightness', level)
                pause(400)
                capture(self.dock, f'screen-bar-{theme}-{name}')
                capture(self.screen_panel(tile), f'screen-panel-{theme}-{name}')
                tile.pop.destroy()
                pause()
