"""The language of the interface, its catalogs, and a watch for text that skips translation."""
import ast
import gettext
import json
import re
import unittest
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from string import Formatter
from tempfile import TemporaryDirectory
from unittest.mock import patch

from araradock import i18n
from araradock.clockface import face
from araradock.core import DEFAULTS, absence, recover, validate
from araradock.folders import Listing
from araradock.integrate import COMMENT, shortcut
from araradock.launcher import menu_model
from araradock.themes import Library
from tools import catalog

ROOT = Path(__file__).resolve().parents[1]
CATALOGS = sorted((ROOT / 'araradock/locale').glob('*/LC_MESSAGES/arara-dock.po'))


def fields(text):
    """Names of the placeholders of a text; a malformed one raises ValueError."""
    return {field for _, field, _, _ in Formatter().parse(text) if field is not None}


class Language(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.use, 'pt_BR')

    def test_follows_the_session(self):
        for env, expected in (
                (dict(LANG='pt_BR.UTF-8'), 'pt_BR'), (dict(LANG='pt_PT.UTF-8'), 'pt_BR'),
                (dict(LANG='pt'), 'pt_BR'), (dict(LANG='en_GB.UTF-8'), 'en'),
                (dict(LANG='fr_FR.UTF-8'), 'en'), (dict(LANG='C'), 'en'), ({}, 'en'),
                (dict(LANG='ptx_XX'), 'en'), (dict(LANG='pt_BR.UTF-8@euro'), 'pt_BR'),
                # The order of gettext: LANGUAGE, LC_ALL, LC_MESSAGES and then LANG.
                (dict(LANG='pt_BR.UTF-8', LC_MESSAGES='en_US.UTF-8'), 'en'),
                (dict(LANG='en_US.UTF-8', LC_ALL='pt_BR.UTF-8', LC_MESSAGES='en_US'), 'pt_BR'),
                (dict(LANG='en_US.UTF-8', LANGUAGE='fr:pt_BR:en'), 'pt_BR'),
                (dict(LANG='pt_BR.UTF-8', LANGUAGE=''), 'pt_BR'),
                (dict(LANG='C', LANGUAGE='pt_BR'), 'en'),
                (dict(LANG='C.UTF-8', LANGUAGE='pt_BR'), 'pt_BR'),
                # How numbers and dates are written says nothing about the language.
                (dict(LANG='en_US.UTF-8', LC_TIME='pt_BR.UTF-8', LC_CTYPE='pt_BR.UTF-8'), 'en')):
            with self.subTest(env=env):
                self.assertEqual(i18n.session(env), expected)

    def test_an_explicit_choice_wins(self):
        with patch.object(i18n, 'session', return_value='en'):
            i18n.use('pt_BR')
            self.assertEqual((i18n.language, i18n.tr('Fechar')), ('pt_BR', 'Fechar'))
            i18n.use('auto')
            self.assertEqual((i18n.language, i18n.tr('Fechar')), ('en', 'Close'))
        with patch.object(i18n, 'read') as read:  # Already in use: nothing is read again.
            i18n.use('en')
        read.assert_not_called()

    def test_a_missing_catalog_leaves_the_source_language(self):
        with patch.object(i18n, 'FOLDER', ROOT / 'nowhere'):
            i18n.use('en')
        self.assertEqual((i18n.language, i18n.tr('Fechar')), ('pt_BR', 'Fechar'))

    def test_a_damaged_catalog_leaves_the_source_language(self):
        whole = (i18n.FOLDER / 'en/LC_MESSAGES/arara-dock.mo').read_bytes()
        size, header = len(whole), whole.index(b'Project-Id-Version')
        damaged = {'empty': b'', 'no charset': whole.replace(b'charset=UTF-8', b'charset=UTF-0'),
                   'no plural': whole.replace(b'nplurals=2; plural=n != 1;',
                                              b'nplurals=2, plural=n != 1,')}
        self.assertNotIn(whole, damaged.values())
        for length in (1, 4, 20, 27, 28, 100, 2000, 5000, size - 1):
            damaged['cut at %d' % length] = whole[:length]
        for length in (28, 2000, header, header + 500, size - 500, size - 2):
            damaged['zeros after %d' % length] = whole[:length] + bytes(size - length)
        with TemporaryDirectory() as folder, patch.object(i18n, 'FOLDER', Path(folder)):
            path = Path(folder, 'en/LC_MESSAGES/arara-dock.mo')
            path.parent.mkdir(parents=True)
            for name, data in damaged.items():
                with self.subTest(name):
                    path.write_bytes(data)
                    with self.assertRaises(OSError):
                        i18n.read('en')
                    i18n.use('en')
                    self.assertEqual((i18n.language, i18n.tr('Fechar')), ('pt_BR', 'Fechar'))
            path.write_bytes(whole)
            i18n.use('en')  # Asked again, a repaired file is read.
            self.assertEqual(i18n.tr('Fechar'), 'Close')

    def test_an_entry_needs_no_catalog(self):
        with TemporaryDirectory() as folder, patch.object(i18n, 'FOLDER', Path(folder)):
            catalog_path = Path(folder, 'en/LC_MESSAGES/arara-dock.mo')
            catalog_path.parent.mkdir(parents=True)
            for damage in (None, b'', b'cut short'):
                with self.subTest(damage=damage):
                    if damage is not None:
                        catalog_path.write_bytes(damage)
                    entry = Path(folder, 'entry.desktop')
                    shortcut(entry, True)
                    lines = entry.read_text(encoding='utf8').splitlines()
                    self.assertIn('Comment=' + COMMENT, lines)
                    self.assertIn('Comment[pt_BR]=' + COMMENT, lines)

    def test_plurals_and_dates(self):
        def said():
            return [i18n.trn('{count} janela', '{count} janelas', n).format(count=n)
                    for n in (0, 1, 2)], i18n.short_date(date(2026, 2, 5)), \
                i18n.short_date(date(2026, 12, 26), year=True), face(datetime(2026, 12, 26))[1], \
                face(datetime(2026, 12, 26), narrow=True)[1]
        self.assertEqual(said(), (['0 janelas', '1 janela', '2 janelas'], '05/02', '26/12/2026',
                                  'sáb 26/12', 'sáb 26'))
        i18n.use('en')
        self.assertEqual(said(), (['0 windows', '1 window', '2 windows'], '5 Feb', '26 Dec 2026',
                                  'Sat 26 Dec', 'Sat 26'))

    def test_logic_speaks_the_language_in_use(self):
        i18n.use('en')
        self.assertEqual(absence(True, False), 'Minimized')
        self.assertEqual([item.label for item in menu_model([], [(1, '', True)], 'pin', True)
                          if item.label], ['Window', 'New window', 'Pin to dock', 'Close'])
        self.assertEqual(Library().names()['noite'], 'Night')
        with self.assertRaisesRegex(ValueError, 'Invalid launchers'):
            validate({'pins': 3})

    def test_preference(self):
        self.assertEqual(DEFAULTS['language'], 'auto')
        self.assertEqual(validate({})['language'], 'auto')  # Older files do not have it.
        for value in ('auto', 'pt_BR', 'en'):
            self.assertEqual(validate({'language': value})['language'], value)
        self.assertEqual(recover({'language': 'xx', 'size': 52})[0]['language'], 'auto')


