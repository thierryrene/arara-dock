import unittest

from araradock.launcher import (REPEAT_MS, SESSION_MS, Attention, Places, Wheel, forget,
                                menu_model, new_window_action, place, recent, shorten, touch)


class History(unittest.TestCase):
    def test_most_recently_used_first(self):
        history = [1, 2, 3]
        touch(history, 3)
        touch(history, None)
        touch(history, 4)
        forget(history, 2)
        forget(history, 9)
        self.assertEqual(history, [4, 3, 1])
        self.assertEqual(recent((1, 7, 3, 8, 4), history), [4, 3, 1, 7, 8])


class Turning(unittest.TestCase):
    def setUp(self):
        self.wheel, self.history, self.active = Wheel(), [1, 2, 3], 1

    def turn(self, step, time, xids=(1, 2, 3), key='app'):
        target = self.wheel.turn(key, xids, self.history, self.active, step, time)
        if target is not None:  # What the window manager and the dock would do next.
            self.active = target
            touch(self.history, target)
        return target

    def test_walks_every_window_both_ways(self):
        self.assertEqual([self.turn(1, n * 300) for n in range(4)], [2, 3, 1, 2])
        self.assertEqual([self.turn(-1, n * 300) for n in range(4, 7)], [1, 3, 2])

    def test_fast_wheel_is_limited(self):
        self.assertEqual(self.turn(1, 1000), 2)
        for time in range(1010, 1000 + REPEAT_MS, 10):
            self.assertIsNone(self.turn(1, time))
        self.assertEqual(self.turn(1, 1000 + REPEAT_MS), 3)

    def test_order_is_read_again_after_a_pause_or_a_click_elsewhere(self):
        self.assertEqual((self.turn(1, 0), self.turn(1, 300)), (2, 3))
        self.assertEqual(self.turn(1, 300 + SESSION_MS), 2)  # 3, 2, 1: the one before.
        self.active = 9
        touch(self.history, 9)
        self.assertEqual(self.turn(1, 600 + SESSION_MS), 2)  # Back to the last used one.

    def test_unfocused_app(self):
        self.active = None
        self.assertEqual(self.turn(1, 0), 1)
        self.active = None
        self.assertEqual(self.turn(-1, 5000), 3)

    def test_activation_still_on_its_way(self):
        self.assertEqual(self.wheel.turn('app', (1, 2, 3), self.history, 1, 1, 0), 2)
        self.assertEqual(self.wheel.turn('app', (1, 2, 3), self.history, 1, 1, 300), 3)

    def test_nothing_to_do(self):
        self.assertIsNone(self.turn(1, 0, xids=()))
        self.assertIsNone(self.turn(1, 0, xids=(1,)))  # The only window already has focus.
        self.active = None
        self.assertEqual(self.turn(1, 300, xids=(1,)), 1)

    def test_another_icon_starts_over(self):
        self.assertEqual(self.turn(1, 0), 2)
        # Not held back by the repeat limit, and in the order as it is now: 2, 1, 3.
        self.assertEqual(self.turn(1, 10, key='other'), 1)


class Menu(unittest.TestCase):
    def test_new_window_action(self):
        for name in ('new-window', 'NewWindow', 'new_window', 'new-empty-window'):
            self.assertEqual(new_window_action(['other', name]), name)
        self.assertIsNone(new_window_action(['new-private-window', 'compose']))

    def summary(self, *args, **kwargs):
        return [(item.kind, item.label) for item in menu_model(*args, **kwargs)]

    def test_running_application(self):
        actions = [('new-window', 'New Window'), ('private', 'Janela anônima')]
        items = menu_model(actions, [(1, 'Um', False), (2, 'Dois', True)], 'unpin', True)
        self.assertEqual([(i.kind, i.label) for i in items], [
            ('action', 'Janela anônima'), ('separator', ''), ('window', 'Um'),
            ('window', 'Dois'), ('separator', ''), ('open', 'Nova janela'),
            ('unpin', 'Desafixar'), ('separator', ''), ('close', 'Fechar todas')])
        self.assertEqual((items[0].arg, items[3].active, items[-1].arg), ('private', True, (1, 2)))

    def test_idle_pin_and_unknown_application(self):
        self.assertEqual(self.summary([], [], 'unpin', True),
                         [('open', 'Abrir'), ('unpin', 'Desafixar')])
        self.assertEqual(self.summary([], [(5, '', False)]),
                         [('window', 'Janela'), ('separator', ''), ('close', 'Fechar')])
        self.assertEqual(self.summary([], []), [])

    def test_titles_are_shortened(self):
        self.assertEqual(shorten('a\n  b'), 'a b')
        self.assertEqual(len(shorten('x' * 100)), 48)


