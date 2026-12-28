"""What can be dropped on the dock and how the pinned list is edited. No toolkit needed.

Everything here treats a drop as untrusted text: any program can start a drag with any URI.
"""
import os
import re
import shlex
import stat
from urllib.parse import unquote, urlsplit

# A window's class-based key never keeps an underscore (see core.normalize) and desktop ids
# end in .desktop, so a separator entry can collide with neither.
SEPARATOR = re.compile(r'separator_[0-9]{1,4}')
MAX_URIS, MAX_URI = 64, 8192
APP_SCHEMES = ('application', 'applications')  # What some menus drag instead of a file.
REMOTE_SCHEMES = ('http', 'https', 'ftp', 'ftps', 'sftp', 'smb', 'dav', 'davs')

# Programs whose argument is code to run, not a document to show.
RUNNERS = re.compile(r'(sh|bash|dash|zsh|fish|ksh|csh|tcsh|busybox|python[\d.]*|perl[\d.]*|'
                     r'ruby[\d.]*|lua[\d.]*|php[\d.]*|node|nodejs|java|javaws|mono|gjs|pwsh|'
                     r'wine(64|-stable|-development)?|wineconsole|proton|sudo|pkexec|su|gio|'
                     r'xdg-open|exo-open|gtk-launch|nohup|nice|ionice|setsid|stdbuf|timeout|xargs|'
                     r'x-terminal-emulator|xterm)')
# An application that declares one of these runs or installs what it is given.
PROGRAM_TYPES = frozenset('application/' + name for name in (
    'x-ms-dos-executable', 'x-msdownload', 'x-msi', 'x-ms-shortcut', 'x-bat', 'x-java-archive',
    'java-archive', 'x-executable', 'x-sharedlib', 'x-appimage', 'vnd.appimage',
    'x-iso9660-appimage'))
PROGRAM_SUFFIXES = ('.appimage', '.bat', '.cmd', '.com', '.desktop', '.exe', '.jar', '.msi',
                    '.lnk', '.py', '.run', '.sh')


def is_separator(value):
    return isinstance(value, str) and SEPARATOR.fullmatch(value) is not None


def new_separator(pins):
    """A separator entry not in pins yet: every entry of the list is unique."""
    number = 1
    while 'separator_%d' % number in pins:
        number += 1
    return 'separator_%d' % number


def move(pins, source, target):
    """Drag source onto target: it takes target's place, pushing target towards the gap."""
    pins = list(pins)
    if source != target and source in pins and target in pins:
        index = pins.index(target)
        pins.remove(source)
        pins.insert(index, source)
    return pins


def insert(pins, keys, before=None):
    """pins with keys placed before the entry before, or at the end. Present keys move."""
    keys = list(dict.fromkeys(keys))
    pins = list(pins)
    index = pins.index(before) if before in pins else len(pins)
    head = [key for key in pins[:index] if key not in keys]
    return head + keys + [key for key in pins[index:] if key not in keys]


def following(pins, key):
    """The entry after key, or None: "after key" expressed as "before the next one"."""
    index = pins.index(key) + 1 if key in pins else len(pins)
    return pins[index] if index < len(pins) else None


def clean_uris(uris):
    """The dropped URIs worth looking at: bounded in number and size, no control characters."""
    return [uri for uri in list(uris or ())[:MAX_URIS]
            if isinstance(uri, str) and 0 < len(uri) <= MAX_URI
            and not any(ord(char) < 32 or ord(char) == 127 for char in uri)]


def parts(uri):
    try:
        return urlsplit(uri)
    except ValueError:  # Such as an unclosed IPv6 bracket.
        return None


def local_path(uri):
    """The absolute path of a file URI of this machine, or None."""
    found = parts(uri)
    if (not found or found.scheme != 'file' or found.netloc not in ('', 'localhost')
            or found.query or found.fragment):  # A literal ? or # must arrive escaped.
        return None
    path = unquote(found.path, errors='surrogateescape')
    return os.path.normpath(path) if path.startswith('/') and '\0' not in path else None


def openable(uri):
    """Whether a URI may be handed to an application: a local file or a plain remote one.

    Any other scheme can mean an action to whoever handles it, so none is passed on.
    """
    if local_path(uri):
        return True
    found = parts(uri)
    return bool(found and found.scheme in REMOTE_SCHEMES and found.netloc
                and not found.netloc.startswith('-'))


def desktop_id(uri, folders):
    """The desktop id a dropped item names, or None. The caller checks that it is installed.

    folders are the applications directories. Only the name is ever taken from the item: a
    file elsewhere, such as a shortcut on the desktop, stands for the installed entry with
    the same name, and what the file says inside is never read or run.
    """
    found = parts(uri)
    if not found:
        return None
    if found.scheme in APP_SCHEMES:
        name = unquote(found.netloc or found.path).strip('/')
    else:
        path = local_path(uri)
        if not path:
            return None
        name = os.path.basename(path)
        for folder in folders:
            prefix = os.path.normpath(folder) + '/'
            if path.startswith(prefix):  # Subdirectories are part of the id.
                name = path[len(prefix):].replace('/', '-')
                break
    valid = name.endswith('.desktop') and len(name) > len('.desktop') and name.isprintable()
    return name if valid and '/' not in name else None


def runs_code(commandline):
    """Whether an Exec line runs what it is given. Anything unreadable counts as if it did."""
    try:
        words = shlex.split(commandline or '')
    except ValueError:
        return True
    if words and os.path.basename(words[0]) == 'env':  # Snap entries start with it.
        words = words[1:]
        while words and '=' in words[0]:
            words = words[1:]
        if words and words[0].startswith('-'):
            return True
    if not words:
        return True
    program = os.path.basename(words[0])
    if program == 'flatpak':
        program = next((os.path.basename(word[10:]) for word in words
                        if word.startswith('--command=')), program)
    return RUNNERS.fullmatch(program) is not None


def is_program(path):
    """Whether a file is something that runs: by name, permission or first bytes."""
    if path.lower().endswith(PROGRAM_SUFFIXES):
        return True
    try:
        mode = os.stat(path).st_mode
        if not stat.S_ISREG(mode):  # A folder is not; a pipe or device must not be opened.
            return not stat.S_ISDIR(mode)
        if mode & 0o111:
            return True
        with open(path, 'rb') as source:
            head = source.read(4)
    except (OSError, ValueError):
        return True  # What cannot be inspected is not assumed harmless.
    return head[:2] in (b'#!', b'MZ') or head == b'\x7fELF'


def files_to_open(uris, commandline, types, remote):
    """The dropped URIs an application may receive; empty when the drop must be refused.

    commandline, types and remote are the entry's Exec line, MIME types and URI support.
    """
    if runs_code(commandline):
        return []
    found = [uri for uri in clean_uris(uris) if openable(uri) and (remote or local_path(uri))]
    if PROGRAM_TYPES.intersection(types or ()):
        found = [uri for uri in found if local_path(uri) and not is_program(local_path(uri))]
    return found
