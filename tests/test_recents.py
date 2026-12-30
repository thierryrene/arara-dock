import os
import tempfile
import unittest
from types import SimpleNamespace

from araradock import recents


class Program(unittest.TestCase):
    def test_wrappers(self):
        for command, expected in (
                ('gedit %U', {'gedit'}), ('/usr/bin/eog %F', {'eog'}), ('soffice x', {'libreoffice'}),
                ('env A=1 -u B /snap/bin/code %F', {'code'}),
                ('sh -c "X=1 exec /opt/app/run %f"', {'run'}), ('snap run slack %U', {'slack'}),
                ('flatpak run --branch=stable --command=gimp-2.10 org.gimp.GIMP @@u %U @@',
                 {'gimp-2.10', 'org.gimp.GIMP'}),
                ('python3.8 -s /usr/bin/meld %F', {'meld'}), ('"unclosed', set()), ('', set())):
            with self.subTest(command=command):
                self.assertEqual(recents.program(command), expected)


class Labels(unittest.TestCase):
    def test_same_names_are_told_apart(self):
        found = recents.labelled(['/h/a/x.txt', '/h/b/x.txt', '/srv/b/x.txt', '/h/y.txt'], '/h')
        self.assertEqual([label for label, _ in found],
                         ['x.txt — a', 'x.txt — ~/b', 'x.txt — /srv/b', 'y.txt'])
        self.assertEqual(found[3][1], '~')

    def test_long_names_keep_their_extension(self):
        (label, _), = recents.labelled(['/h/' + 'a' * 80 + '.odt'], '/h')
        self.assertEqual((len(label), label[-4:]), (48, '.odt'))

    def test_network_mounts(self):
        with tempfile.NamedTemporaryFile('w') as table:
            table.write('a / ext4 rw\nb /mnt/My\\040Share cifs rw\nc /n nfs4 rw\n'
                        'd /run/user/1000/doc fuse.portal rw\ne /s fuse.sshfs rw\n')
            table.flush()
            self.assertEqual(recents.remote_mounts(table.name), ('/mnt/My Share/', '/n/', '/s/'))


def info(uri, when, command='gedit', name='gedit', private=False, mime='text/plain'):
    return SimpleNamespace(
        get_uri=lambda: uri, get_applications=lambda: [name], get_private_hint=lambda: private,
        get_application_info=lambda _: (command + ' ' + uri, 1, when), get_mime_type=lambda: mime)


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = folder.name

    def file(self, name):
        path = os.path.join(self.home, name)
        open(path, 'w').close()
        return 'file://' + path

    def read(self, items, commandline='gedit %U', enabled=True, remote=(), types=()):
        app = SimpleNamespace(
            get_commandline=lambda: commandline, get_id=lambda: 'org.gnome.TextEditor.desktop',
            get_name=lambda: 'Editor de texto', get_display_name=lambda: 'Editor de texto',
            get_supported_types=lambda: list(types))
        manager = SimpleNamespace(get_items=lambda: items)
        return [name for _, name, _ in
                recents.files(app, manager, self.home, remote, enabled)]

    def test_the_last_five_of_this_application(self):
        items = [info(self.file('%d' % n), n) for n in (3, 7, 1, 6, 2, 5, 4)]
        items.append(info(self.file('other'), 9, 'eog', 'eog'))
        self.assertEqual(self.read(items), ['7', '6', '5', '4', '3'])

    def test_what_is_left_out(self):
        items = [info(self.file('secret'), 4, private=True), info('file:///gone/file', 3),
                 info('smb://server/share/x', 2), info(self.file('ok'), 1)]
        self.assertEqual(self.read(items), ['ok'])
        self.assertEqual(self.read(items, remote=(self.home + '/',)), [])
        self.assertEqual(self.read(items, enabled=False), [])

    def test_an_apostrophe_in_the_name_of_the_file(self):
        items = [info(self.file("it's.txt"), 1, name='Outro')]  # Known by its command alone.
        self.assertEqual(self.read(items), ["it's.txt"])

    def test_links_into_a_network_mount(self):
        for name, target in (('near', 'mount/x'), ('folder', self.home + '/mount'), ('loop', 'loop'),
                             ('plain', 'other')):
            os.symlink(target, os.path.join(self.home, name))
        mounts = (self.home + '/mount/',)
        for name, expected in (('mount/x', True), ('near', True), ('folder/x', True), ('loop', True),
                               ('a/../near', True), ('plain', False), ('gone', False)):
            with self.subTest(name=name):
                path = os.path.join(self.home, name)
                self.assertIs(recents.crosses(path, mounts), expected)
                self.assertFalse(recents.crosses(path, ()))

    def test_the_name_is_the_second_chance(self):
        items = [info(self.file('a'), 1, 'gapplication', 'Editor de Texto')]
        self.assertEqual(self.read(items), ['a'])
        self.assertEqual(self.read([info(self.file('b'), 1, 'x', 'Outro')]), [])

    def test_web_applications_list_nothing(self):
        items = [info(self.file('a'), 1, 'chrome', 'chrome')]
        self.assertEqual(self.read(items, 'chrome %U'), ['a'])
        self.assertEqual(self.read(items, 'chrome --app-id=abc'), [])

    def test_libreoffice_modules_list_their_own_types(self):
        items = [info(self.file('t'), 1, 'soffice', 'soffice', mime='text/plain'),
                 info(self.file('c'), 2, 'soffice', 'soffice', mime='text/csv')]
        self.assertEqual(self.read(items, 'libreoffice --calc %U', types=['text/csv']), ['c'])


if __name__ == '__main__':
    unittest.main()
