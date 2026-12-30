"""The icons of the dock itself: in colour, as large as the launchers and in line with them.

Drawn here because no icon theme has them all: for some there is only a thin outline, made for
toolbars, in an SVG file. The first of those makes GTK load a whole library that stays in memory.
"""
import math
import cairo
from .edges import upright
from .glass import INK, glint, gradient, icon_spot, on_the_way, own, plaque, rim, rounded
from .lens import eased, largest, slot
from .motion import ARRIVE, Tween
from .themes import look_of
from .widgets import Gdk, Gtk, styled

COLOURS = ((236, 82, 76), (245, 149, 55), (247, 198, 61),
           (66, 186, 120), (47, 178, 205), (58, 130, 226),
           (108, 98, 214), (178, 94, 205), (232, 92, 150))
METAL = (252, 253, 255), (150, 166, 190)


def applications(cr):
    """The grid that GNOME Shell shows, on a plaque."""
    plaque(cr)
    for n, colour in enumerate(COLOURS):
        x, y = 7.5 + n % 3 * 12, 7.5 + n // 3 * 12
        rounded(cr, x, y, 9, 9, 2.8)
        light = [round(value + (255-value) * .25) for value in colour]
        cr.set_source(gradient(0, 48, [(y/48, light, 1), ((y+9)/48, colour, 1)]))
        cr.fill()


def clipboard(cr):
    rounded(cr, 6.5, 5, 35, 41, 5.5)
    cr.set_source(gradient(0, 48, [(.1, (104, 168, 244), 1), (.96, (34, 92, 186), 1)]))
    cr.fill_preserve()
    cr.set_line_width(1)
    cr.set_source_rgba(1, 1, 1, .3)
    cr.stroke()
    rounded(cr, 11, 11, 26, 30.5, 2.2)  # The sheet and what is written on it.
    cr.set_source(gradient(0, 48, [(.23, (255, 255, 255), 1), (.86, (225, 233, 244), 1)]))
    cr.fill()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for y, length in ((20.5, 17), (26, 17), (31.5, 17), (37, 9)):
        cr.move_to(15.5, y)
        cr.rel_line_to(length, 0)
    cr.set_line_width(2.3)
    cr.set_source_rgb(.42, .51, .65)
    cr.stroke()
    cr.arc(24, 5.4, 3.6, math.pi, 0)  # The clip, over the top of the board.
    cr.rel_line_to(0, 2)
    cr.rel_line_to(-7.2, 0)
    cr.close_path()
    rounded(cr, 15, 5, 18, 8.6, 2.8)
    cr.set_source(gradient(0, 48, [(.04, METAL[0], 1), (.28, METAL[1], 1)]))
    cr.fill()
    rounded(cr, 15, 5, 18, 8.6, 2.8)
    cr.set_line_width(.9)
    cr.set_source_rgba(*INK, .5)
    cr.stroke()
    cr.arc(24, 5.3, 1.35, 0, math.tau)
    cr.set_source_rgba(*INK, .75)
    cr.fill()


def trash(cr, full):
    """With its lid on, or open and with papers in it."""
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    papers = (((12.5, 16), (13.8, 4.4), (25.5, 2.6), (27, 16)),
              ((21, 16), (24.6, 5.2), (36.2, 8), (34.6, 16)),
              ((17, 16), (18.6, 9), (29.5, 8), (30.5, 16)))
    for corners, tone in zip(papers if full else (), ((1, 1, 1), (1, .89, .54), (.89, .93, .99))):
        for corner in corners:
            cr.line_to(*corner)
        cr.close_path()
        cr.set_source_rgb(*tone)
        cr.fill_preserve()
        cr.set_line_width(.9)
        cr.set_source_rgba(*INK, .4)
        cr.stroke()
    cr.move_to(9.5, 13)
    cr.line_to(38.5, 13)
    cr.line_to(36, 41.6)
    cr.curve_to(35.7, 44.8, 34.2, 46, 31.6, 46)
    cr.line_to(16.4, 46)
    cr.curve_to(13.8, 46, 12.3, 44.8, 12, 41.6)
    cr.close_path()
    # Lit from the left, and darker at both sides: round. The outline is for a white wallpaper.
    cr.set_source(gradient(48, 0, [(.2, (116, 134, 164), 1), (.33, (238, 243, 250), 1),
                                   (.57, (202, 213, 230), 1), (.8, (92, 110, 140), 1)]))
    cr.fill_preserve()
    cr.set_line_width(1)
    cr.set_source_rgba(*INK, .5)
    cr.stroke()
    for top, bottom in ((17.2, 18.3), (24, 24), (30.8, 29.7)):
        cr.move_to(top, 21)
        cr.line_to(bottom, 40)
    cr.set_line_width(2.5)
    cr.set_source_rgba(*INK, .72)
    cr.stroke()
    if full:
        rounded(cr, 7, 12, 34, 5, 2.5)
    else:
        rounded(cr, 18.4, 3.6, 11.2, 8, 2.8)
        cr.set_line_width(2.6)
        cr.set_source_rgb(.44, .52, .64)
        cr.stroke()
        rounded(cr, 6, 8, 36, 6.6, 3)
    cr.set_source(gradient(0, 48, [(.17, METAL[0], 1), (.34, METAL[1], 1)]))
    cr.fill_preserve()
    cr.set_line_width(1)
    cr.set_source_rgba(*INK, .5)
    cr.stroke()


