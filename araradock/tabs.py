"""Query the opt-in, per-browser native hosts. No profile or history access."""
import json
from gi.repository import Gio, GLib

from .i18n import tr

PREFIX = 'io.github.thierryrene.AraraDock.Tabs.'
PATH = '/io/github/thierryrene/AraraDock/Tabs'
INTERFACE = 'io.github.thierryrene.AraraDock.Tabs'
DBUS = 'org.freedesktop.DBus'


def family(*aliases):
    for value in aliases:
        app = (value or '').lower().replace('.desktop', '').split('.')[-1].split('_')[-1]
        for known, names in [('Firefox', ('firefox', 'firefox-esr', 'firefox-dev')),
                             ('Chromium', ('chromium', 'chromium-browser')),
                             ('Chrome', ('google-chrome', 'google-chrome-stable', 'chrome'))]:
            if app in names:
                return known


def parse(rows):
    if not isinstance(rows, list):
        return []
    result = []
    for row in rows[:1000]:
        if not isinstance(row, dict) or row.get('private', True) is not False:
            continue
        if not all(type(row.get(k)) is int and 0 <= row[k] < 2**31 for k in ('window', 'id')):
            continue
        title = row.get('title')
        if isinstance(title, str):
            title = ' '.join(title.replace('\x00', '').split())[:160]
            result.append((row['window'], row['id'], title or tr('Sem título'),
                           row.get('active') is True, row.get('audible') is True))
    return result


class Query:
    """One request group per visible panel. Late replies are discarded on close."""
    def __init__(self, bus, browser, render):
        self.bus, self.render = bus, render
        self.prefix = PREFIX + browser + '.'
        self.pending = False
        self.cancel = Gio.Cancellable()
        self.timer = GLib.timeout_add(1500, self.poll)
        self.poll()

    def close(self):
        GLib.source_remove(self.timer)
        self.cancel.cancel()
        self.render = None

    def poll(self):
        if not self.pending:
            self.pending = True
            self.bus.call(DBUS, '/org/freedesktop/DBus', DBUS, 'ListNames', None,
                          GLib.VariantType.new('(as)'), Gio.DBusCallFlags.NONE, 800,
                          self.cancel, self.names)
        return True

    def names(self, bus, result):
        try:
            names = bus.call_finish(result).unpack()[0]
        except GLib.Error:
            names = []
        if not self.render:
            return
        self.waiting = {n for n in names if n.startswith(self.prefix)}
        self.rows = {}
        for name in sorted(self.waiting):
            self.request(name, {'op': 'list'}, self.received)
        if not self.waiting:
            self.pending = False
            self.render({})

    def request(self, name, body, callback):
        def done(bus, result):
            try:
                data = json.loads(bus.call_finish(result).unpack()[0])
            except (GLib.Error, ValueError):
                data = None
            callback(name, data)
        # Activation is a user action and must survive closing the hover panel.
        cancel = self.cancel if body['op'] == 'list' else None
        self.bus.call(name, PATH, INTERFACE, 'Request', GLib.Variant('(s)', (json.dumps(body),)),
                      GLib.VariantType.new('(s)'), Gio.DBusCallFlags.NO_AUTO_START, 1200, cancel, done)

    def received(self, name, data):
        if self.render:
            self.rows[name] = parse(data)
            self.waiting.discard(name)
            if not self.waiting:
                self.pending = False
                self.render(self.rows)
