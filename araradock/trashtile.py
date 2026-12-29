"""Trash tile: empty or not, drop files on it, open or empty it."""
import threading
from .widgets import Gtk, Gdk, Gio, GLib, column, popup, styled
from .glass import glyph, trash_can
from .i18n import tr, trn
from .trashbin import Trash

SETTLE = 200  # ms: a large move or deletion is one recount, not thousands.


class TrashTile(Gtk.Button):
    def __init__(self, error, trash=None):
        super().__init__(valign=Gtk.Align.CENTER)
        styled(self, 'tile', 'trash')
        self.error = error
        self.trash = trash or Trash.of_user()
        self.alive = True
        self.count = self.ticket = self.pending = None
        self.monitor = self.target = self.dialog = self.pop = None
        self.image = glyph(lambda cr: trash_can(cr, bool(self.count)), 24)
        self.image.set_size_request(30, 30)
        self.add(self.image)
        self.present_count(0)
        self.connect('clicked', self.open)
        self.connect('button-press-event', self.pressed)
        self.connect('popup-menu', self.menu)
        # Copy only: with a move, the source could delete the file on its own afterwards.
        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.drag_dest_add_uri_targets()
        self.connect('drag-data-received', self.received)
        self.connect('destroy', self.closed)
        self.watch()
        self.recount()

    def background(self, work, done):
        """Run work off the interface thread; done is skipped if the tile is gone."""
        def deliver(result):
            if self.alive:
                done(result)
            return False

        threading.Thread(target=lambda: GLib.idle_add(deliver, work()), daemon=True).start()

    def watch(self):
        target = self.trash.watched()
        if self.target and target.equal(self.target):
            return
        self.unwatch()
        try:
            self.monitor = target.monitor_directory(Gio.FileMonitorFlags.NONE, None)
        except GLib.Error:
            return  # The state is still read on start and after our own actions.
        self.target = target
        self.monitor.connect('changed', self.changed)

    def unwatch(self):
        if self.monitor:
            self.monitor.cancel()
        self.monitor = self.target = None

    def changed(self, *_):
        if self.alive and self.pending is None:
            self.pending = GLib.timeout_add(SETTLE, self.settled)

    def settled(self):
        self.pending = None
        self.watch()  # The trash may have just been created.
        self.recount()
        return False

    def recount(self):
        ticket = self.ticket = object()

        def done(count):
            if ticket is self.ticket:
                self.present_count(count)

        self.background(self.trash.count, done)

    def present_count(self, count):
        if count == self.count and self.get_tooltip_text():
            return
        if bool(count) != bool(self.count):
            self.image.queue_draw()
        self.count = count
        text = (tr('Lixeira indisponível') if count is None else tr('Lixeira vazia') if not count
                else trn('Lixeira: {count} item', 'Lixeira: {count} itens', count)
                .format(count=count))
        self.set_tooltip_text(text)
        self.get_accessible().set_name(text)

    def open(self, *_):
        uri = self.trash.root.get_uri()
        try:
            Gio.AppInfo.launch_default_for_uri(
                uri, self.get_display().get_app_launch_context())
        except GLib.Error as error:
            self.error(tr('Não foi possível abrir a lixeira: {problem}')
                       .format(problem=error.message))

    def pressed(self, widget, event):
        if event.button != 3:
            return False
        self.menu()
        return True

    def menu(self, *_):
        """A panel and not a GtkMenu, so a hiding dock stays while it is open."""
        if self.pop:
            self.pop.destroy()
            return True
        box = column(4)
        for title, action, usable in ((tr('Abrir a lixeira'), self.open, True),
                                      (tr('Esvaziar a lixeira…'), self.confirm_empty,
                                       bool(self.count))):
            item = styled(Gtk.Button(label=title, sensitive=usable), 'action')
            item.connect('clicked', lambda _, run=action: (self.pop.destroy(), run()))
            box.add(item)
        self.pop = popup(self, box)
        self.pop.connect('destroy', lambda *_: setattr(self, 'pop', None))
        return True

    def confirm_empty(self, *_):
        if self.dialog:
            self.dialog.present()
            return
        self.dialog = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True,
                                        message_type=Gtk.MessageType.WARNING,
                                        text=tr('Esvaziar a lixeira?'))
        self.dialog.format_secondary_text(
            tr('Todos os itens da lixeira serão apagados para sempre. Não é possível desfazer.'))
        self.dialog.add_button(tr('Cancelar'), Gtk.ResponseType.CANCEL)
        styled(self.dialog.add_button(tr('Esvaziar'), Gtk.ResponseType.ACCEPT),
               'destructive-action')
        self.dialog.set_default_response(Gtk.ResponseType.CANCEL)
        self.dialog.connect('response', self.answered)
        self.dialog.show()

    def answered(self, dialog, response):
        dialog.destroy()
        self.dialog = None
        if response == Gtk.ResponseType.ACCEPT:  # Closing or Escape is not a yes.
            self.background(self.trash.empty, self.finished)

    def received(self, widget, context, x, y, data, info, timestamp):
        # Our own launchers may offer their desktop files: dragging one here must not trash it.
        if Gtk.drag_get_source_widget(context) is None:
            self.drop(data.get_uris())

    def drop(self, uris):
        if uris:
            self.background(lambda: self.trash.add(uris), self.finished)

    def finished(self, errors):
        self.watch()
        self.recount()
        if errors:
            shown = errors[:3] + (['…'] if len(errors) > 3 else [])
            self.error('\n'.join(shown))

    def closed(self, *_):
        self.alive = False
        self.unwatch()
        if self.pending is not None:
            GLib.source_remove(self.pending)
            self.pending = None
        for window in (self.dialog, self.pop):
            if window:
                window.destroy()
        self.dialog = self.pop = None
