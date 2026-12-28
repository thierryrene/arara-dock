"""LauncherEntry state, redraw rate and matching. No display and no bus."""
import unittest
from araradock.core import Entry, Matcher, validate
from araradock.entries import (INTERVAL, MAX_APPS, MAX_PER_SENDER, Mark, Model, Throttle,
                               app_id, asks_again, mark, place)

MAIL = 'application://mail.desktop'


class Values(unittest.TestCase):
    def test_uri(self):
        self.assertEqual(app_id(MAIL), 'mail.desktop')
        for uri in (None, 7, '', 'mail.desktop', 'file://mail.desktop', 'application://',
                    'application://.desktop', 'application://../mail.desktop',
                    'application://mail', 'application://' + 'a'*300 + '.desktop'):
            self.assertIsNone(app_id(uri), uri)

    def test_invalid_values_keep_the_previous_ones(self):
        model = Model()
        model.update(':1.1', MAIL, {'count': 3, 'count-visible': True,
                                    'progress': .5, 'progress-visible': True})
        for bad in ({'count': -1}, {'count': True}, {'count': '4'}, {'count': 2.5},
                    {'progress': float('nan')}, {'progress': float('inf')}, {'progress': 1.5},
                    {'progress': -.1}, {'progress': 'x'}, {'count-visible': 0},
                    {'urgent': 'yes'}, {'quicklist': '/menu'}, {}):
            self.assertIsNone(model.update(':1.1', MAIL, bad), bad)
        self.assertEqual(model.mark('mail.desktop'), Mark('3', 50, False))
        # One bad field does not spoil the good ones of the same signal.
        model.update(':1.1', MAIL, {'count': -5, 'progress': 1})
        self.assertEqual(model.mark('mail.desktop'), Mark('3', 100, False))

    def test_what_is_shown(self):
        model = Model()
        show = lambda **values: (model.update(':1.1', MAIL, values),
                                 model.mark('mail.desktop'))[1]
        self.assertIsNone(show(count=4))  # Not visible yet.
        self.assertEqual(show(**{'count-visible': True}), Mark('4'))
        self.assertEqual(show(count=1000), Mark('99+'))
        self.assertIsNone(show(count=0))
        self.assertEqual(show(urgent=True), Mark(urgent=True))
        self.assertEqual(show(**{'progress-visible': True, 'urgent': False}), Mark('', 0))
        self.assertIsNone(show(**{'progress-visible': False}))

    def test_a_higher_counter_asks_again_only_while_urgent(self):
        up = lambda count: Mark(count, None, True)
        for old, new in ((up('1'), up('2')), (up('9'), up('10')), (up('99'), up('99+'))):
            self.assertTrue(asks_again(old, new), (old, new))
        # The flag and the first count of one request may come as two signals.
        for old, new in ((None, up('1')), (up(''), up('1')), (Mark('1'), up('2')),
                         (up('1'), Mark('2')), (up('2'), up('1')), (up('2'), up('2')),
                         (up('3'), Mark('3', 50, True)), (up('99+'), up('99+')), (up('1'), None)):
            self.assertFalse(asks_again(old, new), (old, new))

    def test_sender_leaving_and_replacement(self):
        model = Model()
        model.update(':1.1', MAIL, {'count': 2, 'count-visible': True})
        model.update(':1.1', 'application://files.desktop', {'urgent': True})
        model.update(':1.2', MAIL, {'progress': .2, 'progress-visible': True})
        self.assertEqual(model.mark('mail.desktop'), Mark('', 20))  # Nothing of :1.1 left.
        self.assertEqual(model.forget(':1.1'), ['files.desktop'])
        self.assertIsNone(model.mark('files.desktop'))
        self.assertEqual(model.senders(), {':1.2'})
        self.assertEqual(model.forget(':1.2'), ['mail.desktop'])
        self.assertEqual(model.states, {})

    def test_tracked_applications_are_bounded(self):
        model = Model()
        for n in range(MAX_APPS + 5):
            model.update(':1.%d' % n, 'application://app%d.desktop' % n, {'urgent': True})
        self.assertEqual(len(model.states), MAX_APPS)
        self.assertEqual(model.update(':1.0', 'application://app0.desktop', {'urgent': False}),
                         'app0.desktop')

    def test_one_sender_cannot_keep_the_others_out(self):
        model = Model()
        for n in range(MAX_APPS * 2):
            model.update(':1.5', 'application://x%d.desktop' % n, {'urgent': True})
        self.assertEqual(len(model.states), MAX_PER_SENDER)
        self.assertEqual(model.update(':1.9', MAIL, {'count': 3, 'count-visible': True}),
                         'mail.desktop')
        self.assertIsNone(model.update(':1.5', MAIL, {'urgent': True}))  # Not by taking over.
        self.assertEqual(model.mark('mail.desktop'), Mark('3'))
        self.assertEqual(model.update(':1.5', 'application://x0.desktop', {'progress': .5}),
                         'x0.desktop')  # Its own are still updated.

    def test_nothing_to_show_takes_no_place(self):
        model = Model()
        self.assertIsNone(model.update(':1.5', MAIL, {'count': 0}))
        self.assertEqual(model.states, {})
        model.update(':1.5', MAIL, {'count': 2, 'count-visible': True})
        model.update(':1.5', MAIL, {'count-visible': False})
        self.assertEqual(model.senders(), {':1.5'})  # The number is kept for later.
        self.assertEqual(model.update(':1.5', MAIL, {'count': 0}), 'mail.desktop')
        self.assertEqual((model.states, model.senders()), ({}, set()))

    def test_preference(self):
        self.assertTrue(validate({})['badges'])
        self.assertFalse(validate({'badges': False})['badges'])
        with self.assertRaises(ValueError):
            validate({'badges': 1})


