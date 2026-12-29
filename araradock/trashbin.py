"""The user's trash: how much is in it, moving files there and emptying it."""
import os
import shutil
from pathlib import Path
from gi.repository import Gio, GLib

from .folders import brief
from .i18n import tr

NOFOLLOW = Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS


class Trash:
    def __init__(self, root):
        """root is a Gio.File whose children are the trashed items: trash:/// or a files folder."""
        self.root = root
        self.virtual = root.get_uri_scheme() == 'trash'

    @classmethod
    def of_user(cls):
        """trash:/// also covers other volumes; without GVfs only the home trash exists."""
        if 'trash' in Gio.Vfs.get_default().get_supported_uri_schemes():
            return cls(Gio.File.new_for_uri('trash:///'))
        return cls(Gio.File.new_for_path(
            os.path.join(GLib.get_user_data_dir(), 'Trash', 'files')))

    def names(self):
        return [info.get_name()
                for info in self.root.enumerate_children('standard::name', NOFOLLOW, None)]

    def count(self):
        """Items in the trash; 0 for a trash never used, None if it cannot be read."""
        try:
            if self.virtual:
                info = self.root.query_info('trash::item-count', NOFOLLOW, None)
                return info.get_attribute_uint32('trash::item-count')
            return len(self.names())
        except GLib.Error as error:
            missing = error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.NOT_FOUND)
            return 0 if missing else None

    def add(self, uris):
        """Move local files to the trash; returns what could not be moved, as messages."""
        errors = []
        home = Path.home()
        for uri in uris:
            source = Gio.File.new_for_uri(uri)
            path = source.get_path() if source.has_uri_scheme('file') else None
            if path is None:
                errors.append(tr('{name}: não é um arquivo deste computador')
                              .format(name=brief(uri)))
            elif Path(path) == home or Path(path) in home.parents:
                errors.append(tr('{name}: a pasta pessoal não vai para a lixeira')
                              .format(name=brief(path)))
            else:
                try:
                    source.trash(None)
                except GLib.Error as error:
                    errors.append(f'{brief(path)}: {error.message}')
        return errors

    def empty(self):
        """Delete for good everything in the trash. Call only after the user confirmed."""
        try:
            names = self.names()
        except GLib.Error as error:
            return [] if error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.NOT_FOUND) \
                else [error.message]
        if self.virtual:  # GVfs removes a top level item with everything inside it.
            errors = []
            for name in names:
                try:
                    self.root.get_child(name).delete(None)
                except GLib.Error as error:
                    errors.append(f'{brief(name)}: {error.message}')
            return errors
        files = Path(self.root.get_path())
        info = files.parent / 'info'
        # A linked trash folder would make this delete somewhere else.
        if any(path.is_symlink() for path in (files.parent, files, info)):
            return [tr('A pasta da lixeira é um link; esvazie pelo gerenciador de arquivos.')]
        errors = []
        for name in names:
            item = files / name
            try:
                if item.is_dir() and not item.is_symlink():
                    shutil.rmtree(str(item))  # Never follows links.
                else:
                    item.unlink()
                record = info / (name + '.trashinfo')
                if record.exists():
                    record.unlink()
            except OSError as error:
                errors.append(f'{brief(name)}: {error.strerror}')
        return errors

    def watched(self):
        """What to monitor: the trash, or the nearest folder that exists while it does not.

        GIO would poll for a missing folder, so wait for it from its closest ancestor.
        """
        target = self.root
        while not self.virtual and not target.query_exists(None) and target.get_parent():
            target = target.get_parent()
        return target
