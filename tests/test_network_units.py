import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from araradock.core import (DEFAULTS, Monitor, Traffic, bit_rate, bit_total, network_counters,
                            recover, validate)


class BitsStyle(unittest.TestCase):
    """Sizes and rates are given in bytes and written in bits, base 1000."""

    def test_zero_and_below_a_kilobit(self):
        self.assertEqual((bit_rate(0), bit_total(0)), ('0.0 b/s', '0.00 b'))
        self.assertEqual((bit_rate(1), bit_total(124)), ('8.0 b/s', '992.00 b'))

    def test_units_change_at_1000(self):
        self.assertEqual((bit_rate(124.9), bit_rate(125)), ('999.2 b/s', '1.0 kb/s'))
        self.assertEqual((bit_rate(125_000), bit_rate(125_000_000)), ('1.0 mb/s', '1.0 gb/s'))
        self.assertEqual((bit_total(125_000), bit_total(125_000_000)), ('1.00 mb', '1.00 gb'))

    def test_rounding_never_shows_1000_of_a_unit(self):
        self.assertEqual(bit_rate(124_993), '999.9 kb/s')
        self.assertEqual(bit_rate(124_995), '1.0 mb/s')
        self.assertEqual(bit_total(124_999), '999.99 kb')
        self.assertEqual(bit_total(124_999.9), '1.00 mb')

    def test_one_decimal_for_rates_two_for_totals(self):
        self.assertEqual((bit_rate(200_000), bit_rate(187_500)), ('1.6 mb/s', '1.5 mb/s'))
        self.assertEqual(bit_total(31_340_000_000), '250.72 gb')

    def test_gigabits_are_the_largest_unit(self):
        self.assertEqual(bit_total(2 * 10**12), '16000.00 gb')
        self.assertEqual(bit_rate(2 * 10**11), '1600.0 gb/s')


class Preferences(unittest.TestCase):
    def test_defaults_keep_the_old_behaviour(self):
        self.assertEqual((DEFAULTS['netunit'], DEFAULTS['netscope']), ('bytes', 'physical'))
        self.assertEqual(validate({'network': True})['netunit'], 'bytes')  # An older file.

    def test_only_known_values(self):
        for key, value in (('netunit', 'bits'), ('netscope', 'all')):
            self.assertEqual(validate({key: value})[key], value)
            with self.assertRaises(ValueError):
                validate({key: 'other'})
        prefs, damaged = recover({'netunit': 1, 'netscope': 'all'})
        self.assertEqual((prefs['netunit'], prefs['netscope'], damaged), ('bytes', 'all', True))


class Interfaces(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.proc, self.sys, self.path = root / 'proc', root / 'sys', root / 'traffic.json'
        (self.proc / 'net').mkdir(parents=True)
        (self.proc / 'sys/kernel/random').mkdir(parents=True)
        (self.proc / 'sys/kernel/random/boot_id').write_text('boot\n')
        (self.sys / 'class/net/eth0/device').mkdir(parents=True)
        self.now = 0
        self.count(1000)

    def count(self, eth):
        """A container interface that always carries ten times the physical one."""
        (self.proc / 'net/dev').write_text(''.join(
            f'{name}: {value} 0 0 0 0 0 0 0 {value}\n'
            for name, value in (('lo', 5), ('eth0', eth), ('docker0', 10 * eth))))

    def traffic(self):
        return Traffic(self.path, self.proc, self.sys, clock=lambda: self.now,
                       today=lambda: date(2026, 12, 28))

    def step(self, traffic, eth):
        self.now += 1
        self.count(eth)
        traffic.sample()

    def today(self, traffic):
        return traffic.totals()[0][0]

    def test_physical_or_every_interface_but_the_loopback(self):
        self.assertEqual(set(network_counters(self.proc, self.sys)), {'eth0'})
        self.assertEqual(set(network_counters(self.proc, self.sys, every=True)),
                         {'eth0', 'docker0'})
        monitor = Monitor(self.proc, self.sys)
        self.assertFalse(monitor.every)

    def test_another_set_starts_a_new_baseline(self):
        traffic = self.traffic()
        traffic.sample()
        self.step(traffic, 1100)
        self.assertEqual(self.today(traffic), 100)
        traffic.count(True)
        self.assertEqual((traffic.counters, traffic.rate, list(traffic.down)), ({}, None, []))
        self.step(traffic, 1200)
        self.assertEqual((self.today(traffic), traffic.rate), (100, None))  # No jump.
        self.assertEqual(traffic.interfaces, ('docker0', 'eth0'))
        self.step(traffic, 1300)
        self.assertEqual(self.today(traffic), 100 + 1100)
        traffic.count(False)
        self.step(traffic, 1400)
        self.assertEqual((self.today(traffic), traffic.interfaces), (1200, ('eth0',)))
        self.step(traffic, 1500)
        self.assertEqual(self.today(traffic), 1300)

    def test_the_same_set_keeps_the_baseline(self):
        traffic = self.traffic()
        traffic.sample()
        traffic.count(False)
        self.step(traffic, 1100)
        self.assertEqual(self.today(traffic), 100)

    def test_the_set_is_stored_with_its_counters(self):
        traffic = self.traffic()
        traffic.count(True)
        traffic.sample()
        traffic.save()
        self.assertEqual(json.loads(self.path.read_text())['scope'], 'all')
        self.count(1100)
        again = self.traffic()
        again.count(True)
        again.sample()  # What passed while closed still counts.
        self.assertEqual(self.today(again), 1100)
        other = self.traffic()
        other.count(False)
        other.sample()
        self.assertEqual(self.today(other), 0)

    def test_an_older_file_counted_the_physical_interfaces(self):
        self.path.write_text(json.dumps(dict(version=1, boot='boot', since='2026-12-28',
                                             counters={'eth0': [900, 900]}, days={})))
        traffic = self.traffic()
        self.assertEqual((traffic.every, traffic.damaged), (False, False))
        traffic.sample()
        self.assertEqual(self.today(traffic), 100)


if __name__ == '__main__':
    unittest.main()
