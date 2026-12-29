"""Clipboard history widget: it listens to owner changes and never polls.

GTK hands a text over only when all of it has arrived. An owner that says how long its text is
(the LENGTH target) is not asked for one too long to keep; from any other owner a very large
copy still passes through the memory of the dock once before it is dropped.
"""
import struct
from .widgets import Gtk, Gdk, Panel, column, icon, line, styled
from .history import MAX_BYTES, History, secret, shorten, wanted
from .i18n import tr

LONG = struct.calcsize('l')  # what a 32 bit item of a selection takes in memory
EXCERPT = 500  # characters of a text in the tooltip of its row


def announced_length(data):
    """The number a LENGTH reply carries, or None if there is none."""
    raw = data.get_data() if data.get_format() == 32 else None
    return struct.unpack_from('l', raw)[0] if raw and len(raw) >= LONG else None


class Watch:
    """The history and the only signal behind it. It exists only while the widget is on."""
    def __init__(self, clipboard=None):
        self.clipboard = clipboard or Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        self.history = History()
        self.listeners = []
        self.generation = 0
        self.handler = self.clipboard.connect('owner-change', self.changed)

    def changed(self, *_):
        self.generation += 1
        self.clipboard.request_targets(self.targets_ready, self.generation)

    def stale(self, generation):
        """Replies for an owner that is gone, or that arrive after the widget was turned off."""
        return self.handler is None or generation != self.generation

    def targets_ready(self, clipboard, atoms, *extra):
        generation = extra[-1]
        if self.stale(generation):
            return
        targets = [atom.name() for atom in atoms or ()]
        if not secret(targets) and not wanted(targets):
            return
        if 'LENGTH' in targets:
            clipboard.request_contents(Gdk.Atom.intern('LENGTH', False), self.length_ready,
                                       (generation, secret(targets)))
        else:
            self.request(generation, secret(targets))

    def length_ready(self, clipboard, data, asked):
        length = announced_length(data)
        if not self.stale(asked[0]) and (length is None or length <= MAX_BYTES):
            self.request(*asked)

    def request(self, generation, hidden):
        if hidden:
            self.clipboard.request_text(self.secret_ready)
        else:
            self.clipboard.request_text(self.text_ready, generation)

    def secret_ready(self, clipboard, text, *_):
        if self.handler is not None and self.history.refuse(text):
            self.notify()

    def text_ready(self, clipboard, text, generation):
        # The owner may have changed since its targets were checked: the new one may be secret.
        if not self.stale(generation) and self.history.add(text):
            self.notify()

    def notify(self):
        for listener in list(self.listeners):
            listener()

    def copy(self, text):
        self.clipboard.set_text(text, -1)

    def clear(self):
        self.history.clear()
        self.notify()

    def close(self):
        if self.handler is not None:
            self.clipboard.disconnect(self.handler)
            self.handler = None
        self.clear()
        self.listeners.clear()


def service(watch, enabled):
    """The watcher that should exist now, keeping the history of one that already does."""
    if enabled:
        return watch or Watch()
    if watch:
        watch.close()


def fit(scroll, content, tallest):
    """As tall as its rows, then scroll."""
    scroll.set_min_content_height(-1)
    scroll.set_min_content_height(min(tallest, content.get_preferred_height()[1]))


class HistoryPanel(Panel):
    def __init__(self, anchor, watch):
        self.watch = watch
        box = column(8)
        box.set_size_request(340, -1)
        box.add(line(tr('Área de transferência'), 'heading'))
        box.add(line(tr('Só na memória: some ao encerrar o Arara'), 'minor'))
        self.listing = styled(Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE), 'results')
        self.listing.connect('row-activated', self.choose)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.add(self.listing)
        box.add(self.scroll)
        self.empty = line(tr('Nada copiado desde que o histórico foi ligado.'), 'minor')
        self.empty.set_no_show_all(True)
        box.add(self.empty)
        self.clear = styled(Gtk.Button(label=tr('Limpar histórico')), 'tile')
        self.clear.connect('clicked', lambda *_: watch.clear())
        box.add(self.clear)
        self.tallest = max(160, min(420, anchor.get_toplevel().workarea().height - 260))
        super().__init__(anchor, box)
        self.render()
        watch.listeners.append(self.render)
        self.connect('destroy', self.unlisten)
        row = self.listing.get_row_at_index(0)
        if row:
            row.grab_focus()

    def unlisten(self, *_):
        if self.render in self.watch.listeners:
            self.watch.listeners.remove(self.render)

    def render(self):
        for row in self.listing.get_children():
            row.destroy()
        entries = self.watch.history.entries
        for text in entries:
            row = Gtk.ListBoxRow()
            row.text = text
            row.add(styled(line(shorten(text), 'normal', 42), 'choice'))
            # Two texts may differ only past the end of the row.
            row.set_tooltip_text(text.strip()[:EXCERPT])
            row.get_accessible().set_name(shorten(text))
            self.listing.add(row)
        self.listing.show_all()
        self.empty.set_visible(not entries)
        self.scroll.set_visible(bool(entries))
        self.clear.set_sensitive(bool(entries))
        fit(self.scroll, self.listing, self.tallest)

    def choose(self, listing, row):
        self.watch.copy(row.text)
        self.destroy()


class ClipboardTile(Gtk.Button):
    def __init__(self, watch):
        super().__init__(image=icon('edit-paste', 24), tooltip_text=tr('Área de transferência'))
        styled(self, 'tile')
        self.set_valign(Gtk.Align.CENTER)
        self.get_accessible().set_name(tr('Área de transferência'))
        self.watch, self.pop = watch, None
        self.connect('clicked', self.expand)

    def expand(self, *_):
        if self.pop:
            self.pop.destroy()
            return
        self.pop = HistoryPanel(self, self.watch)
        self.pop.connect('destroy', lambda *_: setattr(self, 'pop', None))
