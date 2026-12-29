"""Counters and progress that applications publish on the session bus (Unity LauncherEntry).

Any process of the session may emit the signal, so every value is checked and the memory it
can take is bounded. Nothing runs between signals: the only timer is the one that delays a
redraw asked for too soon after the previous one.
"""
import math
import sys
import time
from collections import namedtuple
from gi.repository import Gio, GLib
from .core import Matcher, is_pin, normalize
from .i18n import tr

INTERFACE = 'com.canonical.Unity.LauncherEntry'
PREFIX = 'application://'
MAX_APPS = 128
MAX_PER_SENDER = 16  # so that one process cannot keep the others out
INTERVAL = .2  # seconds between two redraws of one launcher

State = namedtuple('State', 'count count_visible progress progress_visible urgent',
                   defaults=(0, False, 0.0, False, False))
# What a tile shows: badge text, progress in percent (or None) and the urgent flag.
Mark = namedtuple('Mark', 'count progress urgent', defaults=('', None, False))


def app_id(uri):
    """Desktop id named by application://name.desktop, or None."""
    if not isinstance(uri, str) or not uri.startswith(PREFIX):
        return None
    name = uri[len(PREFIX):]
    return name if is_pin(name) and 8 < len(name) <= 255 else None


def valid_values(properties):
    """The fields of an Update that are usable; anything else keeps its previous value."""
    found = {}
    for name, value in properties.items():
        if name in ('count-visible', 'progress-visible', 'urgent'):
            if type(value) is bool:
                found[name.replace('-', '_')] = value
        elif name == 'count':
            if type(value) is int and value >= 0:
                found[name] = value
        elif name == 'progress':
            if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1:
                found[name] = float(value)
    return found


def mark(state):
    """None when there is nothing to show."""
    count = ''
    if state.count_visible and state.count:
        count = str(state.count) if state.count <= 99 else '99+'
    progress = int(state.progress * 100) if state.progress_visible else None
    found = Mark(count, progress, state.urgent)
    return None if found == Mark() else found


def asks_again(old, new):
    """Whether an urgent tile got a new request: chats keep the flag up and count one more."""
    if not (old and new and old.urgent and new.urgent and old.count and new.count):
        return False
    was, now = (100 if count == '99+' else int(count) for count in (old.count, new.count))
    return now > was


class Model:
    """Last valid state of each desktop id, and the bus name that published it."""
    def __init__(self):
        self.states = {}  # desktop id -> (sender, State)

    def update(self, sender, uri, properties):
        """Desktop id whose state changed, or None."""
        key, values = app_id(uri), valid_values(properties)
        if not key or not values:
            return None
        owner, state = self.states.get(key, (None, None))
        if owner is None and len(self.states) >= MAX_APPS:
            return None
        if owner != sender:  # Another process: nothing of the previous one carries over.
            if sum(other == sender for other, _ in self.states.values()) >= MAX_PER_SENDER:
                return None
            state = State()
        new = state._replace(**values)
        if new == State():  # Nothing published any more, so it takes no place either.
            return key if self.states.pop(key, None) else None
        self.states[key] = sender, new
        return key if new != state or owner != sender else None

    def forget(self, sender):
        gone = [key for key, (owner, _) in self.states.items() if owner == sender]
        for key in gone:
            del self.states[key]
        return gone

    def senders(self):
        return {owner for owner, _ in self.states.values()}

    def mark(self, key):
        return mark(self.states[key][1]) if key in self.states else None


class Throttle:
    """Deliver a key at once, or later when it was delivered less than INTERVAL ago."""
    def __init__(self, deliver, clock=time.monotonic, later=GLib.timeout_add,
                 cancel=GLib.source_remove):
        self.deliver, self.clock, self.later, self.cancel = deliver, clock, later, cancel
        self.last, self.timers = {}, {}

    def ask(self, key):
        if key in self.timers:  # The pending delivery reads whatever is newest by then.
            return
        wait = self.last.get(key, -INTERVAL) + INTERVAL - self.clock()
        if wait > 0:
            self.timers[key] = self.later(math.ceil(wait * 1000), self.fire, key)
        else:
            self.send(key)

    def fire(self, key):
        del self.timers[key]
        self.send(key)
        return False

    def send(self, key):
        now = self.clock()
        self.last = {k: at for k, at in self.last.items() if now - at < INTERVAL}
        if self.deliver(key):
            self.last[key] = now

    def close(self):
        for timer in self.timers.values():
            self.cancel(timer)
        self.timers.clear()


