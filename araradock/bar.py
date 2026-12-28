"""Puts the enabled widgets on the shelf, in the chosen order."""
from .widgets import Gdk, Gtk
from .registry import BY_KEY

NOTCH = 60  # logical pixels a notch of the wheel moves the widgets


class Strip(Gtk.ScrolledWindow):
    """Part of the bar that may be narrower than what it holds, and then scrolls sideways.

    limit is the width it does not give up while it has that much to show.
    """
    def __init__(self, content):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC,
                         vscrollbar_policy=Gtk.PolicyType.NEVER)
        self.set_propagate_natural_width(True)
        self.set_overlay_scrolling(True)
        self.limit = 0
        self.add(content)

    def do_get_preferred_width(self):
        natural = Gtk.ScrolledWindow.do_get_preferred_width(self)[1]
        return min(natural, self.limit), natural

    def keep(self, limit):
        self.limit = max(0, limit)
        self.queue_resize()

    def turn(self, _, event):
        """An ordinary wheel only turns up and down."""
        step = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(event.direction, 0)
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            step = event.delta_y
        place = self.get_hadjustment()
        if not step or place.get_upper() <= place.get_page_size():
            return False
        place.set_value(place.get_value() + step * NOTCH)
        return True


def separator():
    line = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
    line.set_no_show_all(True)  # Shown by separate(), only between visible groups.
    return line


def populate(dock, row, strip):
    """{key: widget} of what is enabled; a widget that is off is not even constructed.

    They go into row, inside a strip that is hidden while there is nothing in it to see.
    """
    widgets, slots = {}, []
    for key in dock.prefs['widget_order']:
        widget = BY_KEY[key].factory(dock) if dock.prefs[key] else None
        if widget is None:
            continue
        line = separator()
        row.add(line)
        row.add(widget)
        widgets[key] = widget
        slots.append((line, widget, BY_KEY[key].group))

    def separate(*_):
        previous = 'media'  # Folders and media sit with the applications, unseparated.
        for line, widget, group in slots:
            shown = widget.get_visible()
            line.set_visible(shown and group != previous)
            if shown:
                previous = group
        strip.set_visible(any(widget.get_visible() for _, widget, _ in slots))

    for _, widget, _ in slots:
        widget.connect('notify::visible', separate)  # No player, battery or folder hides one.
    strip.set_no_show_all(True)
    strip.get_child().show_all()
    separate()
    return widgets
