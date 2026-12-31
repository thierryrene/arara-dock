"""Component tests of the dock as a column, on the left and right edges of the screen."""
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch
import cairo

from araradock.core import MAX_FOLDERS, dock_width
from araradock.dock import Gdk, Gtk, rect_tuple
from araradock.glass import paint_icon
from araradock.overview import Overview
from araradock.registry import KEYS
from araradock.settings import monitor_id
from araradock.widgets import PANEL_GAP, short_bits
from araradock.workspaces import Workspaces
from .render import capture

SIDES = ('left', 'right')
# The pointer reaches a tile only inside the screen, and a column with everything is taller.
FEW = dict({key: key in ('media', 'metrics', 'network', 'clipboard', 'stacks', 'trash')
            for key in KEYS}, folders=['/usr'])
PADDING = 10  # both sides of the bar together


def slot(size, zoom=130):
    """Width of a launcher in a column: its icon under the lens and the running mark."""
    return max(size + 14, round(size * zoom / 100) + 8)


def descendants(widget):
    """The widget and what is drawn in it; what a scrolled part holds is looked at by itself."""
    yield widget
    if isinstance(widget, Gtk.Container) and not isinstance(widget, Gtk.ScrolledWindow):
        for child in widget.get_children():
            if child.get_visible() and child.get_child_visible():  # Not the hidden page of a stack.
                yield from descendants(child)


