"""Shows on the screen which window a preview card stands for, without touching any window.

A veil dims the monitors the window is on, except for the bar and the panel, and holds a picture
of the window where the window is. The veil takes no input and no focus. It exists only while
a card is pointed at or chosen with the arrow keys, and the picture goes away with it.
An icon that bounces meanwhile leaves the bar, so the veil draws it again where it covers it.
"""
import cairo
from .widgets import Gdk, GLib, Gtk, styled
from .glass import rounded
from .i18n import tr
from .motion import ARRIVE, LEAVE, Tween
from .veil import bounds, in_sight, logical, outline, stage, veiled

REST = 250  # ms on a card before its window is shown: crossing the panel shows nothing
SETTLE = 80  # ms once a window is already shown, or with the arrow keys, which can repeat
REFRESH = 1000  # ms between two pictures of the window shown
SLIVER = .1  # of a window in sight around the bar and the panel: too little to show where it is
LINE = 4  # width of the outline
CORNER = 8  # radius of the picture, close to that of a title bar


def monitors(display):
    areas = [display.get_monitor(i).get_geometry() for i in range(display.get_n_monitors())]
    return [(area.x, area.y, area.width, area.height) for area in areas]


class Veil(Gtk.Window):
    def __init__(self, screens, flying, moves):
        """flying paints the icons in the air, in screen coordinates. moves: may it fade?"""
        # A popup is out of the window manager's hands: never focused, listed or restacked.
        super().__init__(type=Gtk.WindowType.POPUP, accept_focus=False, focus_on_map=False,
                         can_focus=False, title=tr('Arara • Destaque'))
        self.screens, self.area, self.flying = screens, bounds(screens), flying
        self.shot = self.place = self.shape = None
        styled(self, 'arara', 'peek')
        self.set_visual(self.get_screen().get_rgba_visual() or self.get_visual())
        self.connect('draw', self.paint)
        x, y, width, height = self.area
        self.move(x, y)
        self.set_default_size(width, height)
        self.set_size_request(width, height)
        self.realize()
        self.input_shape_combine_region(cairo.Region())  # Clicks reach what is behind.
        self.presence = Tween(self, self.get_window().set_opacity, lambda: moves)
        self.presence.apply(0)

    def cover(self, spared):
        rects = veiled(self.screens, spared)
        if rects != self.shape:
            self.shape = rects
            x, y = self.area[:2]
            self.shape_combine_region(cairo.Region(
                [cairo.RectangleInt(int(r[0] - x), int(r[1] - y), int(r[2]), int(r[3]))
                 for r in rects]))

    def show_shot(self, shot, place):
        self.drop()
        self.shot, self.place = shot, place
        self.queue_draw()

    def appear(self):
        self.show()
        self.presence.to(1, ARRIVE)

    def leave(self):
        self.flying = lambda _: None  # The panel, which knows them, may be gone before it is.
        self.presence.to(0, LEAVE, self.close)

    def close(self):
        self.drop()
        self.destroy()

    def drop(self):
        if self.shot:
            self.shot.finish()  # The X server frees it now, not when the last reference goes.
        self.shot = None

    def paint(self, _, cr):
        style = self.get_style_context()
        x, y, width, height = self.area
        Gtk.render_background(style, cr, 0, 0, width, height)
        cr.translate(-x, -y)
        if self.shot:
            cr.save()
            left, top, w, h = self.place
            rounded(cr, left, top, w, h, CORNER)
            cr.set_source_surface(self.shot, left, top)
            cr.fill()
            rounded(cr, *outline(self.place, self.area, LINE), CORNER + LINE / 2)
            cr.set_line_width(LINE)
            Gdk.cairo_set_source_rgba(cr, style.get_color(Gtk.StateFlags.NORMAL))
            cr.stroke()
            cr.restore()
        self.flying(cr)
        return True


