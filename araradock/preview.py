"""Window contents through libX11: thumbnails, scaled at once, and one window at full size
while it is highlighted, which stays in the X server. Read locally, never stored.

GDK's foreign windows are deliberately not used: GDK keeps them cached by XID with the size
and map state they had first, so reading one again after a resize or a close returns stale
memory or crashes in Cairo. Here every read asks the server again, before and after the
copy, inside an error trap. The server is never grabbed: stalling every client of the desktop
for each thumbnail costs more than dropping the rare one whose window went away meanwhile.
"""
import ctypes
from ctypes import POINTER, byref, c_char_p, c_int, c_long, c_uint, c_ulong, c_void_p
import cairo
import gi
gi.require_version('GdkX11', '3.0')
from gi.repository import Gdk, GdkX11
from .core import fit

VIEWABLE, Z_PIXMAP, LSB_FIRST, INCLUDE_INFERIORS = 2, 2, 0, 1
XLIB_SURFACE = 3  # cairo_surface_type_t
ALL_PLANES = c_ulong(-1)


class Attributes(ctypes.Structure):  # XWindowAttributes
    _fields_ = [(name, c_int) for name in ('x', 'y', 'width', 'height', 'border', 'depth')] + [
        ('visual', c_void_p), ('root', c_ulong),
        *((name, c_int) for name in ('window_class', 'bit_gravity', 'win_gravity', 'backing')),
        ('planes', c_ulong), ('pixel', c_ulong), ('save_under', c_int), ('colormap', c_ulong),
        ('map_installed', c_int), ('map_state', c_int), ('all_events', c_long),
        ('own_events', c_long), ('no_propagate', c_long), ('override', c_int),
        ('screen', c_void_p)]


class Image(ctypes.Structure):  # The public head of XImage.
    _fields_ = [(name, c_int) for name in ('width', 'height', 'xoffset', 'format')] + [
        ('data', c_void_p),
        *((name, c_int) for name in ('byte_order', 'unit', 'bit_order', 'pad', 'depth',
                                     'stride', 'bits'))]


def libraries():
    x11, gdk = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libgdk-3.so.0')
    gdk.gdk_x11_get_default_xdisplay.restype = c_void_p
    pixmaps = ctypes.CDLL('libcairo.so.2')
    for function, result in (('cairo_surface_get_type', c_int),
                             ('cairo_xlib_surface_get_depth', c_int),
                             ('cairo_xlib_surface_get_drawable', c_ulong)):
        getattr(pixmaps, function).restype = result
        getattr(pixmaps, function).argtypes = c_void_p,
    for function, result, arguments in (
            ('XFree', c_int, (c_void_p,)),
            ('XInternAtom', c_ulong, (c_void_p, c_char_p, c_int)),
            ('XGetWindowAttributes', c_int, (c_void_p, c_ulong, POINTER(Attributes))),
            ('XQueryTree', c_int, (c_void_p, c_ulong, POINTER(c_ulong), POINTER(c_ulong),
                                   POINTER(c_void_p), POINTER(c_uint))),
            ('XTranslateCoordinates', c_int, (c_void_p, c_ulong, c_ulong, c_int, c_int,
                                              POINTER(c_int), POINTER(c_int),
                                              POINTER(c_ulong))),
            ('XGetWindowProperty', c_int, (c_void_p, c_ulong, c_ulong, c_long, c_long, c_int,
                                           c_ulong, POINTER(c_ulong), POINTER(c_int),
                                           POINTER(c_ulong), POINTER(c_ulong),
                                           POINTER(c_void_p))),
            ('XCreatePixmap', c_ulong, (c_void_p, c_ulong, c_uint, c_uint, c_uint)),
            ('XFreePixmap', c_int, (c_void_p, c_ulong)),
            ('XCreateGC', c_void_p, (c_void_p, c_ulong, c_ulong, c_void_p)),
            ('XFreeGC', c_int, (c_void_p, c_void_p)),
            ('XSetSubwindowMode', c_int, (c_void_p, c_void_p, c_int)),
            ('XSetGraphicsExposures', c_int, (c_void_p, c_void_p, c_int)),
            ('XCopyArea', c_int, (c_void_p, c_ulong, c_ulong, c_void_p, c_int, c_int, c_uint,
                                  c_uint, c_int, c_int)),
            ('XGetImage', POINTER(Image), (c_void_p, c_ulong, c_int, c_int, c_uint, c_uint,
                                           c_ulong, c_int))):
        getattr(x11, function).restype = result
        getattr(x11, function).argtypes = arguments
    return x11, gdk, pixmaps


SHADOW = b'_GTK_FRAME_EXTENTS'  # The invisible border a client-decorated window draws.
FRAME = b'_NET_FRAME_EXTENTS'  # The title bar and borders the window manager adds.


