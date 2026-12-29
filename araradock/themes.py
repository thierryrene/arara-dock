"""Themes as small data files: reading, validation and the light or dark choice. No GTK here.

A theme is one JSON object. body, rim and reflection are the three colours of the glass;
everything else is optional. Nothing in a theme file can stop the dock from opening: a bad
value falls back to the one of the plain dark or light theme.

With floating the bar has no body, only what is on it: the icons stand on the desktop, and each
tile on a plate of its own in the colour of body. The opacity the user chose is then the one of
the plates: PLATE for the least choice, so the text does not depend on the wallpaper, and up to
nearly solid for the greatest one, transparency being what the theme takes away from that.
"""
import json
import re
from collections import namedtuple
from pathlib import Path

from .i18n import later, tr

BUILTIN = Path(__file__).with_name('palettes')
SHIPPED_IDS = ('noite', 'oceano', 'neve', 'vidro', 'ameixa', 'mata', 'brasa', 'areia', 'lavanda',
               'transparente')
# The rest is the file name without .json. A surrogate stands for a byte that is not UTF-8, which
# neither GTK nor the settings file can hold.
USER_ID = re.compile(r'user:[^/\x00-\x1f\x7f\ud800-\udfff]{1,64}')
MAX_BYTES, MAX_USER, MAX_NAME = 64 * 1024, 64, 32
RANGES = dict(transparency=(0, .35), shine=(0, .4))

PLATE = .7  # least opacity of a plate: enough for text of the usual colours over any wallpaper
CHOICES = 65, 98  # The least and the greatest opacity of the preferences.

Theme = namedtuple('Theme', 'id name mode body rim reflection text accent panel transparency shine '
                            'floating', defaults=(False,))
# What a theme is drawn with: itself, the theme of its panels and the accent, if any.
Look = namedtuple('Look', 'theme panel accent')

# Last resort, and the source of whatever a file leaves out.
BASE = dict(
    dark=Theme('noite', 'Noite', 'dark', (37, 47, 68), (17, 23, 40), (169, 211, 255),
               (247, 251, 255), None, None, 0, .12),
    light=Theme('neve', 'Neve', 'light', (248, 252, 255), (219, 230, 246), (255, 255, 255),
                (17, 38, 65), None, None, 0, .12))

ACCENTS = dict(theme=later('Do tema'), blue=later('Azul'), teal=later('Turquesa'),
               green=later('Verde'), orange=later('Laranja'), pink=later('Rosa'),
               purple=later('Roxo'))
ACCENT_RGB = dict(blue=(108, 182, 255), teal=(74, 222, 200), green=(126, 214, 110),
                  orange=(255, 164, 82), pink=(255, 128, 180), purple=(182, 150, 255))
SELECTION = (167, 207, 255)  # Selected rows and focus rings when nothing asks for an accent.
SELECTED = .22  # Strength of that colour behind a selected row, as in the stylesheet.
MARK = (100, 235, 214)  # The dot beside the active window and the filled part of a progress bar.
LIGHT_SELECTION, LIGHT_MARK = (20, 98, 168), (13, 122, 98)  # Both of them on a light panel.
# The curves and arrows of a panel, download first, and the filled part of its core bars.
CURVES = dict(dark=((84, 237, 199), (112, 189, 255)), light=((13, 122, 98), (20, 98, 168)))
CORE = dict(dark=(88, 229, 204), light=(10, 106, 85))
CORE_TRACK = .17  # Strength of the text colour behind them, as in the stylesheet.
BLACK, WHITE = (0, 0, 0), (255, 255, 255)
# What the launchers draw on top of any icon brings its own background, the same on every theme.
TRACK, TRACK_ALPHA = (8, 18, 36), .86
BADGE = ((220, 48, 72), (196, 28, 58))  # Dark enough for the small white digits.
DARK_NAME = re.compile(r'dark(?!er)|black(?:$|[-_])|inverse$', re.IGNORECASE)


def colour(value):
    if isinstance(value, str) and re.fullmatch('#[0-9a-fA-F]{6}', value):
        return tuple(int(value[i:i+2], 16) for i in (1, 3, 5))
    return None


def hexadecimal(rgb):
    return '#%02x%02x%02x' % tuple(rgb)


def mix(under, over, alpha):
    return tuple(u*(1-alpha) + o*alpha for u, o in zip(under, over))


def luminance(rgb):
    linear = [n/255/12.92 if n/255 <= .04045 else ((n/255+.055)/1.055)**2.4 for n in rgb]
    return .2126*linear[0] + .7152*linear[1] + .0722*linear[2]


def contrast(first, second):
    """WCAG contrast ratio of two 0-255 colours."""
    low, high = sorted((luminance(first), luminance(second)))
    return (high+.05) / (low+.05)


def middle(theme):
    """The body halfway down the bar, between the gradient stops at 0 and .68."""
    return mix(theme.body, theme.rim, .5/.68)


