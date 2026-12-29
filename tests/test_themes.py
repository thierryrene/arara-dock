import json
import os
import tempfile
import unittest
from pathlib import Path

from araradock.core import DEFAULTS, OPTIONS, THEMES, load, recover, resolve, validate
from araradock.themes import (ACCENT_RGB, BASE, BUILTIN, CHOICES, CORE_TRACK, MAX_BYTES, PLATE, RANGES,
                             SHIPPED, SHIPPED_IDS, Library, contrast, curves, faintest, highlights,
                             indicator, middle, mix, parse, plate, read_theme, system_is_dark)

GOOD = dict(version=1, body='#102030', rim='#000000', reflection='#ffffff')


class Parsing(unittest.TestCase):
    def test_shipped_files_are_complete_and_clean(self):
        self.assertEqual({path.stem for path in BUILTIN.glob('*.json')}, set(SHIPPED_IDS))
        for key in SHIPPED_IDS:
            with self.subTest(key):
                theme, problems = read_theme(BUILTIN / (key + '.json'), key, key)
                self.assertEqual(problems, [])
                self.assertEqual(SHIPPED[key], theme)
        self.assertGreaterEqual(sum(t.mode == 'light' for t in SHIPPED.values()), 2)
        self.assertEqual(list(THEMES), list(SHIPPED_IDS))

    def test_minimal_file(self):
        theme, problems = parse(GOOD, 'user:a', 'a')
        self.assertEqual(problems, [])
        self.assertEqual((theme.name, theme.mode, theme.body), ('a', 'dark', (16, 32, 48)))
        self.assertEqual((theme.text, theme.accent, theme.panel), (BASE['dark'].text, None, None))

    def test_light_defaults(self):
        theme = parse(dict(mode='light'), 'user:a', 'a')[0]
        self.assertEqual((theme.body, theme.text), (BASE['light'].body, BASE['light'].text))

    def test_every_bad_key_falls_back_and_is_reported(self):
        base = BASE['dark']
        for key, value in [('mode', 'blue'), ('name', 7), ('name', 'a\nb'), ('body', 'red'),
                           ('rim', '#12'), ('reflection', None), ('text', [1]), ('accent', 'system'),
                           ('panel', 3), ('transparency', 2), ('transparency', True),
                           ('shine', float('nan')), ('shine', float('inf')), ('shine', '1'),
                           ('shine', 10**400), ('transparency', -10**400), ('floating', 1),
                           ('floating', 'true'), ('floating', None), ('FillColor', 1)]:
            with self.subTest(key=key, value=value):
                theme, problems = parse(dict(GOOD, **{key: value}), 'user:a', 'a')
                self.assertTrue(any(line.startswith(key) for line in problems), problems)
                if key in ('text', 'accent', 'panel', 'transparency', 'shine', 'mode',
                           'floating'):
                    self.assertEqual(getattr(theme, key), getattr(base, key))

    def test_low_contrast_is_only_a_warning(self):
        theme, problems = parse(dict(GOOD, text='#111111'), 'user:a', 'a')
        self.assertEqual(theme.text, (17, 17, 17))
        self.assertEqual(len(problems), 1)

    def test_text_that_only_the_panels_make_hard_to_read_is_reported(self):
        # A panel shows the rim of a theme whose bar has none, and more of a pale top than a bar.
        for data in (dict(body='#05080e', rim='#ffffff', floating=True),
                     dict(body='#7a8699', rim='#3a4250', text='#ffffff'),
                     dict(body='#ffffff', rim='#000000', text='#757575')):  # Lost half way down.
            with self.subTest(data):
                problems = parse(dict(GOOD, **data), 'user:a', 'a')[1]
                self.assertEqual([line[:5] for line in problems], ['text:'])

    def test_a_bar_without_a_body_is_asked_for(self):
        self.assertEqual([key for key, theme in SHIPPED.items() if theme.floating],
                         ['transparente'])
        self.assertIs(parse(GOOD, 'user:a', 'a')[0].floating, False)
        theme, problems = parse(dict(GOOD, floating=True), 'user:a', 'a')
        self.assertEqual((theme.floating, problems), (True, []))
        # Read on the plates, over the wallpaper: a text good enough on a whole body may not be.
        grey = dict(GOOD, body='#505050', rim='#505050')
        self.assertEqual(parse(grey, 'user:a', 'a')[1], [])
        self.assertEqual(len(parse(dict(grey, floating=True), 'user:a', 'a')[1]), 1)

    def test_every_opacity_makes_another_plate(self):
        alphas = [plate(SHIPPED['transparente'], opacity) for opacity in OPTIONS['opacity']]
        self.assertEqual(alphas, sorted(set(alphas)))
        self.assertEqual(CHOICES, (min(OPTIONS['opacity']), max(OPTIONS['opacity'])))
        self.assertEqual(alphas[0], PLATE)  # The choice never makes the text hard to read.
        self.assertLess(alphas[-1], 1)
        # In a copy as transparent as the format allows as well, each choice can be told from the
        # next one: that many levels of 255 for a black plate over a white wallpaper.
        for transparency in RANGES['transparency']:
            theme = SHIPPED['transparente']._replace(transparency=transparency)
            alphas = [plate(theme, opacity) for opacity in OPTIONS['opacity']]
            for thin, thick in zip(alphas, alphas[1:]):
                self.assertGreaterEqual(255 * (thick - thin), 12, (transparency, alphas))

    def test_refused_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'a.json'
            for raw in (b'', b'{', b'[1]', b'\xff\xfe', b'{"version": 2}', b'[' * 40000,
                        b' ' * (MAX_BYTES + 1)):
                with self.subTest(raw=raw[:12]):
                    path.write_bytes(raw)
                    theme, problems = read_theme(path, 'user:a', 'a')
                    self.assertIsNone(theme)
                    self.assertTrue(problems)
            path.unlink()
            os.mkfifo(path)  # Would block whoever opens it.
            self.assertIsNone(read_theme(path, 'user:a', 'a')[0])


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.library = Library(self.folder)

    def put(self, filename, /, **data):
        (self.folder / filename).write_text(json.dumps(dict(GOOD, **data)))

    def test_user_themes_join_the_shipped_ones(self):
        self.put('Meu tema.json', name='Meu')
        self.put('noite.json', name='Outra noite')
        self.put('.oculto.json')
        self.put('nota.txt')
        self.assertEqual(self.library.reload(), [])
        self.assertEqual(set(self.library.user), {'user:Meu tema', 'user:noite'})
        self.assertEqual(self.library.names()['user:Meu tema'], 'Meu · seu')
        self.assertEqual(self.library.find('noite').name, 'Noite')  # Never shadowed.

    def test_broken_save_keeps_the_last_good_version_and_removal_drops_it(self):
        self.put('a.json', name='Um')
        self.library.reload()
        (self.folder / 'a.json').write_text('{')
        self.assertTrue(self.library.reload())
        self.assertEqual(self.library.find('user:a').name, 'Um')
        (self.folder / 'a.json').unlink()
        self.library.reload()
        self.assertIsNone(self.library.find('user:a'))

    def test_one_bad_file_leaves_the_others_alone(self):
        self.put('bom.json')
        self.put('numero.json', shine=10**400)
        (self.folder / 'x').write_text(json.dumps(GOOD))
        os.rename(str(self.folder / 'x'), os.fsencode(str(self.folder)) + b'/caf\xe9.json')
        self.put('y' * 65 + '.json')
        report = self.library.reload()
        self.assertEqual(set(self.library.user), {'user:bom', 'user:numero'})
        self.assertEqual(self.library.find('user:numero').shine, BASE['dark'].shine)
        self.assertEqual(len(report), 3, report)
        for text in [part for item in self.library.names().items() for part in item]:
            text.encode('utf8')  # GTK takes nothing else.

    def test_missing_folder(self):
        self.assertEqual(Library(self.folder / 'nada').reload(), [])
        self.assertEqual(Library(None).reload(), [])

    def test_compose(self):
        self.put('claro.json', mode='light', accent='#ff0000')
        self.library.reload()
        look = self.library.compose(dict(theme='user:claro'))
        self.assertEqual((look.theme.id, look.panel.id, look.accent),
                         ('user:claro', 'user:claro', (255, 0, 0)))
        self.assertEqual(self.library.compose(dict(theme='user:claro', accent='green')).accent,
                         ACCENT_RGB['green'])
        # A theme that is not there is the default one.
        self.assertEqual(self.library.compose(dict(theme='user:sumiu')).theme.id, 'noite')
        follow = dict(theme='vidro', follow_system=True, theme_light='areia', theme_dark='mata')
        self.assertEqual(self.library.compose(follow, dark=True).theme.id, 'mata')
        self.assertEqual(self.library.compose(follow, dark=False).theme.id, 'areia')

    def test_the_shipped_themes_dress_their_own_panels(self):
        for key, theme in SHIPPED.items():
            self.assertIs(self.library.compose(dict(theme=key)).panel, theme)

    def test_the_panel_key_and_old_files(self):
        """It names a theme of the same mode. Light files used to have to name a dark one, or got
        Noite without asking: they load as before, now with panels as light as their bar."""
        self.put('escuro.json')
        for mode, panel, expected in (
                ('dark', None, 'user:a'), ('dark', 'mata', 'mata'),
                ('dark', 'user:escuro', 'user:escuro'), ('dark', 'neve', 'user:a'),
                ('dark', 'sumiu', 'user:a'), ('light', None, 'user:a'), ('light', 'noite', 'user:a'),
                ('light', 'user:escuro', 'user:a'), ('light', 'areia', 'areia'),
                ('light', 'sumiu', 'user:a')):
            for floating in (False, True):
                with self.subTest(mode=mode, panel=panel, floating=floating):
                    self.put('a.json', mode=mode, floating=floating,
                             body='#f0f0f0' if mode == 'light' else '#101010',
                             rim='#e0e0e0' if mode == 'light' else '#000000',
                             **(dict(panel=panel) if panel else {}))
                    self.assertEqual(self.library.reload(), [])
                    look = self.library.compose(dict(theme='user:a'))
                    self.assertEqual((look.theme.id, look.panel.id), ('user:a', expected))

    def test_panels_read_even_when_the_theme_does_not(self):
        light, dark = BASE['light'].text, BASE['dark'].text
        slate = dict(body='#252f44', rim='#111728')
        snow = dict(body='#f8fcff', rim='#dbe6f6')
        self.put('ruim.json', text='#252f44', **slate)
        for name, data, mode, text, ends in (
                ('light text in a light theme', dict(snow, mode='light', text='#e0e8f0'),
                 'light', light, ('#f8fcff', '#dbe6f6')),
                ('text equal to the body', dict(slate, text='#252f44'),
                 'dark', dark, ('#252f44', '#111728')),
                ('the panels of an unreadable theme', dict(slate, panel='user:ruim'),
                 'dark', dark, ('#252f44', '#111728')),
                ('light plates with a dark rim', dict(snow, mode='light', rim='#102030',
                                                      text='#112641', floating=True),
                 'light', light, ('#f8fcff', '#f8fcff')),
                ('dark plates with a white rim', dict(body='#05080e', rim='#ffffff', floating=True),
                 'dark', dark, ('#05080e', '#05080e')),
                ('text for the rim alone', dict(body='#7a8699', rim='#3a4250', text='#ffffff'),
                 'dark', (255, 255, 255), ('#3a4250', '#3a4250')),
                ('nothing for either end', dict(body='#ffffff', rim='#000000', text='#ffffff'),
                 'dark', (255, 255, 255), ('#000000', '#000000')),
                ('a text for no end at all', dict(body='#808080', rim='#808080', text='#808080'),
                 'light', (0, 0, 0), ('#808080', '#808080')),
                ('dark colours called light', dict(slate, mode='light', text='#f7fbff'),
                 'dark', dark, ('#252f44', '#111728')),
                ('light colours without a mode', dict(snow, text='#112641'),
                 'light', light, ('#f8fcff', '#dbe6f6'))):
            with self.subTest(name):
                self.put('a.json', **data)
                self.library.reload()
                look = self.library.compose(dict(theme='user:a'))
                panel = look.panel
                self.assertEqual((panel.mode, panel.text), (mode, text))
                self.assertEqual(('#%02x%02x%02x' % panel.body, '#%02x%02x%02x' % panel.rim), ends)
                self.assertEqual(look.theme, self.library.find('user:a'))  # The bar is as written.
                worst = faintest(panel)
                self.assertGreaterEqual(contrast(panel.text, worst), 4.5)
                self.assertGreaterEqual(contrast(panel.text, middle(panel)), 4.5)
                selection, mark = highlights(look)
                for rgb in (selection, mark) + curves(look)[:2]:
                    self.assertGreaterEqual(contrast(rgb, worst), 3)
                self.assertGreaterEqual(
                    contrast(curves(look)[2], mix(worst, panel.text, CORE_TRACK)), 3)

    def test_the_panel_key_goes_by_what_the_colours_are(self):
        self.put('a.json', mode='light', body='#202838', rim='#101828', text='#f7fbff',
                 panel='noite')
        self.library.reload()
        self.assertEqual(self.library.compose(dict(theme='user:a')).panel, SHIPPED['noite'])

    def test_default_marks_are_the_old_ones(self):
        self.assertEqual(indicator(self.library.compose(dict(theme='noite'))), (255, 255, 255))
        self.assertEqual(indicator(self.library.compose(dict(theme='neve'))), (13, 31, 56))