class Catalogs(unittest.TestCase):
    def test_complete_and_up_to_date(self):
        """Run tools/catalog.py after changing a string or a translation."""
        self.assertTrue(CATALOGS)
        self.assertEqual({path.parts[-3] for path in CATALOGS}, set(i18n.LANGUAGES) - {i18n.SOURCE})
        self.assertEqual(catalog.main(check=True), [])

    def test_the_check_notices_a_stale_file(self):
        path = CATALOGS[0].with_suffix('.mo')
        real = Path.read_bytes
        with patch.object(Path, 'read_bytes', lambda p: b'' if p == path else real(p)):
            self.assertRegex('\n'.join(catalog.main(check=True)), 'arara-dock.mo is out of date')
        with patch.object(catalog, 'strings', lambda: {'Texto novo': catalog.Entry(None, (), ())}):
            problems = '\n'.join(catalog.main(check=True))
        self.assertRegex(problems, 'arara-dock.po is out of date')
        self.assertRegex(problems, "no translation for 'Texto novo'")

    def test_placeholders_match(self):
        for path in CATALOGS:
            entries = catalog.parse(path.read_text(encoding='utf8'))
            for msgid, entry in list(entries.items())[1:]:
                with self.subTest(language=path.parts[-3], msgid=msgid):
                    expected = fields(msgid)
                    for text in filter(None, (msgid, entry.plural) + entry.texts):
                        self.assertEqual(fields(text), expected)
                        text.format(**dict.fromkeys(expected, 1))  # Its formats are valid too.
                    self.assertEqual({text.count('\n') for text in entry.texts}, {msgid.count('\n')})
                    for text in entry.texts:
                        self.assertEqual(text, text.strip())

    def test_english_has_no_portuguese_left(self):
        entries = catalog.parse((ROOT / 'araradock/locale/en/LC_MESSAGES/arara-dock.po')
                                .read_text(encoding='utf8'))
        for msgid, entry in entries.items():
            for text in entry.texts:
                self.assertNotRegex(text, '[À-ÿ]')
        self.assertEqual([msgid for msgid, entry in entries.items()
                          if entry.texts == (msgid,)],  # The same word in both languages.
                         ['Monitor {number}', 'P{number}', 'Monitor', 'Widgets', 'Bytes (MiB)', 'Bits (mb)',
                          'Volume: {level}%', 'Volume',
                          '{days} d {hours} h {minutes} min', '{hours} h {minutes} min',
                          '{minutes} min', 'M', 'Download', 'Upload', 'Total'])

    def test_compiled_as_gettext_reads_it(self):
        text = catalog.write({'': catalog.Entry(None, ('Content-Type: text/plain; charset=UTF-8\n'
                                                       'Plural-Forms: nplurals=2; plural=n != 1;\n',), ()),
                              'Um "ç"\\\nnovo': catalog.Entry(None, ('A "c"\\\nnew',), ('a.py',)),
                              'Um': catalog.Entry('Vários', ('One', 'Many'), ()),
                              'Falta': catalog.Entry(None, ('',), ())})
        entries = catalog.parse(text)
        self.assertEqual(catalog.missing(entries), ['Falta'])
        found = gettext.GNUTranslations(BytesIO(catalog.compiled(entries)))
        self.assertEqual(found.gettext('Um "ç"\\\nnovo'), 'A "c"\\\nnew')
        self.assertEqual([found.ngettext('Um', 'Vários', n) for n in (1, 2)], ['One', 'Many'])
        self.assertEqual(found.gettext('Falta'), 'Falta')

    def test_menu_entry_in_the_repository(self):
        lines = (ROOT / 'arara-dock.desktop').read_text(encoding='utf8').splitlines()
        self.assertIn('Comment=' + i18n.read('en').gettext(COMMENT), lines)
        self.assertIn('Comment[pt_BR]=' + COMMENT, lines)


