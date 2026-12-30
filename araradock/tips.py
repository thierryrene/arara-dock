"""Tooltips of the bar open clear of it, towards the middle of the screen, as the panels do.

GTK places every tooltip below its widget and offers no choice. In a column that is over the next
one; along the bottom, over the icon itself and past the end of the screen. Nothing here runs until
a tooltip is asked for, and all of it is GTK's own window.
"""
from gi.repository import GObject
from .edges import beside
from .widgets import Gtk

GAP = 6  # from the bar to a tooltip


class Tips:
    def __init__(self, dock):
        self.dock = dock
        self.widget = None  # on the bar, the one asked for a tooltip last
        self.window = self.placed = None
        self.hook = GObject.add_emission_hook(Gtk.Widget, 'query-tooltip', self.asked)

    def asked(self, widget, x, y, keyboard, tooltip):
        """Before every tooltip of the process, those of panels and preferences included."""
        self.widget = widget if widget.get_toplevel() is self.dock else None
        if self.widget and not (self.window and self.window.get_realized()):
            self.watch()
        return True

    def watch(self):
        """The window exists by the time a tooltip is asked for. GTK replaces it now and then."""
        self.window = next((window for window in Gtk.Window.list_toplevels()
                            if type(window).__name__ == 'GtkTooltipWindow'), None)
        if self.window:
            self.window.realize()
            surface = self.window.get_window()
            self.placed = surface, surface.connect('moved-to-rect', self.correct)

    def correct(self, surface, *_):
        """GTK has just put the tooltip where it wants it, and shows it next."""
        spot = self.widget and self.widget.translate_coordinates(self.dock, 0, 0)
        if not spot:
            return
        bar, area = self.dock.bounds, self.dock.workarea()
        tile = (bar[0] - self.dock.margin + spot[0], bar[1] - self.dock.margin + spot[1],
                self.widget.get_allocated_width(), self.widget.get_allocated_height())
        size = self.window.get_preferred_size()[1]
        surface.move(*beside(self.dock.prefs['edge'], bar, tile, (size.width, size.height), GAP,
                             (area.x, area.y, area.width, area.height)))

    def close(self):
        GObject.remove_emission_hook(Gtk.Widget, 'query-tooltip', self.hook)
        if self.placed:
            surface, handler = self.placed
            if surface.handler_is_connected(handler):
                surface.disconnect(handler)
        self.window = self.placed = self.widget = None
