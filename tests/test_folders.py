import os
import shutil
import socket
import tempfile
import unittest
from pathlib import Path

from araradock.core import MAX_FOLDERS, load, recover, save, validate
from araradock.folders import dropped_folders, folder_name, list_folder, readable


class Listing(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.root))

    def names(self, **kwargs):
        return [item.name for item in list_folder(str(self.root), **kwargs).items]

    def test_folders_first_then_files_ignoring_case_and_accents(self):
        for name in ('beta', 'Árvore'):
            (self.root / name).mkdir()
        for name in ('zeta.txt', 'alfa.txt', 'Casa.txt'):
            (self.root / name).touch()
        self.assertEqual(self.names(), ['Árvore', 'beta', 'alfa.txt', 'Casa.txt', 'zeta.txt'])

    def test_hidden_entries_are_skipped_and_not_counted(self):
        (self.root / '.segredo').touch()
        (self.root / '.cache').mkdir()
        (self.root / 'visível').touch()
        found = list_folder(str(self.root))
        self.assertEqual(([i.name for i in found.items], found.total), (['visível'], 1))

    def test_cap_keeps_the_first_in_order_and_counts_the_rest(self):
        for i in range(30):
            (self.root / ('f%02d' % i)).touch()
        (self.root / 'z-pasta').mkdir()
        found = list_folder(str(self.root), cap=5)
        self.assertEqual([i.name for i in found.items], ['z-pasta', 'f00', 'f01', 'f02', 'f03'])
        self.assertEqual((found.total, found.partial, found.error), (31, False, None))

    def test_large_folder_is_not_read_to_the_end(self):
        for i in range(300):
            (self.root / str(i)).touch()
        found = list_folder(str(self.root), cap=10, scan_limit=100)
        self.assertEqual((len(found.items), found.total, found.partial), (10, 100, True))
        self.assertFalse(list_folder(str(self.root), scan_limit=300).partial)

    def test_broken_links_and_special_files_are_left_out(self):
        (self.root / 'real').mkdir()
        os.symlink(str(self.root / 'real'), str(self.root / 'atalho'))
        os.symlink(str(self.root / 'nada'), str(self.root / 'quebrado'))
        os.symlink('laço', str(self.root / 'laço'))
        os.mkfifo(str(self.root / 'cano'))
        server = socket.socket(socket.AF_UNIX)
        self.addCleanup(server.close)
        server.bind(str(self.root / 'soquete'))
        found = list_folder(str(self.root))
        self.assertEqual([(i.name, i.folder) for i in found.items],
                         [('atalho', True), ('real', True)])
        self.assertIsNone(found.error)

    def test_missing_and_not_a_folder(self):
        self.assertIn('não existe', list_folder(str(self.root / 'nada')).error)
        (self.root / 'arquivo').touch()
        found = list_folder(str(self.root / 'arquivo'))
        self.assertTrue(found.error)
        self.assertEqual(found.items, ())

    @unittest.skipIf(os.geteuid() == 0, 'root reads everything')
    def test_unreadable_folder(self):
        locked = self.root / 'trancada'
        locked.mkdir(mode=0)
        self.addCleanup(locked.chmod, 0o700)
        self.assertIn('Sem permissão', list_folder(str(locked)).error)

    def test_names_that_are_not_text_can_still_be_shown(self):
        with open(os.path.join(os.fsencode(str(self.root)), bytes([255, 10, 97])), 'wb'):
            pass
        item = list_folder(str(self.root)).items[0]
        self.assertEqual(readable(item.name), chr(0xFFFD) + '?a')
        self.assertTrue(os.path.exists(item.path))
        self.assertEqual(folder_name('/home/x/Fotos/'), 'Fotos')
        self.assertEqual(folder_name('/'), '/')


class Dropped(unittest.TestCase):
    def test_only_local_folders_once_each(self):
        with tempfile.TemporaryDirectory() as root:
            folder, other = Path(root) / 'Área nova', Path(root) / 'outra'
            folder.mkdir()
            other.mkdir()
            (Path(root) / 'a.txt').touch()
            uris = [folder.as_uri(), other.as_uri(), folder.as_uri() + '/',
                    (Path(root) / 'a.txt').as_uri(), (Path(root) / 'sumiu').as_uri(),
                    'smb://servidor/pasta', 'file://servidor/tmp', 'javascript:alert(1)',
                    other.as_uri() + '%00', other.as_uri() + '\n']
            self.assertEqual(dropped_folders(uris), [str(folder), str(other)])
            name = os.fsencode(root) + b'/caf\xe9'  # It could not be written to the settings.
            os.mkdir(name)
            self.assertEqual(dropped_folders([Path(root).as_uri() + '/caf%E9']), [])
        self.assertEqual(dropped_folders(None), [])


class Preference(unittest.TestCase):
    def test_default_and_old_files(self):
        self.assertEqual(validate({})['folders'], [])
        self.assertEqual(validate({'pins': ['a.desktop']})['folders'], [])
        first = validate({})
        first['folders'].append('/tmp')
        self.assertEqual(validate({})['folders'], [])  # The default is not shared.

    def test_values_are_checked_deduplicated_and_bounded(self):
        self.assertEqual(validate({'folders': ['/a', '/a', '/b']})['folders'], ['/a', '/b'])
        many = ['/%d' % i for i in range(MAX_FOLDERS + 3)]
        self.assertEqual(validate({'folders': many})['folders'], many[:MAX_FOLDERS])
        for bad in ('/a', ['a'], [1], ['/a' + chr(0)], ['/ruim' + chr(0xDCFF)]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate({'folders': bad})

    def test_recovery_keeps_the_usable_folders(self):
        prefs, incomplete = recover({'folders': ['/a', 'relativa', 3], 'theme': 'neve'})
        self.assertEqual((prefs['folders'], prefs['theme'], incomplete), (['/a'], 'neve', True))

    def test_saved_and_loaded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            save(path, validate({'folders': ['/home/x/Documentos'], 'clipboard': True}))
            prefs = load(path)
            self.assertEqual((prefs['folders'], prefs['clipboard']),
                             (['/home/x/Documentos'], True))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