# Where the code hands text over to be shown, by the position of the text among the arguments.
FIRST, SECOND = {0}, {1}
SHOWN = dict(dict.fromkeys((
    'line', 'error', 'exit', 'selector', 'set_text', 'set_label', 'set_markup', 'set_title',
    'set_name', 'set_description', 'set_body', 'set_tooltip_text', 'set_tooltip_markup',
    'set_placeholder_text', 'format_secondary_text', 'format_secondary_markup', 'add_button',
    'append_text', 'create_pango_layout', 'Label', 'ValueError', 'SystemExit', 'OSError'), FIRST),
    **dict.fromkeys(('button', 'put', 'page', 'insert_text', 'Item'), SECOND),
    row={1, 2}, add_titled={2}, print=set(range(9)), add_buttons=set(range(9)))
KEYWORDS = {'label', 'title', 'text', 'tooltip_text', 'tooltip_markup', 'placeholder_text',
            'secondary_text', 'tip', 'error', 'heading', 'note', 'message'}
WORD = re.compile(r'[^\W\d_]{2,}')
PHRASE = re.compile(r'[^\W\d_]{2,}[,:;.]? (?:[^\W\d_] )*[^\W\d_]{2,}')
LABEL = re.compile('[A-Z][a-z]{2,}(?=$|[ :,.%({])')
FRAGMENT = re.compile(r'\s.*[^\W\d_]{2}|.*[^\W\d_]{2}.*\s$')  # To be joined to something else.
ACCENTED = re.compile('[À-ÿ]')
# Names, symbols and units that are the same in every language.
SAME = {'Arara', 'Dock', 'CPU', 'RAM', 'GiB', 'MiB', 'KiB', 'px', 'ms', 'mb', 'English'}
# Text that nobody sees, or that no language changes. Keep it short: a sentence belongs in tr().
UNSEEN = {'Português (Brasil)',  # A language is offered by its own name.
          'Package id 0', 'Not charging', 'Native Messaging transport.', 'cpu ',  # Read, not written.
          'GNOME Shell', 'Mutter',  # How the window manager calls itself.
          '\nComment[',  # A key of the .desktop format.
          'download', 'upload'}  # Style classes, in the table that also has the titles.
