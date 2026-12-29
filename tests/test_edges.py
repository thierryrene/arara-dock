import unittest

from araradock.bounce import shift
from araradock.core import DEFAULTS, reveal_hit, resolve, strut_values, validate
from araradock.edges import EDGES, beside, flip, leading, level, placed, upright

SCREEN = (0, 0, 1920, 1080)
UNDER_PANEL = (0, 32, 1920, 1048)  # as the top bar of GNOME leaves it
BAR, COLUMN = (900, 63), (73, 900)


def corners(rect):
    return rect[0], rect[1], rect[0] + rect[2], rect[1] + rect[3]


class Axes(unittest.TestCase):
    def test_which_edges_are_which(self):
        self.assertEqual([edge for edge in EDGES if upright(edge)], ['left', 'right'])
        self.assertEqual([edge for edge in EDGES if leading(edge)], ['left', 'top'])

    def test_mirrored_there_and_back(self):
        self.assertEqual(flip((1, 2, 30, 40)), (2, 1, 40, 30))
        self.assertEqual(flip(flip((1, 2, 30, 40))), (1, 2, 30, 40))
        self.assertEqual(level('top', (1, 2, 30, 40)), [(1, 2, 30, 40)])
        self.assertEqual(level('right', (1, 2, 30, 40), (5, 6, 7, 8)), [(2, 1, 40, 30), (6, 5, 8, 7)])

    def test_an_icon_jumps_away_from_every_edge(self):
        self.assertEqual({edge: shift(edge, 9) for edge in EDGES},
                         dict(left=9, right=-9, top=9, bottom=-9))


class Placement(unittest.TestCase):
    def test_centred_ten_pixels_from_the_edge(self):
        self.assertEqual(placed('top', SCREEN, BAR, 10), (510, 10))
        self.assertEqual(placed('bottom', SCREEN, BAR, 10), (510, 1007))
        self.assertEqual(placed('left', SCREEN, COLUMN, 10), (10, 90))
        self.assertEqual(placed('right', SCREEN, COLUMN, 10), (1837, 90))

    def test_below_the_panel_of_the_desktop(self):
        self.assertEqual(placed('top', UNDER_PANEL, BAR, 10), (510, 42))
        for edge in ('left', 'right'):  # The longest column there may be still starts below it.
            x, y = placed(edge, UNDER_PANEL, (73, 1048 - 24), 10)
            self.assertEqual((y, y + 1024), (44, 1068))

    def test_on_a_monitor_that_is_not_the_first(self):
        area = (1920, 200, 1366, 768)
        self.assertEqual(placed('left', area, (73, 700), 10), (1930, 234))
        self.assertEqual(placed('right', area, (73, 700), 10), (1920 + 1366 - 83, 234))
        self.assertEqual(placed('bottom', area, (700, 63), 10), (2253, 895))


class Panels(unittest.TestCase):
    def test_past_the_bar_and_centred_on_the_tile(self):
        size = (300, 200)
        for edge, bar, tile, corner in (
                ('top', (510, 10, 900, 63), (800, 15, 50, 50), (675, 83)),
                ('bottom', (510, 1007, 900, 63), (800, 1012, 50, 50), (675, 797)),
                ('left', (10, 90, 73, 900), (15, 500, 63, 50), (93, 425)),
                ('right', (1837, 90, 73, 900), (1842, 500, 63, 50), (1527, 425))):
            with self.subTest(edge=edge):
                self.assertEqual(beside(edge, bar, tile, size, 10, SCREEN), corner)

    def test_kept_inside_the_work_area(self):
        for edge, bar in (('left', (10, 44, 73, 1024)), ('right', (1837, 44, 73, 1024))):
            for y in (50, 1010):  # The first tile of the column, and the last.
                for size in ((320, 400), (700, 391), (160, 98)):
                    x, top = beside(edge, bar, (bar[0] + 5, y, 63, 50), size, 10, UNDER_PANEL)
                    left, high, right, low = corners((x, top, *size))
                    self.assertTrue(0 <= left and 32 <= high and right <= 1920 and low <= 1080)
                    self.assertTrue(left >= 93 or right <= 1827)  # And never over the bar.

    def test_a_panel_that_does_not_fit_shows_its_beginning(self):
        self.assertEqual(beside('left', (10, 44, 73, 600), (15, 50, 63, 50), (300, 2000), 10,
                                UNDER_PANEL), (93, 32))


