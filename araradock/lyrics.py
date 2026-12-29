"""Lyrics from LRCLIB (lrclib.net/docs), asked only on explicit opt-in. Nothing goes to disk."""
import json
import re
import time
from bisect import bisect_right
from collections import OrderedDict, namedtuple
from urllib.parse import urlencode

from .bounded import bounded

HOST = 'lrclib.net'
AGENT = 'Arara Dock'
LIMIT = 1024 * 1024
TIMEOUT = 8
RECENT = 32
MAX_WAIT = 3600  # seconds; a server cannot turn lyrics off for good
TAG = re.compile(r'\[(\d{1,3}):([0-5]?\d)(?:[.:](\d{1,3}))?\]')

# kind: synced, plain, instrumental, missing or failed. lines: ((seconds, text), ...).
Lyrics = namedtuple('Lyrics', 'kind lines text', defaults=((), ''))
MISSING, FAILED = Lyrics('missing'), Lyrics('failed')

blocked_until = 0  # Set by a 429: the server says how long to stay away.


def parse(text):
    """Timed lines of an LRC text, in order. Lines without a time tag are not lyrics."""
    lines = []
    for row in text.splitlines():
        row, times = row.strip(), []
        match = TAG.match(row)
        while match:
            minutes, seconds, fraction = match.groups(default='')
            times.append(int(minutes) * 60 + int(seconds) + float('0.' + (fraction or '0')))
            row = row[match.end():].lstrip()
            match = TAG.match(row)
        lines += [(at, row) for at in times]
    return tuple(sorted(lines, key=lambda line: line[0]))


def current(lines, position):
    """Index of the line being sung at position (seconds); -1 before the first one."""
    return bisect_right([at for at, _ in lines], position) - 1


def request(title, artist, album='', duration=0):
    """Path of the lookup for a track, or None if it cannot be identified."""
    title, artist, album = title.strip(), artist.strip(), album.strip()
    if not title or not artist:
        return None
    query = {'track_name': title, 'artist_name': artist}
    if album:
        query['album_name'] = album
    if 1 <= round(duration) <= 3600:  # The range the API accepts.
        query['duration'] = round(duration)
    return '/api/get?' + urlencode(query)


def interpret(status, body):
    if status == 404:
        return MISSING
    if status != 200 or len(body) > LIMIT:
        return FAILED
    try:
        data = json.loads(body.decode('utf8'))
    except (ValueError, RecursionError):
        return FAILED
    if not isinstance(data, dict):
        return FAILED
    if data.get('instrumental') is True:
        return Lyrics('instrumental')
    synced, plain = data.get('syncedLyrics'), data.get('plainLyrics')
    lines = parse(synced) if isinstance(synced, str) else ()
    if any(text for _, text in lines):
        return Lyrics('synced', lines)
    if isinstance(plain, str) and plain.strip():
        return Lyrics('plain', text=plain.strip())
    return MISSING


def fetch(path):
    """One GET to the fixed host; redirects are not followed. Blocks: use a worker thread."""
    global blocked_until
    import http.client  # On first use: a dock with lyrics off never loads the HTTP client.
    if time.monotonic() < blocked_until:
        return FAILED
    connection = http.client.HTTPSConnection(HOST, timeout=TIMEOUT)
    try:
        connection.request('GET', path, headers={'User-Agent': AGENT, 'Accept': 'application/json'})
        response = connection.getresponse()
        if response.status == 429:
            wait = (response.getheader('Retry-After') or '').strip()
            blocked_until = time.monotonic() + (min(int(wait), MAX_WAIT) if wait.isdecimal() else 60)
        return interpret(response.status, bounded(response, LIMIT))
    except (OSError, ValueError, http.client.HTTPException):
        return FAILED
    finally:
        connection.close()


class Recent(OrderedDict):
    """The last few answers, "not found" included. A failure is not an answer."""

    def remember(self, key, lyrics):
        if lyrics.kind == 'failed':
            return
        self[key] = lyrics
        self.move_to_end(key)
        while len(self) > RECENT:
            self.popitem(last=False)
