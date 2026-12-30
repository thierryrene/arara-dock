"""Component tests of the picture of a highlighted window, which never leaves the X server."""
import ctypes
import gc
from unittest.mock import patch
import cairo

from araradock.dock import GLib, Gtk
from araradock.preview import Camera, make_solid, read_framed, copy
from araradock.peek import Veil

LARGE = 1400, 740  # Painted from this process, a picture this big takes a pool of 64 MiB.
POOL = 64 * 1024  # KiB


def pause(ms):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


def pixels(shot):
    """Bytes of a picture, wherever it is, as cairo would paint them."""
    width, height = shot.get_width(), shot.get_height()
    own = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    cr = cairo.Context(own)
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_surface(shot, 0, 0)
    cr.paint()
    own.flush()
    return bytes(own.get_data())


def read_here(camera, xid):
    """The same window read into this process with XGetImage: its bytes and its place."""
    display = camera.gdk.gdk_x11_get_default_xdisplay()
    pointer, place, solid = read_framed(camera.x11, display, xid, copy)
    image = pointer.contents
    stride = image.stride
    data = bytearray(ctypes.string_at(image.data, stride * image.height))
    if image.depth == 24:
        solid = 0, 0, image.width, image.height
    camera.x11.XFree(image.data)
    camera.x11.XFree(pointer)
    left, top, width, height = solid or (0, 0, 0, 0)
    for y in range(top, top + height):  # What has no transparency is opaque, whatever it holds.
        start = y * stride + left * 4
        data[start + 3:start + width * 4:4] = b'\xff' * width
    return bytes(data), place


def shared_memory():
    """KiB of each SysV segment this process has mapped."""
    sizes, shared = [], False
    with open('/proc/self/smaps') as rows:
        for row in rows:
            if row.startswith('Size:') and shared:
                sizes.append(int(row.split()[1]))
            elif '-' in row.split(' ')[0]:
                shared = 'SYSV' in row
    return sizes


def paint(_, cr):
    """Something else in every part, with letters, over whatever the window has behind."""
    shade = cairo.LinearGradient(0, 0, 900, 500)
    shade.add_color_stop_rgba(0, 1, .2, .1, .9)
    shade.add_color_stop_rgba(1, .1, .9, 1, .4)
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source(shade)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)
    cr.set_source_rgb(0, 0, 0)
    cr.set_font_size(30)
    for y in range(40, 1200, 40):
        cr.move_to(20, y)
        cr.show_text('Arara %d' % y)
    return True