# A capitalised word first is probably a label, unless a library, a protocol or the kernel says it.
TERMS = {'Accept', 'Battery', 'Budgie', 'Charging', 'Chrome', 'Chromium', 'Device', 'Discharging', 'Firefox',
         'Full', 'Gdk', 'Get', 'Gtk', 'Metadata', 'Next', 'Paused', 'Playing', 'Position', 'Previous',
         'Rate', 'Request', 'Seeked', 'Set', 'Stopped', 'Tctl', 'Tdie', 'Trash', 'Ubuntu', 'Update', 'Volume', 'Wnck',
         'Brightness', 'Lock', 'Logout', 'Reboot', 'Shutdown', 'Suspend',
         'Noite', 'Neve'}  # The last two are the names of themes, translated where they are listed.


def bypasses(source, name='x.py'):
    """Lines with text that seems meant for the user and does not go through tr(), trn() or later().

    A lower case word without accents reads like an identifier: it is only noticed on its way to
    the screen, straight or through variables and tables of the same module.
    """
    found = []
    tree = ast.parse(source)
    skipped = {id(node.args[i]) for node in ast.walk(tree) if isinstance(node, ast.Call)
               and catalog.called(node) == 'namedtuple' for i in range(len(node.args))}
    skipped |= {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)}  # Docstrings.
    scope = {}  # Every node to the outermost function it is in, which its closures share.
    for function in ast.walk(tree):
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(function):
                scope.setdefault(id(node), id(function))
    # What holds text that is shown: (function, variable), (None, variable of the module) and
    # (None, '.attribute'), of whichever object.
    carriers = set()

    def place_of(node):
        if isinstance(node, ast.Attribute):
            return None, '.' + node.attr
        return (scope.get(id(node)), node.id) if isinstance(node, ast.Name) else None

    def assigned(target, value):
        """(value, is it shown) for each part of an assignment, as in a, b = 'x', 'y'."""
        if isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) \
                and len(target.elts) == len(value.elts):
            for pair in zip(target.elts, value.elts):
                yield from assigned(*pair)
        else:
            yield value, place_of(target) in carriers

    def constants(node, shown):
        """(node, is it shown for sure) of the literals under a node, minus the translated ones.

        Variables and attributes that are shown are noted in carriers on the way.
        """
        if id(node) in skipped or isinstance(node, ast.Call) \
                and catalog.called(node) in catalog.WRAPPERS:
            return
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                yield node, shown
            return
        if isinstance(node, (ast.Name, ast.Attribute)):
            if shown:
                carriers.update([place_of(node), (None, place_of(node)[1])])
            if isinstance(node, ast.Attribute):
                yield from constants(node.value, False)
            return
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)) and node.value:
            for target in getattr(node, 'targets', None) or [node.target]:
                for value, seen in assigned(target, node.value):
                    yield from constants(value, seen)
            return
        if isinstance(node, ast.Call):
            function = node.func
            called = getattr(function, 'id', None) or getattr(function, 'attr', None)
            place = SHOWN.get(called, ())
            if called in ('append', 'extend') \
                    and place_of(getattr(function, 'value', None)) in carriers:
                place = FIRST  # To a list whose items are shown.
            inside = shown and called in ('format', 'join')  # Of a text that is shown.
            yield from constants(function.value if inside else function, inside)
            for index, argument in enumerate(node.args):
                yield from constants(argument, inside or index in place)
            for keyword in node.keywords:
                yield from constants(keyword.value, keyword.arg in KEYWORDS)
            return
        if isinstance(node, ast.Dict):  # Options are {value: label}: only the labels are shown.
            for key, value in zip(node.keys, node.values):
                yield from constants(value, shown)
                if key is not None:
                    yield from constants(key, False)
            return
        if isinstance(node, ast.Subscript):  # Of a table, what it holds is shown and not the key.
            yield from constants(node.value, shown)
            yield from constants(node.slice, False)
            return
        if isinstance(node, (ast.Compare, ast.Lambda)):
            shown = False
        if isinstance(node, ast.IfExp):  # The condition is not shown, whatever hangs from it.
            yield from constants(node.test, False)
            yield from constants(node.body, shown)
            yield from constants(node.orelse, shown)
            return
        for child in ast.iter_child_nodes(node):
            yield from constants(child, shown)

    known = -1
    while len(carriers) > known:  # A variable may be shown through another one, or further down.
        known = len(carriers)
        literals = {}
        for node, shown in constants(tree, False):  # Seen twice in a = b = 'x'.
            literals[id(node)] = node, shown or literals.get(id(node), (node, False))[1]
    for node, shown in literals.values():
        text = node.value
        words = set(WORD.findall(text)) - SAME
        if text in UNSEEN | TERMS or not words:
            continue
        # A path, an identifier or a style rule is not a phrase, but words beside a path are, and
        # neither may have accents.
        plain = ' '.join(part for part in text.split() if not re.search(r'\w[/_]\w|://', part))
        technical = re.search('[=<>@]', text) or not set(WORD.findall(plain)) - SAME
        if (ACCENTED.search(text) or not technical and (
                shown or LABEL.match(text) or PHRASE.search(text) or FRAGMENT.match(text))):
            found.append('%s:%d: %r' % (name, node.lineno, text))
    return found


