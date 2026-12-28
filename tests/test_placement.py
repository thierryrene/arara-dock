import unittest

from araradock.core import recover, should_hide, validate
from araradock.placement import Watch, dodged, monitor_of, on_monitor

LAPTOP = (0, 0, 1366, 768)
DESK = (1366, 0, 1920, 1080)
MONITORS = [LAPTOP, DESK]
BAR = (400, 710, 560, 48)  # at the bottom of the laptop
MAXIMISED = (0, 27, 1366, 741)


class MonitorOfWindow(unittest.TestCase):
    def test_window_inside_one_monitor(self):
        self.assertEqual(monitor_of((10, 10, 400, 300), MONITORS), LAPTOP)
        self.assertEqual(monitor_of((1400, 900, 400, 150), MONITORS), DESK)

    def test_spanning_window_belongs_to_the_larger_share(self):
        self.assertEqual(monitor_of((1066, 100, 400, 300), MONITORS), LAPTOP)  # 300 of 400
        self.assertEqual(monitor_of((1266, 100, 400, 300), MONITORS), DESK)  # 300 of 400
        self.assertEqual(monitor_of((1166, 100, 400, 300), MONITORS), LAPTOP)  # even

    def test_share_is_an_area_not_a_width(self):
        # Wider on the laptop, but most of it hangs below the laptop's bottom edge.
        self.assertEqual(monitor_of((1066, 700, 500, 300), MONITORS), DESK)

    def test_window_no_monitor_shows(self):
        self.assertIsNone(monitor_of((5000, 0, 100, 100), MONITORS))
        self.assertIsNone(monitor_of((0, 800, 400, 200), MONITORS))  # under the smaller one
        self.assertIsNone(monitor_of((0, 0, 100, 100), []))

    def test_filter(self):
        inside, spanning = (10, 10, 400, 300), (1266, 100, 400, 300)
        self.assertTrue(on_monitor(inside, MONITORS, LAPTOP))
        self.assertFalse(on_monitor(inside, MONITORS, DESK))
        self.assertTrue(on_monitor(spanning, MONITORS, DESK))
        self.assertFalse(on_monitor(spanning, MONITORS, LAPTOP))
        self.assertTrue(on_monitor((5000, 0, 100, 100), MONITORS, LAPTOP))


class DodgeMaximised(unittest.TestCase):
    def test_maximised_or_full_screen_over_the_bar(self):
        self.assertTrue(dodged(MAXIMISED, True, False, False, BAR))
        self.assertTrue(dodged(LAPTOP, False, True, False, BAR))

    def test_ordinary_or_minimised_window(self):
        self.assertFalse(dodged(MAXIMISED, False, False, False, BAR))
        self.assertFalse(dodged(MAXIMISED, True, False, True, BAR))
        self.assertFalse(dodged(LAPTOP, False, True, True, BAR))

    def test_maximised_on_the_other_monitor(self):
        self.assertFalse(dodged(DESK, True, False, False, BAR))
        self.assertFalse(dodged(DESK, False, True, False, BAR))
        self.assertTrue(dodged(DESK, True, False, False, (2000, 1022, 560, 48)))
        self.assertFalse(dodged(MAXIMISED, True, False, False, (2000, 1022, 560, 48)))

    def test_full_screen_spanning_both_monitors(self):
        self.assertTrue(dodged((0, 0, 3286, 1080), False, True, False, BAR))

    def test_rule(self):
        # mode, fullscreen, covered, hovered, busy
        self.assertTrue(should_hide('dodge', False, True, False, False))
        self.assertFalse(should_hide('dodge', False, False, False, False))
        self.assertFalse(should_hide('dodge', False, True, True, False))
        self.assertFalse(should_hide('dodge', False, True, False, True))


class Preferences(unittest.TestCase):
    def test_new_values_and_old_files(self):
        self.assertFalse(validate({})['monitor_windows'])
        self.assertEqual(validate({})['hide'], 'none')
        prefs = validate(dict(hide='dodge', monitor_windows=True,
                              profiles={'a:b': dict(hide='dodge')}))
        self.assertEqual((prefs['hide'], prefs['monitor_windows']), ('dodge', True))
        kept, damaged = recover(dict(monitor_windows='sim', hide='dodge'))
        self.assertEqual((kept['monitor_windows'], kept['hide'], damaged), (False, 'dodge', True))


class Emitter:
    def __init__(self, xid=0, pid=1, windows=()):
        self.xid, self.pid, self.windows, self.handlers = xid, pid, windows, {}
        self.maximized = self.fullscreen = False

    def connect(self, name, handler):
        key = object()
        self.handlers[key] = name, handler
        return key

    def disconnect(self, key):
        del self.handlers[key]

    def emit(self, name, *args):
        for found, handler in list(self.handlers.values()):
            if found == name:
                handler(self, *args)

    def get_xid(self):
        return self.xid

    def get_pid(self):
        return self.pid

    def get_windows(self):
        return list(self.windows)

    def is_maximized(self):
        return self.maximized

    def is_fullscreen(self):
        return self.fullscreen


class Watching(unittest.TestCase):
    def test_follows_windows_and_lets_go(self):
        first, own, late = Emitter(1), Emitter(2, pid=9), Emitter(3)
        screen, calls = Emitter(windows=[first, own]), []
        watch = Watch(screen, lambda: calls.append(1), 9)
        self.assertEqual(own.handlers, {})
        for name in Watch.SIGNALS:
            first.emit(name)
        screen.emit('active-workspace-changed', None)
        self.assertEqual(len(calls), 3)
        screen.emit('window-opened', late)
        late.emit('state-changed')
        screen.emit('window-closed', late)
        self.assertEqual((len(calls), late.handlers), (6, {}))
        watch.stop()
        self.assertEqual((first.handlers, screen.handlers), ({}, {}))

    def test_dragging_an_ordinary_window_costs_nothing(self):
        window, calls = Emitter(1), []
        watch = Watch(Emitter(windows=[window]), lambda: calls.append(1), 9)
        for _ in range(60):
            window.emit('geometry-changed')
        self.assertEqual(calls, [])
        for state in ('maximized', 'fullscreen'):  # On its way to another monitor, say.
            setattr(window, state, True)
            window.emit('geometry-changed')
            setattr(window, state, False)
        self.assertEqual(len(calls), 2)
        watch.stop()
        self.assertEqual(window.handlers, {})


if __name__ == '__main__':
    unittest.main()
