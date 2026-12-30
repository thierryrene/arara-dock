"""Component tests of the theme without a bar: what is really drawn, over white, black and both."""
from types import SimpleNamespace
from unittest.mock import patch
import cairo

from araradock.core import dock_width
from araradock.dock import Gdk, Gtk
from araradock.bar import Strip
from araradock.core import CORNERS
from araradock.glass import PLATE_CORNERS, miniature, paint_icon
from araradock.registry import KEYS
from araradock.themes import BLACK, PLATE, WHITE, contrast, parse, progress
from .render import capture

THEME = 'transparente'
# What a user makes of it by turning the plates light.
LIGHT = dict(mode='light', body='#f8fcff', rim='#f8fcff', reflection='#ffffff',
             transparency=.35, floating=True)
RING = (255, 180, 84)
HOVER, PRESSED = Gtk.StateFlags.PRELIGHT, Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.ACTIVE
EDGES = ('top', 'bottom', 'left', 'right')


def white(cr, width, height):
    cr.set_source_rgb(1, 1, 1)
    cr.paint()


def black(cr, width, height):
    cr.set_source_rgb(0, 0, 0)
    cr.paint()


def stripes(cr, width, height):
    """Narrower than a word or an icon, so that everything lies on both colours."""
    white(cr, width, height)
    cr.set_source_rgb(0, 0, 0)
    for x in range(0, width, 14):
        cr.rectangle(x, 0, 7, height)
    cr.fill()


def inside(widget, kind):
    found = [widget] if isinstance(widget, kind) else []
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            if child.get_mapped():
                found += inside(child, kind)
    return found


