"""The last picture of a window, left where it was to fade.

What closes or changes does it at once, and only its looks linger: no logic waits for a movement.
The X server copies the picture and the compositor blends it, so nothing is painted twice.
"""
import cairo
from gi.repository import Gdk, Gtk

from .motion import LEAVE, Tween


class Afterimage(Gtk.Window):
    def __init__(self, window, strength, ms):
        # A popup is out of the window manager's hands: never focused, listed or animated by it.
        super().__init__(type=Gtk.WindowType.POPUP, accept_focus=False, focus_on_map=False,
                         can_focus=False)
        source = window.get_window()
        self.area = cairo.RectangleInt(0, 0, window.get_allocated_width(),
                                       window.get_allocated_height())
        size = self.area.width, self.area.height
        self.picture = source.create_similar_surface(cairo.CONTENT_COLOR_ALPHA, *size)
        cr = cairo.Context(self.picture)
        Gdk.cairo_set_source_window(cr, source, 0, 0)
        cr.paint()
        self.set_visual(window.get_visual())
        self.set_app_paintable(True)
        self.connect('draw', self.paint)
        self.connect('destroy', lambda *_: self.picture.finish())
        self.move(*source.get_origin()[1:])
        self.set_size_request(*size)
        self.realize()
        self.input_shape_combine_region(cairo.Region())  # Clicks reach what is behind.
        self.fade(strength)
        self.show()
        # Painted now, not at its first frame: by then the window is gone, and it would blink.
        surface = self.get_window()
        frame = surface.begin_draw_frame(cairo.Region(self.area))
        self.paint(self, frame.get_cairo_context())
        surface.end_draw_frame(frame)
        Tween(self, self.fade, lambda: True, strength).to(0, ms, self.destroy)

    def fade(self, strength):
        self.get_window().set_opacity(strength)

    def paint(self, _, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_surface(self.picture, 0, 0)
        cr.paint()
        return True


def linger(window, strength=1, ms=LEAVE):
    """Where there is a compositor and something to see."""
    if window.get_mapped() and window.get_screen().is_composited() and strength:
        return Afterimage(window, strength, ms)
    return None
