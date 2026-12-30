import re
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from araradock.core import cpu_times, utilization, memory, Monitor, load, save, validate
from araradock.core import TRAFFIC_DAYS, Traffic, add_traffic, traffic_totals
from araradock.core import battery, cpu_temperature, disk_usage, load_average, uptime
from araradock.core import network_counters, network_rate, parse_stat, rank_processes, scan_processes
from araradock.core import DEFAULTS, resolve, reveal_hit, strut_values
from araradock.core import OPTIONS, body_alpha
from araradock.themes import (ACCENTS, BADGE, BLACK, CORE, CORE_TRACK, CURVES, SELECTED, SHIPPED, TRACK,
                             TRACK_ALPHA, WHITE, Library, colour, contrast, curves, faintest,
                             highlights, indicator, ink, middle, mix, plate, progress, spotlight)
from araradock.core import search
from araradock.core import absence, card_columns, fit
from araradock.core import Entry, Matcher, ambiguous_executables, is_pwa, window_group
from araradock.media import choose, Player


MEET = 'kjgfgldnnfoeklkmfkjfagphfepbbdan'
NOTES = 'abcdefghijklmnopabcdefghijklmnop'
MEET_ID = 'chrome-%s-Profile_2.desktop' % MEET
NOTES_ID = 'chrome-%s-Profile_2.desktop' % NOTES
CHROME = Entry('google-chrome.desktop', 'google-chrome', 'Google Chrome', '/usr/bin/google-chrome-stable')
CATALOG = [
    CHROME,
    Entry(MEET_ID, 'crx_' + MEET, 'Meet', '/opt/google/chrome/google-chrome'),
    Entry(NOTES_ID, NOTES_ID[:-8], 'Notes', '/opt/google/chrome/google-chrome'),
    Entry('spotify_spotify.desktop', 'spotify', 'Spotify', 'env'),
    Entry('firefox.desktop', None, 'Firefox', 'firefox'),
    Entry('org.gnome.Nautilus.desktop', None, 'Arquivos', 'nautilus'),
    Entry('org.gnome.Terminal.desktop', None, 'Terminal', 'gnome-terminal'),
    Entry('org.telegram.desktop.desktop', None, 'Telegram', '/usr/bin/flatpak'),
    Entry('libreoffice-writer.desktop', 'libreoffice-writer', 'Writer', 'libreoffice'),
    Entry('libreoffice-calc.desktop', 'libreoffice-calc', 'Calc', 'libreoffice'),
]
# (class, instance) as X11 reports them.
WINDOWS = dict(chrome=('Google-chrome', 'google-chrome'), meet=('Google-chrome', 'crx_' + MEET),
               notes=('Google-chrome', 'crx_' + NOTES), spotify=('Spotify', 'spotify'),
               # Seen in the owner's session: a shortcut from an older Chrome keeps this instance.
               notes_old=('Google-chrome', NOTES_ID[:-8]),
               meet_other=('Google-chrome', 'chrome-%s-Profile_3' % MEET),
               firefox=('Firefox', 'Navigator'),
               nautilus=('Org.gnome.Nautilus', 'org.gnome.Nautilus'),
               terminal=('Gnome-terminal', 'gnome-terminal-server'),
               flatpak=('org.telegram.desktop', 'telegram-desktop'))


class Search(unittest.TestCase):
    def test_accents_and_prefix_order(self):
        catalog = [('Ajustes do Gerenciador de Arquivos', 'files-settings.desktop'),
                   ('Arquivos', 'org.gnome.Nautilus.desktop'),
                   ('Configurações', 'gnome-control-center.desktop')]
        self.assertEqual(search(catalog, 'CONFIGURACOES'), ['gnome-control-center.desktop'])
        self.assertEqual(search(catalog, 'configurações '), ['gnome-control-center.desktop'])
        self.assertEqual(search(catalog, 'arquivos'),
                         ['org.gnome.Nautilus.desktop', 'files-settings.desktop'])
        self.assertEqual(search(catalog, 'nautilus'), ['org.gnome.Nautilus.desktop'])
        self.assertEqual(search(catalog, 'nada'), [])