def plate(theme, opacity):
    """Opacity of what is behind each tile of a floating theme."""
    low, high = CHOICES
    return PLATE + (1-PLATE) * (1-theme.transparency) * (opacity-low) / (high-low)


def ground(theme):
    """What the text of the bar is read on: the body or, with none, the thinnest plate over the
    wallpaper that suits it least."""
    if theme.floating:
        return mix(BLACK if theme.mode == 'light' else WHITE, theme.body, PLATE)
    return middle(theme)


def shift(rgb, ground, towards, ratio=3):
    """rgb, moved towards another colour only as far as needed to show on the ground."""
    for step in range(11):
        shade = tuple(map(round, mix(rgb, towards, step / 10)))
        if contrast(shade, ground) >= ratio:
            break
    return shade


def legible(rgb, theme):
    """rgb, moved towards white or black only as far as needed to show on the theme."""
    return shift(rgb, middle(theme), BLACK if theme.mode == 'light' else WHITE)


def faintest(theme):
    """The part of a panel where its text shows least: the light end of a dark body, or the dark
    end of a light one. In between only when the text is lighter than one end and darker than the
    other."""
    return min((mix(theme.body, theme.rim, step / 10) for step in range(11)),
               key=lambda rgb: contrast(theme.text, rgb))


def ink(rgb):
    """Black or white, whichever reads better on a mark filled with rgb."""
    return max((BLACK, WHITE), key=lambda tone: contrast(tone, rgb))


def readable(theme):
    return contrast(theme.text, faintest(theme)) >= 4.5


def indoors(theme):
    """The theme as its panels are drawn: itself, unless its own colours fail there.

    A bar without a body shows no rim, and a file may say anything, so the text may suit neither.
    Then the usual text colours are tried and, when nothing reads on both ends of the body, the
    panel is all of one end. The mode is what the colours are, not what the file calls them.
    """
    if not readable(theme):
        usual = [BASE[mode].text for mode in (theme.mode, 'dark', 'light')]
        flat = [theme._replace(body=end, rim=end) for end in (theme.body, theme.rim)]
        theme = next(filter(readable, [theme._replace(text=text) for text in usual] + flat +
                            [flat[0]._replace(text=ink(theme.body))]))
    mode = 'light' if luminance(theme.body) > luminance(theme.text) else 'dark'
    return theme if mode == theme.mode else theme._replace(mode=mode)


def parse(data, theme_id, default_name):
    """(theme or None, problems). Only a file that is not a version 1 object is refused."""
    if not isinstance(data, dict):
        return None, [tr('não é um objeto JSON')]
    if data.get('version', 1) != 1:
        return None, [tr('versão de formato desconhecida')]
    problems = []
    mode = data.get('mode', 'dark')
    if mode not in ('dark', 'light'):
        problems.append(tr('mode: use "dark" ou "light"'))
        mode = 'dark'
    base = BASE[mode]
    values = dict(id=theme_id, mode=mode)
    name = data.get('name', default_name)
    if not isinstance(name, str) or not name.strip() or not name.isprintable():
        problems.append(tr('name: texto inválido'))
        name = default_name
    values['name'] = name.strip()[:MAX_NAME]
    for key in ('body', 'rim', 'reflection', 'text', 'accent'):
        values[key] = colour(data.get(key))
        required = key in ('body', 'rim', 'reflection')
        if values[key] is None:
            if key in data or required:
                problems.append(tr('{key}: use uma cor #rrggbb').format(key=key))
            values[key] = getattr(base, key)
    values['panel'] = data.get('panel')
    if not (values['panel'] is None or isinstance(values['panel'], str)):
        problems.append(tr('panel: use o identificador de um tema'))
        values['panel'] = None
    for key, (low, high) in RANGES.items():
        value = data.get(key, getattr(base, key))
        # Compared as they are: a long enough integer cannot be turned into a float.
        if type(value) not in (int, float) or not low <= value <= high:
            problems.append(tr('{key}: use um número de {low} a {high}').format(
                key=key, low=low, high=high))
            value = getattr(base, key)
        values[key] = value
    values['floating'] = data.get('floating', False)
    if type(values['floating']) is not bool:
        problems.append(tr('floating: use true ou false'))
        values['floating'] = False
    theme = Theme(**values)
    if contrast(theme.text, ground(theme)) < 4.5 or not readable(theme):
        problems.append(tr('text: contraste com o fundo abaixo de 4,5:1'))
    known = set(Theme._fields) - {'id'} | {'version'}
    problems += [tr('{key}: chave desconhecida').format(key=key) for key in sorted(set(data) - known)]
    return theme, problems


def read_theme(path, theme_id, default_name):
    try:
        if not path.is_file():  # Opening a pipe would block the dock.
            return None, [tr('não é um arquivo')]
        with path.open('rb') as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return None, [tr('arquivo grande demais')]
        data = json.loads(raw.decode('utf8'))
    except OSError as exc:
        return None, [exc.strerror or tr('ilegível')]
    except (ValueError, RecursionError):
        return None, [tr('JSON inválido')]
    return parse(data, theme_id, default_name)


