"""Pinned folders: a tile on the bar, a panel listing it, and their list in the preferences."""
import os

from . import background
from .widgets import Gtk, Gdk, Gio, GLib, Panel, button, column, line, styled
from .clipboard import fit
from .core import MAX_FOLDERS, is_folder
from .edges import upright
from .folders import Listing, dropped_folders, folder_name, list_folder, readable
from .i18n import tr, trn
from .pins import following, insert, move

FOLDER_TARGET = 'application/x-arara-folder'


def pin_dropped(uris, pin):
    """pin(the folders among dropped items); also True while the disk has not answered yet."""
    answers = []
    done = background.run(lambda: dropped_folders(uris), lambda paths: answers.append(pin(paths)))
    return answers[0] if done else True


def open_path(path):
    """Open with the default application. Nothing is ever executed by Arara itself."""
    Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(path).get_uri(),
                                       Gdk.Display.get_default().get_app_launch_context())


def file_icon(item):
    """Guessed from the name alone: the files are not read."""
    if item.folder:
        return Gio.ThemedIcon.new('folder')
    return Gio.content_type_get_icon(Gio.content_type_guess(readable(item.name), None)[0])


def picture(gicon, size):
    image = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.LARGE_TOOLBAR)
    image.set_pixel_size(size)
    return image


class StackPanel(Panel):
    """The folder is read when this opens and on entering one; nothing watches it."""
    def __init__(self, anchor, path, error):
        self.trail = [path]  # the pinned folder and the ones entered from it
        self.error = error
        box = column(8)
        box.set_size_request(320, -1)
        head = Gtk.Box(spacing=8)
        self.back = button('go-previous', tr('Voltar'), self.leave_folder)
        self.back.set_no_show_all(True)
        head.add(self.back)
        # It takes whatever the width of the panel leaves: a small natural width keeps the panel
        # from growing when the back button appears beside a long name.
        self.title = line('', 'heading', 12)
        head.pack_start(self.title, True, True, 0)
        box.add(head)
        self.listing = styled(Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE), 'results')
        self.listing.connect('row-activated', self.activate_row)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.add(self.listing)
        box.add(self.scroll)
        self.note = line('', 'minor')
        self.note.set_no_show_all(True)
        box.add(self.note)
        self.open_folder = styled(Gtk.Button(label=tr('Abrir pasta')), 'tile')
        self.open_folder.connect('clicked', lambda *_: self.launch(self.trail[-1]))
        box.add(self.open_folder)
        self.tallest = max(160, min(420, anchor.get_toplevel().workarea().height - 240))
        super().__init__(anchor, box)
        self.connect('destroy', self.forget)
        self.render()

    def forget(self, *_):
        self.ticket = None

    def render(self):
        path = self.trail[-1]
        self.title.set_text(folder_name(path))
        self.title.set_tooltip_text(readable(path))
        self.back.set_visible(len(self.trail) > 1)
        ticket = self.ticket = object()

        def show(found):
            if ticket is self.ticket:  # Neither closed nor in another folder by now.
                self.show_listing(found)

        if not background.run(lambda: list_folder(path), show):
            self.show_listing(Listing(error=tr('Lendo a pasta…')))

    def show_listing(self, found):
        for row in self.listing.get_children():
            row.destroy()
        for item in found.items:
            row = Gtk.ListBoxRow()
            row.item = item
            name = readable(item.name)
            content = styled(Gtk.Box(spacing=9), 'choice')
            content.add(picture(file_icon(item), 22))
            content.add(line(name, 'normal', 34))
            row.add(content)
            row.set_tooltip_text(name)
            row.get_accessible().set_name(name)
            self.listing.add(row)
        self.listing.show_all()
        note = found.error
        if not note and found.partial:
            note = tr('Pasta muito grande: mostrando parte dela.')
        elif not note and not found.items:
            note = tr('Pasta vazia.')
        elif not note and found.total > len(found.items):
            more = found.total - len(found.items)
            note = trn('Mais {count} item na pasta.', 'Mais {count} itens na pasta.', more)
            note = note.format(count=more)
        self.note.set_text(note or '')
        self.note.set_visible(bool(note))
        self.scroll.set_visible(bool(found.items))
        fit(self.scroll, self.listing, self.tallest)
        self.scroll.get_vadjustment().set_value(0)
        (self.listing.get_row_at_index(0) or self.open_folder).grab_focus()

    def activate_row(self, listing, row):
        if row.item.folder:
            self.trail.append(row.item.path)
            self.render()
        else:
            self.launch(row.item.path)

    def leave_folder(self, *_):
        if len(self.trail) > 1:
            self.trail.pop()
            self.render()

    def launch(self, path):
        error = self.error
        self.destroy()
        try:
            open_path(path)
        except GLib.Error as exc:
            error(exc.message)

    def key(self, widget, event):
        if event.keyval in (Gdk.KEY_BackSpace, Gdk.KEY_Left) and len(self.trail) > 1:
            self.leave_folder()
            return True
        return super().key(widget, event)


