import errno
import os
import time
import unittest
from unittest.mock import patch

from gi.repository import GLib

from araradock.wallclock import Alarm


def turn(until, seconds=5):
    context, end = GLib.MainContext.default(), time.monotonic() + seconds
    while not until() and time.monotonic() < end:
        context.iteration(False)
        time.sleep(.005)


class Ringing(unittest.TestCase):
    def setUp(self):
        self.rang = []
        self.alarm = Alarm(lambda: self.rang.append(time.time()))
        self.addCleanup(self.alarm.close)

    def test_rings_once_at_the_time_it_was_last_set_to(self):
        self.alarm.set(time.time() + 3600)
        due = time.time() + .1
        self.alarm.set(due)
        turn(lambda: self.rang)
        self.assertGreaterEqual(self.rang[0], due)
        turn(lambda: False, .2)
        self.assertEqual(len(self.rang), 1)

    def test_a_time_already_past_rings_at_once(self):
        self.alarm.set(time.time() - 36000)  # As after a night of sleep.
        turn(lambda: self.rang)
        self.assertEqual(len(self.rang), 1)

    def test_a_changed_clock_rings(self):
        # Only root can change the clock: this is what the kernel then answers.
        with patch('araradock.wallclock.os.read', side_effect=OSError(errno.ECANCELED, '')):
            self.assertTrue(self.alarm.ready())
        self.assertEqual(len(self.rang), 1)
        with patch('araradock.wallclock.os.read', side_effect=BlockingIOError):
            self.assertTrue(self.alarm.ready())
        self.assertEqual(len(self.rang), 1)

    def test_a_clock_changed_while_the_alarm_is_set(self):
        real, times = self.alarm.arm, []

        def arm(when):
            times.append(when)
            return real(when) and len(times) > 1

        with patch.object(self.alarm, 'arm', arm):
            self.alarm.set(time.time() + 3600)
        turn(lambda: self.rang)
        self.assertEqual((len(times), len(self.rang)), (2, 1))
        with patch.object(self.alarm, 'check', side_effect=OSError(errno.ECANCELED, '')):
            self.assertFalse(self.alarm.arm(1))
        with patch.object(self.alarm, 'check', side_effect=OSError(errno.EINVAL, '')), \
                self.assertRaises(OSError):
            self.alarm.arm(1)

    def test_nothing_is_left_open(self):
        fd, source = self.alarm.fd, self.alarm.source
        self.alarm.close()
        self.alarm.close()
        self.assertIsNone(GLib.MainContext.default().find_source_by_id(source))
        with self.assertRaises(OSError):
            os.fstat(fd)


if __name__ == '__main__':
    unittest.main()