class Peek:
    """panel is the Overview: it knows the windows, the camera and what must stay in sight."""
    def __init__(self, panel, enabled):
        self.panel, self.enabled = panel, enabled
        self.target = self.veil = self.timer = self.refresher = None
        self.handlers = []

    def aim(self, xid, wait=REST):
        """Show this window once it has been the chosen one for a moment."""
        if not self.enabled or xid == self.target and (self.veil or self.timer is not None):
            return
        if self.veil:
            wait = SETTLE
        elif xid == self.target:  # It could not be shown: no more than a picture per second.
            wait = REFRESH
        self.target = xid
        self.schedule(wait)

    def schedule(self, wait):
        self.cancel()
        self.timer = GLib.timeout_add(wait, self.start)

    def cancel(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None

    def keep(self, xid):
        """Called when the cards change: only the window of the selected one stays shown."""
        if self.target != xid:
            self.end()

    def end(self):
        self.cancel()
        self.clear()
        self.target = None

    def clear(self):
        """Take the veil off the screen, together with all that runs because of it."""
        self.unwatch()
        if self.veil:
            self.panel.apps.bouncer.echo = None
            self.veil.leave()
            self.veil = None

    def unwatch(self):
        if self.refresher is not None:
            GLib.source_remove(self.refresher)
            self.refresher = None
        for source, handler in self.handlers:
            if source.handler_is_connected(handler):
                source.disconnect(handler)
        self.handlers = []

    def start(self):
        self.timer = None
        self.unwatch()  # Of the window shown until now; its veil stays to be reused.
        if self.refresh():
            self.refresher = GLib.timeout_add(REFRESH, self.refresh)
            self.watch(self.panel.find(self.target))
        return False

    def refresh(self):
        """Read the window again; False, and nothing on the screen, if it cannot be shown."""
        window = self.panel.find(self.target)
        if window is None or self.panel.missing(window):
            self.end()  # Without a target, the same card can bring it back.
            return False
        picture = self.panel.lens().portrait(self.target)
        scale = self.panel.get_scale_factor()
        place = picture and logical(picture[1], scale)
        screens = place and stage(place, monitors(self.panel.get_display()))
        if not screens or in_sight(place, screens, self.panel.spared()) < SLIVER:
            self.clear()
            return False
        shot = picture[0]
        shot.set_device_scale(scale, scale)
        old = self.veil if self.veil and self.veil.screens != screens else None
        if old or not self.veil:
            self.veil = Veil(screens, self.panel.flying, self.panel.moves)
            self.panel.apps.bouncer.echo = self.retouch
        self.veil.show_shot(shot, place)
        self.veil.cover(self.panel.spared())
        self.veil.appear()
        if old:
            old.leave()
        return True

    def retouch(self, x, y, width, height):
        """An icon moved in this part of the dock window."""
        left, top = self.panel.dock_corner()
        self.veil.queue_draw_area(left + x - self.veil.area[0], top + y - self.veil.area[1],
                                  width, height)

    def watch(self, window):
        screen = self.panel.get_screen()
        owner = window.get_screen()
        geometry = window.get_geometry()

        def moved(*_):
            if window.get_geometry() != geometry:
                self.disturbed()

        def checked(*_):
            if self.panel.missing(window):
                self.end()

        def closed(_, gone):
            if gone.get_xid() == self.target:
                self.end()

        def reshape(*_):
            self.veil.cover(self.panel.spared())
            return False
        dock = self.panel.get_transient_for()
        self.handlers = [(source, source.connect(signal, handler)) for source, signal, handler in (
            (window, 'geometry-changed', moved), (window, 'state-changed', checked),
            (window, 'workspace-changed', checked),
            (owner, 'active-workspace-changed', checked), (owner, 'window-closed', closed),
            (screen, 'composited-changed', self.disturbed),
            (screen, 'monitors-changed', self.disturbed),
            (self.panel, 'configure-event', reshape), (dock, 'configure-event', reshape))]

    def disturbed(self, *_):
        """What is on the screen is no longer true: remove it, and look again shortly."""
        self.clear()
        self.schedule(REST)
