"""Puts the enabled widgets on the shelf, in the chosen order."""
from .widgets import Gtk
from .registry import BY_KEY


def separator():
    line = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
    line.set_no_show_all(True)  # Shown by separate(), only between visible groups.
    return line


def populate(dock, shelf):
    """{key: widget} of what is enabled; a widget that is off is not even constructed."""
    widgets, slots = {}, []
    for key in dock.prefs['widget_order']:
        widget = BY_KEY[key].factory(dock) if dock.prefs[key] else None
        if widget is None:
            continue
        line = separator()
        shelf.add(line)
        shelf.add(widget)
        widgets[key] = widget
        slots.append((line, widget, BY_KEY[key].group))

    def separate(*_):
        previous = 'media'  # Folders and media sit with the applications, unseparated.
        for line, widget, group in slots:
            shown = widget.get_visible()
            line.set_visible(shown and group != previous)
            if shown:
                previous = group

    for _, widget, _ in slots:
        widget.connect('notify::visible', separate)  # No player, battery or folder hides one.
    separate()
    return widgets
