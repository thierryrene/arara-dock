"""The bar itself: what is on it shares its length, and glides when something comes or goes.

Everything is laid out once, at its new place, and painted on the way there. A bar that gets
shorter keeps its window until the end, so nothing is cut and there is one resize at most.
"""
from .bar import Strip
from .core import dock_width
from .glass import emblem, icon_box
from .motion import TRAVEL, Tween
from .widgets import Gdk, Gtk

SMALL = .6  # of its size: what an icon starts at when it comes and ends at when it goes


class Shelf(Gtk.Box):
    """Constrain the whole bar: the launchers shrink first, and then the widgets."""
    def __init__(self, available):
        super().__init__(spacing=6)
        self.available = available
        self.strips = ()  # the lists that scroll: launchers and widgets
        self.wanted = self.held = 0  # its length, and the one it keeps until all have arrived
        self.before, self.stale = None, False  # places before a change that waits for its layout
        self.was = 0  # how long the bar was painted then
        self.away, self.fresh = {}, set()  # how far along the bar each one comes from; who is new
        self.leaving, self.ghosts = [], []  # who goes with this change; all who are on their way out
        self.travel = Tween(self, lambda _: self.get_toplevel().queue_draw(), lambda: True)
        self.connect('unmap', lambda *_: self.settle())

    @property
    def column(self):
        return self.get_orientation() == Gtk.Orientation.VERTICAL

    def movers(self):
        """(key, widget) of what glides: each launcher, each widget and the rest around them."""
        loose = [child for child in self.get_children() if not isinstance(child, Strip)]
        return [(getattr(child, 'group_key', child), child) for child in
                [tile for strip in self.strips for tile in strip.content.get_children()] + loose
                if child.get_visible()]

    def offset(self, key):
        """(x, y) between the place of something and where it is painted now."""
        away = round(self.away.get(key, 0) * self.travel.value)
        return (0, away) if self.column else (away, 0)

    def origin(self):
        """Where the window starts, along the bar and on the screen."""
        top = self.get_toplevel()
        return top.bounds[self.column] - top.margin

    def places(self):
        """Where everything is painted now, along the bar and on the screen."""
        top, found = self.get_toplevel(), {}
        for key, widget in self.movers():
            spot = widget.translate_coordinates(top, 0, 0)
            if spot:
                found[key] = self.origin() + spot[self.column] + self.offset(key)[self.column]
        return found

    def length(self):
        """Of the bar as it is painted now."""
        if not self.held:
            return self.get_allocated_height() if self.column else self.get_allocated_width()
        return self.wanted + (self.was - self.wanted) * self.travel.value

    def body(self):
        """The rectangle of the glass inside the shelf, which has more room on the way."""
        self.depart()  # The glass and its shadow are painted before all the rest.
        width, height = self.get_allocated_width(), self.get_allocated_height()
        inset = round(((height if self.column else width) - self.length()) / 2)
        return ((0, inset, width, height - 2*inset) if self.column
                else (inset, 0, width - 2*inset, height))

    def glide(self, before):
        """Something changed: go from those places to the ones of the next layout."""
        if self.before is None:  # Otherwise nothing was painted since the earlier change.
            self.was = self.length()
            self.held = self.get_allocated_height() if self.column else self.get_allocated_width()
            self.before = before
        self.travel.stop()
        self.stale = True
        self.get_toplevel().queue_draw()

    def part(self, tile, edge):
        """A launcher is going: it shrinks where it was while the others close the gap."""
        source, x, y, size = icon_box(tile.image, tile, edge)
        spot = tile.image.translate_coordinates(self.get_toplevel(), 0, 0)
        if spot and source:
            middle = [spot[0] + x + size/2, spot[1] + y + size/2]
            middle[self.column] += self.origin() + self.offset(tile.group_key)[self.column]
            self.leaving.append((source, middle, size, 1))

    def depart(self):
        """At the first frame of the new layout, everything is still where it was."""
        if self.before is None or self.stale:
            return
        self.ghosts = [(*ghost[:3], ghost[3] * self.travel.value) for ghost in self.ghosts]
        self.ghosts, self.leaving = self.ghosts + self.leaving, []
        before, self.before, self.travel.value = self.before, None, 0
        now = self.places()
        self.away = {key: before[key] - now[key] for key in now if key in before}
        self.fresh = {key for key in now if key not in before}
        if self.was != self.wanted or any(self.away.values()):
            self.travel.value = 1
            self.travel.to(0, TRAVEL, self.settle)
        else:
            self.settle()

    def settle(self):
        """All have arrived: give back the room a shorter bar does not need."""
        spare, self.held = self.held > self.wanted, 0
        self.before, self.leaving, self.ghosts = None, [], []
        if spare:
            self.queue_resize()

    def do_size_allocate(self, area):
        self.stale = False
        spare = max(0, (area.height if self.column else area.width) - self.wanted) // 2
        if not (self.held and spare):
            Gtk.Box.do_size_allocate(self, area)
            return
        inner = Gdk.Rectangle()
        inner.x, inner.y, inner.width, inner.height = area.x, area.y, area.width, area.height
        if self.column:
            inner.y, inner.height = area.y + spare, area.height - 2*spare
        else:
            inner.x, inner.width = area.x + spare, area.width - 2*spare
        Gtk.Box.do_size_allocate(self, inner)
        self.set_allocation(area)

    def do_draw(self, cr):
        self.depart()
        if not self.travel.value:
            return Gtk.Box.do_draw(self, cr)
        context, area = self.get_style_context(), self.get_allocation()
        Gtk.render_background(context, cr, 0, 0, area.width, area.height)
        Gtk.render_frame(context, cr, 0, 0, area.width, area.height)
        self.draw_ghosts(cr, area)
        for child in self.get_children():
            if child in self.strips:
                self.draw_strip(cr, child)
                continue
            cr.save()
            cr.translate(*self.offset(child))
            self.propagate_draw(child, cr)
            cr.restore()
        return False

    def draw_ghosts(self, cr, area):
        for source, middle, size, strength in self.ghosts:
            part = strength * self.travel.value
            x, y = middle[0] - area.x, middle[1] - area.y
            if self.column:
                y -= self.origin()
            else:
                x -= self.origin()
            small = size * (SMALL + (1 - SMALL) * part)
            cr.push_group()
            emblem(cr, source, x - small/2, y - small/2, small)
            cr.pop_group_to_source()
            cr.paint_with_alpha(part)

    def draw_strip(self, cr, strip):
        """Painted from here, or the scrolled window would clip those still outside their new
        room. A list that does scroll ends where it always does."""
        cr.save()
        if strip.overflows():
            x, y = strip.translate_coordinates(self, 0, 0)
            cr.rectangle(x, y, strip.get_allocated_width(), strip.get_allocated_height())
            cr.clip()
        for tile in strip.content.get_children():
            if not tile.get_visible():
                continue
            key = getattr(tile, 'group_key', tile)
            x, y = tile.translate_coordinates(self, 0, 0)
            dx, dy = self.offset(key)
            cr.save()
            cr.translate(x + dx, y + dy)
            if key in self.fresh and key is tile:  # A launcher has a way of its own to appear.
                cr.push_group()
                tile.draw(cr)
                cr.pop_group_to_source()
                cr.paint_with_alpha(1 - self.travel.value)
            else:
                tile.draw(cr)
            cr.restore()
        cr.restore()

    def do_get_preferred_width(self):
        return self.limited(*Gtk.Box.do_get_preferred_width(self))

    def limited(self, minimum, natural):
        self.wanted = max(minimum, min(natural, dock_width(self.available)))
        return minimum, max(self.wanted, self.held)

    def shortest(self, widget=None):
        """Least length along the bar: of a widget, or of everything on it."""
        return (widget.get_preferred_width() if widget else Gtk.Box.do_get_preferred_width(self))[0]

    def share(self, launchers, tray, kept):
        """Widgets keep their whole length unless the launchers are then left with less than kept.

        The button of the preferences is in neither, so it is always on the screen.
        """
        self.strips = launchers, tray
        launchers.keep(kept)
        tray.keep(0)
        fixed = self.shortest() - self.shortest(launchers)
        if not tray.get_visible():  # No widget yet: a player may still come.
            fixed += self.get_spacing()
        tray.keep(dock_width(self.available) - fixed - kept)


class Column(Shelf):
    """The same on a side edge: available is the height of the work area."""
    def __init__(self, available):
        super().__init__(available)
        self.set_orientation(Gtk.Orientation.VERTICAL)

    def do_get_preferred_width(self):
        return Gtk.Box.do_get_preferred_width(self)

    def do_get_preferred_height(self):
        return self.limited(*Gtk.Box.do_get_preferred_height(self))

    def do_get_preferred_height_for_width(self, width):
        return self.limited(*Gtk.Box.do_get_preferred_height_for_width(self, width))

    def shortest(self, widget=None):
        return (widget.get_preferred_height() if widget
                else Gtk.Box.do_get_preferred_height(self))[0]
