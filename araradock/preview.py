"""Window thumbnails through libX11. Read locally, scaled at once, never stored.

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
    for function, result, arguments in (
            ('XFree', c_int, (c_void_p,)),
            ('XInternAtom', c_ulong, (c_void_p, c_char_p, c_int)),
            ('XGetWindowAttributes', c_int, (c_void_p, c_ulong, POINTER(Attributes))),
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
    return x11, gdk


def shadow_margins(x11, display, xid):
    """Left, right, top, bottom of the invisible border a client-decorated window draws."""
    atom = x11.XInternAtom(display, b'_GTK_FRAME_EXTENTS', True)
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


def read(x11, display, xid):
    """The window's pixels as an XImage, or None if it has no contents to give."""
    attributes = Attributes()
    if (not x11.XGetWindowAttributes(display, xid, byref(attributes))
            or attributes.map_state != VIEWABLE or attributes.depth not in (24, 32)):
        return None
    left, right, top, bottom = shadow_margins(x11, display, xid)
    width, height = attributes.width - left - right, attributes.height - top - bottom
    if min(left, right, top, bottom) < 0 or width < 1 or height < 1:
        return None
    # Through a pixmap: XGetImage on the window itself fails when part of it is off screen.
    pixmap = x11.XCreatePixmap(display, xid, width, height, attributes.depth)
    context = x11.XCreateGC(display, pixmap, 0, None)
    try:
        x11.XSetGraphicsExposures(display, context, False)
        x11.XSetSubwindowMode(display, context, INCLUDE_INFERIORS)  # Video and web views.
        x11.XCopyArea(display, xid, pixmap, context, left, top, width, height, 0, 0)
        # A window unmapped during the copy leaves undefined pixels and no X error.
        after = Attributes()
        if (not x11.XGetWindowAttributes(display, xid, byref(after))
                or after.map_state != VIEWABLE
                or (after.width, after.height) != (attributes.width, attributes.height)):
            return None
        return x11.XGetImage(display, pixmap, 0, 0, width, height, ALL_PLANES, Z_PIXMAP)
    finally:
        x11.XFreeGC(display, context)
        x11.XFreePixmap(display, pixmap)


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
        self.x11, self.gdk = libraries()

    def capture(self, xid, box_width, box_height):
        """Thumbnail no larger than the box, in device pixels, or None."""
        screen = Gdk.Screen.get_default()
        if not screen.is_composited():  # Covered areas would hold other windows' pixels.
            return None
        gdk_display = screen.get_display()
        if not isinstance(gdk_display, GdkX11.X11Display):
            return None
        display = self.gdk.gdk_x11_get_default_xdisplay()
        image = None
        gdk_display.error_trap_push()
        try:
            image = read(self.x11, display, xid)
        finally:
            failed = gdk_display.error_trap_pop()
        if not image:
            return None
        try:
            return None if failed else shrink(image.contents, box_width, box_height)
        finally:
            self.x11.XFree(image.contents.data)
            self.x11.XFree(image)