class Moving(unittest.TestCase):
    WINDOWS = [(1, 'Um', False), (2, 'Dois', False)]

    def move(self, places, windows=WINDOWS):
        items = menu_model([], windows, places=places)
        return next((i for i in items if i.kind == 'submenu'), None)

    def test_nowhere_to_go(self):
        for places in (Places(), Places(('',), 0, ('A',), 0, False)):
            self.assertIsNone(self.move(places))
        self.assertIsNone(self.move(Places(('', ''), 0), windows=[]))

    def test_workspaces_monitors_and_everywhere(self):
        found = self.move(Places(('', 'Casa'), 0, ('', 'Externo'), 1, False))
        self.assertEqual(found.label, 'Mover 2 janelas para')
        self.assertEqual([(i.kind, i.label, i.mark) for i in found.sub], [
            ('space', 'Espaço 1', True), ('space', 'Casa', False), ('separator', '', None),
            ('monitor', 'Monitor 1', False), ('monitor', 'Monitor 2 · Externo', True),
            ('separator', '', None), ('everywhere', 'Todos os espaços', False)])
        self.assertEqual((found.sub[1].arg, found.sub[-1].arg), (((1, 2), 1), ((1, 2), True)))

    def test_only_monitors_and_a_single_window(self):
        found = self.move(Places(('',), 0, ('', ''), None, False), windows=self.WINDOWS[:1])
        self.assertEqual(found.label, 'Mover janela para')
        self.assertEqual([(i.kind, i.mark) for i in found.sub],
                         [('monitor', False), ('monitor', False)])

    def test_order_of_the_menu(self):
        items = menu_model([('a', 'Ação')], self.WINDOWS, 'pin', True, Places(('', ''), None),
                           [('file:///a', 'a', '~')])
        self.assertEqual([i.label or i.kind for i in items], [
            'Ação', 'Arquivos recentes', 'separator', 'Um', 'Dois', 'Mover 2 janelas para',
            'separator', 'Nova janela', 'Fixar no dock', 'separator', 'Fechar todas'])
        self.assertEqual(items[1].sub[0][:3], ('recent', 'a', 'file:///a'))
        self.assertEqual(items[1].sub[0].tip, '~')


class Placing(unittest.TestCase):
    LEFT, RIGHT = (0, 30, 1000, 770), (1000, 0, 2000, 1100)

    def test_keeps_size_and_relative_place(self):
        self.assertEqual(place((0, 30, 400, 300), self.LEFT, self.RIGHT), (1000, 0, 400, 300))
        self.assertEqual(place((600, 500, 400, 300), self.LEFT, self.RIGHT), (2600, 800, 400, 300))
        self.assertEqual(place((300, 265, 400, 300), self.LEFT, self.RIGHT), (1800, 400, 400, 300))

    def test_shrinks_only_what_does_not_fit(self):
        self.assertEqual(place((1500, 100, 1600, 600), self.RIGHT, self.LEFT)[::2], (0, 1000))
        self.assertEqual(place((1500, 100, 1600, 600), self.RIGHT, self.LEFT)[3], 600)

    def test_outside_the_work_area_is_brought_in(self):
        self.assertEqual(place((-200, 900, 400, 300), self.LEFT, self.RIGHT), (1000, 800, 400, 300))
        self.assertEqual(place((0, 30, 1000, 770), self.LEFT, self.RIGHT), (1000, 0, 1000, 770))


class Urgency(unittest.TestCase):
    def test_each_request_is_signalled_once(self):
        attention = Attention()
        attention.update(1, True)
        self.assertEqual(attention.check((1, 2)), (True, True))
        attention.update(1, True)  # Still the same request.
        self.assertEqual(attention.check((1,)), (True, False))
        attention.update(1, False)
        self.assertEqual(attention.check((1,)), (False, False))
        attention.update(1, True)
        self.assertEqual(attention.check((1,)), (True, True))

    def test_hidden_requests_wait_and_old_ones_stay_quiet(self):
        attention = Attention()
        attention.update(3, True)
        self.assertEqual(attention.check(()), (False, False))  # On another workspace.
        self.assertEqual(attention.check((3,)), (True, True))
        attention.update(4, True, signal=False)
        self.assertEqual(attention.check((4,)), (True, False))

    def test_a_dialog_asks_through_its_listed_window(self):
        attention = Attention()
        attention.update(9, True, owner=1)
        self.assertEqual(attention.check((2,)), (False, False))
        self.assertEqual(attention.check((1, 2)), (True, True))
        self.assertEqual(attention.check((1,)), (True, False))
        attention.update(1, True)
        attention.update(8, True, owner=2)
        attention.seen(1)  # Answers for the window and its dialog, not for the others.
        self.assertEqual((attention.check((1,)), attention.check((2,))),
                         ((False, False), (True, True)))
        attention.update(9, True, owner=1)
        attention.seen(9)
        attention.update(8, False)  # Closed.
        self.assertEqual((attention.asking, attention.owners), ({}, {}))


if __name__ == '__main__':
    unittest.main()
