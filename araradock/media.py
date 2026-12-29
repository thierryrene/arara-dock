"""MPRIS on the session bus. No player startup, shell commands or web API."""
import time
from gi.repository import Gio, GLib

from .i18n import tr

PREFIX = 'org.mpris.MediaPlayer2.'
PATH = '/org/mpris/MediaPlayer2'
PLAYER = 'org.mpris.MediaPlayer2.Player'
DBUS = 'org.freedesktop.DBus'
BUS_PATH = '/org/freedesktop/DBus'
COMMANDS = {'Previous': 'CanGoPrevious', 'Next': 'CanGoNext'}


def choose(players):
    visible = [p for p in players if p.status in ('Playing', 'Paused')]
    return max(visible, key=lambda p: (p.status == 'Playing', p.changed), default=None)


class Player:
    def __init__(self, proxy, notify, error):
        self.proxy, self.notify, self.error = proxy, notify, error
        self.name = proxy.get_name()[len(PREFIX):].split('.')[0]
        self.changed = self.start = time.monotonic()
        self.position = None
        self.pending = self.closed = False
        self.revision = 0
        self.handlers = [proxy.connect('g-properties-changed', self.updated),
                         proxy.connect('g-signal', self.signal)]

    def close(self):
        self.closed = True
        self.revision += 1
        for handler in self.handlers:
            self.proxy.disconnect(handler)

    def get(self, key, default=None):
        value = self.proxy.get_cached_property(key)
        return value.unpack() if value is not None else default

    @property
    def status(self):
        return self.get('PlaybackStatus', 'Stopped')

    @property
    def track(self):
        meta = self.get('Metadata', {})
        artists = meta.get('xesam:artist') or []
        if isinstance(artists, list):
            artists = ', '.join(str(s) for s in artists)
        length = meta.get('mpris:length')
        return (str(meta.get('xesam:title') or self.name), str(artists or self.name),
                str(meta.get('mpris:artUrl') or ''),
                length / 1e6 if isinstance(length, int) and length > 0 else 0)

    def song(self):
        """Title, artist, album and seconds as announced, without the fallbacks of track."""
        meta = self.get('Metadata', {})
        artists = meta.get('xesam:artist') or []
        if isinstance(artists, list):
            artists = ', '.join(str(s) for s in artists)
        return (str(meta.get('xesam:title') or ''), str(artists),
                str(meta.get('xesam:album') or ''), self.track[3])

    def updated(self, proxy, changes, invalidated):
        fields = set(changes.unpack()) | set(invalidated)
        if fields & {'PlaybackStatus', 'Metadata', 'Rate'}:
            self.revision += 1
            self.position = None
            self.changed = time.monotonic()
        if fields - {'Position', 'Volume'}:
            self.notify()

    def signal(self, proxy, sender, name, args):
        if name == 'Seeked':
            self.revision += 1
            self.position = args.unpack()[0] / 1e6
            self.start = time.monotonic()

    def sync_position(self, ready=None):
        if self.pending:
            return
        self.pending = True
        revision = self.revision

        def received(proxy, result):
            self.pending = False
            try:
                value = proxy.call_finish(result).unpack()[0]
            except GLib.Error:
                return
            if revision != self.revision:  # Stale: ask again unless Seeked already answered.
                if self.position is None and not self.closed:
                    self.sync_position(ready)
                return
            if isinstance(value, int):
                self.position = value / 1e6
                self.start = time.monotonic()
                if ready:
                    ready(self)

        self.proxy.call('org.freedesktop.DBus.Properties.Get',
                        GLib.Variant('(ss)', (PLAYER, 'Position')),
                        Gio.DBusCallFlags.NO_AUTO_START, 1500, None, received)

    def elapsed(self):
        if self.position is None:
            return None
        advance = 0
        if self.status == 'Playing':
            advance = (time.monotonic() - self.start) * self.get('Rate', 1.0)
        return max(0, self.position + advance)

    def allowed(self, action):
        flag = COMMANDS.get(action)
        if action == 'PlayPause':
            flag = 'CanPause' if self.status == 'Playing' else 'CanPlay'
        return bool(flag and self.get('CanControl', False) and self.get(flag, False))

    def can_seek(self):
        track = self.get('Metadata', {}).get('mpris:trackid')
        return bool(self.get('CanControl') and self.get('CanSeek') and self.track[3] and
                    isinstance(track, str) and GLib.Variant.is_object_path(track)
                    and track != '/org/mpris/MediaPlayer2/TrackList/NoTrack')

    def seek(self, fraction):
        if not self.can_seek() or not 0 <= fraction <= 1:
            return
        track = self.get('Metadata', {})['mpris:trackid']
        duration = self.get('Metadata')['mpris:length']
        params = GLib.Variant('(ox)', (track, min(duration - 1, int(fraction * duration))))
        self.command('SetPosition', params)

    def send(self, action):
        if not self.allowed(action):
            return

        self.command(action, None)

    def command(self, action, params):
        def finished(proxy, result):
            try:
                proxy.call_finish(result)
                if action == 'SetPosition':
                    self.sync_position()
            except GLib.Error:
                self.error(tr('O reprodutor não aceitou o comando.'))

        self.proxy.call(action, params, Gio.DBusCallFlags.NO_AUTO_START, 2000, None, finished)


class Players:
    def __init__(self, notify, error):
        self.notify, self.error = notify, error
        self.players, self.opening = {}, {}
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.watch = self.bus.signal_subscribe(
            DBUS, DBUS, 'NameOwnerChanged', BUS_PATH, PREFIX[:-1],
            Gio.DBusSignalFlags.MATCH_ARG0_NAMESPACE, self.owner_changed)
        self.bus.call(DBUS, BUS_PATH, DBUS, 'ListNames', None, GLib.VariantType.new('(as)'),
                      Gio.DBusCallFlags.NONE, 2000, None, self.listed)

    def listed(self, bus, result):
        try:
            names = bus.call_finish(result).unpack()[0]
        except GLib.Error:
            return
        if self.watch:
            for name in names:
                if name.startswith(PREFIX):
                    self.add(name)

    def owner_changed(self, bus, sender, path, interface, signal, args):
        name, old, new = args.unpack()
        if not name.startswith(PREFIX):
            return
        if old:
            self.opening.pop(name, None)
            previous = self.players.pop(name, None)
            if previous:
                previous.close()
                self.notify()
        if new:
            self.add(name)

    def add(self, name):
        if name in self.opening or name in self.players:
            return
        token = self.opening[name] = object()

        def ready(obj, result):
            current = self.opening.get(name) is token
            if current:
                self.opening.pop(name)
            try:
                proxy = Gio.DBusProxy.new_finish(result)
            except GLib.Error:
                return
            if current and proxy.get_name_owner():
                self.players[name] = Player(proxy, self.notify, self.error)
                self.notify()

        Gio.DBusProxy.new(self.bus, Gio.DBusProxyFlags.DO_NOT_AUTO_START, None, name,
                          PATH, PLAYER, None, ready)

    def close(self):
        self.bus.signal_unsubscribe(self.watch)
        self.watch = None
        self.opening.clear()
        for player in self.players.values():
            player.close()
        self.players.clear()
