"""Component tests of the volume tile, with a sound server of its own.

The server is private: started with -n on a socket in a temporary folder and stopped at the end.
No test ever reaches the server of the session.
"""
import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

from araradock.sound import Sound, offered
from araradock.widgets import Gdk, GLib
from .render import capture


def wait(ms):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


class Server:
    """pulseaudio with invented devices; the environment points every client to it."""
    def __init__(self, folder, announced=True):
        self.socket = os.path.join(folder, 'native')
        self.env = dict(PULSE_RUNTIME_PATH=folder, PULSE_STATE_PATH=os.path.join(folder, 'state'))
        if announced:
            self.env['PULSE_SERVER'] = 'unix:' + self.socket
        self.process, self.players = None, []

    def start(self):
        self.process = subprocess.Popen(
            ['pulseaudio', '-n', '--daemonize=no', '--use-pid-file=no', '--exit-idle-time=-1',
             '--disable-shm=yes',
             '--load=module-null-sink sink_name=desk '
             'sink_properties=device.description="Caixas\\ da\\ mesa"',
             '--load=module-null-sink sink_name=phones '
             'sink_properties=device.description="Fone\\ sem\\ fio"',
             '--load=module-null-source source_name=mic description="Microfone de mesa"',
             '--load=module-native-protocol-unix auth-anonymous=1 socket=' + self.socket],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ctl(self, *words):
        return subprocess.run(['pactl', '-s', 'unix:' + self.socket, *words], check=True,
                              stdout=subprocess.PIPE, universal_newlines=True, timeout=5).stdout

    def play(self):
        with open('/dev/zero', 'rb') as zero:
            self.players.append(subprocess.Popen(
                ['pacat', '-p', '-s', 'unix:' + self.socket], stdin=zero,
                stderr=subprocess.DEVNULL))

    def stop(self):
        for process in [*self.players, self.process]:
            if process:
                process.terminate()
                process.wait(5)
        self.players, self.process = [], None


class SoundTiles:
    """Mixed into Components, which provides the dock and the helpers."""

    def sound_server(self, start=True, announced=True):
        if not (shutil.which('pulseaudio') and shutil.which('pactl') and offered()):
            self.skipTest('needs pulseaudio, pactl and libpulse')
        folder = tempfile.mkdtemp(prefix='sound-')
        self.addCleanup(shutil.rmtree, folder, True)
        server = Server(folder, announced)
        env = patch.dict(os.environ, server.env)
        env.start()
        self.addCleanup(env.stop)
        if not announced:
            os.environ.pop('PULSE_SERVER', None)
        self.addCleanup(server.stop)
        if start:
            server.start()
            self.eventually(lambda: os.path.exists(server.socket))
        return server

    def eventually(self, true, what=''):
        for _ in range(250):
            if true():
                return
            wait(20)
        self.fail('never happened ' + what)

    @contextmanager
    def listening(self):
        heard = []
        sound = Sound(lambda: heard.append(1))
        try:
            yield sound, heard
        finally:
            sound.close()

    def level_of(self, sound, kind, name):
        device = sound.find(kind, name)
        return device and device.level

    def sound_tile(self, **prefs):
        self.dock.saved = dict(self.prefs, pins=[], volume=True, animations=False, **prefs)
        self.dock.build()
        return self.dock.widgets['volume']

    def test_sound_reads_and_sets(self):
        server = self.sound_server()
        with self.listening() as (sound, _):
            self.eventually(lambda: sound.ready)
            self.assertEqual([(d.name, d.title, d.current) for d in sound.outputs],
                             [('desk', 'Caixas da mesa', True), ('phones', 'Fone sem fio', False)])
            self.assertEqual([d.name for d in sound.inputs], ['mic'])  # No monitors.
            server.ctl('set-sink-volume', 'desk', '40%', '20%')
            self.eventually(lambda: self.level_of(sound, 'output', 'desk') == 40)

            def channels():
                row = server.ctl('list', 'sinks').split('Name: desk')[1].split('Volume:')[1]
                return [int(word[:-1]) for word in row.split('\n')[0].split() if word[-1] == '%']

            sound.set_level('output', 'desk', 80)
            self.eventually(lambda: channels() == [80, 40], 'balance')
            sound.set_level('output', 'desk', 0)
            self.eventually(lambda: channels() == [0, 0], 'silence')
            wait(200)
            sound.set_level('output', 'desk', 60)
            self.eventually(lambda: channels() == [60, 30], 'balance after silence')

            sent, send = [], sound.send
            with patch.object(sound, 'send', lambda key: (sent.append(key), send(key))):
                for percent in range(61, 91):
                    sound.set_level('output', 'desk', percent)
                    self.assertEqual(self.level_of(sound, 'output', 'desk'), percent)
                self.eventually(lambda: channels()[0] == 90, 'the last of a burst')
            self.assertEqual(len(sent), 2)

            for kind, name, listing in (('output', 'desk', 'sinks'), ('input', 'mic', 'sources')):
                sound.set_muted(kind, name, True)
                self.eventually(lambda: 'Mute: yes' in server.ctl('list', listing))
                sound.set_muted(kind, name, False)
                self.eventually(lambda: 'Mute: yes' not in server.ctl('list', listing))
            sound.set_level('input', 'mic', 30)
            self.eventually(lambda: '30%' in server.ctl('list', 'sources'))

    def test_sound_output_change_takes_what_plays(self):
        server = self.sound_server()

        def playing_on():
            rows = server.ctl('list', 'short', 'sink-inputs').split('\n')
            return [row.split('\t')[1] for row in rows if row]

        def index(name):
            rows = server.ctl('list', 'short', 'sinks').split('\n')
            return next(row.split('\t')[0] for row in rows if row and row.split('\t')[1] == name)

        with self.listening() as (sound, _):
            self.eventually(lambda: sound.ready)
            server.play()
            self.eventually(lambda: playing_on() == [index('desk')])
            sound.set_current('output', 'phones')
            self.eventually(lambda: sound.current('output').name == 'phones')
            self.eventually(lambda: playing_on() == [index('phones')], 'the stream follows')

    def test_sound_devices_come_and_go(self):
        server = self.sound_server()
        with self.listening() as (sound, _):
            self.eventually(lambda: sound.ready)
            module = server.ctl('load-module', 'module-null-sink', 'sink_name=tv').strip()
            self.eventually(lambda: sound.find('output', 'tv'))
            server.ctl('unload-module', module)
            self.eventually(lambda: not sound.find('output', 'tv'))
            sound.set_level('output', 'tv', 50)  # Gone: nothing to do.
            self.assertTrue(sound.ready)

    def server_comes_and_goes(self, announced):
        server = self.sound_server(start=False, announced=announced)
        with self.listening() as (sound, _):
            wait(300)
            self.assertFalse(sound.ready)
            self.assertIsNone(sound.timer)  # Waiting costs nothing.
            server.start()
            self.eventually(lambda: sound.ready, 'found the late server')
            server.stop()
            self.eventually(lambda: not sound.ready)
            self.assertEqual((sound.outputs, sound.inputs), ([], []))
            wait(1500)
            self.assertIsNone(sound.timer)  # One new connection, and then it only listens.
            server.start()
            self.eventually(lambda: sound.ready and len(sound.outputs) == 2, 'back')

    def test_sound_server_on_a_socket_comes_and_goes(self):
        self.server_comes_and_goes(announced=True)

    def test_sound_default_server_comes_and_goes(self):
        self.server_comes_and_goes(announced=False)

    def test_sound_close_with_requests_pending(self):
        self.sound_server()
        with self.listening() as (sound, heard):
            self.eventually(lambda: sound.ready)
            sound.set_level('output', 'desk', 20)
            sound.set_level('output', 'desk', 30)
            sound.read()
            count = len(heard)
            sound.close()
            wait(300)
            self.assertEqual(len(heard), count)
        heard = []
        closing = Sound(lambda: (heard.append(1), closing.close()))  # From inside a callback.
        self.eventually(lambda: heard)
        wait(300)
        self.assertEqual(len(heard), 1)

    def test_sound_at_rest_nothing_runs(self):
        self.sound_server()
        calls, make = [], Sound.callback

        def counted(sound, kind, method):
            return make(sound, kind, lambda *args: (calls.append(method.__name__), method(*args)))

        with patch.object(Sound, 'callback', counted):
            tile = self.sound_tile()
        self.eventually(lambda: tile.sound.ready)
        wait(1000)
        self.assertTrue(calls)
        del calls[:]
        wait(5000)
        self.assertEqual(calls, [])
        self.assertEqual((tile.sound.timer, tile.sound.monitor), (None, None))

    def test_sound_tile_without_a_server(self):
        self.sound_server(start=False)
        tile = self.sound_tile()
        wait(100)
        self.assertEqual(tile.get_tooltip_text(), 'Som indisponível')
        self.assertFalse(tile.scrolled(tile, SimpleNamespace(direction=Gdk.ScrollDirection.UP)))
        tile.toggle('output')
        tile.clicked()
        self.assertEqual(tile.pop.sliders, {})
        tile.clicked()
        self.assertIsNone(tile.pop)

    def test_sound_click_asks_again_where_nothing_can_be_watched(self):
        server = self.sound_server(start=False)
        with patch('araradock.sound.socket_path', return_value=None):  # As one on another machine.
            tile = self.sound_tile()
            wait(300)
            server.start()
            self.eventually(lambda: os.path.exists(server.socket))
            wait(300)
            self.assertEqual((tile.sound.ready, tile.sound.timer), (False, None))
            tile.clicked()
            self.eventually(lambda: tile.sound.ready and 'output' in tile.pop.sliders)

    def test_sound_tile_wheel_and_buttons(self):
        server = self.sound_server()
        server.ctl('set-sink-volume', 'desk', '45%')
        tile = self.sound_tile()
        self.eventually(lambda: tile.get_tooltip_text() == 'Volume: 45%')
        self.assertEqual(tile.get_accessible().get_name(), 'Volume: 45%')
        self.assertTrue(tile.get_events() & Gdk.EventMask.SCROLL_MASK)
        wait(200)
        capture(self.dock, 'sound-bar')

        def wheel(direction):
            tile.scrolled(tile, SimpleNamespace(direction=direction))

        with patch.object(tile.image, 'queue_draw') as painted:
            wheel(Gdk.ScrollDirection.UP)
            self.assertEqual(tile.get_tooltip_text(), 'Volume: 50%')
            painted.assert_not_called()  # As many waves as before.
        for _ in range(15):
            wheel(Gdk.ScrollDirection.UP)
        self.eventually(lambda: '100%' in server.ctl('list', 'sinks'))
        self.assertEqual(tile.get_tooltip_text(), 'Volume: 100%')

        middle = SimpleNamespace(button=2, type=Gdk.EventType.BUTTON_PRESS)
        self.assertTrue(tile.pressed(tile, middle))
        self.assertEqual(tile.get_tooltip_text(), 'Sem som')
        wait(200)
        capture(self.dock, 'sound-bar-muted')
        wheel(Gdk.ScrollDirection.UP)
        self.assertEqual(tile.get_tooltip_text(), 'Volume: 100%')
        self.eventually(lambda: 'Mute: yes' not in server.ctl('list', 'sinks'))

        server.ctl('set-sink-volume', 'desk', '130%')
        self.eventually(lambda: tile.get_tooltip_text() == 'Volume: 130%')
        wheel(Gdk.ScrollDirection.UP)
        self.assertEqual(tile.get_tooltip_text(), 'Volume: 130%')
        wheel(Gdk.ScrollDirection.DOWN)
        self.assertEqual(tile.get_tooltip_text(), 'Volume: 125%')

        self.eventually(lambda: '125%' in server.ctl('list', 'sinks'))  # Ours arrives first.
        server.ctl('set-sink-volume', 'desk', '60%')
        server.ctl('set-default-source', 'desk.monitor')
        server.ctl('set-source-mute', 'mic', '1')  # Still the microphone that is shown.
        self.eventually(lambda: tile.look == (2, False, True))
        wait(200)
        capture(self.dock, 'sound-bar-microphone')
        sound = tile.sound
        self.dock.saved['volume'] = False
        self.dock.build()
        self.assertTrue(sound.closed)

    def test_sound_panel(self):
        server = self.sound_server()
        server.ctl('set-sink-volume', 'desk', '45%')
        server.ctl('load-module', 'module-null-source', 'source_name=cam',
                   'description="Microfone da câmera"')
        server.ctl('set-default-source', 'mic')
        for theme in ('noite', 'neve'):
            tile = self.sound_tile(theme=theme)
            self.eventually(lambda: tile.sound.ready and len(tile.sound.inputs) == 2)
            tile.clicked()
            wait(300)
            if tile.pop is None:
                tile.clicked()
                wait(300)
            capture(tile.pop, 'sound-panel-' + theme)
            tile.pop.destroy()
        tile.clicked()
        panel = tile.pop
        slider = panel.sliders['output']
        self.assertTrue(slider.scale.is_focus())
        server.ctl('set-sink-volume', 'desk', '70%')
        self.eventually(lambda: slider.level == 70)
        self.assertIs(panel.sliders['output'], slider)  # Followed, not built again.
        slider.mark.clicked()
        self.eventually(lambda: 'Mute: yes' in server.ctl('list', 'sinks'))
        self.assertEqual(slider.mark.get_accessible().get_name(), 'Reativar o som')
        slider.scale.set_value(80)  # As the arrows do: it also unmutes.
        self.eventually(lambda: 'Mute: yes' not in server.ctl('list', 'sinks'))
        self.eventually(lambda: '80%' in server.ctl('list', 'sinks'))
        rows = panel.lists['output'].get_children()
        self.assertEqual([row.check.get_visible() for row in rows], [True, False])
        panel.lists['output'].emit('row-activated', rows[1])
        self.eventually(lambda: [row.check.get_visible() for row in rows] == [False, True])
        self.assertEqual(rows[1].get_accessible().get_name(), 'Fone sem fio (em uso)')
        server.ctl('load-module', 'module-null-sink', 'sink_name=tv')
        self.eventually(lambda: len(panel.lists['output'].get_children()) == 3)
        self.assertIsNot(panel.sliders['output'], slider)
        server.stop()
        self.eventually(lambda: not panel.sliders)
        self.assertEqual(tile.get_tooltip_text(), 'Som indisponível')
        wait(300)
        capture(panel, 'sound-panel-unavailable')
        panel.destroy()
