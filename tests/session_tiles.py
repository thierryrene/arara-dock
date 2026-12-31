"""Component tests of the tiles that hush the notifications and end the session.

Every service is a fake on the private bus of the sandbox, also the one that stands for the
system bus: the real ones would lock, suspend or end the session of whoever runs this.
"""
import os
from unittest.mock import Mock

from gi.repository import Gio, GLib, Gtk

from araradock.powertile import PowerTile
from araradock.quiettile import KEY, SCHEMA, QuietTile, offered
from araradock.session import Session

from .render import capture

SERVICES = {
    'org.gnome.ScreenSaver': ('/org/gnome/ScreenSaver', '<method name="Lock"/>'),
    'org.gnome.SessionManager': ('/org/gnome/SessionManager', (
        '<method name="Logout"><arg type="u" direction="in"/></method>'
        '<method name="Reboot"/><method name="Shutdown"/>'
        '<method name="CanShutdown"><arg type="b" direction="out"/></method>')),
    'org.freedesktop.login1': ('/org/freedesktop/login1', (
        '<method name="Suspend"><arg type="b" direction="in"/></method>'
        '<method name="CanSuspend"><arg type="s" direction="out"/></method>')),
}
QUESTIONS = {'CanShutdown': ('(b)', (True,)), 'CanSuspend': ('(s)', ('yes',))}


class Fakes:
    """The services of the session, on a connection of their own. calls keeps the orders."""
    def __init__(self, names=tuple(SERVICES), answers=(), refuse=(), deaf=False):
        assert os.environ.get('ARARA_ISOLATED') == 'yes'
        assert os.environ.get('DBUS_SYSTEM_BUS_ADDRESS') == 'unix:path=/nonexistent'
        self.answers, self.refuse, self.deaf = {**QUESTIONS, **dict(answers)}, refuse, deaf
        self.calls, self.held, self.owners = [], [], []
        self.bus = Gio.DBusConnection.new_for_address_sync(
            os.environ['DBUS_SESSION_BUS_ADDRESS'],
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
            | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        for name in names:
            path, methods = SERVICES[name]
            interface = name + '.Manager' if name.endswith('login1') else name
            info = Gio.DBusNodeInfo.new_for_xml(
                '<node><interface name="%s">%s</interface></node>' % (interface, methods))
            self.bus.register_object(path, info.interfaces[0], self.called, None, None)
            # Owned at once: the panel may ask before a main loop has turned.
            self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                               'org.freedesktop.DBus', 'RequestName',
                               GLib.Variant('(su)', (name, 0)), None,
                               Gio.DBusCallFlags.NONE, 2000, None)

    def called(self, bus, sender, path, interface, method, arguments, invocation):
        if method in self.answers:
            invocation.return_value(GLib.Variant(*self.answers[method]))
            return
        self.calls.append((interface, method, arguments.get_type_string(), arguments.unpack()))
        if self.deaf:
            self.held.append(invocation)
        elif method in self.refuse:
            invocation.return_dbus_error('org.freedesktop.DBus.Error.AccessDenied', 'no')
        else:
            invocation.return_value(None)

    def close(self):
        self.bus.close_sync(None)


def private(done):
    """Stands for both buses."""
    assert os.environ.get('ARARA_ISOLATED') == 'yes'
    done(Gio.bus_get_sync(Gio.BusType.SESSION, None))


