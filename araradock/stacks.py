"""Pinned folders: a tile on the bar, a panel listing it, and their list in the preferences."""
import os

from .widgets import Gtk, Gdk, Gio, GLib, Panel, button, column, line, styled
from .clipboard import fit
from .core import MAX_FOLDERS, is_folder
from .folders import folder_name, list_folder, readable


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
        self.back = button('go-previous', 'Voltar', self.leave_folder)
        self.back.set_no_show_all(True)
        head.add(self.back)
        self.title = line('', 'heading', 22)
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
        self.open_folder = styled(Gtk.Button(label='Abrir pasta'), 'tile')
        self.open_folder.connect('clicked', lambda *_: self.launch(self.trail[-1]))
        box.add(self.open_folder)
        self.tallest = max(160, min(420, anchor.get_toplevel().workarea().height - 240))
        super().__init__(anchor, box)
        self.render()

    def render(self):
        for row in self.listing.get_children():
            row.destroy()
        path = self.trail[-1]
        found = list_folder(path)
        self.title.set_text(folder_name(path))
        self.title.set_tooltip_text(readable(path))
        self.back.set_visible(len(self.trail) > 1)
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
            note = 'Pasta muito grande: mostrando parte dela.'
        elif not note and not found.items:
            note = 'Pasta vazia.'
        elif not note and found.total > len(found.items):
            note = 'Mais %d itens na pasta.' % (found.total - len(found.items))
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
        name = folder_name(path)
        # A themed icon, so showing the tile does not touch the folder.
        super().__init__(image=picture(Gio.ThemedIcon.new('folder'), size), tooltip_text=name)
        styled(self, 'tile')
        self.set_valign(Gtk.Align.CENTER)
        self.get_accessible().set_name('Pasta ' + name)
        self.path, self.error, self.pop = path, error, None
        self.connect('clicked', self.expand)

    def expand(self, *_):
        if self.pop:
            self.pop.destroy()
            return
        self.pop = StackPanel(self, self.path, self.error)
        self.pop.connect('destroy', lambda *_: setattr(self, 'pop', None))


class Stacks(Gtk.Box):
    def __init__(self, paths, size, error):
        super().__init__(spacing=3, valign=Gtk.Align.CENTER)
        for path in paths:
            self.add(FolderTile(path, size, error))


class FolderList(Gtk.Box):
    """The draft of the pinned folders in the preferences."""
    def __init__(self, paths, changed):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.changed = changed
        head = Gtk.Box(spacing=8)
        self.title = line('', 'minor')
        head.pack_start(self.title, True, True, 0)
        self.pin_button = styled(Gtk.Button(label='Fixar pasta…'), 'secondary')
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
            for symbol, tip, step in [('go-up', 'Subir', -1), ('go-down', 'Descer', 1),
                                      ('list-remove', 'Desafixar', 0)]:
                btn = button(symbol, tip + ' ' + name,
                             lambda _, ix=index, offset=step: self.move(ix, offset))
                btn.set_sensitive(0 <= index + step < len(self.paths))
                row.add(btn)
            self.rows.add(row)
        self.rows.show_all()
        self.title.set_text('Pastas no dock · %d de %d' % (len(self.paths), MAX_FOLDERS))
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
        dialog = Gtk.FileChooserDialog(title='Fixar pasta', transient_for=self.get_toplevel(),
                                       action=Gtk.FileChooserAction.SELECT_FOLDER, modal=True)
        dialog.add_buttons('Cancelar', Gtk.ResponseType.CANCEL, 'Fixar', Gtk.ResponseType.ACCEPT)
        dialog.connect('response', self.chosen)
        dialog.show()

    def chosen(self, dialog, response):
        if response == Gtk.ResponseType.ACCEPT:
            self.pin(dialog.get_filename())
        dialog.destroy()
