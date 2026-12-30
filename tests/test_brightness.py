"""Decisions of the brightness and night light tile, without a display."""
import unittest
from unittest.mock import patch

from araradock.brightness import Writer, bounded, clock, schedule, stepped


class Brightness(unittest.TestCase):
    def test_steps_and_limits(self):
        self.assertEqual([bounded(value) for value in (-3, 0, 5, 60, 120)], [5, 5, 5, 60, 100])
        self.assertEqual((stepped(60, 1), stepped(60, -1)), (65, 55))
        self.assertEqual((stepped(98, 1), stepped(7, -1), stepped(5, -1)), (100, 5, 5))
        # Below our limit, set by something else: down does not raise it, up leaves it.
        self.assertEqual((stepped(2, -1), stepped(0, 1)), (2, 5))

    def test_one_write_at_a_time_and_then_the_last(self):
        sent = []
        writer = Writer(sent.append)
        for value in (55, 50, 45, 40):
            writer.ask(value)
        self.assertEqual((sent, writer.wanted), ([55], 40))
        writer.done(True)
        self.assertEqual((sent, writer.wanted), ([55, 40], 40))
        writer.done(True)
        self.assertEqual((sent, writer.wanted), ([55, 40], None))

    def test_nothing_is_written_twice_but_after_a_failure(self):
        sent = []
        writer = Writer(sent.append)
        for value in (55, 50, 55):
            writer.ask(value)
        writer.done(True)
        self.assertEqual((sent, writer.wanted), ([55], None))
        for value in (55, 50, 55):
            writer.ask(value)
        writer.done(False)
        self.assertEqual(sent, [55, 55, 55])
        writer.done(False)
        self.assertIsNone(writer.wanted)

    def test_schedule_in_a_24_hour_clock(self):
        self.assertEqual([clock(value) for value in (0, 6.5, 20.75, 23.999, 24)],
                         ['00:00', '06:30', '20:45', '00:00', '00:00'])
        with patch('araradock.brightness.tr', lambda text: text):
            self.assertEqual(schedule(True, 20, 6), 'Do pôr ao nascer do sol')
            self.assertEqual(schedule(False, 20, 6), 'Das 20:00 às 06:00')


if __name__ == '__main__':
    unittest.main()
