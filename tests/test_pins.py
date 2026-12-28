"""Dropped URIs and the pinned list, including what a hostile drag source could send."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from araradock.core import load, save, validate
from araradock.pins import (MAX_URIS, clean_uris, desktop_id, files_to_open, following, insert,
                            is_program, is_separator, local_path, move, new_separator, openable,
                            runs_code)

FOLDERS = ['/usr/share/applications', '/home/u/.local/share/applications/']


class DesktopIds(unittest.TestCase):
    def test_what_menus_and_file_managers_drag(self):
        for uri, key in {
                'file:///usr/share/applications/firefox.desktop': 'firefox.desktop',
                'file://localhost/usr/share/applications/firefox.desktop': 'firefox.desktop',
                'file:///usr/share/applications/kde4/a.desktop': 'kde4-a.desktop',
                'file:///home/u/.local/share/applications/Meu%20App.desktop': 'Meu App.desktop',
                'file:///home/u/Desktop/firefox.desktop': 'firefox.desktop',
                'application://firefox.desktop': 'firefox.desktop',
                'applications:org.kde.kate.desktop': 'org.kde.kate.desktop',
                'applications:///firefox.desktop': 'firefox.desktop'}.items():
            with self.subTest(uri=uri):
                self.assertEqual(desktop_id(uri, FOLDERS), key)

    def test_hostile_items_name_nothing(self):
        for uri in ('', 'firefox.desktop', '/usr/share/applications/firefox.desktop',
                    'http://example.com/firefox.desktop', 'javascript:alert(1)//a.desktop',
                    'file://servidor/usr/share/applications/firefox.desktop',
                    'file:///tmp/script.sh', 'file:///tmp/.desktop', 'file:///tmp/a%00.desktop',
                    'file:///tmp/a.desktop%0A', 'file:///tmp/a.desktop?x=1', 'file:///a#.desktop',
                    'application://../../tmp/x.desktop', 'application:a/b.desktop', 'file://[',
                    'file:relative.desktop'):
            with self.subTest(uri=uri):
                self.assertIsNone(desktop_id(uri, FOLDERS))

    def test_traversal_cannot_reach_a_subfolder_id(self):
        uri = 'file:///usr/share/applications/%2e%2e/%2e%2e/%2e%2e/tmp/x.desktop'
        self.assertEqual(desktop_id(uri, FOLDERS), 'x.desktop')


class Uris(unittest.TestCase):
    def test_bounds(self):
        many = ['file:///a'] * (MAX_URIS + 10)
        self.assertEqual(len(clean_uris(many)), MAX_URIS)
        self.assertEqual(clean_uris(['file:///a\n', 'file:///' + 'a' * 9000, '', None, 3]), [])
        self.assertEqual(clean_uris(None), [])

    def test_only_files_and_plain_remote_schemes_are_openable(self):
        self.assertEqual(local_path('file:///tmp/a%20b'), '/tmp/a b')
        for uri in ('file:///tmp/a', 'https://example.com/x', 'sftp://host/x'):
            self.assertTrue(openable(uri), uri)
        for uri in ('javascript:alert(1)', 'data:text/html,x', 'vscode://x', 'trash:///a',
                    'ssh://-oProxyCommand=x', 'file://host/etc/passwd', '-x', '--help', 'http:x'):
            self.assertFalse(openable(uri), uri)


class Execution(unittest.TestCase):
    def test_interpreters_and_wrappers_run_code(self):
        for line in ('sh -c "x %f"', '/usr/bin/python3 %f', 'java -jar %f', 'wine start /unix %f',
                     'env WINEPREFIX=/x wine-stable %f', 'env -S "sh -c" %f', 'env A=1',
                     'flatpak run --command=bash org.x.App %f', 'pkexec gedit %f', '', None,
                     'quebrado "'):
            self.assertTrue(runs_code(line), line)
        for line in ('gedit %F', '/usr/bin/nautilus --new-window %U',
                     'env BAMF_DESKTOP_FILE_HINT=/x.desktop /snap/bin/firefox %u',
                     '/usr/bin/flatpak run --command=gimp org.gimp.GIMP @@u %U @@'):
            self.assertFalse(runs_code(line), line)

    def test_programs_are_recognised_and_pipes_never_read(self):
        with tempfile.TemporaryDirectory() as folder:
            def file(name, data, mode=0o644):
                path = Path(folder) / name
                path.write_bytes(data)
                path.chmod(mode)
                return str(path)
            self.assertFalse(is_program(file('a.txt', b'texto')))
            self.assertFalse(is_program(folder))
            for path in (file('script', b'#!/bin/sh\n'), file('binario', b'\x7fELF..'),
                         file('jogo', b'MZ..'), file('x', b'texto', 0o755), file('y.EXE', b'')):
                self.assertTrue(is_program(path), path)
            pipe = os.path.join(folder, 'pipe')
            os.mkfifo(pipe)
            self.assertTrue(is_program(pipe))  # Returns at once: it is not opened.
            self.assertTrue(is_program(os.path.join(folder, 'ausente')))

    def test_files_handed_to_an_application(self):
        with tempfile.TemporaryDirectory() as folder:
            text, script = Path(folder) / 'a.txt', Path(folder) / 'b.sh'
            text.write_text('x')
            script.write_text('#!/bin/sh\n')
            uris = [text.as_uri(), script.as_uri(), 'https://example.com/a', 'javascript:x']
            self.assertEqual(files_to_open(uris, 'gedit %U', [], True), uris[:3])
            self.assertEqual(files_to_open(uris, 'gedit %F', [], False), uris[:2])
            self.assertEqual(files_to_open(uris, 'sh %f', [], False), [])
            # An application that runs programs gets none, and nothing it cannot inspect.
            self.assertEqual(files_to_open(uris, 'bottles %U', ['application/x-msi'], True),
                             uris[:1])


class PinList(unittest.TestCase):
    pins = ['a.desktop', 'b.desktop', 'separator_1', 'c.desktop']

    def test_move_keeps_the_existing_drag_semantics(self):
        a, b, line, c = self.pins
        self.assertEqual(move(self.pins, a, line), [b, line, a, c])
        self.assertEqual(move(self.pins, c, a), [c, a, b, line])
        self.assertEqual(move(self.pins, line, a), [line, a, b, c])
        for source, target in ((a, a), ('x', a), (a, 'x'), (a, None)):
            self.assertEqual(move(self.pins, source, target), self.pins)

    def test_insert_at_a_position(self):
        a, b, line, c = self.pins
        self.assertEqual(insert(self.pins, ['d.desktop'], a)[0], 'd.desktop')
        self.assertEqual(insert(self.pins, ['d.desktop', 'd.desktop']), self.pins + ['d.desktop'])
        self.assertEqual(insert(self.pins, [c, 'd.desktop'], b), [a, c, 'd.desktop', b, line])
        self.assertEqual(insert(self.pins, [a], following(self.pins, line)), [b, line, a, c])
        self.assertIsNone(following(self.pins, c))
        self.assertIsNone(following(self.pins, 'x'))

    def test_separators_are_unique_entries(self):
        self.assertEqual(new_separator([]), 'separator_1')
        self.assertEqual(new_separator(self.pins), 'separator_2')
        for bad in ('separator_', 'separator_x', 'separator_12345', 'Separator_1', 5, None,
                    'separator_1\n'):
            self.assertFalse(is_separator(bad), bad)

    def test_settings_with_separators_load_and_old_files_still_do(self):
        pins = ['separator_1'] + self.pins[:2] + ['separator_2']
        self.assertEqual(validate({'pins': pins})['pins'], pins)
        self.assertFalse(validate({'pins': ['a.desktop']})['locked'])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            save(path, {'pins': pins, 'locked': True})
            issues = []
            prefs = load(path, issues)
            self.assertEqual((prefs['pins'], prefs['locked'], issues), (pins, True, []))
            path.write_text(json.dumps({'pins': ['separator_x', 'a.desktop']}))
            self.assertEqual(load(path, issues)['pins'], ['a.desktop'])
        with self.assertRaises(ValueError):
            validate({'locked': 1})


if __name__ == '__main__':
    unittest.main()