def extents(x11, display, xid, name=SHADOW):
    """Left, right, top, bottom of one of the borders above."""
    atom = x11.XInternAtom(display, name, True)
    if not atom:
        return 0, 0, 0, 0
    kind, size, count, rest, data = c_ulong(), c_int(), c_ulong(), c_ulong(), c_void_p()
    status = x11.XGetWindowProperty(display, xid, atom, 0, 4, False, 0, byref(kind), byref(size),
                                    byref(count), byref(rest), byref(data))
    margins = 0, 0, 0, 0
    if status == 0 and data:
        if size.value == 32 and count.value == 4:  # Format 32 arrives as C longs.
            margins = tuple(ctypes.cast(data, POINTER(c_long))[:4])
        x11.XFree(data)
    return margins


def viewable(x11, display, xid):
    """The attributes of a window that has contents to give, or None."""
    attributes = Attributes()
    if (not x11.XGetWindowAttributes(display, xid, byref(attributes))
            or attributes.map_state != VIEWABLE or attributes.depth not in (24, 32)):
        return None
    return attributes


def inside(x11, display, xid, attributes):
    """The window without its invisible border, in its own coordinates, or None."""
    left, right, top, bottom = extents(x11, display, xid)
    width, height = attributes.width - left - right, attributes.height - top - bottom
    if min(left, right, top, bottom) < 0 or width < 1 or height < 1:
        return None
    return left, top, width, height


def read(x11, display, xid):
    """The window's pixels as an XImage, or None if it has no contents to give."""
    attributes = viewable(x11, display, xid)
    area = attributes and inside(x11, display, xid, attributes)
    return copy(x11, display, xid, attributes, *area) if area else None


def origin(x11, display, xid, root):
    x, y, child = c_int(), c_int(), c_ulong()
    x11.XTranslateCoordinates(display, xid, root, 0, 0, byref(x), byref(y), byref(child))
    return x.value, y.value


def frame_of(x11, display, xid, root):
    """The window of the window manager that holds this one, or the window itself."""
    for _ in range(8):  # One level under every known window manager.
        top, parent, children, count = c_ulong(), c_ulong(), c_void_p(), c_uint()
        if not x11.XQueryTree(display, xid, byref(top), byref(parent), byref(children),
                              byref(count)):
            break
        if children:
            x11.XFree(children)
        if parent.value in (0, root):
            break
        xid = parent.value
    return xid


def read_framed(x11, display, xid, copy):
    """The window as it is seen on the screen, title bar included, or None.

    With what copy makes of it come its place on the screen and the part of it, if any, that has no
    transparency although the frame around it does. All in device pixels.
    """
    client = viewable(x11, display, xid)
    area = client and inside(x11, display, xid, client)
    if not area:
        return None
    x, y = origin(x11, display, xid, client.root)
    left, top, width, height = area
    frame = frame_of(x11, display, xid, client.root)
    outer = frame != xid and viewable(x11, display, frame)
    if outer:
        before, after, above, below = extents(x11, display, xid, FRAME)
        outer_x, outer_y = origin(x11, display, frame, client.root)
        x_in, y_in = x - outer_x, y - outer_y
        whole = (x_in + left - before, y_in + top - above, width + before + after,
                 height + above + below)
        if (min(before, after, above, below, *whole[:2]) >= 0
                and whole[0] + whole[2] <= outer.width and whole[1] + whole[3] <= outer.height):
            image = copy(x11, display, frame, outer, *whole)
            solid = (before, above, width, height) if outer.depth > client.depth else None
            return image and (image, (outer_x + whole[0], outer_y + whole[1], *whole[2:]), solid)
    image = copy(x11, display, xid, client, *area)
    return image and (image, (x + left, y + top, width, height), None)


def copy(x11, display, xid, attributes, left, top, width, height):
    """Part of a window as an XImage, or None if the window changed meanwhile."""
    # Through a pixmap: XGetImage on the window itself fails when part of it is off screen.
    pixmap = x11.XCreatePixmap(display, xid, width, height, attributes.depth)
    try:
        if not transfer(x11, display, xid, attributes, pixmap, left, top, width, height):
            return None
        return x11.XGetImage(display, pixmap, 0, 0, width, height, ALL_PLANES, Z_PIXMAP)
    finally:
        x11.XFreePixmap(display, pixmap)


def transfer(x11, display, xid, attributes, pixmap, left, top, width, height):
    """Copy part of a window to a pixmap; False if the window changed meanwhile."""
    context = x11.XCreateGC(display, pixmap, 0, None)
    x11.XSetGraphicsExposures(display, context, False)
    x11.XSetSubwindowMode(display, context, INCLUDE_INFERIORS)  # Video and web views.
    x11.XCopyArea(display, xid, pixmap, context, left, top, width, height, 0, 0)
    x11.XFreeGC(display, context)
    # A window unmapped during the copy leaves undefined pixels and no X error.
    after = Attributes()
    return bool(x11.XGetWindowAttributes(display, xid, byref(after))
                and after.map_state == VIEWABLE
                and (after.width, after.height) == (attributes.width, attributes.height))


