"""The files an application itself opened, for the menu of its launcher.

The list of recent files is read when a menu opens and let go at once: a Gtk.RecentManager that
is kept watches the file and reads all of it again at every change.
"""
import os
import re
import shlex
from collections import Counter

from .pins import local_path
from .widgets import Gtk

LIMIT = 5
# What runs a script or a module: the program is what comes after it.
INTERPRETERS = re.compile(r'(python|ruby|perl)[\d.]*|gjs|java|node')
ALIASES = {'soffice': 'libreoffice', 'soffice.bin': 'libreoffice'}
# Mounts that answer over a network or a daemon: asking about a file there may hang the dock.
REMOTE = re.compile(r'nfs|cifs|smb|9p$|afs$|ceph|glusterfs|davfs|autofs|fuse\.(?!portal)')


def program(commandline):
    """The names under which the program of an Exec line may register what it opens."""
    try:
        words = shlex.split(commandline or '')
    except ValueError:
        return set()
    while words:
        word = words.pop(0)
        name = os.path.basename(word)
        if word in ('-u', '--unset', '-C', '--chdir'):  # An option of env and its value.
            del words[:1]
            continue
        if name == 'env' or word.startswith('-') or re.match(r'\w+=', word) or word == 'exec':
            continue
        if name in ('sh', 'bash') and words[:1] == ['-c']:
            return program(words[1]) if len(words) > 1 else set()
        if name in ('flatpak', 'snap') and words[:1] == ['run']:
            # Inside the sandbox it is known by its command, outside by the application's id.
            found = {os.path.basename(w.partition('=')[2]) for w in words
                     if w.startswith('--command=')}
            return found | set(next(([w] for w in words[1:] if not w.startswith('-')), []))
        if not INTERPRETERS.fullmatch(name):
            return {ALIASES.get(name, name)}
    return set()


def names(app):
    """What an application may call itself, lower case."""
    stem = (app.get_id() or '')
    stem = stem[:-len('.desktop')] if stem.endswith('.desktop') else stem
    found = {app.get_name(), app.get_display_name(), stem, stem.rpartition('.')[2]}
    return {name.casefold() for name in found if name and name != 'desktop'}


def opened(info, programs, known, matches):
    """When the application last registered this file, or None if it never did.

    matches keeps the answer for each registered name: splitting command lines is what costs, and
    a list of thousands of files holds only a few different applications.
    """
    found = []
    for name in info.get_applications():
        if name not in matches:
            command = info.get_application_info(name)[0]
            matches[name] = name.casefold() in known or bool(program(command) & programs)
        if matches[name]:
            found.append(info.get_application_info(name)[2])
    return max(found, default=None)


def remote_mounts(table='/proc/self/mounts'):
    try:
        with open(table, errors='surrogateescape') as lines:
            rows = [line.split() for line in lines]
    except OSError:
        return ()
    # The table writes spaces and the like as octal.
    return tuple(re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), row[1]).rstrip('/') + '/'
                 for row in rows if len(row) > 2 and REMOTE.match(row[2]))


def printable(text):
    return text.encode('utf-8', 'replace').decode()  # A name need not be valid UTF-8.


def short_folder(path, home):
    folder = os.path.dirname(path)
    if folder == home or folder.startswith(home + os.sep):
        folder = '~' + folder[len(home):]
    return printable(folder)


def labelled(paths, home):
    """(name, folder) of each path; files of the same name are told apart by their folder."""
    found = [(printable(os.path.basename(path)), short_folder(path, home)) for path in paths]
    counts = Counter(name for name, _ in found)
    pairs = Counter((name, os.path.basename(folder)) for name, folder in found)
    labels = []
    for name, folder in found:
        label = name if len(name) <= 48 else name[:31] + '…' + name[-16:]  # Keeps the extension.
        if counts[name] > 1:
            last = os.path.basename(folder)
            label += ' — ' + (last if last and pairs[name, last] == 1 else folder)
        labels.append((label, folder))
    return labels


def files(app, manager=None, home=None, remote=None, enabled=None):
    """(uri, name, folder) of the last files this application opened, the last one first."""
    if enabled is None:
        settings = Gtk.Settings.get_default()
        enabled = settings is None or settings.get_property('gtk-recent-files-enabled')
    commandline = app.get_commandline()
    # A web application shares the browser's program and opens no files of its own.
    if not enabled or not isinstance(commandline, str) or re.search(r'--app(-id)?=', commandline):
        return []
    manager = manager or Gtk.RecentManager()
    items = manager.get_items()
    del manager  # The last reference to one made here: it stops watching the file.
    if not items:
        return []
    programs, known = program(commandline), names(app)
    # LibreOffice is one program behind several launchers: each lists the types it declares.
    types = app.get_supported_types() if 'libreoffice' in programs else None
    found, matches = [], {}
    for info in items:
        uri = info.get_uri()
        if uri.startswith('file:'):
            when = opened(info, programs, known, matches)
            if (when is not None and not info.get_private_hint()
                    and (not types or info.get_mime_type() in types)):
                found.append((when, uri))
    remote = remote_mounts() if remote is None else remote
    home = home or os.path.expanduser('~')
    kept = []
    for _, uri in sorted(found, reverse=True):
        path = local_path(uri)
        if (path and not path.startswith(remote) and '/.gvfs/' not in path
                and os.path.isfile(path)):
            kept.append((uri, path))
            if len(kept) == LIMIT:
                break
    return [(uri, *label) for (uri, _), label in
            zip(kept, labelled([path for _, path in kept], home))]
