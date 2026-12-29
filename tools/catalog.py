#!/usr/bin/python3
"""Keep the translation catalogs in step with the code, without gettext's own tools.

    tools/catalog.py            update every .po with the strings of the code, then its .mo
    tools/catalog.py --check    change nothing; fail if a file is out of date or incomplete

The source language is Brazilian Portuguese. To add a language, create
araradock/locale/<code>/LC_MESSAGES/arara-dock.po with the header of the English one, run this,
fill in the empty msgstr lines, run it again and list the language in araradock/i18n.py.
Only what this project uses of the format is understood: no contexts and no fuzzy entries.
"""
import ast
import json
import struct
import sys
from collections import namedtuple
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'araradock'
WRAPPERS = {'tr': 1, 'later': 1, 'trn': 2}  # function name -> leading arguments that are text

# plural is None for a text without a number; places are the files it is used in.
Entry = namedtuple('Entry', 'plural texts places')


def text_of(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def called(node):
    """Name of the function called; None for a method, which may only share the name."""
    return getattr(node.func, 'id', None)


def strings(package=PACKAGE):
    """{msgid: Entry} of all that can be translated, in the order of the code."""
    found = {}

    def add(one, many, place):
        known = found.get(one)
        if known and many and known.plural and known.plural != many:
            raise SystemExit('%s: two plurals for %r' % (place, one))
        places = known.places if known else ()
        found[one] = Entry(many or (known and known.plural), (),
                           places + ((place,) if place not in places else ()))

    for path in sorted(package.glob('*.py')):
        for node in sorted((n for n in ast.walk(ast.parse(path.read_text(encoding='utf8')))
                            if isinstance(n, ast.Call) and called(n) in WRAPPERS),
                           key=lambda n: (n.lineno, n.col_offset)):
            texts = [text_of(argument) for argument in node.args[:WRAPPERS[called(node)]]]
            if all(texts):
                add(texts[0], texts[1] if len(texts) > 1 else None, 'araradock/' + path.name)
            elif not isinstance(node.args[0], (ast.Name, ast.Attribute, ast.Subscript)):
                # tr(spec.title) is fine: the title was marked with later(). An f-string is not.
                raise SystemExit('araradock/%s:%d: %s() needs a plain string' % (
                    path.name, node.lineno, called(node)))
    for path in sorted(package.glob('palettes/*.json')):
        add(json.loads(path.read_text(encoding='utf8'))['name'], None,
            'araradock/palettes/' + path.name)
    return found


def quote(text):
    """A text as .po lines, broken after each line break as gettext does."""
    def escape(part):
        return '"%s"' % part.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
    parts = text.splitlines(True)
    return escape(text) if len(parts) < 2 else '\n'.join(['""'] + list(map(escape, parts)))


def parse(source):
    """{msgid: Entry} of a .po, with the header under the empty msgid."""
    entries, fields, field = {}, {}, None

    def close():
        if 'msgid' in fields:
            texts = tuple(fields[key] for key in sorted(fields) if key.startswith('msgstr'))
            entries[fields['msgid']] = Entry(fields.get('msgid_plural'), texts, ())
        fields.clear()

    for line in source.splitlines() + ['']:
        line = line.strip()
        if line.startswith('msgid '):
            close()
        if line.startswith('msg'):
            field, _, line = line.partition(' ')
            fields[field] = ''
        if line.startswith('"'):
            fields[field] += ast.literal_eval(line)  # The same escapes as in Python.
    close()
    return entries


def write(entries):
    """Text of a .po. File names without line numbers, so that moving code changes nothing."""
    blocks = []
    for msgid, (plural, texts, places) in entries.items():
        lines = ['#: ' + place for place in places] + ['msgid ' + quote(msgid)]
        if plural:
            lines.append('msgid_plural ' + quote(plural))
            lines += ['msgstr[%d] %s' % (n, quote(text)) for n, text in enumerate(texts)]
        else:
            lines.append('msgstr ' + quote(texts[0]))
        blocks.append('\n'.join(lines) + '\n')
    return '\n'.join(blocks)


def merge(old, found):
    """The strings of the code with the translations there are; those out of use are dropped."""
    merged = {'': old['']}
    for msgid, entry in found.items():
        known = old.get(msgid)
        size = 2 if entry.plural else 1
        texts = known.texts if known and len(known.texts) == size else ('',) * size
        merged[msgid] = entry._replace(texts=texts)
    return merged


def compiled(entries):
    """Bytes of the .mo: two tables of (length, offset), then the texts, each ended by a zero."""
    rows = sorted(('\0'.join(filter(None, (msgid, entry.plural))).encode('utf8'),
                   '\0'.join(entry.texts).encode('utf8'))
                  for msgid, entry in entries.items() if all(entry.texts))
    data, place = b'', 28 + 16 * len(rows)
    tables = []
    for column in (0, 1):
        for row in rows:
            tables += [len(row[column]), place + len(data)]
            data += row[column] + b'\0'
    header = 0x950412de, 0, len(rows), 28, 28 + 8 * len(rows), 0, place
    return struct.pack('<%dI' % (7 + len(tables)), *header, *tables) + data


def missing(entries):
    return [msgid for msgid, entry in entries.items() if not all(entry.texts)]


def main(check=False):
    found, problems = strings(), []
    for path in sorted(PACKAGE.glob('locale/*/LC_MESSAGES/*.po')):
        source = path.read_text(encoding='utf8')
        entries = merge(parse(source), found)
        for target, data in ((path, write(entries).encode('utf8')),
                             (path.with_suffix('.mo'), compiled(entries))):
            if target.exists() and target.read_bytes() == data:
                continue
            if check:
                problems.append('%s is out of date: run tools/catalog.py' % target.relative_to(ROOT))
            else:
                target.write_bytes(data)
        problems += ['%s: no translation for %r' % (path.relative_to(ROOT), msgid)
                     for msgid in missing(entries)]
    return problems


if __name__ == '__main__':
    sys.exit('\n'.join(main(check='--check' in sys.argv[1:])) or None)
