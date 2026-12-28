import unittest

from araradock.core import overlaps, validate
from araradock.veil import bounds, in_sight, logical, outline, rounded_rows, stage, subtract, veiled

LAPTOP = (0, 0, 1366, 768)
DESK = (1366, 0, 1920, 1080)
BAR = (400, 700, 560, 58)
PANEL = (420, 440, 520, 250)


def covers(rects, x, y):
    return any(overlaps(rect, (x, y, 1, 1)) for rect in rects)


def area(rects):
    return sum(width * height for _, _, width, height in rects)


class Stage(unittest.TestCase):
    def test_only_the_monitors_of_the_window(self):
        self.assertEqual(stage((100, 100, 400, 300), [LAPTOP, DESK]), [LAPTOP])
        self.assertEqual(stage((1500, 900, 400, 300), [LAPTOP, DESK]), [DESK])
        self.assertEqual(stage((1300, 100, 400, 300), [LAPTOP, DESK]), [LAPTOP, DESK])
        self.assertEqual(stage((100, 800, 400, 300), [LAPTOP, DESK]), [])  # Below the laptop.

    def test_bounds(self):
        self.assertEqual(bounds([DESK]), DESK)
        self.assertEqual(bounds([LAPTOP, DESK]), (0, 0, 3286, 1080))
        self.assertEqual(bounds([(-1920, 200, 1920, 1080), LAPTOP]), (-1920, 0, 3286, 1280))

    def test_scale_factor(self):
        self.assertEqual(logical((2732, 101, 800, 601), 2), (1366, 50.5, 400, 300.5))
        self.assertEqual(stage(logical((2732, 101, 800, 601), 2), [LAPTOP, DESK]), [DESK])


class Veiled(unittest.TestCase):
    def test_bar_and_panel_stay_in_sight(self):
        rects = veiled([LAPTOP], [(BAR, 0), (PANEL, 0)])
        self.assertEqual(area(rects), 1366 * 768 - 560 * 58 - 520 * 250)
        for x, y in ((400, 700), (959, 757), (420, 440), (939, 689), (700, 500)):
            self.assertFalse(covers(rects, x, y), (x, y))
        for x, y in ((399, 700), (960, 757), (419, 440), (940, 689), (700, 695), (0, 0)):
            self.assertTrue(covers(rects, x, y), (x, y))
        for i, rect in enumerate(rects):  # Nothing is dimmed twice.
            self.assertFalse(any(overlaps(rect, other) for other in rects[i + 1:]))

    def test_round_corners_are_followed(self):
        rects = veiled([LAPTOP], [(PANEL, 16)])
        x, y, width, height = PANEL
        for cx, cy in ((x, y), (x + width - 1, y), (x, y + height - 1),
                       (x + width - 1, y + height - 1)):
            self.assertTrue(covers(rects, cx, cy))
        for px, py in ((x + 16, y), (x, y + 16), (x + 5, y + 5), (x + width - 1, y + 100)):
            self.assertFalse(covers(rects, px, py), (px, py))

    def test_other_monitor_is_covered_whole(self):
        self.assertEqual(veiled([DESK], [(BAR, 12), (PANEL, 12)]), [DESK])

    def test_panel_across_two_monitors(self):
        rects = veiled([LAPTOP, DESK], [((1266, 100, 300, 200), 0)])
        self.assertEqual(area(rects), 1366 * 768 + 1920 * 1080 - 300 * 200)

    def test_rows_of_small_and_square_shapes(self):
        self.assertEqual(rounded_rows(PANEL, 0), [PANEL])
        self.assertLessEqual(area(rounded_rows((0, 0, 10, 10), 40)), 100)
        self.assertEqual(subtract([(0, 0, 10, 10)], (-5, -5, 50, 50)), [])


class InSight(unittest.TestCase):
    def test_share_of_the_window(self):
        spared = [(BAR, 0), (PANEL, 0)]
        self.assertEqual(in_sight((10, 10, 300, 200), [LAPTOP], spared), 1)
        self.assertEqual(in_sight((500, 500, 100, 100), [LAPTOP], spared), 0)
        self.assertAlmostEqual(in_sight((500, 600, 100, 100), [LAPTOP], spared), .1)
        self.assertAlmostEqual(in_sight((370, 500, 100, 100), [LAPTOP], spared), .5)

    def test_only_what_the_monitors_have_counts(self):
        self.assertEqual(in_sight((-390, 100, 400, 300), [LAPTOP], [(PANEL, 0)]), 1)
        self.assertAlmostEqual(
            in_sight((1266, 100, 200, 100), [LAPTOP, DESK], [((1266, 0, 100, 768), 0)]), .5)


class Outline(unittest.TestCase):
    def test_around_the_window(self):
        self.assertEqual(outline((100, 100, 400, 300), LAPTOP, 4), (98, 98, 404, 304))

    def test_inside_the_screen_for_a_maximised_one(self):
        self.assertEqual(outline(LAPTOP, LAPTOP, 4), (2, 2, 1362, 764))
        self.assertEqual(outline((-50, 100, 400, 300), LAPTOP, 4), (2, 98, 350, 304))


class Preference(unittest.TestCase):
    def test_on_by_default_and_checked(self):
        self.assertIs(validate({})['highlight'], True)
        self.assertIs(validate({'previews': True})['highlight'], True)  # An older file.
        self.assertIs(validate({'highlight': False})['highlight'], False)
        with self.assertRaises(ValueError):
            validate({'highlight': 'sim'})


if __name__ == '__main__':
    unittest.main()