def desktop(cr):
    """A wallpaper with a dock on it, and nothing else."""
    cr.save()
    rounded(cr, 2, 2, 44, 44, 10.5)
    cr.clip()
    cr.set_source(gradient(0, 48, [(.04, (54, 122, 196), 1), (.52, (128, 190, 220), 1),
                                   (.76, (255, 201, 150), 1), (.96, (240, 150, 104), 1)]))
    cr.paint()
    cr.arc(33.5, 21, 4.6, 0, math.tau)
    cr.set_source_rgb(1, .96, .82)
    cr.fill()
    cr.move_to(2, 27)
    cr.curve_to(12, 16, 19, 28, 30, 33)
    cr.line_to(46, 36)
    cr.line_to(46, 46)
    cr.line_to(2, 46)
    cr.close_path()
    cr.set_source(gradient(0, 48, [(.4, (44, 96, 150), 1), (.96, (24, 60, 102), 1)]))
    cr.fill()
    cr.restore()
    rounded(cr, 11, 36.5, 26, 5.4, 2.7)
    cr.set_source_rgba(1, 1, 1, .88)
    cr.fill()
    rim(cr)


def badge(cr, top, bottom):
    """The body of those that tell a state by their colour."""
    rounded(cr, 2, 2, 44, 44, 10.5)
    cr.set_source(gradient(0, 48, [(.04, top, 1), (.96, bottom, 1)]))
    cr.fill()
    rim(cr)


def struck(cr, colour):
    """A line across what is off, apart from what is under it."""
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for width, tone in ((7.4, colour), (3, (1, 1, 1))):
        cr.move_to(12.5, 12.5)
        cr.line_to(35.5, 35.5)
        cr.set_line_width(width)
        cr.set_source_rgb(*tone)
        cr.stroke()


def loudspeaker(cr, level, muted):
    """As many waves lit as the volume deserves; level goes from 0 to 1."""
    badge(cr, *(((158, 168, 184), (96, 108, 128)) if muted else ((255, 112, 128), (214, 40, 92))))
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_source_rgb(1, 1, 1)
    for point in ((9.5, 20), (14.5, 20), (21.5, 13.5), (21.5, 34.5), (14.5, 28), (9.5, 28)):
        cr.line_to(*point)
    cr.close_path()
    cr.set_line_width(2.4)
    cr.stroke_preserve()
    cr.fill()
    cr.set_line_width(2.8)
    for n, radius in enumerate((5.6, 10.8, 16)):
        cr.set_source_rgba(1, 1, 1, 1 if level > n/3 and not muted else .34)
        cr.arc(23, 24, radius, -.82, .82)
        cr.stroke()
    if muted:
        struck(cr, (.5, .55, .63))