class Matching(unittest.TestCase):
    def group(self, window, pinned=(), catalog=CATALOG):
        ambiguous = ambiguous_executables(catalog)
        pins = Matcher([e for key in pinned for e in CATALOG if e.id == key], ambiguous, loose=True)
        return window_group(*WINDOWS[window], pins, Matcher(catalog, ambiguous))

    def test_known_apps_pinned_or_not(self):
        expected = dict(chrome=CHROME.id, meet=MEET_ID, notes=NOTES_ID, notes_old=NOTES_ID,
                        meet_other=MEET_ID,
                        spotify='spotify_spotify.desktop', firefox='firefox.desktop',
                        nautilus='org.gnome.Nautilus.desktop',
                        terminal='org.gnome.Terminal.desktop',
                        flatpak='org.telegram.desktop.desktop')
        for window, desktop_id in expected.items():
            with self.subTest(window=window):
                self.assertEqual(self.group(window), desktop_id)
                self.assertEqual(self.group(window, [desktop_id]), desktop_id)

    def test_web_app_next_to_pinned_chrome(self):
        for pinned in ([CHROME.id, MEET_ID], [MEET_ID, CHROME.id]):
            self.assertEqual(self.group('meet', pinned), MEET_ID)
            self.assertEqual(self.group('chrome', pinned), CHROME.id)
        self.assertEqual(self.group('meet', [CHROME.id]), MEET_ID)
        self.assertEqual(self.group('notes_old', [CHROME.id]), NOTES_ID)
        self.assertEqual(self.group('chrome', [MEET_ID]), CHROME.id)
        self.assertEqual(self.group('chrome', [NOTES_ID]), CHROME.id)

    def test_web_app_without_an_entry_stays_apart(self):
        self.assertEqual(self.group('meet', [CHROME.id], [CHROME]), 'crx-' + MEET)
        self.assertEqual(self.group('notes_old', [CHROME.id], [CHROME]),
                         'chrome-%s-profile-2' % NOTES)

    def test_shared_launchers_are_not_guessed(self):
        self.assertEqual(ambiguous_executables(CATALOG), {'libreoffice'})
        pins = Matcher([CATALOG[-2]], {'libreoffice'}, loose=True)
        self.assertIsNone(pins.match('Libreoffice-draw', 'libreoffice'))
        self.assertIsNone(Matcher(CATALOG).match('Env', 'env'))

    def test_declared_identity_outranks_a_guess(self):
        other = Entry('old.spotify.desktop', None, 'Old', 'old')
        pins = Matcher([other, CATALOG[3]], loose=True)
        self.assertEqual(pins.match('Spotify', 'spotify'), 'spotify_spotify.desktop')

    def test_unknown_window(self):
        empty = Matcher([])
        self.assertEqual(window_group('My_App', 'x', empty, empty), 'my-app')
        self.assertIsNone(window_group(None, None, empty, empty))

    def test_web_app_detection(self):
        self.assertTrue(is_pwa(MEET_ID))
        self.assertTrue(is_pwa(None, 'crx_' + MEET))
        self.assertTrue(is_pwa(None, NOTES_ID[:-8]))
        self.assertFalse(is_pwa(None, 'chrome-devtools'))
        self.assertFalse(is_pwa(CHROME.id, 'google-chrome'))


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


def put(root, path, content):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)


