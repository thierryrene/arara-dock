"""The brightness of the screen and the night light, both kept by gnome-settings-daemon.

Signals only, and no call waits: the daemon may be late, absent or restarted. Its services are
never started from here.
"""
from gi.repository import Gio, GLib

from .i18n import tr

SCHEMA = 'org.gnome.settings-daemon.plugins.color'
KEY = 'night-light-enabled'
POWER = ('org.gnome.SettingsDaemon.Power', '/org/gnome/SettingsDaemon/Power',
         'org.gnome.SettingsDaemon.Power.Screen')
COLOR = ('org.gnome.SettingsDaemon.Color', '/org/gnome/SettingsDaemon/Color',
         'org.gnome.SettingsDaemon.Color')
TIMEOUT = 5000  # ms
LOWEST = 5  # From here no turn of the wheel nor drag leaves the screen black.
NOTCH = 5


def bounded(level):
    return max(LOWEST, min(100, level))


def stepped(level, notches):
    """A turn of the wheel. Downwards never raises a level that something else left below ours."""
    target = bounded(level + NOTCH * notches)
    return min(level, target) if notches < 0 else target


def clock(hours):
    """The schema keeps a time of the day as a number of hours: 22.5 is 22:30."""
    return '{:02d}:{:02d}'.format(*divmod(round(hours * 60) % (24 * 60), 60))


def schedule(automatic, start, end):
    if automatic:
        return tr('Do pôr ao nascer do sol')
    return tr('Das {start} às {end}').format(start=clock(start), end=clock(end))


def night_schema():
    """None where there is no night light: to open an unknown schema ends the process."""
    source = Gio.SettingsSchemaSource.get_default()
    schema = source and source.lookup(SCHEMA, True)
    return schema if schema and schema.has_key(KEY) else None


class Writer:
    """One write at a time, and of what is asked meanwhile only the last: the hardware is slow.

    send(value) starts a write, whose end is told with done(ok).
    """
    def __init__(self, send):
        self.send = send
        self.sent = self.next = None

    @property
    def wanted(self):
        """What the screen is on its way to, or None."""
        return self.sent if self.next is None else self.next

    def ask(self, value):
        if self.sent is None:
            self.sent = value
            self.send(value)
        else:
            self.next = value

    def done(self, ok):
        written, value = self.sent, self.next
        self.sent = self.next = None
        if value is not None and (value != written or not ok):
            self.ask(value)


class Service:
    """One object of the daemon, followed whenever its name has an owner."""
    def __init__(self, name, path, interface, changed):
        self.interface, self.changed = interface, changed
        self.proxy, self.handlers = None, []
        self.cancel = Gio.Cancellable()
        Gio.DBusProxy.new_for_bus(Gio.BusType.SESSION, Gio.DBusProxyFlags.DO_NOT_AUTO_START, None,
                                  name, path, interface, self.cancel, self.ready)

    def ready(self, _, result):
        try:
            proxy = Gio.DBusProxy.new_for_bus_finish(result)
        except GLib.Error:
            return
        if self.cancel.is_cancelled():
            return
        self.proxy = proxy
        self.handlers = [proxy.connect(signal, lambda *_: self.changed())
                         for signal in ('g-properties-changed', 'notify::g-name-owner')]
        self.changed()

    def get(self, name):
        """None while there is nobody to say it."""
        if not (self.proxy and self.proxy.get_name_owner()):
            return None
        value = self.proxy.get_cached_property(name)
        return None if value is None else value.unpack()

    def set(self, name, value, done):
        """done(ok) once the daemon has answered; never after close()."""
        def answered(proxy, result):
            if self.cancel.is_cancelled():
                return
            try:
                proxy.call_finish(result)
            except GLib.Error:
                done(False)
                return
            # The daemon tells of the change in its own time: until then the old value would show.
            proxy.set_cached_property(name, value)
            done(True)

        self.proxy.call('org.freedesktop.DBus.Properties.Set',
                        GLib.Variant('(ssv)', (self.interface, name, value)),
                        Gio.DBusCallFlags.NO_AUTO_START, TIMEOUT, self.cancel, answered)

    def close(self):
        self.cancel.cancel()
        for handler in self.handlers:
            self.proxy.disconnect(handler)
        self.proxy, self.handlers = None, []


class Screen:
    """What can be read and changed of the screen. Its listeners are called at every change."""
    def __init__(self):
        self.listeners = []
        self.writer = Writer(self.send)
        self.power = Service(*POWER, self.notify)
        self.color = Service(*COLOR, self.notify)
        schema = night_schema()
        self.settings = Gio.Settings.new_full(schema, None, None) if schema else None
        self.handler = None
        if self.settings:
            self.handler = self.settings.connect('changed', lambda *_: self.notify())
            self.settings.get_boolean(KEY)  # GSettings only tells of keys that have been read.

    def notify(self):
        for listener in list(self.listeners):
            listener()

    @property
    def brightness(self):
        """From 0 to 100, or None when no screen can be adjusted."""
        level = self.power.get('Brightness')
        if level is None or level < 0:
            return None
        return level if self.writer.wanted is None else self.writer.wanted

    def set_brightness(self, level):
        level = bounded(level)
        if self.brightness not in (None, level):
            self.writer.ask(level)
            self.notify()

    def step(self, notches):
        if self.brightness is not None:
            level = stepped(self.brightness, notches)
            if level != self.brightness:
                self.set_brightness(level)

    def send(self, level):
        self.power.set('Brightness', GLib.Variant('i', level), self.written)

    def written(self, ok):
        self.writer.done(ok)
        self.notify()

    @property
    def active(self):
        """Is the night light warming the screen now? None while nobody says."""
        active = self.color.get('NightLightActive')
        return None if active is None else active and not self.paused

    @property
    def paused(self):
        """Turned off until tomorrow."""
        return bool(self.color.get('DisabledUntilTomorrow'))

    def pause(self):
        if self.active:
            self.color.set('DisabledUntilTomorrow', GLib.Variant('b', True),
                           lambda ok: self.notify())

    def schedule(self):
        read = self.settings
        return schedule(read.get_boolean('night-light-schedule-automatic'),
                        read.get_double('night-light-schedule-from'),
                        read.get_double('night-light-schedule-to'))

    def close(self):
        self.listeners.clear()
        self.power.close()
        self.color.close()
        if self.handler is not None:
            self.settings.disconnect(self.handler)
            self.handler = None
