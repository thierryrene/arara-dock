"""The lens: sizes, room and pace. No display."""
import unittest

from araradock.core import OPTIONS
from araradock.lens import PACE, eased, largest, slot


def prefs(size=42, zoom=130, animations=True):
    return dict(size=size, zoom=zoom, animations=animations)


class Lens(unittest.TestCase):
    def test_largest(self):
        self.assertEqual([largest(prefs(size)) for size in OPTIONS['size']], [42, 55, 68])
        self.assertEqual(largest(prefs(zoom=100)), 42)
        self.assertEqual(largest(prefs(zoom=150, animations=False)), 42)

    def test_room_for_the_largest_and_for_the_marks(self):
        self.assertEqual(slot(prefs()), (55, 63))
        self.assertEqual(slot(prefs(zoom=100)), (50, 56))
        for size in OPTIONS['size']:
            for zoom in OPTIONS['zoom']:
                along, across = slot(prefs(size, zoom))
                self.assertGreaterEqual(along, max(size + 8, largest(prefs(size, zoom))))
                self.assertGreaterEqual(across, largest(prefs(size, zoom)) + 8)

    def test_pace(self):
        self.assertEqual((eased(0), eased(PACE), eased(9 * PACE)), (0, 1, 1))
        way = [eased(PACE * n / 10) for n in range(11)]
        self.assertEqual(way, sorted(way))
        self.assertGreater(way[5], .5)  # It slows down as it arrives.


if __name__ == '__main__':
    unittest.main()