class Portraits:
    """Mixed into Components, which provides the dock and the helpers."""
    def sketched(self, width, height, x=100, y=150, prepare=None, **options):
        window = Gtk.Window(title='Retrato', **options)
        self.addCleanup(window.destroy)
        window.set_default_size(width, height)
        window.set_app_paintable(True)
        window.connect('draw', paint)
        window.move(x, y)
        if prepare:
            prepare(window)
        window.show_all()
        pause(500)
        return window

    def pixmap_bytes(self):
        """What the X server holds in pixmaps for this process."""
        try:
            xres = ctypes.CDLL('libXRes.so.1')
        except OSError:
            self.skipTest('libXRes is not installed')
        ask = xres.XResQueryClientPixmapBytes
        ask.argtypes = ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)
        found = ctypes.c_ulong()
        self.dock.get_display().sync()
        if not ask(Camera().gdk.gdk_x11_get_default_xdisplay(),
                   self.dock.get_window().get_xid(), ctypes.byref(found)):
            self.skipTest('The X server does not count resources')
        return found.value

    def held_so_far(self):
        """The same, without what the tests before this one left for the collector to free.

        Python frees it at its next full collection, which may come in the middle of a measure.
        """
        gc.collect()
        return self.pixmap_bytes()

    def test_portrait_has_the_pixels_of_the_window(self):
        def translucent(window):
            window.set_visual(window.get_screen().get_rgba_visual())

        def bare(window):  # No frame of the window manager, and an invisible border of its own.
            window.set_titlebar(Gtk.HeaderBar(title='Retrato', show_close_button=True))

        def oversized(window):
            window.set_size_request(area.width + 200, area.height + 100)

        area = self.dock.get_display().get_monitor(0).get_geometry()
        camera = Camera()
        # Mutter keeps the windows it manages on the screen, unless they do not fit.
        corner = dict(type=Gtk.WindowType.POPUP)
        for name, size, prepare, options in (
                ('plain', (500, 300), None, {}),
                ('partly off the screen', (500, 300, area.width - 200, area.height - 200), None,
                 corner),
                ('translucent', (501, 301), translucent, {}),
                ('client side decorations', (500, 300), bare, {}),
                ('larger than the screen', (500, 300, 0, 0), oversized, {})):
            with self.subTest(name):
                window = self.sketched(*size, prepare=prepare, **options)
                xid = window.get_window().get_xid()
                shot, place = camera.portrait(xid)
                self.assertIsInstance(shot, cairo.XlibSurface)
                self.assertEqual((shot.get_width(), shot.get_height()), place[2:])
                self.assertTrue((pixels(shot), place) == read_here(camera, xid))
                if name == 'partly off the screen':
                    self.assertGreater(place[0] + place[2], area.width)
                if name == 'larger than the screen':
                    self.assertGreater(place[2], area.width)
                window.resize(620, 420)  # The size must be read again, not remembered.
                pause(400)
                shot, place = camera.portrait(xid)
                self.assertTrue((pixels(shot), place) == read_here(camera, xid))
                window.destroy()

    def test_opaque_window_inside_a_translucent_frame(self):
        """The window has no alpha of its own: what its pixels hold there means nothing."""
        width, height = 8, 6
        shot = cairo.ImageSurface.create_for_data(
            bytearray(b'\x99\x66\x33\x00' * (width * height)), cairo.FORMAT_ARGB32, width, height)
        make_solid(shot, (1, 2, 7, 4))
        shot.flush()
        data = bytes(shot.get_data())
        found = [data[at:at + 4] for at in (y * width * 4 + x * 4
                                            for x, y in ((0, 0), (1, 2), (7, 5)))]
        self.assertEqual(found, [b'\x99\x66\x33\x00', b'\x99\x66\x33\xff', b'\x99\x66\x33\xff'])

    def test_portrait_makes_the_opaque_part_solid(self):
        # Said to be opaque, because the pixels of a window that is so may well have alpha already.
        window = self.sketched(500, 300, prepare=lambda window: window.set_visual(
            window.get_screen().get_rgba_visual()))
        xid, camera, area = window.get_window().get_xid(), Camera(), (40, 60, 300, 100)

        def alphas():
            shot = camera.portrait(xid)[0]
            data, width = pixels(shot), shot.get_width()
            return [data[(y * width + x) * 4 + 3] for x, y in ((41, 61), (339, 159), (400, 200))]
        before = alphas()
        self.assertLess(max(before), 255)
        with patch('araradock.preview.read_framed',
                   lambda *arguments: (*read_framed(*arguments)[:2], area)):
            self.assertEqual(alphas(), [255, 255, before[2]])

    def test_window_that_closes_during_the_copy(self):
        camera, window = Camera(), self.sketched(500, 300)
        xid = window.get_window().get_xid()
        held = self.held_so_far()

        class Late:
            """libX11, with the window gone just before its pixels are asked for."""
            def __getattr__(_, name):
                return getattr(x11, name)

            def XCopyArea(_, display, source, *others):
                return x11.XCopyArea(display, 0x1234567, *others)
        x11, camera.x11 = camera.x11, Late()
        self.assertIsNone(camera.portrait(xid))
        self.assertIsNone(camera.capture(xid, 220, 140))
        self.assertEqual(self.pixmap_bytes(), held)
        camera.x11 = x11
        self.assertTrue(camera.portrait(xid))

    def test_window_that_changes_during_the_copy(self):
        """No X error comes of it, but part of the pixels may be undefined."""
        camera, window = Camera(), self.sketched(500, 300)
        xid = window.get_window().get_xid()
        held, x11 = self.held_so_far(), camera.x11

        class Changed:
            """libX11, with the window in another state from the moment its pixels are copied."""
            def __init__(self, **state):
                self.state, self.copied = state, False

            def __getattr__(self, name):
                return getattr(x11, name)

            def XCopyArea(self, *arguments):
                self.copied = True
                return x11.XCopyArea(*arguments)

            def XGetWindowAttributes(self, display, source, found):
                answer = x11.XGetWindowAttributes(display, source, found)
                if self.copied:
                    for name, value in self.state.items():
                        setattr(found._obj, name, value)
                return answer
        for state in ({'map_state': 0}, {'width': 501}, {'height': 301}):
            with self.subTest(**state):
                camera.x11 = Changed(**state)
                self.assertIsNone(camera.portrait(xid))
                self.assertTrue(camera.x11.copied)
                camera.x11 = Changed(**state)
                self.assertIsNone(camera.capture(xid, 220, 140))
                self.assertTrue(camera.x11.copied)
        self.assertEqual(self.pixmap_bytes(), held)
        camera.x11 = Changed()  # Nothing but the state above made it give up.
        self.assertTrue(camera.portrait(xid))

    def test_highlight_leaves_no_memory_behind(self):
        camera, portrait = Camera(), Camera.portrait
        # The windows are not in the bar: reading its list again would close their panel. Not a
        # Mock, which would remember the windows of Wnck it is given after Wnck is done with them.
        listing = patch.object(self.dock.apps, 'schedule', lambda *_: None)
        listing.start()
        self.addCleanup(listing.stop)
        windows = [self.sketched(*LARGE, 60, 120), self.sketched(900, 500)]
        view, portraits = self.peeking(self.watched_windows(2))
        portraits.side_effect = lambda number: portrait(
            camera, windows[number - 1].get_window().get_xid())
        pause(1200)  # The panel and its thumbnails are complete.
        closed = self.held_so_far()

        def shown(number, reads):
            self.aim(view, number)
            self.until(lambda: portraits.call_count >= reads and view.peek.veil, 5000)
            pause(300)
            shot = view.peek.veil.shot
            size = shot.get_width() * shot.get_height() * 4
            return self.pixmap_bytes() - size, size
        first, size = shown(0, 1)
        self.assertGreater(size, LARGE[0] * LARGE[1] * 4 - 1)
        self.assertFalse([size for size in shared_memory() if size >= POOL])
        self.assertGreaterEqual(first, closed)  # It is there, and so is the one of the veil.
        # Read again each second, and then another window: never more than one picture.
        for number, reads in ((0, 4), (1, 5)):
            self.assertLess(abs(shown(number, reads)[0] - first), 100000)
        self.aim(view, 1, dy=3)
        self.assertQuiet(view)
        pause(300)
        self.assertLess(abs(self.pixmap_bytes() - closed), 100000)