def stat_line(pid, name, ticks=0, pages=0, start=1):
    fields = ['S'] + ['0'] * 21
    fields[11], fields[12] = str(ticks - ticks // 2), str(ticks // 2)
    fields[19], fields[21] = str(start), str(pages)
    return f'{pid} ({name}) ' + ' '.join(fields)


class Metrics(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.proc, self.sys = self.root / 'proc', self.root / 'sys'
        self.proc.mkdir()

    def process(self, pid, name, ticks=0, pages=0, start=1):
        put(self.proc, f'{pid}/stat', stat_line(pid, name, ticks, pages, start))

    def test_stat_line_with_spaces_and_parentheses(self):
        line = stat_line(7, 'a (b) c)', ticks=9, pages=3, start=5).encode()
        self.assertEqual(parse_stat(line), ('a (b) c)', 5, 9, 3))
        odd = parse_stat(b'7 (' + bytes([255, 10]) + b') ' + line.rpartition(b')')[2])
        self.assertEqual(odd[0], '\N{REPLACEMENT CHARACTER}?')
        with self.assertRaises(ValueError):
            parse_stat(b'7 (cut) S 1 2')

    def test_scan_skips_vanished_and_unreadable(self):
        self.process(1, 'kept')
        (self.proc / '2').mkdir()  # Ended between the listing and the read.
        (self.proc / '3/stat').mkdir(parents=True)  # Cannot be read as a file.
        put(self.proc, '4/stat', 'garbage')
        put(self.proc, 'self/stat', stat_line(5, 'not a pid'))
        self.assertEqual(list(scan_processes(self.proc)), [1])
        self.assertEqual(scan_processes(self.root / 'missing'), {})

    def test_grouping_and_ranking(self):
        before = {1: ('web', 1, 10, 5), 2: ('web', 1, 10, 5), 3: ('gone', 1, 0, 900),
                  4: ('reused', 1, 500, 1), 6: ('big', 1, 0, 100), 7: ('small', 1, 0, 2)}
        after = {1: ('web', 1, 30, 5), 2: ('web', 1, 20, 5), 4: ('reused', 9, 40, 1),
                 5: ('new', 8, 10, 1), 6: ('big', 1, 0, 100), 7: ('small', 1, 0, 2)}
        found = rank_processes(before, after, 100, 1000)
        self.assertEqual([tuple(item) for item in found], [
            ('reused', 1, 40, 1000), ('web', 2, 30, 10000), ('new', 1, 10, 1000),
            ('big', 1, 0, 100000), ('small', 1, 0, 2000)])
        first = rank_processes(None, after, None, 1000, limit=2)
        self.assertEqual([(item.name, item.cpu) for item in first], [('big', None), ('web', None)])

    def test_sensors(self):
        put(self.proc, 'loadavg', '0.50 1.25 2.00 1/300 42')
        put(self.proc, 'uptime', '3725.5 100.0')
        put(self.sys, 'class/thermal/thermal_zone0/type', 'iwlwifi_1')
        put(self.sys, 'class/thermal/thermal_zone0/temp', '30000')
        put(self.sys, 'class/thermal/thermal_zone1/type', 'x86_pkg_temp')
        put(self.sys, 'class/thermal/thermal_zone1/temp', '48000')
        self.assertEqual(cpu_temperature(self.sys), 48)
        put(self.sys, 'class/hwmon/hwmon2/name', 'coretemp')
        for number, label, value in ((1, 'Package id 0', 55), (2, 'Core 0', 61)):
            put(self.sys, f'class/hwmon/hwmon2/temp{number}_label', label)
            put(self.sys, f'class/hwmon/hwmon2/temp{number}_input', str(value * 1000))
        self.assertEqual(cpu_temperature(self.sys), 55)
        for name, kind, scope, level in (('AC', 'Mains', None, '1'),
                                         ('A_mouse', 'Battery', 'Device', '10'),
                                         ('BAT0', 'Battery', None, '87')):
            put(self.sys, f'class/power_supply/{name}/type', kind)
            put(self.sys, f'class/power_supply/{name}/capacity', level)
            if scope:
                put(self.sys, f'class/power_supply/{name}/scope', scope)
        put(self.sys, 'class/power_supply/BAT0/status', 'Discharging')
        self.assertEqual(battery(self.sys), (87, 'Discharging'))
        self.assertEqual(load_average(self.proc), (.5, 1.25, 2))
        self.assertEqual(uptime(self.proc), 3725.5)
        used, total, free = disk_usage(str(self.root))
        self.assertTrue(0 <= used <= total and 0 <= free <= total)

    def test_missing_sensors(self):
        for read in (load_average, uptime):
            self.assertIsNone(read(self.proc))
        self.assertIsNone(cpu_temperature(self.sys))
        self.assertIsNone(battery(self.sys))
        self.assertIsNone(disk_usage(str(self.root / 'missing')))
        self.assertEqual(network_counters(self.proc, self.sys), {})
        self.assertIsNone(network_rate({}, {}, 1))

    def test_network_without_loopback(self):
        row = ' {}: {} 0 0 0 0 0 0 0 {} 0 0 0 0 0 0 0'
        rows = ['Inter-| Receive', ' face |bytes', row.format('lo', 9, 9), row.format('eth0', 1000, 200)]
        put(self.proc, 'net/dev', chr(10).join(rows))
        before = network_counters(self.proc, self.sys)
        self.assertEqual(before, {'eth0': (1000, 200)})  # No physical device known: all of them.
        put(self.proc, 'net/dev', chr(10).join(rows + [row.format('veth1', 5, 5)]))
        put(self.sys, 'class/net/eth0/device/vendor', '')
        self.assertEqual(network_counters(self.proc, self.sys), before)
        after = {'eth0': (3000, 100), 'wlan0': (10**9, 10**9)}  # A reset and a new interface.
        self.assertEqual(network_rate(before, after, 2), (1000, 0))

    def test_sampled_only_while_open(self):
        now = [100.0]
        put(self.proc, 'stat', chr(10).join(['cpu 0 0 0 0', 'cpu0 0 0 0 0']))
        put(self.proc, 'meminfo', chr(10).join(['MemAvailable: 30 kB', 'MemTotal: 100 kB']))
        put(self.sys, 'class/power_supply/BAT0/type', 'Battery')
        put(self.sys, 'class/power_supply/BAT0/capacity', '50')
        self.process(1, 'busy', ticks=0, pages=1)
        monitor = Monitor(self.proc, self.sys, str(self.root), clock=lambda: now[0])
        monitor.sample(details=False)
        self.assertEqual((monitor.processes, monitor.storage, monitor.battery_reader), ([], None, None))
        monitor.open_details()
        monitor.battery_reader.join(5)
        self.assertEqual(monitor.battery, (50, None))
        self.assertEqual([(item.name, item.cpu) for item in monitor.processes], [('busy', None)])
        self.process(1, 'busy', ticks=25, pages=1)
        put(self.proc, 'stat', chr(10).join(['cpu 50 0 0 50', 'cpu0 50 0 0 50']))
        now[0] += .1
        monitor.sample()  # Too soon to measure.
        self.assertIsNone(monitor.processes[0].cpu)
        now[0] += 1
        monitor.sample()
        self.assertEqual(monitor.processes[0].cpu, 25)
        monitor.sample(details=False)
        self.assertEqual((monitor.processes, monitor.scanned, monitor.storage), ([], None, None))


class NetworkTraffic(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.proc, self.sys = self.root / 'proc', self.root / 'sys'
        self.path = self.root / 'data/arara-dock/traffic.json'
        self.now, self.day = 100.0, date(2026, 12, 28)  # A Monday.
        self.boot('first')
        put(self.sys, 'class/net/eth0/device', '')
        self.count(1000, 500)

    def boot(self, name):
        put(self.proc, 'sys/kernel/random/boot_id', name + '\n')

    def count(self, received, sent):
        put(self.proc, 'net/dev', f'header\n  lo: 9 0 0 0 0 0 0 0 9\n'
            f'eth0: {received} 0 0 0 0 0 0 0 {sent}\n'
            f'veth1: {received * 7} 0 0 0 0 0 0 0 {sent * 7}\n')

    def traffic(self):
        return Traffic(self.path, self.proc, self.sys, clock=lambda: self.now,
                       today=lambda: self.day)

    def step(self, traffic, received, sent, seconds=1):
        self.now += seconds
        self.count(received, sent)
        traffic.sample()

    def test_rates_count_physical_interfaces_only(self):
        traffic = self.traffic()
        traffic.sample()
        self.assertEqual((traffic.rate, traffic.days), (None, {}))  # Only a baseline.
        self.step(traffic, 5000, 1500, seconds=2)
        self.assertEqual(traffic.rate, (2000, 500))
        self.assertEqual(traffic.days, {'2026-12-28': (4000, 1000)})
        self.assertEqual((traffic.interfaces, traffic.since), (('eth0',), '2026-12-28'))
        self.assertEqual((list(traffic.down), list(traffic.up)), ([None, 2000], [None, 500]))

    def test_a_counter_that_goes_back_is_a_reset(self):
        traffic = self.traffic()
        traffic.sample()
        self.step(traffic, 40, 700)
        self.assertEqual(traffic.rate, (0, 200))
        self.assertEqual(traffic.days['2026-12-28'], (0, 200))
        self.step(traffic, 100, 700)  # Counting goes on from the new value.
        self.assertEqual(traffic.days['2026-12-28'], (60, 200))

    def test_a_failed_read_keeps_the_baseline(self):
        traffic = self.traffic()
        traffic.sample()
        (self.proc / 'net/dev').unlink()
        self.now += 1
        traffic.sample()
        self.assertEqual((traffic.rate, traffic.interfaces), (None, ()))
        self.step(traffic, 3000, 500)
        self.assertEqual(traffic.days['2026-12-28'], (2000, 0))
        self.assertEqual(traffic.rate, (1000, 0))  # Averaged over both seconds.

    def test_restart_within_the_same_boot_adds_what_passed(self):
        traffic = self.traffic()
        traffic.sample()
        self.step(traffic, 2000, 600)
        traffic.save()
        self.day += timedelta(days=1)
        self.count(9000, 900)
        self.now = 3.0
        again = self.traffic()
        again.sample()
        self.assertIsNone(again.rate)  # Not a speed: nobody knows when it passed.
        self.assertEqual(again.days, {'2026-12-28': (1000, 100), '2026-12-29': (7000, 300)})

    def test_reboot_starts_a_new_baseline(self):
        traffic = self.traffic()
        traffic.sample()
        self.step(traffic, 2000, 600)
        traffic.save()
        self.boot('second')
        self.count(50000, 40000)
        again = self.traffic()
        again.sample()
        self.assertEqual(again.days, {'2026-12-28': (1000, 100)})
        self.step(again, 50010, 40000)
        self.assertEqual(again.days['2026-12-28'], (1010, 100))
        self.assertEqual(again.since, '2026-12-28')

    def test_midnight_starts_another_day(self):
        traffic = self.traffic()
        traffic.sample()
        self.step(traffic, 1100, 500)
        self.day += timedelta(days=1)
        self.step(traffic, 1300, 550)
        self.assertEqual(traffic.days, {'2026-12-28': (100, 0), '2026-12-29': (200, 50)})
        self.assertEqual(traffic.totals()[0], (200, 50))

    def test_saves_once_a_minute_and_privately(self):
        traffic = self.traffic()
        traffic.sample()
        self.step(traffic, 2000, 600, seconds=58)
        self.assertFalse(self.path.exists())
        self.step(traffic, 3000, 700, seconds=2)
        stored = json.loads(self.path.read_text())
        self.assertEqual(stored['days'], {'2026-12-28': [2000, 200]})
        self.assertEqual((stored['boot'], stored['counters']), ('first', {'eth0': [3000, 700]}))
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.path.unlink()
        self.step(traffic, 3000, 700, seconds=61)  # Nothing changed, nothing written.
        self.assertFalse(self.path.exists())

    def test_week_and_month_boundaries(self):
        days = {'2026-11-30': (1, 0), '2026-12-01': (2, 0), '2026-12-27': (4, 0),
                '2026-12-28': (8, 0), '2026-12-31': (16, 0), '2027-01-01': (32, 1),
                '2027-01-02': (64, 0)}
        received = lambda day: [total[0] for total in traffic_totals(days, day)]
        self.assertEqual(received(date(2026, 12, 27)), [4, 4, 6])  # Sunday ends its week.
        self.assertEqual(received(date(2026, 12, 28)), [8, 8, 14])
        # The week crosses the year; the month does not.
        self.assertEqual(received(date(2027, 1, 1)), [32, 8 + 16 + 32, 32])
        self.assertEqual(traffic_totals(days, date(2027, 1, 1))[0], (32, 1))

    def test_pruning_keeps_the_newest_days(self):
        days, first = {}, date(2025, 1, 1)
        for i in range(TRAFFIC_DAYS + 30):
            add_traffic(days, (first + timedelta(days=i)).isoformat(), 1, 1)
        self.assertEqual(len(days), TRAFFIC_DAYS)
        self.assertEqual(min(days), (first + timedelta(days=30)).isoformat())
        add_traffic(days, '2099-01-01', 1, 1)  # A wrong clock costs one day, not the history.
        self.assertEqual(len(days), TRAFFIC_DAYS)

    def test_damaged_file_starts_again_and_is_kept(self):
        self.path.parent.mkdir(parents=True)
        backup = self.path.with_name('traffic.json.bak')
        for content in (b'{ cut', b'\xff\xfe', b'[1]', b'{"version": 9}', b'[' * 100000):
            self.path.write_bytes(content)
            traffic = self.traffic()
            self.assertEqual((traffic.days, traffic.damaged), ({}, True))
            self.assertEqual(backup.read_bytes(), content)
        traffic.sample()
        self.step(traffic, 2000, 600, seconds=60)
        self.assertEqual(json.loads(self.path.read_text())['days'], {'2026-12-28': [1000, 100]})

    def test_good_days_survive_bad_ones(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps(dict(version=1, boot='first', counters={'eth0': [-1, 2]},
            since='2026-12-01', days={'2026-12-01': [5, 6], 'ontem': [1, 1],
                                      '2026-12-02': [1.5, 2], '2026-12-03': [True, 1]})))
        traffic = self.traffic()
        self.assertEqual((traffic.days, traffic.since), ({'2026-12-01': (5, 6)}, '2026-12-01'))
        self.assertEqual((traffic.counters, traffic.damaged), ({}, True))

    def test_unreadable_file_is_set_aside(self):
        self.path.mkdir(parents=True)  # Reading a folder fails even for root.
        traffic = self.traffic()
        self.assertTrue(traffic.damaged)
        self.assertTrue(self.path.with_name('traffic.json.bak').is_dir())
        traffic.sample()
        traffic.save()
        self.assertTrue(self.path.is_file())

    def test_unwritable_folder_never_raises(self):
        self.path.parent.parent.mkdir(parents=True)
        self.path.parent.write_text('a file where the folder should be')
        traffic = self.traffic()
        traffic.sample()
        traffic.save()
        self.assertTrue(traffic.dirty)  # Tried again later.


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
        for opts in ({'theme': 'other'}, {'metrics': 1}, {'network': 'yes'}, {'size': 22}, {'pins': ['../x.desktop']}):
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


class Recovery(unittest.TestCase):
    def read(self, raw):
        with tempfile.TemporaryDirectory() as folder:
            path, issues = Path(folder) / 'settings.json', []
            path.write_bytes(raw)
            prefs = load(path, issues)
            backup = path.with_name('settings.json.bak')
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(bool(issues), backup.exists())
            if issues:
                self.assertEqual(backup.read_bytes(), raw)
                self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
            return prefs, bool(issues)

    def test_unreadable_content(self):
        for raw in (b'{"theme": "vid', b'\xff\xfe{}', b'[1, 2]', b'null'):
            self.assertEqual(self.read(raw), (DEFAULTS, True))

    def test_absurd_nesting(self):
        raw = b'{"pins":' + b'[' * 5000 + b']' * 5000 + b'}'
        self.assertEqual(self.read(raw), (DEFAULTS, True))

    def test_a_pin_list_with_nothing_usable_is_damage(self):
        prefs, warned = self.read(b'{"pins": [3, "../b.desktop", []]}')
        self.assertEqual((prefs['pins'], warned), (None, True))
        self.assertEqual(self.read(b'{"pins": []}'), (dict(DEFAULTS, pins=[]), False))

    def test_only_the_bad_parts_are_lost(self):
        prefs, warned = self.read(b'{"theme": "aurora", "size": 52, "zoom": 130.0, "monitor": 999,'
                                  b' "pins": ["a.desktop", 3, "../b.desktop"],'
                                  b' "profiles": {"0:a:b": {"blur": true, "edge": "bottom"},'
                                  b' "bad": 5, "1:a:b": {"size": 32}}}')
        self.assertTrue(warned)
        self.assertEqual((prefs['theme'], prefs['size'], prefs['zoom'], prefs['monitor']),
                         ('noite', 52, 130, -1))
        self.assertEqual(prefs['pins'], ['a.desktop'])
        self.assertEqual(prefs['profiles'], {'0:a:b': {'edge': 'bottom'}, '1:a:b': {'size': 32}})

    def test_newer_option_is_backed_up(self):
        prefs, warned = self.read(b'{"future": 1, "size": 52}')
        self.assertEqual((prefs['size'], warned), (52, True))
        self.assertFalse(self.read(b'{"size": 52}')[1])


class Profiles(unittest.TestCase):
    def test_resolution_order(self):
        device = 'ACM:HDMI-1'
        saved = validate({'theme': 'vidro', 'profiles': {
            '-1:' + device: {'theme': 'neve'}, '0:' + device: {'theme': 'oceano'}}})
        for index, theme in ((0, 'oceano'), (-1, 'neve'), (1, 'neve')):
            self.assertEqual(resolve(saved, device, index)['theme'], theme)
        saved['profiles'][device] = {'theme': 'ameixa'}
        self.assertEqual(resolve(saved, device, 0)['theme'], 'ameixa')
        unknown = resolve(saved, 'AUO:eDP-1', 0)
        self.assertEqual(unknown['theme'], 'vidro')
        unknown['theme'] = 'noite'
        self.assertEqual(saved['theme'], 'vidro')

    def test_reveal_strip_reaches_the_screen_edge(self):
        screen, under_panel = (0, 0, 1920, 1080), (0, 32, 1920, 1048)
        other = (1920, 0, 1920, 1080)
        for py, hit in ((0, True), (20, True), (38, True), (39, False)):
            self.assertEqual(reveal_hit('top', screen, under_panel, 600, 700, 900, py), hit, py)
        self.assertTrue(reveal_hit('top', other, other, 2500, 700, 2900, 0))
        self.assertFalse(reveal_hit('top', other, other, 2500, 700, 900, 0))
        for py, hit in ((1079, True), (1074, True), (1073, False), (1080, False)):
            self.assertEqual(reveal_hit('bottom', screen, under_panel, 600, 700, 900, py), hit, py)

    def test_strut_top_and_bottom(self):
        left, right = (0, 0, 1920, 1080), (1920, 0, 1920, 1080)
        screens = [left, right]
        under_panel = (0, 32, 1920, 1048)
        self.assertEqual(strut_values(under_panel, screens, 'top', 66, 1),
                         (0, 0, 98, 0, 0, 0, 0, 0, 0, 1919, 0, 0))
        self.assertEqual(strut_values(right, screens, 'top', 66, 1),
                         (0, 0, 66, 0, 0, 0, 0, 0, 1920, 3839, 0, 0))
        self.assertEqual(strut_values(right, screens, 'bottom', 66, 1),
                         (0, 0, 0, 66, 0, 0, 0, 0, 0, 0, 1920, 3839))
        self.assertEqual(strut_values(under_panel, screens, 'top', 66, 2),
                         (0, 0, 196, 0, 0, 0, 0, 0, 0, 3839, 0, 0))

    def test_strut_counts_from_the_screen_edge(self):
        tall, short = (0, 0, 1920, 1200), (1920, 0, 1920, 1080)
        self.assertEqual(strut_values(short, [tall, short], 'bottom', 66, 1)[3], 186)
        upper, lower = (0, 0, 1920, 1080), (0, 1080, 1920, 1080)
        self.assertIsNone(strut_values(lower, [upper, lower], 'top', 66, 1))
        self.assertIsNone(strut_values(upper, [upper, lower], 'bottom', 66, 1))
        self.assertEqual(strut_values(upper, [upper, lower], 'top', 66, 1)[2], 66)


class Contrast(unittest.TestCase):
    def test_text_on_the_composited_mid_tone(self):
        css = (Path(__file__).resolve().parent.parent/'araradock/theme.css').read_text()
        muted = float(re.search(r'\.arara \.muted \{[^}]*opacity: ([.\d]+)', css)[1])
        for key, theme in SHIPPED.items():
            if theme.floating:  # No body behind the text: see the next test.
                continue
            light = theme.mode == 'light'  # Worst backdrop: the opposite of the text.
            backdrop = (0, 0, 0) if light else (255, 255, 255)
            body = mix(backdrop, middle(theme), body_alpha(key, 90))
            # The overlays of the music and CPU/RAM tiles, which hold the small text.
            tiles = [((255, 255, 255), .4) if light else ((5, 18, 36), .14)]
            if theme.transparency:
                tiles.append(((11, 32, 59), .24))
            for background in [body] + [mix(body, *tile) for tile in tiles]:
                for alpha in (1, muted):
                    with self.subTest(theme=key, background=background, alpha=alpha):
                        self.assertGreaterEqual(
                            contrast(mix(background, theme.text, alpha), background), 4.5)

    def test_a_bar_without_a_body_over_any_wallpaper(self):
        css = (Path(__file__).resolve().parent.parent/'araradock/theme.css').read_text()
        # The small print is not faded there, so its colour is the one of the rest.
        self.assertRegex(css, r'\.floating \.minor, \.arara \.floating \.muted, '
                              r'\.arara \.shelf\.floating label\.period \{ opacity: 1; \}')
        arrows = [colour(re.search(r'label\.%s:backdrop \{\s*color: (#\w{6})' % name, css)[1])
                  for name in ('download', 'upload')]
        load = [colour(re.search(r'\.side\.floating label\.%s \{ color: (#\w{6})' % name, css)[1])
                for name in ('cpu', 'ram')]
        ring = colour(re.search(r'\.floating button\.launcher\.urgent \{[^}]*3px (#\w{6})', css)[1])
        themes = [theme for theme in SHIPPED.values() if theme.floating]
        self.assertTrue(themes)
        # A light one of the user, which has colours of its own for the arrows and the load.
        light = themes[0]._replace(id='claro', mode='light', body=SHIPPED['neve'].body,
                                   text=SHIPPED['neve'].text)
        dark = [colour(re.search(r'\.floating\.light label\.%s \{ color: (#\w{6})' % name, css)[1])
                for name in ('download:backdrop', 'upload:backdrop', 'cpu', 'ram')]
        for backdrop in (WHITE, BLACK):
            ground = mix(backdrop, light.body, plate(light, min(OPTIONS['opacity'])))
            for rgb, least in zip([light.text] + dark[2:] + dark[:2], (4.5, 4.5, 4.5, 3, 3)):
                with self.subTest(theme=light.id, backdrop=backdrop, rgb=rgb):
                    self.assertGreaterEqual(contrast(rgb, ground), least)
        for theme in themes:
            for backdrop in (WHITE, BLACK):
                for opacity in OPTIONS['opacity']:
                    ground = mix(backdrop, theme.body, plate(theme, opacity))
                    with self.subTest(theme=theme.id, backdrop=backdrop, opacity=opacity):
                        # Text, with the load of CPU and RAM in colours on a side edge.
                        for rgb in [theme.text] + load:
                            self.assertGreaterEqual(contrast(rgb, ground), 4.5)
                        for rgb in arrows:
                            self.assertGreaterEqual(contrast(rgb, ground), 3)
                for choice in ACCENTS:
                    mark = indicator(Library().compose(dict(theme=theme.id, accent=choice)))
                    outline = mix(backdrop, ink(mark), .8)
                    with self.subTest(theme=theme.id, backdrop=backdrop, accent=choice):
                        self.assertGreaterEqual(contrast(mark, outline), 3)
                        self.assertGreaterEqual(
                            max(contrast(rgb, backdrop) for rgb in (mark, outline)), 3)
                        self.assertGreaterEqual(contrast(ring, BLACK), 3)  # Its own outline.

    def test_marks_show_on_every_theme_with_every_accent(self):
        library = Library()
        css = (Path(__file__).resolve().parent.parent/'araradock/theme.css').read_text()
        veil = float(re.search(r'\.peek \{[^}]*background-color: alpha\(black,([.\d]+)\)', css)[1])
        for key in SHIPPED:
            for choice in ACCENTS:
                look = library.compose(dict(theme=key, accent=choice))
                with self.subTest(theme=key, accent=choice):
                    self.assertGreaterEqual(contrast(indicator(look), middle(look.theme)), 3)
                    # A panel is solid, and its rows may be where its text shows least.
                    selection, mark = highlights(look)
                    row = mix(faintest(look.panel), selection, SELECTED)
                    self.assertGreaterEqual(contrast(selection, faintest(look.panel)), 3)
                    self.assertGreaterEqual(contrast(mark, row), 3)
                    self.assertGreaterEqual(contrast(look.panel.text, row), 4.5)
                    # The screen around the highlighted window is dimmed, whatever the theme. Where
                    # it was white, white itself is only 3.4 to 1.
                    self.assertGreaterEqual(contrast(spotlight(look), mix(BLACK, WHITE, .2)), 3)
                    self.assertGreaterEqual(contrast(spotlight(look), mix(WHITE, BLACK, veil)), 1.8)
                    # The workspace number is written on the mark itself.
                    self.assertGreaterEqual(contrast(ink(indicator(look)), indicator(look)), 4.5)
                    for art in ((0, 0, 0), WHITE):  # The icon under the track of a progress bar.
                        track = mix(art, TRACK, TRACK_ALPHA)
                        self.assertGreaterEqual(contrast(progress(look), track), 3)

    def test_a_selected_row_is_as_strong_as_the_contrast_counts_on(self):
        css = (Path(__file__).resolve().parent.parent/'araradock/theme.css').read_text()
        fills = re.findall(r':selected \{[^}]*background: alpha\(@arara_accent,([.\d]+)\)', css)
        self.assertEqual([float(fill) for fill in fills], [SELECTED])  # Rows; cards are ringed.

    def test_the_curves_keep_their_usual_colours_in_the_shipped_themes(self):
        css = (Path(__file__).resolve().parent.parent/'araradock/theme.css').read_text()
        track = re.search(r'progressbar trough \{[^}]*background: alpha\(currentColor,([.\d]+)\)', css)
        self.assertEqual(float(track[1]), CORE_TRACK)
        named = tuple(colour(re.search(r'arara_%s (#\w{6});' % name, css)[1])
                      for name in ('download', 'upload', 'core'))
        self.assertEqual(named, CURVES['dark'] + (CORE['dark'],))
        for key, theme in SHIPPED.items():
            self.assertEqual(curves(Library().compose(dict(theme=key))),
                             CURVES[theme.mode] + (CORE[theme.mode],), key)

    def test_badge_and_urgency_on_every_theme(self):
        for red in BADGE:
            self.assertGreaterEqual(contrast(WHITE, red), 4.5)
        css = (Path(__file__).resolve().parent.parent/'araradock/theme.css').read_text()
        ring = r'%s button\.launcher\.urgent \{[^}]*inset 0 0 0 2px (#\w{6})'
        rings = dict(dark=colour(re.search(ring % r'\.arara', css)[1]),
                     light=colour(re.search(ring % r'\.arara \.light', css)[1]))
        for key, theme in SHIPPED.items():
            with self.subTest(theme=key):
                self.assertGreaterEqual(contrast(rings[theme.mode], middle(theme)), 3)
                # The badge has a white outline, which is what shows on the dark themes.
                self.assertGreaterEqual(
                    max(contrast(edge, middle(theme)) for edge in BADGE + (WHITE,)), 3)

    def test_body_alpha(self):
        self.assertEqual(body_alpha('noite', 65), .65)
        self.assertAlmostEqual(body_alpha('vidro', 90), .765)
        self.assertEqual(body_alpha('vidro', 65, composited=False), 1)

    def test_preview_fit_keeps_proportions_and_never_enlarges(self):
        self.assertEqual(fit(1920, 1080, 220, 140), (220, 124))
        self.assertEqual(fit(600, 1200, 220, 140), (70, 140))
        self.assertEqual(fit(1366, 768, 440, 280), (440, 247))  # Scale factor 2.
        self.assertEqual(fit(100, 80, 220, 140), (100, 80))
        self.assertEqual(fit(5000, 1, 220, 140), (220, 1))

    def test_preview_layout_and_absence(self):
        self.assertEqual([card_columns(n, 1286) for n in (0, 1, 3, 4, 9)], [1, 1, 3, 4, 4])
        self.assertEqual(card_columns(6, 750), 3)
        self.assertEqual(card_columns(6, 100), 1)
        self.assertIsNone(absence(False, False))
        self.assertEqual(absence(True, True), 'Minimizada')
        self.assertEqual(absence(False, True), 'Em outro espaço')

    def test_previews_preference(self):
        self.assertIs(validate({})['previews'], True)
        self.assertIs(validate({'previews': False})['previews'], False)
        with self.assertRaises(ValueError):
            validate({'previews': 1})


if __name__ == '__main__':
    unittest.main()
