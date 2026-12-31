"""The sound server of the session, over libpulse on the GLib main loop. No GTK here.

PulseAudio and pipewire-pulse speak the same protocol. Everything is told by the server: there
is no thread and nothing is asked on a timer. The one timer waits a moment, once, before a new
connection.
"""
import ctypes as C
import functools
import os
import sys
import traceback
from collections import namedtuple

from gi.repository import Gio, GLib

from .i18n import tr

Device = namedtuple('Device', 'name title level muted current')

STEP = 5  # points of one notch of the wheel
RETRY = 500  # ms from a lost server to the next connection
NORM = 0x10000  # PA_VOLUME_NORM: 100 %
INVALID = 0xFFFFFFFF  # PA_INVALID_INDEX
CHANNELS = 32  # PA_CHANNELS_MAX
NOAUTOSPAWN, NOFAIL = 1, 2
READY, FAILED, TERMINATED = 4, 5, 6
SINK, SOURCE, SERVER = 0x1, 0x2, 0x80
KINDS = {'output': 'sink', 'input': 'source'}  # ours and theirs


class SampleSpec(C.Structure):
    _fields_ = [('format', C.c_int), ('rate', C.c_uint32), ('channels', C.c_uint8)]


class ChannelMap(C.Structure):
    _fields_ = [('channels', C.c_uint8), ('map', C.c_int * CHANNELS)]


class CVolume(C.Structure):
    _fields_ = [('channels', C.c_uint8), ('values', C.c_uint32 * CHANNELS)]


# Of the two structures of a device only the first fields are declared: the library owns them,
# and new ones are only ever added at the end.
FIRST = [('name', C.c_char_p), ('index', C.c_uint32), ('description', C.c_char_p),
         ('sample_spec', SampleSpec), ('channel_map', ChannelMap), ('owner_module', C.c_uint32),
         ('volume', CVolume), ('mute', C.c_int)]


class SinkInfo(C.Structure):
    _fields_ = FIRST


class SourceInfo(C.Structure):
    _fields_ = FIRST + [('monitor_of_sink', C.c_uint32)]


class ServerInfo(C.Structure):
    _fields_ = [('user_name', C.c_char_p), ('host_name', C.c_char_p),
                ('server_version', C.c_char_p), ('server_name', C.c_char_p),
                ('sample_spec', SampleSpec), ('default_sink_name', C.c_char_p),
                ('default_source_name', C.c_char_p)]


POINTER, TEXT, NUMBER = C.c_void_p, C.c_char_p, C.c_int
STATE = C.CFUNCTYPE(None, POINTER, POINTER)
EVENT = C.CFUNCTYPE(None, POINTER, C.c_uint32, C.c_uint32, POINTER)
SUCCESS = C.CFUNCTYPE(None, POINTER, NUMBER, POINTER)
SERVER_INFO = C.CFUNCTYPE(None, POINTER, C.POINTER(ServerInfo), POINTER)
SINK_INFO = C.CFUNCTYPE(None, POINTER, C.POINTER(SinkInfo), NUMBER, POINTER)
SOURCE_INFO = C.CFUNCTYPE(None, POINTER, C.POINTER(SourceInfo), NUMBER, POINTER)

