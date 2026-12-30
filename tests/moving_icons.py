"""Movement of the icons: places, arrivals, marks, badges and the trash."""
import math
from types import SimpleNamespace
from unittest.mock import patch

import cairo

from araradock.dock import GLib
from araradock.glass import ink, paint_icon, rounded


def settle(ms=300):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


def painted(widget):
    canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, widget.get_allocated_width(),
                                widget.get_allocated_height())
    widget.draw(cairo.Context(canvas))
    canvas.flush()
    return bytes(canvas.get_data())


class MovingIcons:
    def moving_bar(self, **changes):
        self.dock.saved = dict(self.prefs, **changes)
        self.dock.build()
        settle()

    def pin(self, pins):
        """New pins on the bar as it stands, up to the first frame that shows them."""
        self.dock.prefs['pins'] = pins
        self.dock.apps.reload()
        self.first_frame()

    def first_frame(self):
        for _ in range(100):
            if self.dock.shelf.before is None:
                return
            settle(5)
        self.fail('the change was never painted')

    def spots(self):
        """Where each thing on the bar is painted, along it and on the screen."""
        return self.dock.shelf.places()

    def held(self):
        """The frame clock does not move anything: the test does."""
        return patch('araradock.motion.Tween.to', lambda tween, goal, ms, *_:
                     setattr(tween, 'goal', goal))

    def ticking(self):
        shelf, apps = self.dock.shelf, self.dock.apps
        owners = apps.launchers() + [self.dock.widgets['trash']]
        return [t for t in [shelf.travel] + [getattr(owner, name, None) for owner in owners
                for name in ('arrival', 'opened', 'stretched', 'popped', 'swelling')]
                if t and t.running]

    def test_icons_glide_to_their_new_places(self):
        for edge in ('bottom', 'left'):
            with self.subTest(edge=edge):
                first, second, third = self.icons[:3]
                self.moving_bar(edge=edge, pins=[first, third])
                shelf = self.dock.shelf
                old = self.spots()
                with patch.object(shelf.travel, 'to') as start:
                    self.pin([first, second, third])
                self.assertEqual(shelf.travel.value, 1)
                start.assert_called_once()
                at_start = self.spots()
                self.assertEqual({key: at_start[key] for key in old}, old)
                new = self.dock.apps.get_children()[1]
                self.assertEqual(new.group_key, second)
                shelf.travel.value = .5
                middle = self.spots()
                self.assertNotEqual(middle[third], old[third])
                # A second change on the way starts from what is painted.
                with patch.object(shelf.travel, 'to'):
                    self.pin([third, first])
                again = self.spots()
                for key in (first, third):
                    self.assertAlmostEqual(again[key], middle[key], delta=1)
                shelf.travel.to(0, 200)
                settle(600)
                self.assertEqual(shelf.travel.value, 0)
                rest = self.spots()
                self.assertLess(rest[third], rest[first])
                self.assertEqual(self.ticking(), [])

    def test_a_widget_that_comes_appears_where_it_lands(self):
        self.moving_bar(network=True, clipboard=True, trash=True)
        shelf, widgets = self.dock.shelf, self.dock.widgets
        come, other = widgets['clipboard'], widgets['network']
        come.hide()
        settle(400)
        before = self.spots()
        with self.held():
            come.show()
            self.first_frame()
            self.assertEqual((shelf.travel.value, shelf.fresh), (1, {come}))
            self.assertNotIn(come, shelf.away)
            self.assertEqual(self.spots()[other], before[other])
        shelf.travel.finish()
        self.assertEqual(self.ticking(), [])

    def test_icons_do_not_move_without_animations_or_on_a_hidden_bar(self):
        first, second, third = self.icons[:3]
        self.moving_bar(pins=[first], animations=False)
        self.pin([first, second, third])
        self.assertEqual((self.dock.shelf.travel.value, self.dock.shelf.away), (0, {}))
        self.assertEqual(self.ticking(), [])
        self.moving_bar(pins=[first])
        self.assertEqual(self.ticking(), [])  # The first build.
        self.dock.hide()
        self.dock.prefs['pins'] = [second, first]
        self.dock.apps.reload()
        self.assertIsNone(self.dock.shelf.before)
        self.dock.show()
        settle()
        self.assertEqual((self.ticking(), self.dock.shelf.travel.value), ([], 0))

    def test_new_icon_grows_in_and_leaves_nothing_running(self):
        first, second = self.icons[:2]
        self.moving_bar(pins=[first])
        with self.held():
            self.pin([first, second])
            tile = self.dock.apps.launchers()[1]
            tile.arrival.tick = -1  # On its way, as far as painting goes.
            unseen = painted(tile.image)
            tile.arrival.tick = None
        tile.arrival.value = 0
        self.assertFalse(any(unseen))
        tile.arrival.to(1, 160)
        settle(600)
        self.assertTrue(any(painted(tile.image)))
        self.assertEqual(self.ticking(), [])

    def test_marks_and_badge_move_and_rest_as_before(self):
        apps = self.dock.apps
        tile = apps.launchers()[0]
        style = tile.get_style_context()

        def state(xids, focused):
            had, was = bool(tile.xids), style.has_class('focused')
            tile.xids = xids
            (style.add_class if focused else style.remove_class)('focused')
            apps.play(tile, 'opened', had, bool(xids))
            apps.play(tile, 'stretched', was, focused)

        def plain(xids, focused):
            """The tile as painted by state alone."""
            kept = tile.__dict__.pop('opened', None), tile.__dict__.pop('stretched', None)
            tile.xids = xids
            (style.add_class if focused else style.remove_class)('focused')
            found = painted(tile.image)
            tile.opened, tile.stretched = kept
            return found

        closed = painted(tile.image)
        state((1,), False)
        self.assertEqual(len(self.ticking()), 1)
        settle(600)
        dot = painted(tile.image)
        state((1,), True)
        settle(600)
        dash = painted(tile.image)
        self.assertEqual(len({closed, dot, dash}), 3)
        self.assertEqual((dot, dash), (plain((1,), False), plain((1,), True)))
        state((), False)
        settle(600)
        self.assertEqual(painted(tile.image), closed)
        uri = 'application://' + tile.desktop_id
        self.dock.entries.update(':1.99', uri, {'count': 2, 'count-visible': True})
        for _ in range(100):
            if getattr(tile, 'popped', None):
                break
            settle(5)
        self.assertEqual(tile.popped.goal or tile.popped.value, 1)
        settle(600)
        self.assertEqual(self.ticking(), [])
        self.dock.entries.forget(':1.99')

    def test_mark_shapes_at_rest(self):
        """The dot and the dash, pixel by pixel as they were before they moved."""
        context = SimpleNamespace(has_class=lambda name: focused)
        btn = SimpleNamespace(icon_size=42, rest=42, limit=55, rest_texture=None, texture=None,
                              xids=(1,), get_style_context=lambda: context)
        area = SimpleNamespace(get_allocated_width=lambda: 55, get_allocated_height=lambda: 63,
                               get_scale_factor=lambda: 1)
        for focused, floating in ((False, False), (True, False), (False, True), (True, True)):
            canvas, expected = (cairo.ImageSurface(cairo.FORMAT_ARGB32, 55, 63) for _ in 'ab')
            paint_icon(area, cairo.Context(canvas), btn, (13, 31, 56), 'bottom', floating=floating)
            cr = cairo.Context(expected)
            if focused:
                rounded(cr, 55/2 - 6, 63 - 3.5 - 1.5, 12, 3, 1.5)
            else:
                cr.arc(55/2, 63 - 3.5, 1.9, 0, math.tau)
            if floating:
                cr.set_source_rgba(*(n / 255 for n in ink((13, 31, 56))), .8)
                cr.set_line_width(2.6)
                cr.stroke_preserve()
            cr.set_source_rgba(13/255, 31/255, 56/255, 1 if focused or floating else .72)
            cr.fill()
            canvas.flush()
            expected.flush()
            self.assertEqual(bytes(canvas.get_data()), bytes(expected.get_data()))

    def test_trash_swells_only_when_it_changes(self):
        tile = self.dock.widgets['trash']
        settle(500)
        self.assertIsNone(tile.swelling)  # What was there at the start is not a change.
        with self.held():
            tile.present_count(3)
            self.assertEqual((tile.swelling.value, tile.icon_size), (.86, tile.rest))
        tile.swelling.to(1, 160)
        settle(600)
        with patch.object(tile, 'swell') as swell:
            tile.present_count(4)
            swell.assert_not_called()
            tile.present_count(0)
            swell.assert_called_once()
        self.assertEqual(self.ticking(), [])