class FolderTile(Gtk.Button):
    def __init__(self, path, size, error):
        # A themed icon, so showing the tile does not touch the folder.
        super().__init__(image=picture(Gio.ThemedIcon.new('folder'), size),
                         tooltip_text=readable(path))
        styled(self, 'tile')
        self.set_valign(Gtk.Align.CENTER)
        self.path, self.error, self.pop = path, error, None
        self.connect('clicked', self.expand)

    def introduce(self, shared):
        """Its name for a screen reader, with the place when another tile has the same one."""
        text = tr('Pasta {name} em {place}') if shared else tr('Pasta {name}')
        self.get_accessible().set_name(text.format(
            name=folder_name(self.path), place=readable(os.path.dirname(self.path.rstrip('/')))))

    def expand(self, *_):
        if self.pop:
            self.pop.destroy()
            return
        self.pop = StackPanel(self, self.path, self.error)
        self.pop.connect('destroy', lambda *_: setattr(self, 'pop', None))


class Stacks(Gtk.Box):
    """The pinned folders, hidden without any.

    Changes are reconciled in place: a rebuild would destroy the tile being dragged.
    """
    def __init__(self, prefs, error, save):
        super().__init__(spacing=3, valign=Gtk.Align.CENTER)
        self.set_no_show_all(True)  # An empty one must not leave a gap on the bar.
        self.column = upright(prefs['edge'])
        if self.column:
            self.set_orientation(Gtk.Orientation.VERTICAL)
        self.size, self.locked = prefs['size'], prefs['locked']
        self.error, self.save = error, save
        self.dragging = False
        self.render(prefs['folders'])

    def render(self, paths):
        self.paths = list(paths)
        tiles = {tile.path: tile for tile in self.get_children()}
        for index, path in enumerate(self.paths):
            tile = tiles.pop(path, None) or self.tile(path)
            self.reorder_child(tile, index)
        for tile in tiles.values():
            tile.destroy()
        names = [folder_name(path) for path in self.paths]
        for tile in self.get_children():
            tile.introduce(names.count(folder_name(tile.path)) > 1)
        self.set_visible(bool(self.paths))

    def tile(self, path):
        tile = FolderTile(path, self.size, self.error)
        if not self.locked:
            self.accept_drags(tile)
        self.add(tile)
        tile.show_all()
        return tile

    def accept_drags(self, tile):
        own = Gtk.TargetEntry.new(FOLDER_TARGET, Gtk.TargetFlags.SAME_APP, 0)
        tile.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, [own], Gdk.DragAction.COPY)
        tile.connect('drag-begin', self.start_drag)
        tile.connect('drag-end', self.end_drag)
        tile.connect('drag-data-get', lambda widget, context, data, *_: data.set(
            data.get_target(), 8, widget.path.encode()))
        # Never a move: after one, a file manager would delete the folder that was only pinned.
        tile.drag_dest_set(Gtk.DestDefaults.ALL, [own, Gtk.TargetEntry.new('text/uri-list', 0, 1)],
                           Gdk.DragAction.COPY | Gdk.DragAction.LINK)
        tile.connect('drag-data-received', self.received)

    def start_drag(self, tile, context):
        self.dragging = True
        if tile.pop:
            tile.pop.destroy()

    def end_drag(self, *_):
        self.dragging = False

    def received(self, tile, context, x, y, data, info, timestamp):
        if info == 0:
            self.change(move(self.paths, data.get_data().decode('utf8', 'replace'), tile.path))
        else:
            path, after = tile.path, (y > tile.get_allocated_height() / 2 if self.column
                                      else x > tile.get_allocated_width() / 2)
            pin_dropped(data.get_uris(), lambda paths: self.get_parent() is not None and self.pin(
                paths, following(self.paths, path) if after else path))

    def pin(self, paths, before=None):
        """Add folders in front of the one named, or at the end; False if nothing changed."""
        paths = [path for path in paths if path not in self.paths]
        if self.locked or not paths:
            return False
        if len(self.paths) + len(paths) > MAX_FOLDERS:
            self.error(tr('Cabem até {count} pastas no dock.').format(count=MAX_FOLDERS))
            return False
        return self.change(insert(self.paths, paths, before))

    def change(self, paths):
        if paths == self.paths or not self.save(paths):
            return False
        self.render(paths)
        return True