class SideEdges:
    """Mixed into Components, which provides the dock and the helpers."""
    def column(self, edge, **changes):
        """The dock on that edge with something in every widget. All of them are on, unless the
        changes turn some off."""
        dock, screen = self.dock, Mock()
        screen.get_workspaces.return_value = [
            Mock(**{'get_name.return_value': str(n), 'get_number.return_value': n})
            for n in range(5)]
        screen.get_active_workspace.return_value = screen.get_workspaces()[0]
        with patch('araradock.workspaces.Workspaces',
                   lambda **options: Workspaces(screen, **options)), \
                patch('araradock.batterytile.battery', return_value=(100, 'Full')):
            self.switch(True, edge=edge, **changes)
            self.until(lambda: not dock.saved['battery'] or dock.widgets['battery'].get_visible())
        dock.music.registry.players = {'demo': self.fake_player()}
        dock.music.refresh()
        self.settled()
        self.assertEqual({key for key, w in dock.widgets.items() if w.get_visible()},
                         {key for key in KEYS if dock.saved[key]})
        return dock

    def settled(self):
        """GTK gave the bar the size it asks for, and the window manager its place."""
        dock, seen = self.dock, []

        def done():
            width, height = (size[1] - 2 * dock.margin for size in (
                dock.shelf.get_preferred_width(), dock.shelf.get_preferred_height()))
            seen.append(dock.bounds and dock.bounds[2:] == (width, height)
                        and dock.shelf.get_allocated_height() == height
                        and tuple(dock.get_position()) == (dock.bounds[0] - dock.margin,
                                                           dock.bounds[1] - dock.margin))
            return len(seen) > 2 and all(seen[-2:])  # Twice, for a layout still to come.
        self.until(done)

    def assertWhole(self, box, inside):
        """Nothing in the box overlaps, sticks out of the column or lacks the room it needs."""
        width, end = inside.get_allocated_width(), None
        for child in filter(Gtk.Widget.get_visible, box.get_children()):
            x, y = child.translate_coordinates(inside, 0, 0)
            wide, tall = child.get_allocated_width(), child.get_allocated_height()
            self.assertTrue(0 <= x and x + wide <= width, (child, x, wide, width))
            self.assertTrue(end is None or y >= end, (child, y, end))
            end = y + tall
            for part in descendants(child):
                need = part.get_preferred_width()[0], part.get_preferred_height()[0]
                self.assertGreaterEqual(part.get_allocated_width(), need[0], part)
                self.assertGreaterEqual(part.get_allocated_height(), need[1], part)
                if isinstance(part, Gtk.Label):
                    text = part.get_layout()
                    self.assertFalse(text.is_ellipsized(), part.get_text())
                    self.assertLessEqual(text.get_pixel_size()[0], part.get_allocated_width(),
                                         part.get_text())

    def show_values(self, widgets, high, day):
        """The narrowest or the widest that each widget may have to write."""
        monitor, traffic = self.dock.usage_history, self.dock.traffic
        for series in (monitor.cpu, monitor.ram):
            series.append(100 if high else 0)
        widgets['metrics'].refresh()
        traffic.rate = (999 * 2**20, 999 * 125000) if high else (0, 1700)
        widgets['network'].refresh()
        widgets['battery'].present((100, 'Charging') if high else (1, 'Discharging'))
        moment = datetime(2026, 9, 21, 20, 58) + timedelta(days=day)
        widgets['clock'].now = lambda: moment
        widgets['clock'].tick()
        widgets['media'].registry.players = {'demo': self.fake_player(
            title='Uma faixa com um título muito comprido mesmo' if high else 'A')}
        widgets['media'].refresh()

    def test_side_edges_hold_every_widget(self):
        for edge, theme, size, zoom, unit in (
                ('left', 'noite', 42, 130, 'bytes'), ('right', 'neve', 42, 130, 'bits'),
                ('left', 'areia', 32, 100, 'bits'), ('right', 'noite', 32, 100, 'bytes'),
                ('left', 'transparente', 32, 100, 'bits'), ('left', 'transparente', 42, 130, 'bytes'),
                ('left', 'vidro', 52, 150, 'bytes'), ('right', 'neve', 32, 115, 'bytes')):
            with self.subTest(edge=edge, theme=theme, size=size, zoom=zoom, unit=unit):
                dock = self.column(edge, theme=theme, size=size, zoom=zoom, netunit=unit,
                                   pins=self.icons[:3] + ['separator_1'] + self.icons[3:])
                capture(dock, 'side-%s-%s-%d' % (edge, theme, size))
                _, launchers, strip, line, config = dock.shelf.get_children()
                width = slot(size, zoom) + PADDING  # Every widget fits where an icon does.
                self.assertEqual(dock.bounds[2], width)
                self.assertLessEqual(dock.bounds[3], dock_width(dock.workarea().height))
                self.assertWhole(dock.shelf, dock.shelf)
                keys = [tile.group_key for tile in dock.apps.get_children()]
                self.assertEqual(keys, dock.prefs['pins'])  # The same order as along the top.
                stacks = dock.widgets['stacks']
                self.assertEqual(len(stacks.get_children()), MAX_FOLDERS)
                with patch.object(dock.usage_history, 'sample'), \
                        patch.object(dock.traffic, 'sample'):
                    before = dock.bounds
                    for day in range(7):
                        self.show_values(dock.widgets, day % 2, day)
                        dock.shelf.check_resize()
                        self.settled()
                        self.assertEqual(dock.bounds, before)
                        for box, view in ((dock.apps, launchers), (dock.tray, strip),
                                          (stacks, stacks)):
                            self.assertWhole(box, view)
                    shown = [label.get_text() for label in dock.network.compact]
                    self.assertEqual(shown, ['0b', '14k'] if unit == 'bits' else ['0B', '1,7K'])

    def test_short_rates(self):
        self.assertEqual([short_bits(rate) for rate in (0, 100, 200, 1250, 125000, 1.2e6, 1.249e6,
                                                        999.96e6 / 8, 2e6, 5e11)],
                         ['0b', '800b', '1.6k', '10k', '1.0m', '9.6m', '10m', '1.0g', '16m', '4000g'])

    def opened(self, tile, view):
        """Wait for a panel to be where it stays, and return its rectangle without the shadow."""
        self.addCleanup(view.destroy)
        spots, margin = [], view.margin

        def still():
            (left, top), (width, height) = view.get_position(), view.get_size()
            spots.append((left + margin, top + margin, width - 2*margin, height - 2*margin))
            return view.get_mapped() and len(spots) > 10 and len(set(spots[-10:])) == 1
        self.until(still)
        self.assertEqual(spots[-1], view.bounds)
        return spots[-1]

    def test_side_panels_open_beside_their_tile(self):
        for edge, theme in (('left', 'noite'), ('right', 'neve')):
            dock = self.column(edge, theme=theme)
            apps, widgets, area = dock.apps, dock.widgets, dock.workarea()
            folder = widgets['stacks'].get_children()[-1]
            windows = patch.multiple(  # The real list, read again, would close the panel of these.
                apps, live=lambda btn: self.fake_windows(6),
                reload=lambda: setattr(apps, 'pending', None))
            windows.start()
            self.addCleanup(windows.stop)

            def previews():
                apps.overview = Overview(apps, apps.launchers()[0], False)
            for tile, open_panel, find in (
                    (widgets['media'].anchor, widgets['media'].expand, lambda: widgets['media'].pop),
                    (widgets['metrics'], widgets['metrics'].expand, lambda: widgets['metrics'].pop),
                    (widgets['network'], widgets['network'].expand, lambda: widgets['network'].pop),
                    (folder, folder.expand, lambda: folder.pop),
                    (widgets['clipboard'], widgets['clipboard'].expand,
                     lambda: widgets['clipboard'].pop),
                    (widgets['trash'], widgets['trash'].menu, lambda: widgets['trash'].pop),
                    (apps.launchers()[0], previews, lambda: apps.overview)):
                with self.subTest(edge=edge, panel=type(tile).__name__):
                    open_panel()
                    view = find()
                    x, y, width, height = self.opened(tile, view)
                    bar = dock.bounds
                    self.assertTrue(area.x <= x and x + width <= area.x + area.width)
                    self.assertTrue(area.y <= y and y + height <= area.y + area.height)
                    self.assertEqual(x - (bar[0] + bar[2]) if edge == 'left' else bar[0] - x - width,
                                     PANEL_GAP)
                    middle = (dock.get_position()[1] + tile.translate_coordinates(dock, 0, 0)[1]
                              + tile.get_allocated_height() / 2)
                    ends = y == area.y or y + height == area.y + area.height
                    self.assertTrue(ends or abs(y + height / 2 - middle) <= 1, (y, height, middle))
                    view.destroy()
            windows.stop()

    @contextmanager
    def short_screen(self, height, width=None):
        real = self.dock.workarea()

        def workarea():
            area = Gdk.Rectangle()
            area.x, area.y, area.width, area.height = real.x, real.y, width or real.width, height
            return area
        with patch.object(self.dock, 'workarea', workarea):
            yield

    def test_performance_panel_fits_beside_the_bar_of_a_narrow_screen(self):
        dock = self.dock
        level, tall = Gtk.Orientation.HORIZONTAL, Gtk.Orientation.VERTICAL
        for edge, size, zoom, (width, height), form in (
                ('left', 42, 130, (800, 584), level), ('right', 52, 150, (800, 584), level),
                ('left', 52, 150, (540, 933), tall), ('right', 42, 130, (720, 500), tall)):
            with self.subTest(edge=edge, width=width, height=height), \
                    self.short_screen(height, width):
                self.column(edge, size=size, zoom=zoom)
                metrics, area, bar = dock.metrics, dock.workarea(), dock.bounds
                metrics.clicked()
                x, y, wide, high = self.opened(metrics, metrics.pop)
                capture(metrics.pop, 'side-monitor-%s-%d' % (edge, width))
                self.assertEqual(x - bar[0] - bar[2] if edge == 'left' else bar[0] - x - wide,
                                 PANEL_GAP)
                self.assertTrue(area.x <= x and x + wide <= area.x + width)
                self.assertTrue(area.y <= y and y + high <= area.y + height)
                self.assertEqual(metrics.columns.get_orientation(), form)
                for part in filter(Gtk.Widget.get_visible, (
                        part for side in metrics.columns.get_children()
                        for part in descendants(side))):
                    self.assertGreaterEqual(part.get_allocated_width(),
                                            part.get_preferred_width()[0], part)
                metrics.pop.destroy()

    def test_a_column_taller_than_the_screen_scrolls(self):
        dock = self.dock
        down, sideways = Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.RIGHT
        for edge, height in (('left', 768), ('right', 640)):
            with self.subTest(edge=edge, height=height), self.short_screen(height):
                self.column(edge, pins=self.icons + ['separator_1'])
                capture(dock, 'side-crowded-' + edge)
                _, launchers, strip, _, config = dock.shelf.get_children()
                self.assertEqual(dock.bounds[2], slot(42) + PADDING)
                self.assertLessEqual(dock.bounds[3], dock_width(height))
                self.assertGreaterEqual(dock.bounds[1], dock.workarea().y)
                self.assertWhole(dock.shelf, dock.shelf)  # The preferences button included.
                self.assertGreaterEqual(launchers.get_allocated_height(), dock.apps.room(3))
                for view, direction in ((strip, down), (launchers, sideways)):
                    place = view.get_vadjustment()
                    self.assertGreater(place.get_upper(), place.get_page_size())
                    for _ in range(40):
                        self.assertTrue(view.turn(view, SimpleNamespace(direction=direction)))
                    self.assertEqual(place.get_value(), place.get_upper() - place.get_page_size())
                    self.assertEqual(view.get_hadjustment().get_upper(),
                                     view.get_hadjustment().get_page_size())
                # The wheel over a running launcher walks its windows; sideways is left alone.
                tile = dock.apps.launchers()[0]
                tile.xids = (1, 2)
                self.assertFalse(self.wheel(tile, sideways, 1000))
                tile.xids = ()

    def pixels(self):
        """The dock window as rows of RGBA, drawn anew."""
        width, height = self.dock.get_size()
        canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        self.dock.draw(cairo.Context(canvas))
        canvas.flush()
        data, stride = bytes(canvas.get_data()), canvas.get_stride()
        return [[data[at:at + 4] for at in range(row * stride, row * stride + width * 4, 4)]
                for row in range(height)]

    def test_side_bounce_and_lens(self):
        dock = self.dock
        for edge in SIDES:
            for size, zoom in ((42, 130), (52, 100)):
                with self.subTest(edge=edge, size=size, zoom=zoom):
                    dock.saved = dict(self.prefs, edge=edge, size=size, zoom=zoom)
                    dock.build()
                    self.settled()
                    apps, bounds, still = dock.apps, dock.bounds, self.pixels()
                    tile = apps.launchers()[1]
                    with self.held():
                        apps.bouncer.open(tile.group_key)
                    self.frame(0)
                    self.assertEqual(self.pixels(), still)
                    self.frame(.5)
                    self.assertGreaterEqual(tile.rise, min(size * .5, 19) - 2 * (not dock.margin))
                    flying = self.pixels()
                    rows = [y for y, row in enumerate(flying) if row != still[y]]
                    columns = [x for x in range(len(still[0]))
                               if any(flying[y][x] != still[y][x] for y in rows)]
                    top = tile.translate_coordinates(dock, 0, 0)[1]
                    # Along its own row, away from the edge and past the bar.
                    self.assertTrue(top <= rows[0]
                                    and rows[-1] < top + tile.get_allocated_height())
                    bar = dock.shelf.get_allocation()
                    if dock.margin:
                        self.assertTrue(columns[-1] >= bar.x + bar.width if edge == 'left'
                                        else columns[0] < bar.x, columns)
                    left, _, wide, _ = apps.bouncer.column(tile)
                    self.assertTrue(left <= columns[0] and columns[-1] < left + wide)
                    apps.bouncer.clear()
                    self.at_rest()
                    self.assertEqual(self.pixels(), still)
                    apps.hovered = tile
                    apps.zoom(tile)
                    self.until(lambda: apps.zoom_timer is None)
                    sizes = [other.icon_size for other in apps.launchers()[:4]]
                    self.assertEqual(sizes[1], round(size * zoom / 100))
                    if zoom > 100:  # The neighbours above and below follow, the far one less.
                        self.assertEqual(sizes[0], sizes[2])
                        self.assertTrue(sizes[1] > sizes[2] > sizes[3] > size)
                    self.assertEqual(dock.bounds, bounds)
                    apps.hovered = None

    def painted(self, window):
        """Wait until the window holds what it draws now."""
        clock, frames = window.get_frame_clock(), []
        handler = clock.connect('after-paint', frames.append)
        window.queue_draw()
        self.until(lambda: frames)
        clock.disconnect(handler)

    def test_side_highlight_keeps_a_bouncing_icon_in_sight(self):
        def margin():
            """What the veil's window holds beside the bar, where only a bouncing icon gets."""
            veil, (x, y, width, height) = view.peek.veil, dock.bounds
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, height)
            left = x + width if edge == 'left' else x - 8
            cr = cairo.Context(canvas)
            Gdk.cairo_set_source_window(cr, veil.get_window(), veil.area[0] - left,
                                        veil.area[1] - y)
            cr.paint()
            canvas.flush()
            return bytes(canvas.get_data())

        dock = self.dock
        for edge in SIDES:
            with self.subTest(edge=edge):
                dock.saved = dict(self.prefs, edge=edge)
                dock.build()
                self.settled()
                bouncer, tile = dock.apps.bouncer, dock.apps.launchers()[1]
                view, _ = self.peeking(self.watched_windows(2))
                self.aim(view, 0)
                self.until(lambda: view.peek.veil and view.peek.veil.get_mapped())
                self.painted(view.peek.veil)  # Mapped comes first: until then it holds anything.
                still = margin()
                with self.held():
                    bouncer.open(tile.group_key)
                self.frame(0)
                self.frame(.5)
                self.until(lambda: margin() != still)
                bouncer.opened(tile.group_key)
                self.frame(1.01)
                self.at_rest()
                self.until(lambda: margin() == still)  # Nothing left where it was.
                view.destroy()
                self.assertQuiet(view)

    def test_side_indicator_is_on_the_edge_of_the_screen(self):
        solid = cairo.ImageSurface(cairo.FORMAT_ARGB32, 42, 42)
        cr = cairo.Context(solid)
        cr.set_source_rgb(1, 0, 0)
        cr.paint()
        context = SimpleNamespace(has_class=lambda name: True)
        btn = SimpleNamespace(icon_size=42, rest=42, limit=55, rest_texture=solid, texture=None,
                              xids=(1,), get_style_context=lambda: context)
        area = SimpleNamespace(get_allocated_width=lambda: 63, get_allocated_height=lambda: 55,
                               get_scale_factor=lambda: 1)
        # The quarter turn of what the same icon has along the bottom and the top.
        for edge, left, dash, empty in (('right', 8, 59, 3), ('left', 13, 3, 59)):
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, 63, 55)
            paint_icon(area, cairo.Context(canvas), btn, (255, 255, 255), edge)
            canvas.flush()
            data, stride = bytes(canvas.get_data()), canvas.get_stride()
            pixel = lambda x, y: data[y * stride + x * 4:y * stride + x * 4 + 4]
            self.assertEqual({pixel(x, y) for x in range(left, left + 42) for y in range(6, 48)},
                             {b'\0\0\xff\xff'})
            self.assertEqual([pixel(dash, y)[3] for y in (15, 23, 31, 40)], [0, 255, 255, 0])
            self.assertEqual(pixel(empty, 27)[3], 0)

    def side_monitors(self):
        """A smaller screen beside a larger one that is lower, each below a panel."""
        def monitor(x, y, width, height):
            whole, area = Gdk.Rectangle(), Gdk.Rectangle()
            whole.x, whole.y, whole.width, whole.height = x, y, width, height
            area.x, area.y, area.width, area.height = x, y + 27, width, height - 27
            return SimpleNamespace(get_geometry=lambda: whole, get_workarea=lambda: area,
                                   get_scale_factor=lambda: 1, is_primary=lambda: x == 0,
                                   get_manufacturer=lambda: 'Teste', get_model=lambda: str(width))
        screens, chosen = [monitor(0, 0, 1366, 900), monitor(1366, 300, 1920, 1080)], [0]
        for mock in (patch.object(self.dock, 'monitors', lambda: screens),
                     patch('araradock.dock.monitor_id',
                           lambda display, index: (screens[chosen[0]], 'Teste:0'))):
            mock.start()
            self.addCleanup(mock.stop)
        return chosen

    def test_side_struts_on_each_monitor(self):
        chosen, dock = self.side_monitors(), self.dock
        for index, edge, left, values in (
                (0, 'left', 10, lambda depth: (depth, 0, 0, 0, 27, 899, 0, 0, 0, 0, 0, 0)),
                (0, 'right', 1366 - 10, None), (1, 'left', 1366 + 10, None),
                (1, 'right', 1366 + 1920 - 10,
                 lambda depth: (0, depth, 0, 0, 0, 0, 327, 1379, 0, 0, 0, 0))):
            with self.subTest(monitor=index, edge=edge):
                chosen[0] = index
                dock.saved = dict(self.prefs, edge=edge)
                dock.build()
                self.until(lambda: dock.bounds and dock.bounds[2] == slot(42) + PADDING
                           and dock.bounds[3] == dock.shelf.get_allocated_height() > 100)
                x, y, width, height = dock.bounds
                self.assertEqual(x if edge == 'left' else x + width, left)
                area = dock.workarea()
                self.assertGreaterEqual(y, area.y)  # Below the panel of the desktop.
                self.assertLessEqual(abs(2 * y + height - 2 * area.y - area.height), 1)
                # 10 pixels to the edge of the screen and 6 to a maximised window.
                self.assertEqual(dock.strut.values, values and values(width + 16))
                dock.prefs['hide'] = 'auto'
                dock.reserve()
                self.assertIsNone(dock.strut.values)

    def test_a_change_of_edge_builds_the_bar_once(self):
        """The work area still lacks the old strut for a moment: that is not a new screen."""
        dock = self.dock
        for edge in ('left', 'bottom', 'right', 'top'):
            with patch.object(dock, 'build', wraps=dock.build) as build:
                dock.saved = dict(self.prefs, edge=edge)
                dock.update_layout()
                self.until(lambda: dock.reread_timer is None and dock.strut.values)
                self.until(lambda: dock.layout_timer is None)
                dock.monitors_changed()
                self.until(lambda: dock.layout_timer is None)
            build.assert_called_once_with()

    def test_a_panel_that_appears_before_a_change_of_edge_is_kept_clear_of(self):
        dock = self.dock
        self.side_monitors()
        for edge in ('left', 'right'):
            with self.subTest(edge=edge):
                self.switch(True)
                screen = dock.monitors()[0]
                area = Gdk.Rectangle()
                area.x, area.y, area.width, area.height = 0, 27, 1366, 873
                screen.get_workarea = lambda area=area: area
                dock.release_strut()  # The work areas are read again, as on a new screen.
                dock.base, dock.released = {}, float('-inf')
                dock.reserve()
                self.assertEqual(rect_tuple(dock.workarea()), (0, 27, 1366, 873))
                lower = Gdk.Rectangle()
                lower.x, lower.y, lower.width, lower.height = 0, 127, 1366, 700
                screen.get_workarea = lambda lower=lower: lower
                dock.saved = dict(dock.saved, edge=edge)
                dock.update_layout()
                self.until(lambda: dock.reread_timer is None and dock.layout_timer is None)
                self.settled()
                self.assertEqual(dock.shelf.available, 700)
                self.assertGreaterEqual(dock.bounds[1], 127)
                self.assertLessEqual(dock.bounds[1] + dock.bounds[3], 827)

    def test_side_dock_hides_and_returns_in_every_mode(self):
        self.two_monitors()
        dock = self.dock
        pointer = dock.get_display().get_default_seat().get_pointer()
        home = (0, 0, 1366, 768)
        screen, alone = Mock(), SimpleNamespace(get_windows=lambda: [])
        screen.get_active_workspace.return_value = 'um'

        def check(hidden, what):
            dock.grace = 0
            dock.visibility()
            self.assertEqual(dock.hidden, hidden, what)

        def warp(x, y):
            pointer.warp(dock.get_screen(), x, y)
            self.until(lambda: tuple(pointer.get_position()[1:]) == (x, y))

        for edge, column in (('left', 0), ('right', 1365)):
            dock.saved = dict(self.prefs, edge=edge)
            dock.build()
            self.until(lambda: dock.bounds[3] == dock.shelf.get_allocated_height() > 100)
            middle = dock.bounds[1] + dock.bounds[3] // 2
            for mode, state in (('auto', None), ('smart', None), ('dodge', 'maximized'),
                                ('dodge', 'fullscreen'), ('none', 'fullscreen')):
                with self.subTest(edge=edge, mode=mode, state=state), \
                        patch.object(dock, 'wnck', screen), \
                        patch.object(dock.apps, 'screen', screen), \
                        patch.object(dock, 'get_application', lambda: alone):
                    window = self.placed_window(home)
                    screen.get_windows.return_value = [window] if state or mode == 'smart' else []
                    if state:
                        setattr(window, state, True)
                    screen.get_active_window.return_value = window if state else None
                    dock.prefs['hide'] = mode
                    dock.watch_visibility()
                    warp(683, 30)
                    check(True, 'away')
                    warp(683, 0 if edge == 'left' else 767)
                    check(True, 'the edges of the other positions')
                    warp(column, middle)
                    # Full screen is only left by leaving it.
                    check(state == 'fullscreen', 'edge')
                    if state != 'fullscreen':
                        warp(column + (5 if edge == 'left' else -5), middle)
                        check(False, 'between the edge and the bar')
                    warp(683, 30)
                    check(True, 'away again')
                    screen.get_windows.return_value = []
                    screen.get_active_window.return_value = None
                    if mode != 'auto':
                        check(False, 'nothing there')
                    dock.prefs['hide'] = 'none'
                    dock.watch_visibility()
                    check(False, 'never')

    def test_side_drops_count_along_the_column(self):
        dock, apps = self.dock, self.dock.apps
        dock.saved = dict(self.prefs, edge='left', pins=self.icons[:3])
        dock.build()
        self.settled()
        apps, (first, second, third) = dock.apps, self.icons[:3]
        tiles = apps.launchers()
        height = tiles[1].get_allocated_height()
        self.assertEqual(apps.place_before(tiles[1], 2), second)
        self.assertEqual(apps.place_before(tiles[1], height - 2), third)
        self.assertEqual([apps.place_before(apps, y) for y in (0, height + 5, 5000)],
                         [first, second, None])
        with patch.object(apps, 'receive_pin', return_value=True) as pin:
            data = SimpleNamespace(get_data=lambda: first.encode())
            apps.receive_drag(tiles[1], None, 3, 40, data, 0, 0)
        pin.assert_called_once_with(tiles[1], 40, first)
        self.switch(True, edge='left')
        stacks = dock.widgets['stacks']
        tile = stacks.get_children()[0]
        data = SimpleNamespace(get_uris=lambda: ['file:///var'])
        for y, before in ((2, stacks.paths[0]), (tile.get_allocated_height() - 2, stacks.paths[1])):
            with patch.object(stacks, 'pin') as pin, \
                    patch('araradock.stacks.pin_dropped', lambda uris, act: act(['/var'])):
                stacks.received(tile, None, 20, y, data, 1, 0)
            pin.assert_called_once_with(['/var'], before)

    def test_side_menu_opens_beside_its_launcher(self):
        west, east = ((getattr(Gdk.Gravity, 'NORTH_' + side)) for side in ('WEST', 'EAST'))
        for edge, corners in (('left', (east, west)), ('right', (west, east))):
            self.dock.saved = dict(self.prefs, edge=edge)
            self.dock.build()
            apps = self.dock.apps
            with patch('araradock.apps.Gtk.Menu.popup_at_widget') as popup:
                apps.open_menu(apps.launchers()[0], None)
            self.assertEqual(popup.call_args[0][1:3], corners)

    def tooltip(self):
        return next((w for w in Gtk.Window.list_toplevels()
                     if type(w).__name__ == 'GtkTooltipWindow' and w.get_mapped()), None)

    def centred(self, edge):
        """The bar before this one has given its space back: until then, this one is off centre."""
        dock, side, root = self.dock, edge in SIDES, Gdk.get_default_root_window()
        span = root.get_height() if side else root.get_width()
        self.until(lambda: abs(2 * dock.bounds[side] + dock.bounds[2 + side] - span) <= 1)

    def test_tooltips_keep_off_the_panel_of_their_tile(self):
        dock = self.dock
        pointer = dock.get_display().get_default_seat().get_pointer()
        for edge in (*SIDES, 'top', 'bottom'):
            # With hover, launchers with windows have no tooltip.
            self.column(edge, hover=False, **FEW)
            self.centred(edge)
            folder, tray = dock.widgets['stacks'].get_children()[0], dock.widgets
            apps = dock.apps
            launcher = apps.launchers()[0]
            windows = patch.multiple(  # The real list, read again, would close the panel of these.
                apps, live=lambda btn: self.fake_windows(3),
                reload=lambda: setattr(apps, 'pending', None))
            windows.start()
            self.addCleanup(windows.stop)
            for tile, show, panel in (
                    (tray['media'].anchor, tray['media'].expand, lambda: tray['media'].pop),
                    (tray['metrics'], tray['metrics'].expand, lambda: tray['metrics'].pop),
                    (tray['network'], tray['network'].expand, lambda: tray['network'].pop),
                    (tray['clipboard'], tray['clipboard'].expand, lambda: tray['clipboard'].pop),
                    (folder, folder.expand, lambda: folder.pop),
                    (tray['trash'], tray['trash'].menu, lambda: tray['trash'].pop),
                    (launcher, lambda: apps.clicked(launcher, None, ''), lambda: apps.overview)):
                with self.subTest(edge=edge, tile=tile.get_accessible().get_name()):
                    pointer.warp(dock.get_screen(), 700, 500)
                    self.until(lambda: self.tooltip() is None)
                    x, y = tile.translate_coordinates(dock, tile.get_allocated_width() // 2,
                                                      tile.get_allocated_height() // 2)
                    x, y = (at + start - dock.margin for at, start in zip((x, y), dock.bounds))
                    asked = []
                    handler = tile.connect('query-tooltip', lambda *_: asked.append(1))
                    pointer.warp(dock.get_screen(), x, y)
                    self.until(self.tooltip)
                    show()
                    self.opened(tile, panel())
                    self.until(lambda: self.tooltip() is None)  # The one already there goes.
                    for step in (1, 2, 1, 0):
                        count = len(asked)
                        if tile is tray['media'].anchor:  # A new track writes the tooltip again.
                            tile.set_tooltip_text('Faixa %d' % step)
                        pointer.warp(dock.get_screen(), x + step, y)
                        self.until(lambda: len(asked) > count)
                        self.assertIsNone(self.tooltip())
                    panel().destroy()
                    # Back once the panel is closed. Half a second after the last tooltip went, GTK
                    # also drops one that is about to come, but a hand does not move only once.
                    for step in (1, 2):
                        pointer.warp(dock.get_screen(), x + step, y)
                        late = time.monotonic() + .8
                        self.until(lambda: self.tooltip() or time.monotonic() > late)
                    self.assertTrue(self.tooltip())
                    tile.disconnect(handler)
            windows.stop()

    def test_tooltips_open_clear_of_the_bar(self):
        dock = self.dock
        pointer = dock.get_display().get_default_seat().get_pointer()
        tooltip = self.tooltip
        for edge in (*SIDES, 'top', 'bottom'):
            self.column(edge, **FEW)
            self.centred(edge)
            for tile in (dock.apps.launchers()[1], dock.widgets['trash']):
                with self.subTest(edge=edge, tile=type(tile).__name__):
                    pointer.warp(dock.get_screen(), 700, 500)
                    self.until(lambda: tooltip() is None)
                    x, y = tile.translate_coordinates(dock, tile.get_allocated_width() // 2,
                                                      tile.get_allocated_height() // 2)
                    left, top = (at - dock.margin for at in dock.bounds[:2])
                    pointer.warp(dock.get_screen(), left + x, top + y)
                    self.until(tooltip)
                    self.idle()  # It shows with the size of the last one for a moment.
                    window = tooltip()
                    _, tip_x, tip_y = window.get_window().get_origin()
                    width, height = window.get_size()
                    bar = dock.bounds
                    self.assertEqual({'left': tip_x - bar[0] - bar[2], 'top': tip_y - bar[1] - bar[3],
                                      'right': bar[0] - tip_x - width,
                                      'bottom': bar[1] - tip_y - height}[edge], 6)
                    self.assertLessEqual(abs(tip_y + height / 2 - top - y if edge in SIDES
                                             else tip_x + width / 2 - left - x), 1)
        pointer.warp(dock.get_screen(), 700, 500)

    def test_side_position_in_the_preferences(self):
        dock = self.dock
        dock.settings()
        panel = dock.panel
        edge = panel.fields['edge']
        self.assertEqual([row[0] for row in edge.get_model()],
                         ['Em cima', 'Embaixo', 'Esquerda', 'Direita'])

        def preview():
            """Columns of the picture where it differs from the one with the bar on the top."""
            area = panel.preview
            width, height = area.get_allocated_width(), area.get_allocated_height()
            canvas = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
            area.draw(cairo.Context(canvas))
            canvas.flush()
            return width, canvas.get_stride(), bytes(canvas.get_data())
        self.until(lambda: panel.preview.get_allocated_width() > 100)
        pictures = {}
        for value in ('left', 'right'):
            edge.set_active_id(value)
            self.assertTrue(panel.apply_btn.get_sensitive())
            pictures[value] = preview()
        width, stride, left = pictures['left']
        changed = {at % stride // 4 for at in range(len(left)) if left[at] != pictures['right'][2][at]}
        self.assertTrue({20, width - 20} <= changed)  # A column near each end of it,
        self.assertFalse(changed & set(range(60, width - 60)))  # and nothing in the middle.
        edge.set_active_id('left')
        with patch('araradock.settings.save') as save:
            panel.apply()
        saved = save.call_args[0][1]
        key = monitor_id(dock.get_display(), -1)[1]
        self.assertEqual((saved['edge'], saved['profiles'][key]['edge']), ('left', 'left'))
        self.settled()
        x, y, width, height = dock.bounds
        self.assertGreater(height, width * 3)
        dock.saved = dict(dock.saved, profiles={key: dict(saved['profiles'][key], edge='right')})
        dock.update_layout()
        self.settled()
        self.assertGreater(dock.bounds[0], x + 500)
        self.assertEqual(dock.saved['edge'], 'left')  # The profile alone moved it.