# name: (result, arguments)
PULSE = {
    'context_new': (POINTER, (POINTER, TEXT)),
    'context_connect': (NUMBER, (POINTER, TEXT, NUMBER, POINTER)),
    'context_disconnect': (None, (POINTER,)),
    'context_unref': (None, (POINTER,)),
    'context_get_state': (NUMBER, (POINTER,)),
    'context_set_state_callback': (None, (POINTER, STATE, POINTER)),
    'context_set_subscribe_callback': (None, (POINTER, EVENT, POINTER)),
    'context_subscribe': (POINTER, (POINTER, NUMBER, SUCCESS, POINTER)),
    'context_get_server_info': (POINTER, (POINTER, SERVER_INFO, POINTER)),
    'context_get_sink_info_list': (POINTER, (POINTER, SINK_INFO, POINTER)),
    'context_get_source_info_list': (POINTER, (POINTER, SOURCE_INFO, POINTER)),
    'context_set_default_sink': (POINTER, (POINTER, TEXT, SUCCESS, POINTER)),
    'context_set_default_source': (POINTER, (POINTER, TEXT, SUCCESS, POINTER)),
    'operation_unref': (None, (POINTER,)),
    'cvolume_max': (C.c_uint32, (C.POINTER(CVolume),)),
    'cvolume_scale': (POINTER, (C.POINTER(CVolume), C.c_uint32)),
}
for kind in KINDS.values():
    PULSE['context_set_%s_volume_by_name' % kind] = (
        POINTER, (POINTER, TEXT, C.POINTER(CVolume), SUCCESS, POINTER))
    PULSE['context_set_%s_mute_by_name' % kind] = (
        POINTER, (POINTER, TEXT, NUMBER, SUCCESS, POINTER))
LOOP = {
    'glib_mainloop_new': (POINTER, (POINTER,)),
    'glib_mainloop_get_api': (POINTER, (POINTER,)),
    'glib_mainloop_free': (None, (POINTER,)),
}


class Library:
    """The functions of one shared library, typed, without their pa_ prefix."""
    def __init__(self, file, functions):
        library = C.CDLL(file)
        for name, (result, arguments) in functions.items():
            function = getattr(library, 'pa_' + name)
            function.restype, function.argtypes = result, arguments
            setattr(self, name, function)


@functools.lru_cache(maxsize=None)
def libraries():
    """Loaded when the first tile asks, never on import."""
    return (Library('libpulse.so.0', PULSE),
            Library('libpulse-mainloop-glib.so.0', LOOP))


def offered():
    try:
        libraries()
    except (OSError, AttributeError):
        return False
    return True