class FolderList(Gtk.Box):
    """The draft of the pinned folders in the preferences."""
    def __init__(self, paths, changed):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.changed = changed
        head = Gtk.Box(spacing=8)
        self.title = line('', 'minor')
        head.pack_start(self.title, True, True, 0)
        self.pin_button = styled(Gtk.Button(label=tr('Fixar pasta…')), 'secondary')
        self.pin_button.connect('clicked', self.choose)
        head.add(self.pin_button)
        self.add(head)
        self.rows = column()
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(108)
        scroll.add(self.rows)
        self.add(scroll)
        self.paths = list(paths)
        self.render()

    def reset(self, paths):
        self.paths = list(paths)
        self.render()

    def render(self):
        for row in self.rows.get_children():
            row.destroy()
        for index, path in enumerate(self.paths):
            row = styled(Gtk.Box(spacing=8), 'app-row')
            row.add(picture(Gio.ThemedIcon.new('folder'), 26))
            name = folder_name(path)
            label = line(name, width=30)
            label.set_tooltip_text(readable(path))
            row.pack_start(label, True, True, 0)
            for symbol, tip, step in [('go-up', tr('Subir {name}'), -1),
                                      ('go-down', tr('Descer {name}'), 1),
                                      ('list-remove', tr('Desafixar {name}'), 0)]:
                btn = button(symbol, tip.format(name=name),
                             lambda _, ix=index, offset=step: self.move(ix, offset))
                btn.set_sensitive(0 <= index + step < len(self.paths))
                row.add(btn)
            self.rows.add(row)
        self.rows.show_all()
        self.title.set_text(tr('Pastas no dock · {count} de {limit}').format(
            count=len(self.paths), limit=MAX_FOLDERS))
        self.pin_button.set_sensitive(len(self.paths) < MAX_FOLDERS)

    def move(self, index, step):
        path = self.paths.pop(index)
        if step:
            self.paths.insert(index + step, path)
        self.render()
        self.changed()

    def pin(self, path):
        path = os.path.normpath(path) if path else path
        if not is_folder(path) or path in self.paths or len(self.paths) >= MAX_FOLDERS:
            return False
        self.paths.append(path)
        self.render()
        self.changed()
        return True

    def choose(self, *_):
        dialog = Gtk.FileChooserDialog(title=tr('Fixar pasta'), transient_for=self.get_toplevel(),
                                       action=Gtk.FileChooserAction.SELECT_FOLDER, modal=True)
        dialog.add_buttons(tr('Cancelar'), Gtk.ResponseType.CANCEL,
                           tr('Fixar'), Gtk.ResponseType.ACCEPT)
        dialog.connect('response', self.chosen)
        dialog.show()

    def chosen(self, dialog, response):
        if response == Gtk.ResponseType.ACCEPT:
            self.pin(dialog.get_filename())
        dialog.destroy()
