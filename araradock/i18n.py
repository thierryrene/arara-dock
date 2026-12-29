"""The language of the interface. No GTK here.

The strings in the code are Brazilian Portuguese, so that language needs no catalog. Any other one
is read once, when the dock starts or the preference changes; after that a string costs a
dictionary lookup. The catalogs are made by tools/catalog.py from the .po files beside them.
"""
import gettext
import os
import struct
from io import BytesIO
from pathlib import Path

DOMAIN = 'arara-dock'
FOLDER = Path(__file__).with_name('locale')  # The same in a checkout and when installed.
SOURCE, FALLBACK = 'pt_BR', 'en'
# Each one by its own name, so that it can be found from any other language.
LANGUAGES = {'pt_BR': 'Português (Brasil)', 'en': 'English'}

language, catalog = SOURCE, gettext.NullTranslations()


def supported(name):
    """The language that serves a locale such as pt_PT.UTF-8, or None."""
    code = name.replace('-', '_').partition('.')[0].partition('@')[0]
    if code in LANGUAGES:
        return code
    family = code.partition('_')[0]
    return next((key for key in LANGUAGES if key.partition('_')[0] == family), None)


def session(env=os.environ):
    """The language of the session, by the rules of GNU gettext; English if we lack it."""
    locale = env.get('LC_ALL') or env.get('LC_MESSAGES') or env.get('LANG') or 'C'
    names = [locale]
    if locale not in ('C', 'POSIX'):  # There a list of preferred languages does not count.
        names = env.get('LANGUAGE', '').split(':') + names
    return next(filter(None, map(supported, names)), FALLBACK)


def read(code):
    """The catalog of a language; OSError if it is missing or damaged."""
    if code == SOURCE:
        return gettext.NullTranslations()
    path = FOLDER / code / 'LC_MESSAGES' / (DOMAIN + '.mo')
    data = path.read_bytes()
    try:
        if data[-2:-1] == b'\0':
            # Its last text is never empty. Zeros are what a power cut leaves of a file, and they
            # would pass for texts that GTK then refuses.
            raise ValueError()
        return gettext.GNUTranslations(BytesIO(data))
    except (struct.error, ValueError, LookupError) as exc:
        # An empty file, one cut short, or bytes that are no text, charset or plural rule.
        raise OSError(str(path)) from exc


def load(code):
    """(language, catalog), or those of the source language if the catalog cannot be read."""
    try:
        return code, read(code)
    except OSError:  # That must not keep the dock from opening, or an entry from being written.
        return SOURCE, gettext.NullTranslations()


def use(choice='auto'):
    """Speak the language chosen in the preferences; 'auto' is the one of the session."""
    global language, catalog
    code = choice if choice in LANGUAGES else session()
    if code != language:
        language, catalog = load(code)


def tr(text):
    """The text in the language in use. Fill in what varies afterwards, with format()."""
    return catalog.gettext(text)


def trn(one, many, count):
    return catalog.ngettext(one, many, count)


def later(text):
    """Marks a text of a table made on import, to be translated where it is shown."""
    return text


# As a short date shows them: 26/12 in Portuguese, 26 Dec in English.
MONTHS = (later('01'), later('02'), later('03'), later('04'), later('05'), later('06'),
          later('07'), later('08'), later('09'), later('10'), later('11'), later('12'))


def short_date(when, year=False):
    text = tr('{day:02d}/{month}/{year}') if year else tr('{day:02d}/{month}')
    return text.format(day=when.day, month=tr(MONTHS[when.month - 1]), year=when.year)