class Untranslated(unittest.TestCase):
    def test_every_visible_text_is_translated(self):
        found = []
        for path in sorted((ROOT / 'araradock').glob('*.py')) + [ROOT / 'arara-dock']:
            found += bypasses(path.read_text(encoding='utf8'), path.name)
        self.assertEqual(found, [], 'Wrap these in tr(), or in later() if made on import.')

    def test_browser_extension(self):
        """Read by the browser, so its texts are in the format of extensions."""
        for browser in ('chrome', 'firefox'):
            folder = ROOT / 'browser' / browser
            manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
            # As in the dock, English is for whoever has a language that is missing.
            self.assertEqual(manifest['default_locale'], i18n.FALLBACK)
            self.assertEqual((manifest['name'], manifest['description']),
                             ('__MSG_name__', '__MSG_description__'))
            said = {path.parent.name: {key: entry['message'] for key, entry in
                                       json.loads(path.read_text(encoding='utf8')).items()}
                    for path in folder.glob('_locales/*/messages.json')}
            self.assertEqual(set(said), set(i18n.LANGUAGES))
            self.assertEqual(said['pt_BR']['name'], 'Arara • Guias')
            self.assertEqual(said['en']['name'], 'Arara • Tabs')
            for texts in said.values():
                self.assertEqual(set(texts), {'name', 'description'})
            self.assertEqual(bypasses(repr(manifest)), [], browser)
        # The host is copied alone, without catalogs: its only message is in both languages.
        found = [text for text in bypasses((ROOT / 'browser/host').read_text(encoding='utf8'))
                 if 'Invalid request' not in text]  # That one answers a program, over D-Bus.
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], 'Use o registro.*Register the browser')

    def test_the_search_finds_what_it_should(self):
        for bad in ("x = 'Lixeira indisponível'", "label.set_text('Abrir')", "Gtk.Label(label='Abrir')",
                    "Gtk.Button(tooltip_text='Fechar')", "line('Rede', 'heading')",
                    "button('go-up', 'Subir', act)", "button('go-up', 'Subir ' + name, act)",
                    "put(label, f'{n} livres')", "error('Falhou')", "x = 'Abrir a pasta'", 
                    "PAIRS = [('Next', 'Seguinte')]",
                    "row('hide', tr('Ocultar'), {'none': 'Nunca'})", "ValueError('Ruim')",
                    "w.set_title('A' if on else 'Desligado')", "print('Erro:', exc)",
                    "dialog.add_buttons('Fixar', 1)", "x.set_text(' · '.join(['Um', y]))",
                    "stack.add_titled(box, 'apps', 'Aplicativos')", "x.set_text('{} itens'.format(2))",
                    # Joined to something else, or with more than letters.
                    "x = 'Contador: ' + n", "x = 'Progresso: %d%%' % n", "x = 'Mais %d janelas' % n",
                    "x = 'Janela %d' % n", "x = f'Bateria: {n}%'", "x = 'Pasta ' + name",
                    "x = 'Lixeira: 1 item'", "x = f'Lixeira: {n} itens'", "x = str(n) + ' itens'",
                    "x = f'{n:.0f} livres'", "x = name + ' · seu'", "x = f'{n} min'",
                    "T = (later('Total'), 'Carga 1/5/15 min')", "T = ('Disco (/)',)",
                    "T = ('Pico (60 s)',)", "print('Verifique ~/.config/arara-dock/settings.json:')",
                    # Through a variable, a table or an attribute.
                    "def f(path):\n name = 'Pasta ' + path\n tile.get_accessible().set_name(name)",
                    "def f(n):\n text = 'Janela %d' % n\n tile.set_tooltip_text(text)",
                    "def f():\n text = 'desligada'\n x.set_text(text)",
                    "def f():\n text = tr('Rede')\n text += 'desligada'\n x.set_text(text)",
                    "def f():\n state = 'nenhuma'\n text = f'({state})'\n x.set_text(text)",
                    "def f():\n kind, n = 'janela', 2\n x.set_text('%d %s' % (n, kind))",
                    "def f():\n text = '{} guia'\n x.set_text(text.format(2))",
                    "def f():\n parts = []\n parts.append('completa')\n x.set_text(' '.join(parts))",
                    "def f():\n text = other = 'desligada'\n x.set_text(text)",
                    "def f():\n text = 'desligada'\n def g():\n  x.set_text(text)",
                    "STATE = {'Full': 'completa'}\ndef f(s):\n x.set_text(STATE[s])",
                    "def f(self):\n self.kind = 'guia' if tabs else 'janela'\n"
                    "def g(self):\n self.count.set_text(self.kind)"):
            self.assertTrue(bypasses(bad), bad)
        self.assertEqual(len(bypasses("x = 'guia' if tabs else 'janela'\ny.set_text(x)")), 2)

    def test_the_search_leaves_the_rest_alone(self):
        for good in ("line(tr('Rede'), 'heading')", "TITLES = (later('Relógio'),)", "'''Não é visível'''",
                     "label.set_text(trn('{count} guia', '{count} guias', 2).format(count=2))",
                     "x.set_text('—')", "x.set_text(f'{value:.0f}% · {size} GiB')",
                     "if status == 'Playing': pass", "bus.call('org.freedesktop.DBus', 'ListNames')",
                     "row('hide', tr('Ocultar'), {'none': tr('Nunca')})",
                     "x.set_text(names['first'])", "Entry = namedtuple('Entry', 'id name shown')",
                     "Gtk.Window(title='Arara Dock')",
                     "def f():\n name = 'folder'\n icon(name)\n x.set_text(tr('Pasta'))",
                     # The same name in another function is another variable.
                     "def f():\n name = 'folder'\n icon(name)\ndef g(name):\n x.set_text(name)",
                     "x = '~/.config/arara-dock/settings.json'", "x = 'Gtk/FontName'",
                     "def f():\n key = 'first'\n x.set_text(names[key])"):
            self.assertEqual(bypasses(good), [], good)


if __name__ == '__main__':
    unittest.main()