class Rate(unittest.TestCase):
    def test_a_burst_is_drawn_at_the_limit_and_ends_on_the_last_value(self):
        now, timers, seen, value = [100.0], [], [], [0]
        throttle = Throttle(lambda key: seen.append(value[0]) or True, clock=lambda: now[0],
                            later=lambda ms, call, key: timers.append((now[0] + ms/1000, call, key))
                            or len(timers), cancel=lambda timer: None)
        for step in range(100):  # One second of updates every 10 ms.
            value[0] = step
            throttle.ask('a')
            now[0] += .01
            for timer in [t for t in timers if t[0] <= now[0]]:
                timers.remove(timer)
                timer[1](timer[2])
        now[0] += INTERVAL
        for _, call, key in timers:
            call(key)
        self.assertLessEqual(len(seen), 1/INTERVAL + 2)
        self.assertEqual((seen[0], seen[-1]), (0, 99))
        self.assertFalse(throttle.timers)

    def test_each_launcher_has_its_own_limit_and_unchanged_values_do_not_count(self):
        seen, timers, cancelled, draws = [], [], [], [False]
        throttle = Throttle(lambda key: seen.append(key) or draws[0], clock=lambda: 5.0,
                            later=lambda *args: timers.append(args) or 9,
                            cancel=cancelled.append)
        throttle.ask('a')
        throttle.ask('a')  # Nothing was drawn, so nothing has to wait.
        draws[0] = True
        throttle.ask('a')
        throttle.ask('b')
        throttle.ask('a')
        throttle.ask('a')
        self.assertEqual((seen, len(timers)), (['a', 'a', 'a', 'b'], 1))
        throttle.close()
        self.assertEqual(cancelled, [9])


class Placement(unittest.TestCase):
    def setUp(self):
        self.entries = [Entry('firefox_firefox.desktop', 'firefox', 'Firefox', 'env'),
                        Entry('org.gnome.Nautilus.desktop', None, 'Arquivos', 'nautilus'),
                        Entry('writer.desktop', None, 'Writer', 'office')]
        self.installed = {e.id: e for e in self.entries}
        self.installed['nautilus-other.desktop'] = None
        self.catalog = Matcher(self.entries)
        self.tiles = {e.id: e for e in self.entries}

    def placed(self, *ids):
        marks = {key: Mark(str(n + 1)) for n, key in enumerate(ids)}
        found = place(marks, self.tiles, self.installed, self.catalog)
        return {tile: value.count for tile, value in found.items()}

    def test_exact_id_and_matcher_rules(self):
        self.assertEqual(self.placed('writer.desktop'), {'writer.desktop': '1'})
        self.assertEqual(self.placed('firefox.desktop'), {'firefox_firefox.desktop': '1'})
        self.assertEqual(self.placed('nautilus.desktop'), {'org.gnome.Nautilus.desktop': '1'})
        self.assertEqual(self.placed('unknown.desktop'), {})
        self.assertEqual(self.placed('nautilus-other.desktop'), {})  # Installed: itself only.
        self.assertEqual(self.placed('firefox_firefox.desktop', 'firefox.desktop'),
                         {'firefox_firefox.desktop': '1'})

    def test_tile_without_a_desktop_entry(self):
        self.tiles['my-tool'] = None
        self.assertEqual(self.placed('My_Tool.desktop'), {'my-tool': '1'})

    def test_web_app_never_marks_its_browser(self):
        self.tiles['google-chrome.desktop'] = Entry('google-chrome.desktop', 'google-chrome',
                                                    'Google Chrome', 'google-chrome')
        self.assertEqual(self.placed('chrome-%s-Default.desktop' % ('a'*32)), {})


if __name__ == '__main__':
    unittest.main()
