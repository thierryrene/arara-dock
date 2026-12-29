"""The order of the enabled widgets, edited in the preferences."""
from .i18n import tr
from .widgets import Gtk, button, column, line, styled
from .registry import BY_KEY


class OrderList(Gtk.Box):
    def __init__(self, order, enabled, changed):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        styled(self, 'sheet')
        self.order, self.enabled, self.changed = list(order), enabled, changed
        self.add(line(tr('Ordem na barra'), 'main'))
        self.rows = column()
        self.add(self.rows)
        self.refresh()

    def shown(self):
        return [key for key in self.order if self.enabled(key)]

    def refresh(self, *_):
        for child in self.rows.get_children():
            child.destroy()
        keys = self.shown()
        for index, key in enumerate(keys):
            row = styled(Gtk.Box(spacing=8), 'app-row')
            title = tr(BY_KEY[key].title)
            row.pack_start(line(title), True, True, 0)
            for symbol, tip, step in (('go-up', tr('Subir {name}'), -1),
                                      ('go-down', tr('Descer {name}'), 1)):
                btn = button(symbol, tip.format(name=title),
                             lambda _, k=key, offset=step: self.move(k, offset))
                btn.set_sensitive(0 <= index + step < len(keys))
                row.add(btn)
            self.rows.add(row)
        self.rows.show_all()

    def move(self, key, step):
        """Trade places with the neighbour on the bar; widgets that are off stay put."""
        keys = self.shown()
        other = keys[keys.index(key) + step]
        a, b = self.order.index(key), self.order.index(other)
        self.order[a], self.order[b] = other, key
        self.refresh()
        self.changed()

    def reset(self, order):
        self.order = list(order)
        self.refresh()
