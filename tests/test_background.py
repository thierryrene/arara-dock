import threading
import time
import unittest

from gi.repository import GLib

from araradock import background


class Work(unittest.TestCase):
    def test_quick_work_is_done_at_once(self):
        seen = []
        self.assertTrue(background.run(lambda: 7, seen.append, grace=5000))
        self.assertEqual(seen, [7])

    def test_slow_work_never_holds_the_caller(self):
        gate, seen = threading.Event(), []
        self.addCleanup(gate.set)

        def work():
            gate.wait(10)
            return threading.current_thread()

        start = time.monotonic()
        self.assertFalse(background.run(work, seen.append, grace=20))
        self.assertLess(time.monotonic() - start, 5)
        gate.set()
        context, end = GLib.MainContext.default(), time.monotonic() + 10
        while not seen and time.monotonic() < end:
            context.iteration(False)
            time.sleep(.005)
        self.assertEqual(len(seen), 1)  # Delivered once, by the main loop.
        self.assertIsNot(seen[0], threading.current_thread())


if __name__ == '__main__':
    unittest.main()
