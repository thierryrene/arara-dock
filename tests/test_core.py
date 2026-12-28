import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from araradock.core import cpu_times, utilization, memory, Monitor, load, save, validate
from araradock.media import choose, Player


class Linux(unittest.TestCase):
    def test_count_steal_not_guest(self):
        self.assertEqual(cpu_times('cpu 10 1 2 40 5 1 1 10 8 1'), (70, 45))

    def test_delta(self):
        self.assertEqual(utilization((100, 80), (200, 120)), 60)
        self.assertEqual(utilization((100, 80), (200, 180)), 0)
        self.assertEqual(utilization((100, 80), (200, 80)), 100)

    def test_unreliable(self):
        for prev in (None, (101, 40), (100, 40), (91, 60), (91, 30)):
            self.assertIsNone(utilization(prev, (100, 50)))

    def test_mem_named_fields(self):
        self.assertEqual(memory('MemFree: 0 kB\nOther: 8 kB\nMemAvailable: 300 kB\n'
                                'MemTotal: 1000 kB\n'), (70, 700, 1000))

    def test_invalid_memory(self):
        for invalid in ('MemTotal: 100 kB', 'MemAvailable: 2 kB\nMemTotal: 0 kB',
                        'MemAvailable: 2 MB\nMemTotal: 20 kB'):
            with self.assertRaises((ValueError, KeyError)):
                memory(invalid)

    def test_rolling_window_and_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            monitor = Monitor(root)
            monitor.sample()
            self.assertIsNone(monitor.ram[-1])
            (root / 'meminfo').write_text('MemAvailable: 30 kB\nMemTotal: 100 kB\n')
            for i in range(65):
                (root / 'stat').write_text(f'cpu {i} 0 0 {i * 3}')
                monitor.sample()
            self.assertEqual(list(monitor.cpu), [25] * 60)
            self.assertEqual(list(monitor.ram), [70] * 60)


class Playback(unittest.TestCase):
    def test_priority(self):
        a = SimpleNamespace(status='Playing', changed=11)
        b = SimpleNamespace(status='Paused', changed=12)
        c = SimpleNamespace(status='Stopped', changed=13)
        self.assertIs(choose([a, b, c]), a)
        self.assertIs(choose([b, c]), b)
        self.assertIsNone(choose([c]))
        b.status = 'Playing'
        self.assertIs(choose([a, b]), b)

    def test_player_capabilities(self):
        player = Player.__new__(Player)
        fields = {'CanControl': True, 'CanPlay': True, 'PlaybackStatus': 'Paused'}
        player.get = fields.get
        self.assertTrue(player.allowed('PlayPause'))
        self.assertFalse(player.allowed('Previous'))
        self.assertFalse(player.allowed('Quit'))
        fields.update(PlaybackStatus='Playing')
        self.assertFalse(player.allowed('PlayPause'))
        fields.update(CanPause=True, CanControl=False)
        self.assertFalse(player.allowed('PlayPause'))

    def test_metadata(self):
        p = Player.__new__(Player)
        p.name = 'Teste'
        p.get = {'Metadata': {'xesam:artist': ['A', 'B'], 'mpris:length': 42000000}}.get
        self.assertEqual(p.track, ('Teste', 'A, B', '', 42))


class Config(unittest.TestCase):
    def test_bad_values(self):
        for opts in ({'theme': 'other'}, {'metrics': 1}, {'size': 22}, {'pins': ['../x.desktop']}):
            with self.assertRaises(ValueError):
                validate(opts)

    def test_permissions_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'dock' / 'settings.json'
            data = load(path)
            self.assertFalse(path.exists())
            data.update(pins=['foo.desktop', 'foo.desktop'], theme='neve')
            save(path, data)
            self.assertEqual(load(path)['pins'], ['foo.desktop'])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):
                save(path, dict(theme='broken'))
            self.assertEqual(load(path)['theme'], 'neve')
