"""Lock, suspend and end the session, asking the services that do it.

The buses are factories that call done with a connection, or with None, so that tests never reach
the real ones. Nothing is connected or watched here: each question and order is a single call.
GNOME asks for confirmation before it ends the session, restarts or powers off.
"""
from gi.repository import Gio, GLib

PATIENCE = 10000  # ms
# GNOME answers a restart only when its dialog is over, and logind may ask for a password before it
# answers a suspend: how long either takes is up to the user.
UNHURRIED = {'suspend': 120000, 'logout': GLib.MAXINT, 'reboot': GLib.MAXINT, 'shutdown': GLib.MAXINT}

SCREEN = 'org.gnome.ScreenSaver', '/org/gnome/ScreenSaver', 'org.gnome.ScreenSaver'
LOGIN = 'org.freedesktop.login1', '/org/freedesktop/login1', 'org.freedesktop.login1.Manager'
SESSION = 'org.gnome.SessionManager', '/org/gnome/SessionManager', 'org.gnome.SessionManager'
DBUS = 'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus'

# action: the bus, the service, the method, the signature of its arguments and the arguments.
ORDERS = {
    'lock': ('session', SCREEN, 'Lock', None),
    'suspend': ('system', LOGIN, 'Suspend', ('(b)', (True,))),  # True: may ask who you are.
    'logout': ('session', SESSION, 'Logout', ('(u)', (0,))),  # 0: with confirmation.
    'reboot': ('session', SESSION, 'Reboot', None),
    'shutdown': ('session', SESSION, 'Shutdown', None),
}


def connector(kind):
    def connect(done):
        def connected(_, result):
            try:
                bus = Gio.bus_get_finish(result)
            except GLib.Error:
                bus = None
            else:
                bus.set_exit_on_close(False)  # Losing a bus is no reason to end the dock.
            done(bus)

        Gio.bus_get(kind, None, connected)

    return connect


def remote(error):
    return Gio.DBusError.get_remote_error(error) or ''


def given_up(error):
    """The user said no in the dialog of GNOME: that is an answer, not a failure."""
    return error is not None and error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED)


class Session:
    def __init__(self, session=None, system=None):
        self.buses = {'session': session or connector(Gio.BusType.SESSION),
                      'system': system or connector(Gio.BusType.SYSTEM)}

    def call(self, kind, service, method, arguments, then, patience=PATIENCE):
        """then(value, None), or then(None, error); the error is None when there is no bus."""
        def connected(bus):
            if bus is None:
                then(None, None)
                return

            def answered(bus, result):
                try:
                    value = bus.call_finish(result).unpack()
                except GLib.Error as error:
                    then(None, error)
                else:
                    then(value, None)

            # Without the flag, a question could start a service of another desktop.
            bus.call(*service, method, arguments and GLib.Variant(*arguments), None,
                     Gio.DBusCallFlags.NO_AUTO_START, patience, None, answered)

        self.buses[kind](connected)

    def run(self, action, done):
        """done(True) unless the order was refused."""
        kind, service, method, arguments = ORDERS[action]
        self.call(kind, service, method, arguments,
                  lambda value, error: done(value is not None or given_up(error)),
                  UNHURRIED.get(action, PATIENCE))

    def ask(self, report):
        """report(action, usable) as answers arrive; usable is None without the whole service."""
        def owned(name, then):
            self.call('session', DBUS, 'NameHasOwner', ('(s)', (name,)),
                      lambda value, error: then(bool(value and value[0])))

        def screen(there):
            report('lock', True if there else None)

        def manager(there):
            report('logout', True if there else None)
            if not there:
                ending(None)
                return
            # A session manager without the question, or slow to answer it, is left to try.
            self.call('session', SESSION, 'CanShutdown', None,
                      lambda value, error: ending(value is None or bool(value[0])))

        def ending(usable):
            report('reboot', usable)
            report('shutdown', usable)

        def suspend(value, error):
            if value is not None:
                report('suspend', value[0] in ('yes', 'challenge'))
            else:
                missing = error is None or remote(error).endswith(
                    ('.ServiceUnknown', '.NameHasNoOwner'))
                report('suspend', None if missing else False)

        owned(SCREEN[0], screen)
        owned(SESSION[0], manager)
        self.call('system', LOGIN, 'CanSuspend', None, suspend)