class SessionTiles:
    """Mixed into Components, which provides the dock and the helpers."""

    def fakes(self, **options):
        fakes = Fakes(**options)
        self.addCleanup(fakes.close)
        return fakes

    def on_bar(self, tile):
        self.dock.shelf.add(tile)
        tile.show_all()
        self.addCleanup(tile.destroy)
        self.pause()
        return tile

    def pause(self, ms=200):
        loop = GLib.MainLoop()
        GLib.timeout_add(ms, loop.quit)
        loop.run()

    def power(self):
        return self.on_bar(PowerTile(Mock(), self.dock.prefs, Session(private, private)))

    def panel(self, tile):
        tile.clicked()
        self.pause()
        return tile.pop

    def states(self, panel):
        return {action: (row.get_visible(), row.get_sensitive())
                for action, row in panel.rows.items()}

    def test_each_row_sends_exactly_its_order(self):
        fakes, tile = self.fakes(), self.power()
        manager = 'org.gnome.SessionManager'
        expected = {
            'lock': ('org.gnome.ScreenSaver', 'Lock', '()', ()),
            'suspend': ('org.freedesktop.login1.Manager', 'Suspend', '(b)', (True,)),
            'logout': (manager, 'Logout', '(u)', (0,)),
            'reboot': (manager, 'Reboot', '()', ()),
            'shutdown': (manager, 'Shutdown', '()', ()),
        }
        for action, call in expected.items():
            del fakes.calls[:]
            panel = self.panel(tile)
            self.assertEqual(set(self.states(panel).values()), {(True, True)})
            panel.rows[action].clicked()
            self.assertIsNone(tile.pop)  # Closed before the order has left.
            self.assertEqual(fakes.calls, [])
            self.pause()
            self.assertEqual(fakes.calls, [call])
            self.assertFalse(tile.pending)
        tile.error.assert_not_called()

    def test_opening_and_closing_order_nothing(self):
        fakes, tile = self.fakes(), self.power()
        panel = self.panel(tile)
        self.assertIs(panel.get_focus(), panel.rows['lock'])
        self.assertEqual([row.get_accessible().get_name() for row in panel.rows.values()],
                         ['Bloquear a tela', 'Suspender', 'Encerrar a sessão', 'Reiniciar',
                          'Desligar'])
        tile.clicked()
        self.assertIsNone(tile.pop)
        panel = self.panel(tile)
        panel.key(panel, Mock(keyval=0xff1b))  # Escape
        self.pause()
        self.assertEqual((tile.pop, fakes.calls), (None, []))

    def test_missing_services_hide_their_rows(self):
        fakes = self.fakes(names=('org.freedesktop.login1',),
                           answers={'CanSuspend': ('(s)', ('no',))})
        panel = self.panel(self.power())
        self.assertEqual(self.states(panel), {
            'lock': (False, False), 'suspend': (True, False), 'logout': (False, False),
            'reboot': (False, False), 'shutdown': (False, False)})
        self.assertFalse(panel.separator.get_visible())
        self.assertIsNone(panel.get_focus())
        self.assertEqual(fakes.calls, [])

    def test_focus_never_starts_on_an_order_that_ends(self):
        self.fakes(names=('org.gnome.SessionManager',),
                   answers={'CanShutdown': ('(b)', (False,))})
        panel = self.panel(self.power())
        self.assertEqual(self.states(panel), {
            'lock': (False, False), 'suspend': (False, False), 'logout': (True, True),
            'reboot': (True, False), 'shutdown': (True, False)})
        self.assertIsNone(panel.get_focus())

    def test_a_refused_order_is_told_in_plain_words(self):
        self.fakes(refuse=('Lock',))
        tile = self.power()
        self.panel(tile).rows['lock'].clicked()
        self.pause()
        tile.error.assert_called_once_with('Não foi possível bloquear a tela.')

    def test_giving_up_in_the_dialog_of_gnome_is_no_error(self):
        fakes, tile = self.fakes(deaf=True), self.power()
        for action in ('reboot', 'shutdown'):
            self.panel(tile).rows[action].clicked()
            self.pause()
            self.assertFalse(tile.pending)  # However long the user thinks about it.
            fakes.held.pop().return_gerror(GLib.Error.new_literal(
                Gio.io_error_quark(), 'Operation was cancelled', Gio.IOErrorEnum.CANCELLED))
            self.pause()
        tile.error.assert_not_called()

    def test_nothing_more_while_an_order_is_pending(self):
        fakes, tile = self.fakes(deaf=True), self.power()
        panel = self.panel(tile)
        panel.rows['suspend'].clicked()
        self.pause()
        tile.clicked()
        self.assertIsNone(tile.pop)
        self.assertEqual(len(fakes.calls), 1)
        fakes.held.pop().return_value(None)
        self.pause()
        self.assertIsNotNone(self.panel(tile))

    def test_quiet_follows_and_changes_the_setting(self):
        self.assertTrue(offered())
        self.assertEqual(os.environ.get('GSETTINGS_BACKEND'), 'memory')
        settings = Gio.Settings.new(SCHEMA)
        self.addCleanup(settings.reset, KEY)
        tile = self.on_bar(QuietTile(self.dock.prefs))
        tile.swell = Mock()
        self.assertEqual((tile.hushed, tile.get_tooltip_text()),
                         (False, 'Não Perturbe: desligado'))
        tile.clicked()
        self.pause()
        self.assertEqual((settings.get_boolean(KEY), tile.hushed,
                          tile.get_accessible().get_name()), (False, True, 'Não Perturbe: ligado'))
        settings.set_boolean(KEY, True)  # From the menu of the Shell.
        self.pause()
        self.assertEqual((tile.hushed, tile.swell.call_count), (False, 2))
        tile.destroy()
        self.assertEqual(tile.handlers, [])

    def test_quiet_locked_by_the_administrator(self):
        settings = Mock(**{'get_boolean.return_value': True, 'is_writable.return_value': False})
        tile = self.on_bar(QuietTile(self.dock.prefs, settings))
        self.assertFalse(tile.get_sensitive())
        settings.set_boolean.assert_not_called()

    def test_pictures_of_the_session_tiles(self):
        self.fakes()
        settings = Gio.Settings.new(SCHEMA)
        self.addCleanup(settings.reset, KEY)
        for theme in ('noite', 'neve'):
            # Only these and a few others: the whole bar is pictured elsewhere.
            dock = self.dock
            dock.saved = dict(self.prefs, theme=theme, animations=False, quiet=True, power=True)
            dock.build()
            self.pause()
            power = dock.widgets['power']
            power.session = Session(private, private)
            for shown in (True, False):
                settings.set_boolean(KEY, shown)
                self.pause(500)
                capture(dock, 'bar-%s-%s' % (theme, 'banners' if shown else 'hushed'))
            panel = self.panel(power)
            self.pause(300)
            self.assertGreaterEqual(min(row.get_allocated_height()
                                        for row in panel.rows.values()), 40)
            capture(panel, 'power-' + theme)
            panel.destroy()
