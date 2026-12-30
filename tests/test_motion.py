import unittest

from araradock.motion import Tween, out


class Stage:
    """Stands for a widget and for its frame clock: a frame comes when it is told to."""
    def __init__(self, mapped=True):
        self.mapped, self.now, self.step, self.steps = mapped, 0, None, 0

    def connect(self, signal, handler):
        self.unmap = handler

    def get_mapped(self):
        return self.mapped

    def add_tick_callback(self, step):
        self.step = step
        return 7

    def remove_tick_callback(self, tick):
        assert tick == 7 and self.step
        self.step = None

    def get_frame_time(self):
        return self.now

    def frame(self, ms=0):
        self.now += ms * 1000
        if self.step and not self.step(self, self):
            self.step = None


class Movement(unittest.TestCase):
    def setUp(self):
        self.stage, self.seen, self.moves = Stage(), [], True
        self.tween = Tween(self.stage, self.seen.append, lambda: self.moves)

    def test_curve(self):
        self.assertEqual((out(0), out(1)), (0, 1))
        steps = [out(n / 20) for n in range(21)]
        gains = [b - a for a, b in zip(steps, steps[1:])]
        self.assertEqual(gains, sorted(gains, reverse=True))
        self.assertGreater(gains[-1], 0)

    def test_arrives_and_then_nothing_runs(self):
        ends = []
        self.tween.to(10, 100, lambda: ends.append(self.tween.value))
        self.assertTrue(self.tween.running)
        self.stage.now = 5e6  # A late first frame does not eat the movement.
        for _ in range(6):
            self.stage.frame(20)
        self.assertEqual(self.seen[0], 0)
        self.assertEqual(self.seen, sorted(self.seen))
        self.assertEqual((self.seen[-1], self.tween.value, ends), (10, 10, [10]))
        self.assertFalse(self.tween.running)
        self.assertIsNone(self.stage.step)

    def test_turns_back_from_where_it_is(self):
        self.tween.to(1, 100)
        for _ in range(3):
            self.stage.frame(20)
        middle = self.tween.value
        self.assertTrue(0 < middle < 1)
        self.tween.to(0, 100)
        self.stage.frame(20)
        self.assertEqual(self.seen[-1], middle)
        for _ in range(5):
            self.stage.frame(20)
        self.assertEqual((self.seen[-1], self.stage.step), (0, None))

    def test_at_once_where_nothing_moves(self):
        ends = []
        self.moves = False
        self.tween.to(1, 100, lambda: ends.append(1))
        self.assertEqual((self.seen, ends, self.stage.step), ([1], [1], None))
        self.moves, self.stage.mapped = True, False
        self.tween.to(0, 100, lambda: ends.append(0))
        self.assertEqual((self.seen, ends, self.stage.step), ([1, 0], [1, 0], None))

    def test_out_of_sight_it_is_over(self):
        ends = []
        self.tween.to(1, 100, lambda: ends.append(1))
        self.stage.frame()
        self.stage.unmap(self.stage)
        self.assertEqual((self.seen[-1], ends, self.stage.step), (1, [1], None))
        self.stage.unmap(self.stage)
        self.assertEqual(ends, [1])

    def test_a_new_goal_forgets_the_end_of_the_old_one(self):
        ends = []
        self.tween.to(1, 100, lambda: ends.append('old'))
        self.stage.frame()
        self.tween.to(0, 100, lambda: ends.append('new'))
        self.assertEqual((self.tween.value, ends, self.stage.step), (0, ['new'], None))


if __name__ == '__main__':
    unittest.main()
