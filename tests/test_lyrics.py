"""Parsing and requests of araradock.lyrics, with canned answers: nothing here uses the network."""
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from araradock import lyrics
from araradock.core import DEFAULTS, validate

LRC = '[ar:Someone]\n[00:01.50]first\n[00:12.00][01:02.25] chorus\n[00:20.05]\n\nno tag\n'


def body(**fields):
    return json.dumps(fields).encode()


class Response:
    def __init__(self, status=200, data=b'', headers=()):
        self.status, self.data, self.headers = status, data, dict(headers)

    def read(self, limit):
        return self.data[:limit]

    def getheader(self, name):
        return self.headers.get(name)


class Parsing(unittest.TestCase):
    def test_time_tags(self):
        self.assertEqual(lyrics.parse(LRC), ((1.5, 'first'), (12, 'chorus'), (20.05, ''),
                                             (62.25, 'chorus')))
        self.assertEqual(lyrics.parse('just words'), ())

    def test_line_for_a_position(self):
        lines = lyrics.parse(LRC)
        for position, index in [(0, -1), (1.49, -1), (1.5, 0), (15, 1), (62.25, 3), (999, 3),
                                (13, 1), (2, 0)]:  # The last two: after seeking back.
            self.assertEqual(lyrics.current(lines, position), index, position)
        self.assertEqual(lyrics.current((), 3), -1)

    def test_request(self):
        url = urlsplit(lyrics.request('Song & more', 'A, B', 'Álbum', 200.6))
        self.assertEqual(url.path, '/api/get')
        self.assertEqual(parse_qs(url.query), {'track_name': ['Song & more'], 'artist_name': ['A, B'],
                                               'album_name': ['Álbum'], 'duration': ['201']})
        for duration in (0, 4000):
            self.assertEqual(lyrics.request('S', 'A', '', duration),
                             '/api/get?track_name=S&artist_name=A')
        self.assertIsNone(lyrics.request('', 'A'))
        self.assertIsNone(lyrics.request('S', '  '))

    def test_answers(self):
        synced = lyrics.interpret(200, body(syncedLyrics=LRC, plainLyrics='first'))
        self.assertEqual((synced.kind, len(synced.lines)), ('synced', 4))
        plain = lyrics.interpret(200, body(syncedLyrics=None, plainLyrics=' a\nb \n'))
        self.assertEqual((plain.kind, plain.text), ('plain', 'a\nb'))
        self.assertEqual(lyrics.interpret(200, body(instrumental=True)).kind, 'instrumental')
        self.assertEqual(lyrics.interpret(200, body(plainLyrics=None)), lyrics.MISSING)
        self.assertEqual(lyrics.interpret(404, body(name='TrackNotFound')), lyrics.MISSING)
        for status, data in [(200, b'<html>'), (200, b'[1]'), (200, b'\xff'), (503, b''),
                             (302, b''), (200, b' ' * (lyrics.LIMIT + 1))]:
            self.assertEqual(lyrics.interpret(status, data), lyrics.FAILED)


class Fetching(unittest.TestCase):
    def setUp(self):
        patcher = patch('http.client.HTTPSConnection')
        self.connection = patcher.start()
        self.addCleanup(patcher.stop)
        lyrics.blocked_until = 0
        self.addCleanup(setattr, lyrics, 'blocked_until', 0)

    def answer(self, *args):
        self.connection.return_value.getresponse.return_value = Response(*args)

    def test_fixed_host_and_generic_client(self):
        self.answer(200, body(plainLyrics='x'))
        self.assertEqual(lyrics.fetch('/api/get?x').kind, 'plain')
        self.connection.assert_called_once_with('lrclib.net', timeout=lyrics.TIMEOUT)
        self.connection.return_value.request.assert_called_once_with(
            'GET', '/api/get?x', headers={'User-Agent': 'Arara Dock', 'Accept': 'application/json'})

    def test_timeout(self):
        self.connection.return_value.getresponse.side_effect = TimeoutError
        self.assertEqual(lyrics.fetch('/api/get?x'), lyrics.FAILED)
        self.connection.return_value.close.assert_called_once_with()

    def test_retry_after_is_honored(self):
        self.answer(429, b'', {'Retry-After': '30'})
        with patch('araradock.lyrics.time.monotonic', return_value=100):
            self.assertEqual(lyrics.fetch('/a'), lyrics.FAILED)
            self.assertEqual(lyrics.fetch('/b'), lyrics.FAILED)
        self.assertEqual(self.connection.call_count, 1)
        self.answer(404)
        with patch('araradock.lyrics.time.monotonic', return_value=131):
            self.assertEqual(lyrics.fetch('/b'), lyrics.MISSING)

    def test_retry_after_is_bounded(self):
        for wait in ('9' * 400, '9' * 30):
            lyrics.blocked_until = 0
            self.answer(429, b'', {'Retry-After': wait})
            with patch('araradock.lyrics.time.monotonic', return_value=100):
                self.assertEqual(lyrics.fetch('/a'), lyrics.FAILED)
            self.assertEqual(lyrics.blocked_until, 100 + lyrics.MAX_WAIT)


class Cache(unittest.TestCase):
    def test_recent_answers(self):
        recent = lyrics.Recent()
        recent.remember('failed', lyrics.FAILED)
        for number in range(lyrics.RECENT + 1):
            recent.remember(number, lyrics.MISSING)
        self.assertEqual((len(recent), 0 in recent, 'failed' in recent), (lyrics.RECENT, False, False))


class Preference(unittest.TestCase):
    def test_off_by_default_and_boolean(self):
        self.assertIs(DEFAULTS['lyrics'], False)
        self.assertIs(validate({'lyrics': True})['lyrics'], True)
        with self.assertRaises(ValueError):
            validate({'lyrics': 1})


if __name__ == '__main__':
    unittest.main()
