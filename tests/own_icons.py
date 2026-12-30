"""Component tests of the icons of the dock itself: they stand, grow and show as the launchers."""
from types import SimpleNamespace
import cairo

from araradock.core import OPTIONS
from araradock.dock import Gdk, Gtk
from araradock.glass import controls, icon_spot, own
from araradock.icons import (IconButton, applications, bell, clipboard, desktop, loudspeaker,
                             sunlight, switch, trash)
from araradock.lens import slot
from araradock.themes import BLACK, WHITE, contrast
from .portraits import pause
from .render import capture

EDGES = ('top', 'bottom', 'left', 'right')
DRAWN = dict(applications=applications, clipboard=clipboard, desktop=desktop, controls=controls,
             empty=lambda cr: trash(cr, False), full=lambda cr: trash(cr, True),
             loud=lambda cr: loudspeaker(cr, 1, False), muted=lambda cr: loudspeaker(cr, 1, True),
             day=lambda cr: sunlight(cr, False), dusk=lambda cr: sunlight(cr, True),
             bell=lambda cr: bell(cr, False), hushed=lambda cr: bell(cr, True), power=switch)


def colours(paint, size, ground):
    """Of every pixel of an icon of that size on that ground."""
    canvas = cairo.ImageSurface(cairo.FORMAT_RGB24, size, size)
    cr = cairo.Context(canvas)
    cr.set_source_rgb(*(n / 255 for n in ground))
    cr.paint()
    own(cr, paint, 0, 0, size)
    canvas.flush()
    data, stride = bytes(canvas.get_data()), canvas.get_stride()
    return [tuple(data[y*stride + x*4:y*stride + x*4 + 3][::-1])
            for y in range(size) for x in range(size)]


class OwnIcons:
    """Mixed into Components, which provides the dock and the helpers."""
    def own_buttons(self):
        """The preferences, and every tile that is a single icon."""
        dock = self.dock
        found = [widget for widget in (*dock.widgets.values(), dock.shelf.get_children()[-1])
                 if isinstance(widget, IconButton)]
        self.assertEqual(len(found), 9)
        return found

    def test_own_icons_stand_as_the_launchers(self):
        dock = self.dock
        for edge in EDGES:
            for size in OPTIONS['size']:
                with self.subTest(edge=edge, size=size):
                    self.switch(True, edge=edge, size=size)
                    self.settled()
                    capture(dock, 'own-icons-%s-%d' % (edge, size))

                    def across(btn):
                        """Where its icon is from one side of the bar to the other, and its size."""
                        base = btn.image.translate_coordinates(dock.shelf, 0, 0)
                        spot = icon_spot(btn.image, btn, edge)
                        axis = edge in ('top', 'bottom')
                        return base[axis] + spot[axis], spot[2]
                    line = across(dock.apps.launchers()[0])
                    self.assertEqual(line[1], size)
                    self.assertEqual({across(btn) for btn in self.own_buttons()}, {line})
                    room = slot(dock.prefs)[0]
                    for btn in self.own_buttons():
                        self.assertEqual(btn.get_allocated_width() if edge in ('top', 'bottom')
                                         else btn.get_allocated_height(), room)

    def test_own_icons_grow_only_under_the_pointer(self):
        dock = self.dock
        pointer = dock.get_display().get_default_seat().get_pointer()
        pointer.warp(dock.get_screen(), 80, 400)
        self.switch(True)
        self.settled()

        def state(btn):
            return btn.icon_size, btn.motion

        def grow(btn):
            x, y = btn.translate_coordinates(dock, btn.get_allocated_width() // 2,
                                             btn.get_allocated_height() // 2)
            left, top = dock.get_position()
            pointer.warp(dock.get_screen(), left + x, top + y)
            self.until(lambda: state(btn) == (btn.limit, None))  # And then nothing runs.
            self.assertGreater(btn.limit, btn.rest)

        for btn in (dock.widgets['trash'], dock.shelf.get_children()[-1]):
            grow(btn)
            capture(dock, 'own-icons-lens')
            pointer.warp(dock.get_screen(), 80, 400)
            self.until(lambda: state(btn) == (btn.rest, None))
        # GNOME Shell may refuse the grid at the first click, and that turns the button off.
        btn = dock.widgets['appgrid']
        grow(btn)
        btn.set_sensitive(False)
        self.until(lambda: state(btn) == (btn.rest, None))
        pointer.warp(dock.get_screen(), 80, 400)
        # The dock may hide, or be built again, with the pointer still there.
        for leave in (dock.hide, dock.build):
            btn = dock.widgets['trash']
            for reached in (False, True):
                btn.magnify(btn.limit)
                if reached:
                    self.until(lambda: btn.motion is None)
                self.assertNotEqual(state(btn), (btn.rest, None))
                leave()
                self.assertEqual(state(btn), (btn.rest, None))
                dock.show()
                btn = dock.widgets['trash']
        btn.crossed(btn, SimpleNamespace(detail=Gdk.NotifyType.INFERIOR), btn.limit)
        self.assertEqual(state(btn), (btn.rest, None))

    def test_own_icons_light_up_where_there_is_no_lens(self):
        hover, pressed = Gtk.StateFlags.PRELIGHT, Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.ACTIVE

        def alphas(flags):
            for btn in buttons:
                btn.set_state_flags(flags, True)
            pause(250)  # Where motion is on, the highlight fades in.
            return [btn.get_style_context().get_background_color(btn.get_state_flags()).alpha
                    for btn in buttons]

        for theme in ('noite', 'neve', 'transparente'):
            for change, lit in ((dict(), False), (dict(zoom=100), True), (dict(animations=False), True)):
                with self.subTest(theme=theme, **change):
                    self.switch(True, theme=theme, **change)
                    buttons = self.own_buttons()
                    rest, over, down = map(alphas, (Gtk.StateFlags.NORMAL, hover, pressed))
                    self.assertEqual(set(rest), {0})
                    self.assertEqual({value > 0 for value in over}, {lit})
                    self.assertTrue(all(a < b for a, b in zip(over, down)))
                    for btn in buttons:
                        btn.magnify(btn.limit)
                        self.assertEqual(btn.motion is None, lit)

    def test_own_icons_show_on_any_wallpaper(self):
        for name, paint in DRAWN.items():
            for size in OPTIONS['size']:
                for ground in (WHITE, BLACK):
                    with self.subTest(icon=name, size=size, over=ground):
                        strong = sum(contrast(rgb, ground) >= 3 for rgb in colours(paint, size, ground))
                        self.assertGreater(strong / size**2, .08)

    def test_a_full_trash_does_not_look_empty(self):
        for size in OPTIONS['size']:
            empty, full = (colours(DRAWN[name], size, BLACK) for name in ('empty', 'full'))
            changed = sum(contrast(a, b) > 1.5 for a, b in zip(empty, full))
            self.assertGreater(changed / size**2, .08, size)