class Floating:
    """Mixed into Components, which provides the dock and the helpers."""
    def floating(self, edge='bottom', **changes):
        """The bar with every widget on, a player and all the marks a launcher may have."""
        dock = self.column(edge, animations=False,  # The urgent mark is steady.
                           pins=self.icons[:2] + ['separator_1'] + self.icons[2:],
                           **dict(dict(theme=THEME), **changes))
        with patch.object(dock.apps.bouncer, 'enabled', False):
            first, second, third = dock.apps.launchers()[:3]
            first.xids, second.xids = (1,), (2,)
            second.get_style_context().add_class('focused')
            dock.entries.update(':1.99', 'application://' + first.desktop_id, {
                'count': 12, 'count-visible': True, 'progress': .75, 'progress-visible': True})
            dock.entries.update(':1.99', 'application://' + third.desktop_id, {'urgent': True})
            self.until(lambda: first.mark and third.get_style_context().has_class('urgent'))
        self.addCleanup(dock.entries.forget, ':1.99')
        return dock

    def seen(self, backdrop, window=None):
        """pixels(widget): {(x, y): RGB} under a widget, the bar or a panel over the backdrop."""
        dock = window or self.dock
        width, height = dock.get_allocated_width(), dock.get_allocated_height()
        canvas = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
        cr = cairo.Context(canvas)
        backdrop(cr, width, height)
        dock.draw(cr)
        canvas.flush()
        data, stride = bytes(canvas.get_data()), canvas.get_stride()

        def pixels(widget):
            left, top = widget.translate_coordinates(dock, 0, 0)
            return {(x, y): tuple(data[y*stride + x*4:y*stride + x*4 + 3][::-1])
                    for y in range(top, top + widget.get_allocated_height())
                    for x in range(left, left + widget.get_allocated_width())}
        return pixels

    def ink(self, drawn, bare):
        """Where a letter or a symbol has its own colour, and not the one of its soft edge."""
        ratios = {spot: contrast(rgb, bare[spot]) for spot, rgb in drawn.items()}
        full = sum(sorted(ratios.values())[-6:]) / 6
        self.assertGreater(full, 3)
        return [spot for spot, ratio in ratios.items() if ratio >= .9 * full]

    def test_everything_reads_without_a_bar(self):
        figures = {}
        for edge in ('bottom', 'left'):
            for opacity in (65, 90):
                dock = self.floating(edge, opacity=opacity)
                if not dock.margin:
                    self.skipTest('no compositor: this theme has an ordinary body then')
                self.assertGreater(len(self.parts(dock.widgets)), 12)
                self.readable(dock.widgets, figures, edge=edge, opacity=opacity)
                capture(dock, 'floating-' + edge)
                # Pointed at or pressed, a tile keeps its plate under the highlight.
                tiles = {key: tile for key, tile in dock.widgets.items()
                         if isinstance(tile, Gtk.Button) and self.plated(tile)}
                self.assertEqual(set(tiles), {'metrics', 'network'})  # The others are icons.
                for row, (state, flags) in enumerate((('hover', HOVER), ('pressed', PRESSED))):
                    last = [self.seen(backdrop)(dock) for backdrop in (black, white)]
                    for tile in tiles.values():
                        tile.set_state_flags(flags, True)
                    for before, backdrop in zip(last, (black, white)):  # Its edge gets thicker.
                        lit = self.seen(backdrop)
                        for key, tile in tiles.items():
                            with self.subTest(edge=edge, over=backdrop.__name__, state=state,
                                              tile=key):
                                left, top = tile.translate_coordinates(dock, 0, 0)
                                spot = left + tile.get_allocated_width() // 2, top + row
                                self.assertGreaterEqual(contrast(before[spot], lit(tile)[spot]), 1.5)
                    self.readable(tiles, figures, edge=edge, opacity=opacity, state=state)
                    capture(dock, 'floating-%s-%s' % (edge, state))
        for (opacity, state, over, name), ratio in sorted(figures.items()):
            print('without a bar, opacity %d, %s, over %s: %s at least %.1f:1' % (
                opacity, state, over, name, ratio))

    @staticmethod
    def plated(widget):
        return widget.get_style_context().has_class('plate')

    def parts(self, widgets):
        """The words and symbols on the plates."""
        return [part for widget in widgets.values() if self.plated(widget)
                for part in inside(widget, (Gtk.Label, Gtk.Image, Gtk.DrawingArea))
                if part is not self.dock.music.cover
                and not getattr(part, 'get_text', lambda: 'icon')() == '']

    def readable(self, widgets, figures, state='rest', **case):
        """Every part shows on what is really behind it, whatever the wallpaper."""
        ink, parts = {}, self.parts(widgets)
        for backdrop in (black, white, stripes):
            drawn = self.seen(backdrop)
            for part in parts:
                part.set_opacity(0)
            bare = self.seen(backdrop)
            for part in parts:
                part.set_opacity(1)
            for part in parts:
                classes = part.get_style_context().list_classes()
                text = isinstance(part, Gtk.Label) and not {'download', 'upload'} & set(classes)
                what = part.get_text() if text else 'symbol ' + ' '.join(classes)
                with self.subTest(over=backdrop.__name__, part=what, state=state, **case):
                    over, behind = drawn(part), bare(part)
                    if part not in ink:
                        ink[part] = self.ink(over, behind)
                    # The worst place, not the average one.
                    ratio = min(contrast(over[at], behind[at]) for at in ink[part])
                    name = 'text' if text else 'symbols'
                    key = case['opacity'], state, backdrop.__name__, name
                    figures[key] = min(figures.get(key, 99), ratio)
                    self.assertGreaterEqual(ratio, 4.5 if text else 3)

    def test_a_light_copy_of_the_theme_reads_too(self):
        theme, problems = parse(LIGHT, 'user:claro', 'claro')
        self.assertEqual(problems, [])
        figures = {}
        with patch.dict(self.dock.themes.library.user, {theme.id: theme}):
            for edge in ('bottom', 'left'):
                dock = self.floating(edge, theme=theme.id, opacity=65)
                if not dock.margin:
                    self.skipTest('no compositor: this theme has an ordinary body then')
                # The words and the arrows; the arcs of the dial only repeat the figures beside it.
                with patch.object(self, 'parts', lambda widgets: [
                        part for widget in widgets.values() for part in inside(widget, Gtk.Label)
                        if part.get_text()]):
                    self.readable(dock.widgets, figures, edge=edge, opacity=65)
                    capture(dock, 'floating-light-' + edge)
                    tiles = {key: dock.widgets[key] for key in ('metrics', 'network')}
                    for state, flags in (('hover', HOVER), ('pressed', PRESSED)):
                        for tile in tiles.values():
                            tile.set_state_flags(flags, True)
                        self.readable(tiles, figures, edge=edge, opacity=65, state=state)

    def test_a_launcher_list_that_does_not_fit_draws_no_line(self):
        for edge in ('bottom', 'left'):
            dock = self.floating(edge, size=52, zoom=150)
            if not dock.margin:
                self.skipTest('no compositor: this theme has an ordinary body then')
            strips = [strip for strip in inside(dock.shelf, Strip)
                      if strip.position().get_upper() > strip.position().get_page_size()]
            with self.subTest(edge=edge):
                self.assertTrue(strips)
                for strip in strips:
                    place = strip.position()
                    strip.get_child().set_opacity(0)
                    for spot in (0, 20, place.get_upper()):  # More past the end, both, the start.
                        place.set_value(spot)
                        alpha = self.covered()
                        left, top = strip.translate_coordinates(dock, 0, 0)
                        self.assertFalse(any(
                            alpha(x, y) for x in range(left, left + strip.get_allocated_width())
                            for y in range(top, top + strip.get_allocated_height())))
                    strip.get_child().set_opacity(1)

    def test_nothing_joins_the_counter_to_the_running_mark(self):
        empty = cairo.ImageSurface(cairo.FORMAT_ARGB32, 42, 42)
        area = SimpleNamespace(get_allocated_width=lambda: 63, get_allocated_height=lambda: 71,
                               get_scale_factor=lambda: 1)
        counter = SimpleNamespace(count='12', progress=None)
        context = SimpleNamespace(has_class=lambda name: False)  # Running, not focused.

        def painted(edge, *tiles):
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, 63, 71)
            for mark, xids in tiles:
                btn = SimpleNamespace(icon_size=42, rest=42, limit=55, texture=empty, xids=xids,
                                      rest_texture=empty, mark=mark, rise=None,
                                      get_style_context=lambda: context)
                paint_icon(area, cairo.Context(canvas), btn, WHITE, edge, floating=True)
            canvas.flush()
            return bytes(canvas.get_data())
        for edge in EDGES:
            with self.subTest(edge=edge):  # Together, the two are what each of them is alone.
                self.assertEqual(painted(edge, (counter, (1,))),
                                 painted(edge, (counter, ()), (None, (1,))))

    def test_the_menu_of_a_launcher_keeps_its_lines(self):
        """GTK styles it as part of the bar, where this theme hides the separators."""
        for theme in ('noite', THEME):
            self.dock.saved = dict(self.prefs, theme=theme)
            self.dock.build()
            menu, line = Gtk.Menu(), Gtk.SeparatorMenuItem()
            menu.append(line)
            menu.attach_to_widget(self.dock.apps.launchers()[0], None)
            self.addCleanup(menu.destroy)
            context = line.get_style_context()
            self.assertGreater(context.get_background_color(context.get_state()).alpha, .2, theme)

    def test_the_marks_of_a_launcher_need_no_bar(self):
        for edge in ('bottom', 'left'):
            dock = self.floating(edge)
            if not dock.margin:
                self.skipTest('no compositor: this theme has an ordinary body then')
            first, second, third = dock.apps.launchers()[:3]
            line = next(child for child in dock.apps.get_children()
                        if child.group_key == 'separator_1')
            for name, backdrop, colours in (('white', white, [WHITE]), ('black', black, [BLACK]),
                                            ('stripes', stripes, [WHITE, BLACK])):
                pixels = self.seen(backdrop)

                def strip(widget, start, end):
                    """Of its pixels, those that far from the edge of the screen."""
                    left, top = widget.translate_coordinates(dock, 0, 0)
                    size = widget.get_allocated_height()
                    return [rgb for (x, y), rgb in pixels(widget).items()
                            if start <= (x - left if edge == 'left' else top + size - 1 - y) < end]
                for widget, what, found in (
                        (first, 'running', strip(first.image, 0, 7)),
                        (second, 'active', strip(second.image, 0, 7)),
                        (third, 'urgent', strip(third, 0, 4)),
                        (line, 'separator', list(pixels(line).values()))):
                    with self.subTest(edge=edge, over=name, mark=what):
                        for ground in colours:
                            strong = [rgb for rgb in found if contrast(rgb, ground) >= 3]
                            self.assertGreaterEqual(len(strong), 6 if ground in found else 4)
                with self.subTest(edge=edge, over=name):
                    self.assertIn(RING, pixels(third).values())
                    face = list(pixels(first.image).values())
                    self.assertGreater(face.count(progress(dock.prefs['look'])), 40)
                    self.assertGreater(sum(r > 180 and g < 80 and b < 100 for r, g, b in face), 60)
                    self.assertGreater(sum(min(rgb) > 235 for rgb in face), 10)  # The digits.

    def covered(self):
        """Alpha of every pixel of the dock window, by row."""
        dock = self.dock
        width, height = dock.get_allocated_width(), dock.get_allocated_height()
        canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        dock.draw(cairo.Context(canvas))
        canvas.flush()
        data, stride = bytes(canvas.get_data()), canvas.get_stride()
        return lambda x, y: data[y*stride + x*4 + 3]

    def test_nothing_but_the_icons_and_the_plates_is_drawn(self):
        dock = self.dock
        for edge in EDGES:
            with self.subTest(edge=edge):
                with patch('araradock.glass.material') as body:
                    dock.saved = dict(self.prefs, theme=THEME, edge=edge)
                    dock.build()
                    self.settled()
                    if not dock.margin:
                        self.skipTest('no compositor: this theme has an ordinary body then')
                    tile = dock.apps.launchers()[1]
                    for size in (tile.rest, tile.limit):  # At rest and under the lens.
                        tile.icon_size = size
                        alpha = self.covered()
                        bar = dock.shelf.get_allocation()
                        for x in range(dock.get_allocated_width()):  # Its outline and shadow.
                            for y in (0, bar.y - 1, bar.y, bar.y + bar.height - 1,
                                      dock.get_allocated_height() - 1):
                                self.assertEqual(alpha(x, y), 0, (x, y))
                        for y in range(dock.get_allocated_height()):
                            for x in (0, bar.x, bar.x + bar.width - 1):
                                self.assertEqual(alpha(x, y), 0, (x, y))
                    body.assert_not_called()

    def test_no_light_behind_a_magnified_icon(self):
        empty = cairo.ImageSurface(cairo.FORMAT_ARGB32, 42, 42)
        btn = SimpleNamespace(icon_size=55, rest=42, limit=55, texture=empty, xids=())
        area = SimpleNamespace(get_allocated_width=lambda: 58, get_allocated_height=lambda: 63)
        for floating in (False, True):
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, 58, 63)
            paint_icon(area, cairo.Context(canvas), btn, WHITE, 'bottom', floating=floating)
            canvas.flush()
            self.assertEqual(any(bytes(canvas.get_data())), not floating)

    def test_icons_bounce_over_the_desktop(self):
        dock = self.dock
        for edge in ('bottom', 'right'):
            dock.saved = dict(self.prefs, theme=THEME, edge=edge)
            dock.build()
            self.settled()
            if not dock.margin:
                self.skipTest('no compositor: this theme has an ordinary body then')
            tile = dock.apps.launchers()[1]
            with self.held():
                dock.apps.bouncer.open(tile.group_key)
            self.frame(0)
            self.frame(.5)
            alpha, bar = self.covered(), dock.shelf.get_allocation()
            x, y = tile.image.translate_coordinates(dock, 0, 0)
            along = [n + (x if edge == 'bottom' else y) for n in range(
                tile.image.get_allocated_width() if edge == 'bottom'
                else tile.image.get_allocated_height())]
            past = [alpha(n, bar.y - 3) if edge == 'bottom' else alpha(bar.x - 3, n) for n in along]
            self.assertGreater(max(past), 200, edge)  # Past where the bar ends, and whole.
            dock.apps.bouncer.clear()
            self.at_rest()

    def test_the_invisible_bar_keeps_its_place(self):
        dock = self.dock
        for edge in EDGES:
            for size in (32, 42, 52):
                places = []
                for theme in ('noite', THEME):
                    dock.saved = dict(self.prefs, theme=theme, edge=edge, size=size)
                    dock.build()
                    dock.music.registry.players = {'demo': self.fake_player()}
                    dock.music.refresh()
                    self.settled()
                    side = edge in ('left', 'right')
                    self.assertLessEqual(dock.bounds[3 if side else 2], dock_width(
                        dock.workarea().height if side else dock.workarea().width))
                    places.append((dock.bounds[2 if side else 3], dock.strut.values
                                   and dock.strut.values[:4], dock.margin))
                with self.subTest(edge=edge, size=size):
                    self.assertTrue(places[0][1])
                    self.assertEqual(*places)

    def test_highlight_does_not_light_up_an_empty_bar(self):
        dock = self.dock
        for theme, spared in (('noite', 2), (THEME, 1 if dock.margin else 2)):
            dock.saved = dict(self.prefs, theme=theme)
            dock.build()
            self.until(lambda: not dock.apps.pending)
            # The simulated window stays listed. Not a mock, which would keep Wnck's objects.
            with patch.object(dock.apps, 'schedule', lambda *_: None):
                view, _ = self.peeking(self.watched_windows(1))
                self.assertEqual(len(view.spared()), spared, theme)
                view.destroy()

    def test_the_preview_shows_what_the_opacity_changes(self):
        self.dock.settings()
        panel = self.dock.panel
        self.addCleanup(panel.destroy)

        def picture(**choices):
            for key, value in choices.items():
                panel.fields[key].set_active_id(str(value))
            canvas = cairo.ImageSurface(cairo.FORMAT_RGB24, 540, 104)
            area = SimpleNamespace(get_allocated_width=lambda: 540, get_screen=panel.get_screen,
                                   get_allocated_height=lambda: 104)
            miniature(area, cairo.Context(canvas), panel)
            canvas.flush()
            return bytes(canvas.get_data())
        names = [row[0] for row in panel.fields['theme'].get_model()]
        self.assertIn('Transparente', names)
        # It does not depend on what is behind it: as good in a light desktop as in a dark one.
        for key in ('theme_light', 'theme_dark'):
            self.assertIn('Transparente', [row[0] for row in panel.fields[key].get_model()])
        for edge in ('bottom', 'left'):
            thin = picture(theme=THEME, edge=edge, opacity=65)
            self.assertNotEqual(thin, picture(opacity=98))
            body = picture(theme='noite')
            changed = sum(thin[n:n+3] != body[n:n+3] for n in range(0, len(thin), 4))
            self.assertGreater(changed, 500)  # The bar of the other one is there, and wide.
            self.assertEqual(len({picture(theme=THEME, corners=radius) for radius in CORNERS}),
                             len(CORNERS))

    def test_the_preview_has_the_corners_of_the_plates(self):
        for corners in CORNERS:
            self.switch(True, theme=THEME, corners=corners)
            self.assertEqual(self.dock.widgets['clock'].get_style_context().get_property(
                'border-radius', Gtk.StateFlags.NORMAL), PLATE_CORNERS[corners])

    def test_opacity_and_theme_reach_the_plates(self):
        dock = self.dock
        self.switch(True, theme=THEME)
        clock = lambda: dock.widgets['clock'].get_style_context().get_property(
            'background-color', Gtk.StateFlags.NORMAL).alpha
        before = clock()
        dock.saved = dict(dock.saved, opacity=65)
        dock.update_layout()
        self.assertAlmostEqual(clock(), PLATE, 2)
        self.assertGreater(before, clock())
        self.assertEqual(dock.widgets['stacks'].get_children()[0].get_style_context().get_property(
            'background-color', Gtk.StateFlags.NORMAL).alpha, 0)
        dock.saved = dict(dock.saved, theme='noite')
        dock.update_layout()
        self.assertEqual(clock(), 0)