def to_percent(volume):
    return (volume * 100 + NORM // 2) // NORM


def to_volume(percent):
    return (percent * NORM + 50) // 100


def limit(current, wanted):
    """Never above 100, unless it was set higher elsewhere: then it only goes down."""
    return max(0, min(wanted, max(100, current)))


def turned(level, direction):
    """The level after one notch of the wheel, up (1) or down (-1)."""
    if direction > 0:
        return level if level >= 100 else min(100, level + STEP)
    return max(0, level - STEP)


def socket_path(environ):
    """The file whose arrival tells that a server is back, if the server is a local one."""
    server = environ.get('PULSE_SERVER', '').split()
    if server:
        address = server[0].split('}')[-1]
        address = address[5:] if address.startswith('unix:') else address
        return address if address.startswith('/') else None
    runtime = environ.get('PULSE_RUNTIME_PATH')
    if not runtime and environ.get('XDG_RUNTIME_DIR'):
        runtime = os.path.join(environ['XDG_RUNTIME_DIR'], 'pulse')
    return os.path.join(runtime, 'native') if runtime else None


def text(raw):
    return (raw or b'').decode('utf8', 'replace')


class Sound:
    """The devices of the server and what can be done to them; notify() follows every change.

    A server that is not there yet, or that goes away, is waited for without polling: by
    libpulse itself where it can (NOFAIL, on the session bus), else by watching its socket.
    """
    def __init__(self, notify):
        self.notify = notify
        self.pa, self.ml = libraries()
        self.ready, self.outputs, self.inputs = False, [], []
        self.context = self.timer = self.monitor = None
        self.closed, self.depth, self.token = False, 0, 0
        self.forget()
        # Kept here for as long as the library may call them.
        self.on_state = self.callback(STATE, self.state_changed)
        self.on_event = self.callback(EVENT, self.event)
        self.on_server = self.callback(SERVER_INFO, self.server_read)
        self.on_sink = self.callback(SINK_INFO, self.sink_read)
        self.on_source = self.callback(SOURCE_INFO, self.source_read)
        self.on_sent = self.callback(SUCCESS, self.sent)
        self.loop = self.ml.glib_mainloop_new(None)
        self.connect()

    def callback(self, kind, method):
        """An exception must not cross into C, nor vanish."""
        def run(*args):
            self.depth += 1
            try:
                if not self.closed:
                    method(*args)
            except Exception:
                traceback.print_exc()
            finally:
                self.depth -= 1
        return kind(run)

    def forget(self):
        """What belongs to one connection."""
        self.reading = self.again = self.was_ready = self.failed = False
        self.default, self.found = {}, {}
        self.volumes = {}  # the last one heard in each device: it has the balance
        self.flying = {}  # (kind, name): (token, percent) of the request on its way
        self.queued = {}  # (kind, name): the percent to send after it

    def connect(self):
        self.drop()
        self.forget()
        api = self.ml.glib_mainloop_get_api(self.loop)
        self.context = self.pa.context_new(api, b'Arara Dock')
        self.pa.context_set_state_callback(self.context, self.on_state, None)
        if self.pa.context_connect(self.context, None, NOAUTOSPAWN | NOFAIL, None) < 0:
            self.lost()

    def drop(self):
        if self.context:
            self.pa.context_set_state_callback(self.context, STATE(), None)
            self.pa.context_set_subscribe_callback(self.context, EVENT(), None)
            self.pa.context_disconnect(self.context)  # Cancels what is pending.
            self.pa.context_unref(self.context)
            self.context = None

    def state_changed(self, context, _):
        state = self.pa.context_get_state(context)
        if state == READY:
            self.was_ready = True
            self.pa.context_set_subscribe_callback(context, self.on_event, None)
            self.ask(self.pa.context_subscribe(context, SINK | SOURCE | SERVER, SUCCESS(), None))
            self.read()
        elif state in (FAILED, TERMINATED):
            self.lost()

    def lost(self):
        """The dead context is only let go when the next one is made, outside its callback."""
        if self.failed:
            return
        self.failed = True
        self.reading = False
        self.flying.clear()
        self.queued.clear()
        if self.was_ready:
            self.later()
        else:
            self.watch()  # Trying again on a timer would be polling.
        self.publish(False, [], [])

    def later(self):
        if self.timer is None:
            self.timer = GLib.timeout_add(RETRY, self.retry)

    def retry(self):
        self.timer = None
        self.unwatch()
        self.connect()
        return False

    def wake(self):
        """Somebody wants it now. One on another machine has no socket to watch: ask again."""
        if self.failed and self.timer is None:
            self.retry()

    def watch(self):
        path = socket_path(os.environ)
        if path and not self.monitor:
            try:
                self.monitor = Gio.File.new_for_path(path).monitor_file(
                    Gio.FileMonitorFlags.NONE, None)
            except GLib.Error as error:
                print(error.message, file=sys.stderr)
                return
            self.monitor.connect('changed', self.appeared)

    def unwatch(self):
        if self.monitor:
            self.monitor.cancel()
            self.monitor = None

    def appeared(self, monitor, file, other, event):
        if not self.closed and event == Gio.FileMonitorEvent.CREATED:
            self.later()  # The socket exists a moment before anybody listens on it.

    def ask(self, operation):
        """We never wait on an operation: only its callback matters."""
        if operation:
            self.pa.operation_unref(operation)
        return bool(operation)

    def event(self, *_):
        self.read()

    def read(self):
        """One reading at a time, and one more if something happened meanwhile."""
        if self.reading:
            self.again = True
            return
        self.again = False
        self.found = {'output': [], 'input': []}
        self.reading = self.ask(
            self.pa.context_get_server_info(self.context, self.on_server, None))

    def server_read(self, context, info, _):
        if not info:
            self.reading = False
            return
        self.default = {'output': text(info.contents.default_sink_name),
                        'input': text(info.contents.default_source_name)}
        self.reading = self.ask(
            self.pa.context_get_sink_info_list(context, self.on_sink, None))

    def sink_read(self, context, info, eol, _):
        if eol:
            self.reading = self.ask(
                self.pa.context_get_source_info_list(context, self.on_source, None))
        else:
            self.collect('output', info.contents)

    def source_read(self, context, info, eol, _):
        if not eol:
            if info.contents.monitor_of_sink == INVALID:  # A monitor is no microphone.
                self.collect('input', info.contents)
            return
        self.reading = False
        self.publish(True, self.found['output'], self.found['input'])
        if self.again:
            self.read()

    def collect(self, kind, info):
        name = text(info.name)
        key = kind, name
        volume = CVolume.from_buffer_copy(info.volume)
        level = to_percent(self.pa.cvolume_max(C.byref(volume)))
        kept = self.volumes.get(key)
        # A silent device has lost its balance: keep the one it had.
        if key not in self.flying and (level or not kept or kept.channels != volume.channels):
            self.volumes[key] = volume
        if key in self.flying:  # What we are setting is newer than what was read.
            level = self.queued.get(key, self.flying[key][1])
        self.found[kind].append(Device(name, text(info.description) or name, level,
                                       bool(info.mute), name == self.default.get(kind)))

    def publish(self, ready, outputs, inputs):
        if (ready, outputs, inputs) != (self.ready, self.outputs, self.inputs):
            self.ready, self.outputs, self.inputs = ready, list(outputs), list(inputs)
            self.notify()

    def devices(self, kind):
        return self.outputs if kind == 'output' else self.inputs

    def find(self, kind, name):
        return next((device for device in self.devices(kind) if device.name == name), None)

    def current(self, kind):
        """The default device. The default source may be a monitor: then the first microphone."""
        devices = self.devices(kind)
        return next((device for device in devices if device.current),
                    devices[0] if devices else None)

    def assume(self, kind, name, **changes):
        """Shown at once; the server confirms it afterwards."""
        lists = {'output': self.outputs, 'input': self.inputs}
        lists[kind] = [device._replace(**changes) if device.name == name else device
                       for device in lists[kind]]
        self.publish(self.ready, lists['output'], lists['input'])

    def set_level(self, kind, name, percent):
        """One request at a time per device: of those that come meanwhile only the last goes."""
        device = self.find(kind, name)
        if not self.ready or not device:
            return
        key = kind, name
        self.queued[key] = limit(device.level, percent)
        wanted = self.queued[key]
        if key not in self.flying:
            self.send(key)
        self.assume(kind, name, level=wanted)

    def send(self, key):
        kind, name = key
        percent = self.queued.pop(key)
        volume = CVolume.from_buffer_copy(self.volumes[key])
        self.pa.cvolume_scale(C.byref(volume), to_volume(percent))
        if percent:
            self.volumes[key] = volume
        self.token += 1
        self.flying[key] = self.token, percent
        setter = getattr(self.pa, 'context_set_%s_volume_by_name' % KINDS[kind])
        if not self.ask(setter(self.context, name.encode(), C.byref(volume),
                               self.on_sent, self.token)):
            del self.flying[key]

    def set_muted(self, kind, name, muted):
        if not self.ready or not self.find(kind, name):
            return
        setter = getattr(self.pa, 'context_set_%s_mute_by_name' % KINDS[kind])
        self.ask(setter(self.context, name.encode(), muted, self.on_sent, None))
        self.assume(kind, name, muted=bool(muted))

    def set_current(self, kind, name):
        """The server itself moves what is playing to the new default device."""
        if self.ready and self.find(kind, name):
            setter = getattr(self.pa, 'context_set_default_%s' % KINDS[kind])
            self.ask(setter(self.context, name.encode(), self.on_sent, None))

    def sent(self, context, success, token):
        key = next((key for key, (mine, _) in self.flying.items() if mine == token), None)
        if key:
            del self.flying[key]
        if not success:
            print(tr('O servidor de som recusou a mudança.'), file=sys.stderr)
        if key in self.queued:
            self.send(key)
        elif not success:
            self.read()  # What we assumed is not so.

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
        self.unwatch()
        self.drop()
        loop, free = self.loop, self.ml.glib_mainloop_free
        if self.depth:  # Not from under the feet of the dispatch that is running.
            GLib.idle_add(lambda: free(loop) and False)
        else:
            free(loop)
