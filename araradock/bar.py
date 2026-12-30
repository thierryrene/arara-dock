"""Puts the enabled widgets on the shelf, in the chosen order."""
from .edges import upright
from .icons import IconButton
from .widgets import Gdk, Gtk, styled
from .registry import BY_KEY

NOTCH = 60  # logical pixels a notch of the wheel moves the widgets


class Strip(Gtk.ScrolledWindow):
    """Part of the bar that may be shorter than what it holds, and then scrolls along the bar.

    limit is the length it does not give up while it has that much to show.
    """
    def __init__(self, content, column=False):
        policies = Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER
        across, down = policies[::-1] if column else policies
        super().__init__(hscrollbar_policy=across, vscrollbar_policy=down)
        self.column = column
        if column:
            self.set_propagate_natural_height(True)
        else:
            self.set_propagate_natural_width(True)
        self.set_overlay_scrolling(True)
        self.limit, self.content = 0, content
        self.add(content)

    def do_get_preferred_width(self):
        minimum, natural = Gtk.ScrolledWindow.do_get_preferred_width(self)
        return (minimum if self.column else min(natural, self.limit)), natural

    def do_get_preferred_height(self):
        minimum, natural = Gtk.ScrolledWindow.do_get_preferred_height(self)
        return (min(natural, self.limit) if self.column else minimum), natural

    def keep(self, limit):
        self.limit = max(0, limit)
        self.queue_resize()

    def position(self):
        return self.get_vadjustment() if self.column else self.get_hadjustment()

    def overflows(self):
        place = self.position()
        return place.get_upper() > place.get_page_size()

    def turn(self, _, event):
        """An ordinary wheel only turns up and down.

        In a column sideways counts as well: over the launchers it is what does not switch windows.
        """
        step = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(event.direction, 0)
        if self.column and not step:
            step = {Gdk.ScrollDirection.LEFT: -1, Gdk.ScrollDirection.RIGHT: 1}.get(
                event.direction, 0)
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            step = event.delta_y
        if not step or not self.overflows():
            return False
        place = self.position()
        place.set_value(place.get_value() + step * NOTCH)
        return True


def rule(column):
    """A line across the bar, whichever way the bar goes."""
    return Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL if column
                         else Gtk.Orientation.VERTICAL)


def separator(column):
    line = rule(column)
    line.set_no_show_all(True)  # Shown by separate(), only between visible groups.
    return line


def populate(dock, row, strip):
    """{key: widget} of what is enabled; a widget that is off is not even constructed.

    They go into row, inside a strip that is hidden while there is nothing in it to see.
    """
    widgets, slots = {}, []
    column = upright(dock.prefs['edge'])
    for key in dock.prefs['widget_order']:
        widget = BY_KEY[key].factory(dock) if dock.prefs[key] else None
        if widget is None:
            continue
        # An icon is as a launcher: across the whole bar, and with nothing behind it in a theme
        # without a bar. So are the folders, except that they keep to the middle.
        if not isinstance(widget, IconButton):
            styled(widget, 'stacks' if key == 'stacks' else 'plate')
            if column:  # As narrow as it needs, in the middle of the column.
                widget.set_halign(Gtk.Align.CENTER)
        if key == 'appgrid' and dock.prefs['appgrid_place'] == 'start':
            # Before the launchers, where opening an application does not move it.
            dock.shelf.add(widget)
            dock.shelf.reorder_child(widget, 0)
            widgets[key] = widget
            continue
        line = separator(column)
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
