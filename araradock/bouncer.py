"""Drives the bouncing icons of a launcher list. Nothing here runs while they all rest."""
from .bounce import Bounce, peak, shift
from .edges import leading, upright
from .glass import icon_box, paint_art
from .themes import look_of, progress

BADGE = 4  # how far a counter sticks out above its icon
DROP = 2  # the icon's own shadow, below it


class Bouncer:
    """The tick callback and the draw handler exist only while an icon is off the ground.

    A tile is too small to jump in and the scrolled list clips its children, so an icon in the
    air is drawn by the dock window, over the bar and the transparent margin around it.
    """
    def __init__(self, apps):
        self.apps, self.edge = apps, apps.prefs['edge']
        self.enabled = apps.prefs['animations'] and apps.prefs['bounce']
        self.fill = progress(look_of(apps.prefs))  # Another look rebuilds the list, and this too.
        self.bounces = {}  # group key -> Bounce, so a rebuilt tile goes on where it was
        self.top = self.tick = self.painter = None
        self.echo = None  # told what to redraw by what covers the margin, while it does: Peek

    def open(self, key):
        self.begin(key, Bounce.open)

    def call(self, key):
        self.begin(key, Bounce.call)

    def begin(self, key, reason):
        if self.enabled:
            reason(self.bounces.setdefault(key, Bounce()))
            self.wake()

    def opened(self, key):
        if key in self.bounces:
            self.bounces[key].opened()

    def answered(self, key):
        if key in self.bounces:
            self.bounces[key].answered()

    def wake(self):
        """Run whatever waits for a frame. A hidden dock has none, nor one on its way out: it
        resumes when shown."""
        top = self.apps.get_toplevel()
        if self.bounces and self.tick is None and top.get_mapped() and not top.hidden:
            self.top = top
            self.painter = top.connect_after('draw', self.draw)
            self.tick = self.apps.add_tick_callback(self.step)

    def resume(self):
        """The dock is back: requests made meanwhile and launches still under way bounce."""
        for tile in self.apps.launchers():
            if tile.desktop_id in self.apps.launching:
                self.open(tile.group_key)
        self.wake()

    def rest(self):
        """Let go of the frame clock and of the window."""
        if self.tick is not None:
            self.apps.remove_tick_callback(self.tick)
            self.top.disconnect(self.painter)
            self.top = self.tick = self.painter = None

    def clear(self):
        self.bounces.clear()
        for tile in self.apps.launchers():
            self.release(tile)
        self.rest()

    def release(self, tile):
        """Put the icon back on its tile, leaving no trace where it was."""
        if tile.rise is not None:
            tile.rise = None
            tile.image.queue_draw()
            self.redraw(tile)
            tile.column = None

    def step(self, apps, clock):
        now = clock.get_frame_time() / 1e6
        tiles = {tile.group_key: tile for tile in apps.launchers()}
        for key, bounce in list(self.bounces.items()):
            tile = tiles.get(key)
            fraction = bounce.rise(now) if tile else None
            if fraction is None:
                del self.bounces[key]
                if tile:
                    self.release(tile)
            else:
                if tile.rise is None:
                    # The icon leaves the tile, whose drawing an overflowing list keeps cached.
                    tile.image.queue_draw()
                if self.placed(tile):
                    bounce.peak = self.peak(tile)
                tile.rise = fraction * bounce.peak
                self.redraw(tile)
        if not self.bounces:
            self.rest()
        return bool(self.bounces)

    def placed(self, tile):
        """A new tile only gets its size and place later in its first frame."""
        return tile.image.get_allocated_height() > 1

    def spot(self, tile):
        """Where the tile's drawing is in the window; None once it left the window."""
        spot = self.top and tile.image.translate_coordinates(self.top, 0, 0)
        if spot:  # A bar whose launchers just changed paints them on their way there.
            dx, dy = self.top.shelf.offset(tile.group_key)
            return spot[0] + dx, spot[1] + dy
        return None

    def peak(self, tile):
        """The room follows the lens: a zoomed icon starts closer to the end of the window."""
        _, x, y, size = icon_box(tile.image, tile, self.edge)
        left, top = self.spot(tile)
        badge = BADGE if tile.mark and tile.mark.count else 0  # On the upper right corner.
        if self.edge == 'top':
            room = self.top.get_allocated_height() - (top + y + size) - DROP
        elif self.edge == 'bottom':
            room = top + y - badge
        elif self.edge == 'left':
            room = self.top.get_allocated_width() - (left + x + size) - badge
        else:
            room = left + x
        return peak(size, room)

    def redraw(self, tile):
        """The column the icon travels through and, if the list moved, the one it was in."""
        column = self.column(tile)
        for area in {tile.column, column} - {None}:
            self.top.queue_draw_area(*area)
            if self.echo:
                self.echo(*area)
        tile.column = column

    def column(self, tile):
        """From the tile to the end of the window it jumps towards, which on a side edge is a
        row; None once the tile left."""
        spot = self.spot(tile)
        if not spot:
            return None
        if not self.placed(tile):
            return 0, 0, self.top.get_allocated_width(), self.top.get_allocated_height()
        x, y = spot
        width, height = tile.image.get_allocated_width(), tile.image.get_allocated_height()
        if upright(self.edge):
            if leading(self.edge):
                return x, y, self.top.get_allocated_width() - x, height
            return 0, y, x + width, height
        if leading(self.edge):
            return x, y, width, self.top.get_allocated_height() - y
        return x, 0, width, y + height

    def draw(self, top, cr):
        view = self.apps.get_parent()  # A list too long for the screen still ends where it did.
        cr.save()
        if view.get_parent().overflows():
            left, above = view.translate_coordinates(top, 0, 0)
            if upright(self.edge):
                cr.rectangle(0, above, top.get_allocated_width(), view.get_allocated_height())
            else:
                cr.rectangle(left, 0, view.get_allocated_width(), top.get_allocated_height())
            cr.clip()
        for tile in self.apps.launchers():
            if tile.rise is not None:
                x, y = self.spot(tile)
                cr.save()
                away = shift(self.edge, tile.rise)
                cr.translate(*((x + away, y) if upright(self.edge) else (x, y + away)))
                paint_art(tile.image, cr, tile, self.edge, self.fill)
                cr.restore()
        cr.restore()
        return False
