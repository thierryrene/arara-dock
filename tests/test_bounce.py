import unittest

from araradock.bounce import CALLS, PATIENCE, PERIOD, Bounce, height, peak, shift
from araradock.core import DEFAULTS, validate

FRAME = 1 / 60


class Motion(unittest.TestCase):
    def test_one_bounce(self):
        self.assertEqual((height(-1), height(0)), (0, 0))
        self.assertAlmostEqual(height(PERIOD / 2), 1)
        self.assertAlmostEqual(height(PERIOD), 0)
        self.assertTrue(.6 <= PERIOD <= .7)
        # Under gravity: half way up in time is already three quarters of the way in height.
        self.assertAlmostEqual(height(PERIOD / 4), .75)
        self.assertAlmostEqual(height(PERIOD * 3 / 4), .75)
        speeds = [height((n+1) * PERIOD/20) - height(n * PERIOD/20) for n in range(20)]
        changes = [b - a for a, b in zip(speeds, speeds[1:])]
        for change in changes:
            self.assertAlmostEqual(change, changes[0])
        self.assertLess(changes[0], 0)

    def test_repeats_and_never_goes_below_the_bar(self):
        for n in range(400):
            t = n * .0137
            self.assertTrue(0 <= height(t) <= 1, t)
            self.assertAlmostEqual(height(t), height(t + 3*PERIOD))

    def test_direction_and_room(self):
        self.assertEqual((shift('top', 5), shift('bottom', 5)), (5, -5))
        self.assertEqual((peak(42, 40), peak(52, 21), peak(42, -3)), (21, 21, 0))


class Reasons(unittest.TestCase):
    def run_until_rest(self, bounce, start=100, limit=20):
        """(seconds in the air, bounces, last height) of frames until the icon rests."""
        now, last, bounces, rising = start, 0, 0, False
        while now - start < limit:
            rise = bounce.rise(now)
            if rise is None:
                return now - start, bounces, last
            if rise > last and not rising:
                bounces += 1
            rising, last = rise > last, rise
            now += FRAME
        self.fail('still bouncing')

    def test_attention_is_three_bounces(self):
        bounce = Bounce()
        bounce.call()
        time, bounces, last = self.run_until_rest(bounce)
        self.assertEqual((bounces, CALLS), (3, 3))
        self.assertAlmostEqual(time, 3 * PERIOD, delta=2*FRAME)
        self.assertLess(last, .15)  # One frame before the ground, never in mid air.

    def test_a_new_request_bounces_three_more_without_a_jump(self):
        bounce = Bounce()
        bounce.call()
        self.assertEqual(bounce.rise(0), 0)
        before = bounce.rise(1.4 * PERIOD)
        bounce.call()
        self.assertEqual(bounce.rise(1.4 * PERIOD), before)
        self.assertIsNotNone(bounce.rise(4.9 * PERIOD))
        self.assertIsNone(bounce.rise(5.01 * PERIOD))

    def test_opening_stops_at_the_first_landing_after_the_window(self):
        bounce = Bounce()
        bounce.open()
        bounce.rise(0)
        self.assertGreater(bounce.rise(2.3 * PERIOD), .5)
        bounce.opened()
        self.assertGreater(bounce.rise(2.5 * PERIOD), .9)
        self.assertGreater(bounce.rise(2.99 * PERIOD), 0)
        self.assertIsNone(bounce.rise(3.01 * PERIOD))

    def test_opening_gives_up_by_itself(self):
        bounce = Bounce()
        bounce.open()
        time = self.run_until_rest(bounce)[0]
        self.assertTrue(PATIENCE <= time <= PATIENCE + PERIOD + 2*FRAME, time)

    def test_nothing_leaves_the_ground_for_a_launch_that_failed(self):
        bounce = Bounce()
        bounce.open()
        bounce.opened()
        self.assertIsNone(bounce.rise(3))

    def test_an_answer_only_ends_its_own_reason(self):
        bounce = Bounce()
        bounce.open()
        bounce.call()
        bounce.rise(0)
        bounce.rise(.5 * PERIOD)
        bounce.answered()
        self.assertIsNotNone(bounce.rise(3.5 * PERIOD))  # Still opening.
        bounce.call()
        bounce.opened()
        self.assertIsNotNone(bounce.rise(6.9 * PERIOD))  # Three more for the request.
        self.assertIsNone(bounce.rise(7.01 * PERIOD))

    def test_time_counts_from_the_first_frame(self):
        bounce = Bounce()
        bounce.call()
        self.assertEqual(bounce.rise(1234.5), 0)


class Preference(unittest.TestCase):
    def test_on_by_default_and_validated(self):
        self.assertIs(DEFAULTS['bounce'], True)
        self.assertIs(validate({'theme': 'neve'})['bounce'], True)
        self.assertIs(validate({'bounce': False})['bounce'], False)
        with self.assertRaises(ValueError):
            validate({'bounce': 1})


if __name__ == '__main__':
    unittest.main()