def shipped(folder=BUILTIN):
    found = {}
    for key in SHIPPED_IDS:
        theme = read_theme(folder / (key + '.json'), key, key.capitalize())[0]
        found[key] = theme or BASE['dark']._replace(id=key, name=key.capitalize())
    return found


SHIPPED = shipped()


class Library:
    """The shipped themes plus whatever the user keeps in one folder."""
    def __init__(self, folder=None):
        self.folder, self.user = folder, {}

    def reload(self):
        """Read the folder again; returns the lines worth telling the user about.

        A file that no longer parses keeps its last good version, so a theme that is being
        edited does not flash back to the default on every save.
        """
        try:
            paths = sorted(p for p in self.folder.iterdir()
                           if p.suffix == '.json' and not p.name.startswith('.'))
        except (AttributeError, OSError):
            paths = []
        found, report = {}, []
        for path in paths[:MAX_USER]:
            key = 'user:' + path.stem
            if not USER_ID.fullmatch(key):
                report.append(tr('{name}: use um nome em UTF-8 com até 64 caracteres').format(
                    name=path.name))
                continue
            theme, problems = read_theme(path, key, path.stem)
            theme = theme or self.user.get(key)
            if theme:
                found[key] = theme
            report += ['%s: %s' % (path.name, problem) for problem in problems]
        self.user = found
        return report

    def find(self, key):
        return SHIPPED.get(key) or self.user.get(key)

    def names(self):
        names = {key: tr(theme.name) for key, theme in SHIPPED.items()}
        names.update((key, tr('{name} · seu').format(name=theme.name))
                     for key, theme in self.user.items())
        return names

    def compose(self, prefs, dark=True):
        """The look the preferences ask for; dark only matters while following the system."""
        key = prefs['theme']
        if prefs.get('follow_system'):
            key = prefs['theme_dark' if dark else 'theme_light']
        theme = self.find(key) or BASE['dark']
        # A panel is as light or dark as its bar. Light themes used to have to name a dark one.
        panel, named = indoors(theme), self.find(theme.panel)
        if named and indoors(named).mode == panel.mode:
            panel = indoors(named)
        choice = prefs.get('accent', 'theme')
        return Look(theme, panel, ACCENT_RGB.get(choice, theme.accent))


def unavailable(key):
    """Label of a theme the preferences name but no file provides, as short as the others."""
    return tr('{name} · indisponível').format(name=key.partition(':')[2][:MAX_NAME])


def look_of(prefs):
    """The dock stores the composed look in its preferences; anything else has a shipped one."""
    return prefs.get('look') or Library().compose(prefs)


def find(theme):
    """A Theme as given, or the shipped one of that id."""
    return theme if isinstance(theme, Theme) else SHIPPED.get(theme, BASE['dark'])


def indicator(look):
    """Colour of the running and active marks under the icons."""
    if look.accent:
        return legible(look.accent, look.theme)
    return (13, 31, 56) if look.theme.mode == 'light' else (255, 255, 255)


def progress(look):
    """Filled part of the progress bars. Its track is dark on light themes as well."""
    if look.accent:
        return shift(look.accent, mix(WHITE, TRACK, TRACK_ALPHA), WHITE)
    return MARK


def highlights(look):
    """(selection, mark) colours used inside the panels. The mark may be on a selected row."""
    if look.panel.mode == 'light':
        chosen, mark, towards = LIGHT_SELECTION, LIGHT_MARK, BLACK
    else:
        chosen, mark, towards = SELECTION, MARK, WHITE
    ground = faintest(look.panel)
    selection = shift(look.accent or chosen, ground, towards, 4)
    row = mix(ground, selection, SELECTED)
    return selection, shift(look.accent or mark, row, towards, 3.9)


def curves(look):
    """(download, upload, core bars) colours used inside the panels."""
    panel = look.panel
    ground, towards = faintest(panel), BLACK if panel.mode == 'light' else WHITE
    down, up = (shift(rgb, ground, towards, 3.3) for rgb in CURVES[panel.mode])
    return down, up, shift(CORE[panel.mode], mix(ground, panel.text, CORE_TRACK), towards, 3.3)


def spotlight(look):
    """Outline of the highlighted window: bright on every theme, for the screen is dimmed. What was
    white there is a middle grey, on which white itself has no more than 3.4:1."""
    return shift(look.accent, middle(BASE['dark']), WHITE, 9) if look.accent else SELECTION


def system_is_dark(scheme, gtk_theme):
    """color-scheme decides when the desktop has it and states a preference.

    GNOME 3.36 has no such key, so there the name of the GTK theme is all there is.
    """
    if scheme in ('prefer-dark', 'prefer-light'):
        return scheme == 'prefer-dark'
    return bool(DARK_NAME.search(gtk_theme or ''))