def sunlight(cr, warm):
    """The sky of the day, or that of dusk while the night light is on."""
    badge(cr, *(((255, 176, 84), (226, 92, 40)) if warm else ((96, 176, 250), (38, 104, 212))))
    cr.set_source_rgb(1, .97, .84)
    cr.arc(24, 24, 7.4, 0, math.tau)
    cr.fill()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_width(3)
    for n in range(8):
        x, y = math.cos(n * math.tau/8), math.sin(n * math.tau/8)
        cr.move_to(24 + 11.8*x, 24 + 11.8*y)
        cr.line_to(24 + 15.8*x, 24 + 15.8*y)
    cr.stroke()


def bell(cr, hushed):
    badge(cr, *(((132, 124, 226), (72, 60, 160)) if hushed else ((255, 206, 92), (240, 146, 30))))
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgb(1, 1, 1)
    cr.move_to(12, 31.5)
    cr.curve_to(16.5, 28, 15, 24, 15.4, 20.5)
    cr.curve_to(16, 15, 19.5, 12.4, 24, 12.4)
    cr.curve_to(28.5, 12.4, 32, 15, 32.6, 20.5)
    cr.curve_to(33, 24, 31.5, 28, 36, 31.5)
    cr.close_path()
    cr.set_line_width(2)
    cr.stroke_preserve()
    cr.fill()
    cr.arc(24, 11.4, 2.2, 0, math.tau)
    cr.fill()
    cr.arc(24, 34.6, 3.6, 0, math.pi)
    cr.fill()
    if hushed:
        struck(cr, (.4, .36, .75))


def switch(cr):
    """The mark that every button of this kind has."""
    badge(cr, (92, 104, 126), (38, 46, 62))
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_width(3.6)
    cr.set_source_rgb(1, 1, 1)
    cr.arc(24, 25.4, 10.6, -math.pi/2 + .72, 1.5*math.pi - .72)
    cr.stroke()
    cr.move_to(24, 12.4)
    cr.line_to(24, 23.6)
    cr.stroke()


class IconButton(Gtk.Button):
    """A button of the dock itself that stands, and grows under the pointer, as a launcher."""
    def __init__(self, paint, prefs, name):
        super().__init__(tooltip_text=name)
        styled(self, 'icon')
        self.get_accessible().set_name(name)
        self.edge = prefs['edge']
        self.floating = look_of(prefs).theme.floating
        self.icon_size = self.rest = prefs['size']
        self.limit = largest(prefs)
        self.motion = self.swelling = None
        self.animations = prefs['animations']
        self.image = Gtk.DrawingArea()
        along, across = slot(prefs)
        self.image.set_size_request(*((across, along) if upright(self.edge) else (along, across)))
        self.image.connect('draw', self.draw_icon, paint)
        self.add(self.image)
        if self.limit == self.rest:
            styled(self, 'still')  # No lens: the stylesheet marks it instead.
            return
        self.connect('enter-notify-event', self.crossed, self.limit)
        self.connect('leave-notify-event', self.crossed, self.rest)
        self.connect('unmap', self.settle)  # The dock may hide under the pointer.

    def draw_icon(self, area, cr, paint):
        if not self.floating:
            glint(area, cr, self, self.edge)
        x, y, size = icon_spot(area, self, self.edge)
        part = on_the_way(self, 'swelling', 1)  # Of the size the lens gives it.
        own(cr, paint, x + size*(1-part)/2, y + size*(1-part)/2, size*part)

    def swell(self):
        """The picture changed: it comes up to its size again."""
        if self.swelling is None:
            self.swelling = Tween(self.image, lambda _: self.image.queue_draw(),
                                  lambda: self.animations)
        if not self.swelling.running:
            self.swelling.value = .86
        self.swelling.to(1, ARRIVE)

    def crossed(self, _, event, size):
        if event.detail != Gdk.NotifyType.INFERIOR:
            self.magnify(size)

    def magnify(self, size):
        """Runs only until that size is reached."""
        self.stop()
        start, began = self.icon_size, self.get_frame_clock().get_frame_time()

        def step(_, clock):
            done = eased(clock.get_frame_time() - began)
            self.icon_size = round(start + (size-start)*done, 1)
            self.image.queue_draw()
            if done == 1:
                self.motion = None
            return done < 1

        if size != start:
            self.motion = self.add_tick_callback(step)

    def stop(self):
        if self.motion is not None:
            self.remove_tick_callback(self.motion)
            self.motion = None

    def settle(self, *_):
        self.stop()
        self.icon_size = self.rest
