"""The trash model on temporary folders. The real trash is never touched: files are only
moved to a trash by the component tests, inside their sandbox."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from gi.repository import Gio

from araradock.trashbin import Trash


class TrashModel(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.files, self.info = self.base / 'Trash' / 'files', self.base / 'Trash' / 'info'
        self.trash = Trash(Gio.File.new_for_path(str(self.files)))

    def fill(self):
        self.files.mkdir(parents=True)
        self.info.mkdir()
        outside = self.base / 'outside'
        outside.mkdir()
        (outside / 'keep').write_text('keep')
        (self.files / 'note').write_text('x')
        (self.files / '.hidden').write_text('x')
        (self.files / 'tree' / 'deep').mkdir(parents=True)
        (self.files / 'tree' / 'link').symlink_to(outside)
        (self.files / 'link').symlink_to(outside)
        (self.info / 'note.trashinfo').write_text('[Trash Info]')
        return outside

    def test_missing_folder_is_empty(self):
        self.assertEqual(self.trash.count(), 0)
        self.assertEqual(self.trash.empty(), [])
        self.assertEqual(self.trash.watched().get_path(), str(self.base))
        self.files.mkdir(parents=True)
        self.assertEqual(self.trash.watched().get_path(), str(self.files))

    def test_count_and_empty_stay_inside(self):
        outside = self.fill()
        self.assertEqual(self.trash.count(), 4)
        self.assertEqual(self.trash.empty(), [])
        self.assertEqual((self.trash.count(), list(self.info.iterdir())), (0, []))
        self.assertEqual((outside / 'keep').read_text(), 'keep')

    def test_linked_trash_is_not_emptied(self):
        real = self.base / 'real'
        real.mkdir()
        (real / 'keep').write_text('keep')
        self.files.parent.mkdir()
        self.files.symlink_to(real)
        self.assertEqual(len(self.trash.empty()), 1)
        self.assertTrue((real / 'keep').exists())

    @unittest.skipIf(os.geteuid() == 0, 'root reads everything')
    def test_permission_errors(self):
        self.fill()
        self.files.chmod(0)
        self.addCleanup(self.files.chmod, 0o700)
        self.assertIsNone(self.trash.count())
        self.assertEqual(len(self.trash.empty()), 1)
        self.files.chmod(0o500)  # Readable, but nothing can be removed from it.
        errors = self.trash.empty()
        self.assertEqual(len(errors), 4, errors)
        self.files.chmod(0o700)
        self.assertEqual(self.trash.count(), 4)

    def test_what_is_never_moved(self):
        errors = self.trash.add(['https://example.org/a', 'trash:///a',
                                 Path.home().as_uri(), Path('/').as_uri(),
                                 (self.base / 'absent').as_uri()])
        self.assertEqual(len(errors), 5, errors)

    def test_messages_are_short_text(self):
        errors = self.trash.add(['data:image/png;base64,' + 'A' * 3000000,
                                 (self.base / 'absent').as_uri() + '/caf%E9.txt'])
        self.assertEqual(len(errors), 2)
        for message in errors:
            self.assertLess(len(message), 300)
            message.encode('utf8')
        self.assertIn('caf' + chr(0xFFFD) + '.txt', errors[1])
        self.files.mkdir(parents=True)
        os.mkdir(os.fsencode(str(self.files)) + b'/caf\xe9')
        with patch('araradock.trashbin.shutil.rmtree', side_effect=OSError(1, 'negado')):
            self.assertEqual(self.trash.empty(), ['caf' + chr(0xFFFD) + ': negado'])
