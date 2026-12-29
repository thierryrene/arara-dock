"""Opens the applications grid of GNOME Shell. Nothing here runs until a click.

There are three ways, tried in this order, because none of them works everywhere:

1. ShowApplications. It is the call made for this, and GNOME Shell 3.36 to 40 take it from
   anyone. From 41 on only a few programs of GNOME itself are let in, and we get AccessDenied.
2. The shortcut the user has for the grid, pressed through XTest: see xkeys.py. It is a toggle and
   gives no answer, so it is only sent once the shell has clearly refused the first way.
3. OverviewActive, which any program may still set. It shows the overview, one step short of the
   grid, and is there for when the shortcut is off or cannot be sent.

GNOME Shell may accept a call and still show nothing, for instance while another program holds
the keyboard. So what counts as success is that it then says the overview is open.
"""
import traceback

from gi.repository import Gio, GLib

NAME = INTERFACE = 'org.gnome.Shell'
PATH = '/org/gnome/Shell'
PROPERTIES = 'org.freedesktop.DBus.Properties'
SHORTCUTS, SHORTCUT = 'org.gnome.shell.keybindings', 'toggle-application-view'
PATIENCE = 5000  # ms for each answer: the first opening after the login is slow
STEP, LOOKS = 200, 6  # ms between looks at the overview, and how many: one second in all

# How a click ended.
GRID, OVERVIEW = 'grid', 'overview'  # it worked, the second one step short of the grid
ABSENT, LATE, CLOSED = 'absent', 'late', 'closed'  # not now; the next click may do better
REFUSED, FOREIGN = 'refused', 'foreign'  # not in this session
LASTING = REFUSED, FOREIGN


def offered(environment):
    """Is this the desktop of GNOME Shell? One that does not say what it is gets the benefit.

    Flashback and Budgie call themselves GNOME as well, and have no grid.
    """
    names = set(filter(None, (environment.get('XDG_CURRENT_DESKTOP') or '').split(':')))
    return not names or 'GNOME' in names and not names & {'GNOME-Flashback', 'Budgie'}


def reason(error):
    """What a failed call means: 'denied', 'missing', ABSENT, LATE or 'other'."""
    codes, plain = Gio.DBusError, Gio.IOErrorEnum
    for meaning, quark, known in (
            ('denied', codes.quark(), (codes.ACCESS_DENIED, codes.AUTH_FAILED)),
            ('missing', codes.quark(), (codes.UNKNOWN_METHOD, codes.UNKNOWN_OBJECT,
                                        codes.UNKNOWN_INTERFACE, codes.UNKNOWN_PROPERTY,
                                        codes.PROPERTY_READ_ONLY,
                                        codes.INVALID_ARGS)),  # What GDBus says of properties.
            (ABSENT, codes.quark(), (codes.SERVICE_UNKNOWN, codes.NAME_HAS_NO_OWNER,
                                     codes.NO_REPLY, codes.DISCONNECTED)),
            (LATE, codes.quark(), (codes.TIMEOUT, codes.TIMED_OUT)),
            (LATE, Gio.io_error_quark(), (plain.TIMED_OUT,)),
            (ABSENT, Gio.io_error_quark(), (plain.CLOSED,))):
        if any(error.matches(quark, code) for code in known):
            return meaning
    return 'other'


def shortcut():
    """What the user has for "show all applications", as written in the settings; maybe nothing."""
    source = Gio.SettingsSchemaSource.get_default()
    schema = source and source.lookup(SHORTCUTS, True)  # A missing one would end the process.
    if not schema or not schema.has_key(SHORTCUT):
        return []
    return Gio.Settings.new(SHORTCUTS).get_strv(SHORTCUT)


def press():
    from .xkeys import press
    return press(shortcut())


def session(then):
    """then(the session bus), or then(None)."""
    def connected(_, result):
        try:
            bus = Gio.bus_get_finish(result)
        except GLib.Error:
            bus = None
        then(bus)

    Gio.bus_get(Gio.BusType.SESSION, None, connected)


class Opener:
    """done(outcome) is called once for each click that was taken, unless closed before."""
    def __init__(self, done, press=press, connect=session, wait=GLib.timeout_add):
        self.done, self.press, self.connect, self.wait = done, press, connect, wait
        self.pending = self.closed = False
        self.bus = None

    def open(self):
        if self.pending or self.closed:  # A second shortcut would close the grid again.
            return
        self.pending = True
        self.forced = False
        self.connect(self.connected)

    def close(self):
        self.closed = True

    def finish(self, outcome):
        self.pending, self.bus = False, None
        self.done(outcome)

    def call(self, interface, method, arguments, then, reply='()'):
        """then(value, None), or then(None, reason). An answer of another shape is a failure."""
        def answered(bus, result):
            value = failure = None
            try:
                value = bus.call_finish(result).unpack()
            except GLib.Error as error:
                failure = reason(error)
            if not self.closed:
                then(value, failure)

        # Without the flag, a click could start a GNOME Shell on another desktop.
        self.bus.call(NAME, PATH, interface, method, arguments, GLib.VariantType(reply),
                      Gio.DBusCallFlags.NO_AUTO_START, PATIENCE, None, answered)

    def connected(self, bus):
        if self.closed:
            return
        if not bus:
            self.finish(ABSENT)
            return
        self.bus = bus
        self.call(PROPERTIES, 'GetAll', GLib.Variant('(s)', (INTERFACE,)), self.known, '(a{sv})')

    def known(self, value, failure):
        """Who answers to the name, and what it shows already."""
        if failure:
            self.finish({'missing': FOREIGN, 'denied': REFUSED, 'other': CLOSED}
                        .get(failure, failure))
        elif not value[0].get('ShellVersion'):  # Others take this name, and leave it empty.
            self.finish(FOREIGN)
        else:
            self.showing = value[0].get('OverviewActive') is True
            self.call(INTERFACE, 'ShowApplications', None, self.asked)

    def asked(self, _, failure):
        if failure not in ('denied', 'missing'):
            # Even a late or a strange answer may come from a shell that is opening the grid, and
            # the shortcut would then close it.
            self.look(GRID)
        elif not self.showing and self.sent():
            self.look(GRID)
        else:  # What it shows may be closing just now, and would only be toggled by the shortcut.
            self.force()

    def sent(self):
        """Did the shortcut leave? If that broke, the overview can still be opened."""
        try:
            return self.press()
        except Exception:
            traceback.print_exc()
            return False

    def look(self, outcome, times=LOOKS):
        """Did the overview open? It may take a moment."""
        def seen(value, failure):
            if failure:
                self.finish(failure if failure in (ABSENT, LATE) else CLOSED)
            elif value[0] is True:
                self.finish(outcome)
            elif times > 1:
                self.wait(STEP, again)
            elif self.forced:
                self.finish(CLOSED)
            else:
                self.force()

        def again():
            if not self.closed:
                self.look(outcome, times - 1)
            return False

        self.call(PROPERTIES, 'Get', GLib.Variant('(ss)', (INTERFACE, 'OverviewActive')), seen, '(v)')

    def force(self):
        """Harmless if the shell was only slow: showing what is shown changes nothing."""
        def set_(_, failure):
            if failure in ('denied', 'missing'):
                self.finish(REFUSED)
            elif failure:
                self.finish(failure if failure in (ABSENT, LATE) else CLOSED)
            else:
                self.look(OVERVIEW)

        self.forced = True
        self.call(PROPERTIES, 'Set', GLib.Variant(
            '(ssv)', (INTERFACE, 'OverviewActive', GLib.Variant('b', True))), set_)