def place(marks, tiles, installed, catalog, ambiguous=()):
    """{tile key: Mark} for the published ids.

    tiles maps each tile key to its Entry, or None for a window no entry claims. An installed
    id only ever marks its own tile; other ids are matched with the rules used for windows.
    """
    found, exact, pins = {}, {}, None
    for key, value in marks.items():
        if key in tiles:
            exact[key] = value
        elif key not in installed:
            if pins is None:
                pins = Matcher([e for e in tiles.values() if e], ambiguous, loose=True)
            stem = key[:-8]
            tile = pins.match(stem, stem) or catalog.match(stem, stem) or normalize(stem)
            if tile in tiles:
                found[tile] = value
    found.update(exact)  # The exact id wins over a guess for the same tile.
    return found


class LauncherEntries:
    """One subscription for the whole dock; it outlives the launcher list."""
    def __init__(self):
        self.model, self.marks, self.listener = Model(), {}, None
        self.throttle = Throttle(self.publish)
        self.watches = {}  # sender -> NameOwnerChanged subscription
        self.bus = self.subscription = None
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except GLib.Error:
            print(tr('Contadores indisponíveis: sem barramento de sessão.'), file=sys.stderr)
            return
        self.subscription = self.bus.signal_subscribe(
            None, INTERFACE, 'Update', None, None, Gio.DBusSignalFlags.NONE, self.received)

    def close(self):
        self.throttle.close()
        self.listener = None
        for watch in self.watches.values():
            self.bus.signal_unsubscribe(watch)
        self.watches.clear()
        if self.subscription is not None:
            self.bus.signal_unsubscribe(self.subscription)
            self.subscription = None

    def received(self, bus, sender, path, interface, signal, parameters):
        if self.subscription is None or parameters.get_type_string() != '(sa{sv})':
            return
        self.update(sender, *parameters.unpack())
        if sender in self.model.senders():
            self.watch(sender)
        self.unwatch_idle()

    def update(self, sender, uri, properties):
        key = self.model.update(sender, uri, properties)
        if key:
            self.throttle.ask(key)

    def watch(self, sender):
        """Hear only about this name, instead of every name that changes on the bus."""
        if sender in self.watches:
            return
        self.watches[sender] = self.bus.signal_subscribe(
            'org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged',
            '/org/freedesktop/DBus', sender, Gio.DBusSignalFlags.NONE, self.owner_changed)
        # It may have left before the subscription existed (one-shot command line tools).
        self.bus.call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                      'NameHasOwner', GLib.Variant('(s)', (sender,)), GLib.VariantType('(b)'),
                      Gio.DBusCallFlags.NONE, -1, None, self.checked, sender)

    def checked(self, bus, result, sender):
        try:
            present = bus.call_finish(result).unpack()[0]
        except GLib.Error:
            return
        if not present:
            self.forget(sender)

    def owner_changed(self, bus, name, path, interface, signal, parameters):
        sender, _, new = parameters.unpack()
        if not new:
            self.forget(sender)

    def forget(self, sender):
        if self.subscription is None:
            return
        for key in self.model.forget(sender):
            self.throttle.ask(key)
        self.unwatch_idle()

    def unwatch_idle(self):
        for sender in set(self.watches) - self.model.senders():
            self.bus.signal_unsubscribe(self.watches.pop(sender))

    def publish(self, key):
        """Tell the launchers, only when what they show differs."""
        value = self.model.mark(key)
        if value == self.marks.get(key):
            return False
        if value is None:
            del self.marks[key]
        else:
            self.marks[key] = value
        if self.listener:
            self.listener()
        return True
