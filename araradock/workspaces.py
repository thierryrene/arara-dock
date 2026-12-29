"""Workspace switcher: a numbered cell per workspace, driven by Wnck signals only."""
from .widgets import Gtk, Gdk, styled
from .apps import Wnck


class Workspaces(Gtk.Box):
    def __init__(self, screen=None, narrow=False):
        super().__init__(valign=Gtk.Align.CENTER)
        self.narrow = narrow
        styled(self, 'workspaces')
        self.screen = screen or Wnck.Screen.get_default()
        self.screen.force_update()
        self.grid = Gtk.Grid(row_spacing=2, column_spacing=2)
        self.area = Gtk.EventBox(visible_window=False, halign=Gtk.Align.CENTER,
                                 valign=Gtk.Align.CENTER)
        self.area.add_events(Gdk.EventMask.SCROLL_MASK)
        self.area.add(self.grid)
        self.area.connect('scroll-event', self.scrolled)
        self.pack_start(self.area, True, True, 0)
        self.cells = []
        self.handlers = [self.screen.connect('workspace-created', self.reload),
                         self.screen.connect('workspace-destroyed', self.reload),
                         self.screen.connect('active-workspace-changed', self.mark)]
        self.connect('destroy', self.closed)
        self.reload()

    def reload(self, *_):
        for cell in self.cells:
            cell.destroy()
        self.cells = []
        spaces = self.screen.get_workspaces()
        rows = 2 if len(spaces) > 2 else 1  # Two rows keep the tile narrow and in the band.
        columns = -(-len(spaces) // rows)
        if self.narrow:  # Two columns at most on a side edge, and as many rows as it takes.
            columns = rows
        for index, space in enumerate(spaces):
            cell = styled(Gtk.Button(label=str(index + 1), tooltip_text=space.get_name()), 'space')
            cell.connect('clicked', lambda _, target=space: self.activate(target))
            cell.add_events(Gdk.EventMask.SCROLL_MASK)
            self.grid.attach(cell, index % columns, index // columns, 1, 1)
            self.cells.append(cell)
        self.grid.show_all()
        self.mark()

    def current(self):
        active = self.screen.get_active_workspace()
        return None if active is None else active.get_number()

    def mark(self, *_):
        current = self.current()
        for index, cell in enumerate(self.cells):
            context = cell.get_style_context()
            (context.add_class if index == current else context.remove_class)('current')

    def activate(self, space):
        space.activate(Gtk.get_current_event_time())

    def scrolled(self, widget, event):
        step = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.LEFT: -1,
                Gdk.ScrollDirection.DOWN: 1, Gdk.ScrollDirection.RIGHT: 1}.get(event.direction)
        current, spaces = self.current(), self.screen.get_workspaces()
        if step is None or current is None or not 0 <= current + step < len(spaces):
            return False
        self.activate(spaces[current + step])
        return True

    def closed(self, *_):
        for handler in self.handlers:
            self.screen.disconnect(handler)
        self.handlers = []