class SystemSetting(unittest.TestCase):
    def test_color_scheme_wins_when_it_states_a_preference(self):
        self.assertTrue(system_is_dark('prefer-dark', 'Yaru'))
        self.assertFalse(system_is_dark('prefer-light', 'Yaru-dark'))
        self.assertTrue(system_is_dark('default', 'Yaru-dark'))

    def test_gtk_theme_name_otherwise(self):
        for name in ('Yaru-dark', 'Adwaita:dark', 'WhiteSur-Dark', 'Arc-Dark-solid', 'Matcha-dark-sea',
                     'HighContrastInverse', 'Mint-Y-Darker-Black'):
            self.assertTrue(system_is_dark(None, name), name)
        for name in ('Yaru', 'Adwaita', 'Arc-Darker', 'Yaru-light', 'Blackberry', '', None):
            self.assertFalse(system_is_dark(None, name), name)


class Preferences(unittest.TestCase):
    def test_old_files_keep_their_theme(self):
        old = {'theme': 'ameixa', 'profiles': {'a:b': {'theme': 'neve'}}}
        prefs = validate(old)
        self.assertEqual((prefs['theme'], prefs['follow_system'], prefs['accent']),
                         ('ameixa', False, 'theme'))
        self.assertEqual(resolve(prefs, 'a:b', 0)['theme'], 'neve')

    def test_user_theme_ids_are_valid_even_without_their_file(self):
        data = {'theme': 'user:x', 'theme_light': 'user:y y', 'theme_dark': 'user:z',
                'profiles': {'a:b': {'theme': 'user:w'}}}
        self.assertEqual(recover(data)[1], False)
        for bad in ('user:', 'user:a/b', 'user:' + 'x' * 65, 'user:caf' + chr(0xDCE9), 'nada', 3):
            prefs, incomplete = recover({'theme': bad, 'theme_dark': bad, 'accent': 'green'})
            self.assertEqual((prefs['theme'], prefs['theme_dark'], prefs['accent'], incomplete),
                             ('noite', 'noite', 'green', True), bad)

    def test_invalid_new_keys(self):
        for data in ({'accent': 'red'}, {'follow_system': 1}, {'theme_light': None}):
            with self.assertRaises(ValueError):
                validate(data)


if __name__ == '__main__':
    unittest.main()
