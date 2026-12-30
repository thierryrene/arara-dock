"""The decisions of the volume tile that need no server."""
import unittest

from araradock import sound


class Levels(unittest.TestCase):
    def test_percent_and_volume_round_trip(self):
        self.assertEqual((sound.to_volume(0), sound.to_volume(100)), (0, sound.NORM))
        self.assertEqual(sound.to_percent(sound.NORM // 2), 50)
        for percent in range(0, 154):
            self.assertEqual(sound.to_percent(sound.to_volume(percent)), percent)

    def test_the_wheel_stops_at_the_ends(self):
        self.assertEqual(sound.turned(45, 1), 50)
        self.assertEqual(sound.turned(45, -1), 40)
        self.assertEqual(sound.turned(98, 1), 100)
        self.assertEqual(sound.turned(100, 1), 100)
        self.assertEqual(sound.turned(3, -1), 0)

    def test_louder_than_full_only_goes_down(self):
        self.assertEqual(sound.turned(130, 1), 130)
        self.assertEqual(sound.turned(130, -1), 125)
        self.assertEqual(sound.limit(130, 150), 130)
        self.assertEqual(sound.limit(130, 110), 110)
        self.assertEqual(sound.limit(60, 150), 100)
        self.assertEqual(sound.limit(60, -5), 0)


class Socket(unittest.TestCase):
    def test_the_socket_that_is_watched(self):
        self.assertEqual(sound.socket_path({'PULSE_SERVER': 'unix:/a/b'}), '/a/b')
        self.assertEqual(sound.socket_path({'PULSE_SERVER': '{id}unix:/a/b tcp:host'}), '/a/b')
        self.assertIsNone(sound.socket_path({'PULSE_SERVER': 'tcp:host:4713'}))
        self.assertEqual(sound.socket_path({'XDG_RUNTIME_DIR': '/run/u'}), '/run/u/pulse/native')
        self.assertEqual(sound.socket_path({'PULSE_RUNTIME_PATH': '/p'}), '/p/native')
        self.assertIsNone(sound.socket_path({}))


if __name__ == '__main__':
    unittest.main()
