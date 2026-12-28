"""Clipboard history kept in memory only. Toolkit-free; nothing here touches the disk."""
import hashlib
import os
from collections import deque

LIMIT = 15
MAX_BYTES = 64 * 1024  # larger copies are documents, not snippets
SECRET = 'x-kde-passwordManagerHint'  # set by password managers on what must not be kept
TEXT = frozenset(('UTF8_STRING', 'STRING', 'TEXT', 'COMPOUND_TEXT', 'text/plain',
                  'text/plain;charset=utf-8'))
# A file manager also offers the paths of copied files as text.
FILES = frozenset(('text/uri-list', 'x-special/gnome-copied-files',
                   'application/x-kde-cutselection'))


def secret(targets):
    return SECRET in targets


def wanted(targets):
    """Is this plain text: not marked secret, not files and not a picture?"""
    names = set(targets)
    return (not secret(names) and bool(names & TEXT) and not names & FILES
            and not any(name.startswith('image/') for name in names))


def shorten(text, limit=64):
    """One line for a row."""
    head = text.lstrip()[:limit * 4]
    line = ' '.join(head.split())
    if len(line) <= limit and not text.lstrip()[limit * 4:].strip():
        return line
    return line[:limit - 1] + '…'


class History:
    """The newest texts first, without repeats."""
    def __init__(self, limit=LIMIT, max_bytes=MAX_BYTES):
        self.entries = []
        self.limit, self.max_bytes = limit, max_bytes
        # A clipboard manager may offer a secret again without its mark, once the password
        # manager is gone. A salted digest recognises it without keeping the text.
        self.salt = os.urandom(16)
        self.refused = deque(maxlen=32)

    def digest(self, text):
        return hashlib.sha256(self.salt + text.encode('utf-8', 'replace')).digest()

    def add(self, text):
        """True if the list changed."""
        if (not text or text.isspace() or len(text) > self.max_bytes
                or len(text.encode('utf-8', 'replace')) > self.max_bytes
                or self.digest(text) in self.refused or self.entries[:1] == [text]):
            return False
        if text in self.entries:
            self.entries.remove(text)
        self.entries.insert(0, text)
        del self.entries[self.limit:]
        return True

    def refuse(self, text):
        """Never keep this text; True if it had to be removed."""
        if not text or len(text) > self.max_bytes:  # Too long to be ever added.
            return False
        self.refused.append(self.digest(text))
        if text in self.entries:
            self.entries.remove(text)
            return True
        return False

    def clear(self):
        self.entries.clear()