class Struts(unittest.TestCase):
    """left, right, top, bottom, then where each of them starts and ends."""
    def test_side_edges_reserve_their_rows(self):
        self.assertEqual(strut_values(UNDER_PANEL, [SCREEN], 'left', 89, 1),
                         (89, 0, 0, 0, 32, 1079, 0, 0, 0, 0, 0, 0))
        self.assertEqual(strut_values(UNDER_PANEL, [SCREEN], 'right', 89, 1),
                         (0, 89, 0, 0, 0, 0, 32, 1079, 0, 0, 0, 0))
        self.assertEqual(strut_values(UNDER_PANEL, [SCREEN], 'left', 89, 2),
                         (178, 0, 0, 0, 64, 2159, 0, 0, 0, 0, 0, 0))

    def test_what_another_panel_took_first_is_counted(self):
        beside_a_panel = (64, 0, 1856, 1080)
        self.assertEqual(strut_values(beside_a_panel, [SCREEN], 'left', 89, 1)[0], 64 + 89)
        self.assertEqual(strut_values(beside_a_panel, [SCREEN], 'right', 89, 1)[1], 89)

    def test_not_on_an_edge_two_monitors_share(self):
        near, far = SCREEN, (1920, 0, 2560, 1440)
        both = [near, far]
        self.assertEqual(strut_values(near, both, 'left', 89, 1)[:6], (89, 0, 0, 0, 0, 1079))
        self.assertEqual(strut_values(far, both, 'right', 89, 1)[:8], (0, 89, 0, 0, 0, 0, 0, 1439))
        self.assertIsNone(strut_values(near, both, 'right', 89, 1))
        self.assertIsNone(strut_values(far, both, 'left', 89, 1))
        # A third of the height in common is enough to steal space from the other one.
        self.assertIsNone(strut_values((1920, 720, 1920, 1080), [near, (1920, 720, 1920, 1080)],
                                       'left', 89, 1))

    def test_counted_from_the_edge_of_the_whole_screen(self):
        upper, lower = (0, 0, 2560, 1440), (400, 1440, 1366, 768)
        both = [upper, lower]
        self.assertEqual(strut_values(lower, both, 'left', 89, 1),
                         (489, 0, 0, 0, 1440, 2207, 0, 0, 0, 0, 0, 0))
        self.assertEqual(strut_values(lower, both, 'right', 89, 1)[:8],
                         (0, 2560 - 1766 + 89, 0, 0, 0, 0, 1440, 2207))
        self.assertEqual(strut_values(upper, both, 'left', 89, 1)[:6], (89, 0, 0, 0, 0, 1439))


class Reveal(unittest.TestCase):
    def test_the_strip_is_the_column_of_the_edge(self):
        for px, hit in ((0, True), (6, True), (7, False)):
            self.assertEqual(reveal_hit('left', SCREEN, UNDER_PANEL, 100, 900, px, 500), hit, px)
        for px, hit in ((1919, True), (1914, True), (1913, False), (1920, False)):
            self.assertEqual(reveal_hit('right', SCREEN, UNDER_PANEL, 100, 900, px, 500), hit, px)
        for py, hit in ((99, False), (100, True), (1000, True), (1001, False)):
            self.assertEqual(reveal_hit('left', SCREEN, UNDER_PANEL, 100, 900, 0, py), hit, py)

    def test_on_the_other_monitor(self):
        other = (1920, 0, 1366, 768)
        self.assertTrue(reveal_hit('left', other, other, 50, 600, 1920, 300))
        self.assertFalse(reveal_hit('left', other, other, 50, 600, 0, 300))
        self.assertFalse(reveal_hit('right', other, other, 50, 600, 1919, 300))
        self.assertTrue(reveal_hit('right', other, other, 50, 600, 3285, 300))


class Preference(unittest.TestCase):
    def test_every_edge_also_in_profiles(self):
        self.assertEqual(DEFAULTS['edge'], 'top')
        for edge in ('top', 'bottom', 'left', 'right'):
            prefs = validate({'edge': edge, 'profiles': {'AUO:eDP-1': {'edge': edge}}})
            self.assertEqual((prefs['edge'], resolve(prefs, 'AUO:eDP-1', 0)['edge']), (edge, edge))
        with self.assertRaises(ValueError):
            validate({'edge': 'middle'})

    def test_older_settings_stay_where_they_were(self):
        self.assertEqual(validate({'theme': 'neve'})['edge'], 'top')
        self.assertEqual(validate({'edge': 'bottom', 'size': 52})['edge'], 'bottom')


if __name__ == '__main__':
    unittest.main()