def make_solid(shot, area):
    """No transparency in this part: alpha is added, and the colours stay as they are."""
    cr = cairo.Context(shot)
    cr.set_operator(cairo.OPERATOR_ADD)
    cr.set_source_rgba(0, 0, 0, 1)
    cr.rectangle(*area)
    cr.fill()


def shrink(image, box_width, box_height):
    """A small cairo copy of the XImage, which is not kept."""
    width, height, stride = image.width, image.height, image.stride
    if image.bits != 32 or image.byte_order != LSB_FIRST or stride != width * 4:
        return None
    data = (ctypes.c_ubyte * (stride * height)).from_address(image.data)
    kind = cairo.FORMAT_ARGB32 if image.depth == 32 else cairo.FORMAT_RGB24
    full = cairo.ImageSurface.create_for_data(data, kind, width, height, stride)
    w, h = fit(width, height, box_width, box_height)
    small = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(small)
    cr.scale(w / width, h / height)
    cr.set_source_surface(full, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.get_source().set_extend(cairo.EXTEND_PAD)
    cr.paint()
    small.flush()
    del cr
    full.finish()  # Nothing may point at the pixels once they are freed.
    return small


class Camera:
    def __init__(self):
        self.x11, self.gdk, self.pixmaps = libraries()

    def capture(self, xid, box_width, box_height):
        """Thumbnail no larger than the box, in device pixels, or None."""
        def free(image):
            self.x11.XFree(image.contents.data)
            self.x11.XFree(image)
        image = self.ask(lambda display: read(self.x11, display, xid), free)
        if not image:
            return None
        try:
            return shrink(image.contents, box_width, box_height)
        finally:
            free(image)

    def portrait(self, xid):
        """The whole window at full size and its (x, y, width, height) on the screen, or None.

        The picture is a pixmap of the X server, in device pixels. Read into this process, every
        one would leave its size behind in the heap, and painting it makes cairo open a pool of
        shared memory, of 64 MiB for a window of 4 MiB, that it never closes.
        """
        def framed(display):
            found = read_framed(self.x11, display, xid, self.keep)
            if found and found[2]:
                make_solid(found[0], found[2])
            return found
        found = self.ask(framed, lambda found: found[0].finish())
        return found and found[:2]

    def keep(self, x11, display, xid, attributes, left, top, width, height):
        """Part of a window as a cairo surface in the X server, or None if the window changed."""
        content = cairo.CONTENT_COLOR_ALPHA if attributes.depth == 32 else cairo.CONTENT_COLOR
        root = Gdk.get_default_root_window()
        scale = root.get_scale_factor()  # GDK counts in logical pixels: rounded up, to fit all.
        shot = root.create_similar_surface(content, -(-width // scale), -(-height // scale))
        shot.set_device_scale(1, 1)
        shot.flush()
        pixmap = self.pixmap(shot, attributes.depth)
        if not pixmap or not transfer(x11, display, xid, attributes, pixmap, left, top, width,
                                      height):
            return None
        shot.mark_dirty()  # Not drawn by cairo.
        return shot

    def pixmap(self, surface, depth):
        """The pixmap a cairo surface draws on, or None if it has none of this depth."""
        # pycairo has no call for it. The address of the cairo_surface_t is the first field of
        # its object, as the macros of its public header, compiled into PyGObject, rely on.
        address = c_void_p.from_address(id(surface) + object.__basicsize__).value
        if (self.pixmaps.cairo_surface_get_type(address) != XLIB_SURFACE
                or self.pixmaps.cairo_xlib_surface_get_depth(address) != depth):
            return None
        return self.pixmaps.cairo_xlib_surface_get_drawable(address)

    def ask(self, question, discard):
        """What the server answers, or None if it cannot or if an X error came on the way."""
        screen = Gdk.Screen.get_default()
        if not screen.is_composited():  # Covered areas would hold other windows' pixels.
            return None
        gdk_display = screen.get_display()
        if not isinstance(gdk_display, GdkX11.X11Display):
            return None
        answer = None
        gdk_display.error_trap_push()
        try:
            answer = question(self.gdk.gdk_x11_get_default_xdisplay())
        finally:
            failed = gdk_display.error_trap_pop()
        if answer and failed:
            # Trapped too: a pixmap the server had no memory for cannot be freed either.
            gdk_display.error_trap_push()
            discard(answer)
            gdk_display.error_trap_pop_ignored()
            return None
        return answer or None
