"""Reading of covers, with invented images: nothing here uses the network or a display."""
import io
import os
import struct
import unittest
import zlib
from unittest.mock import Mock, patch

from araradock import covers, lyrics
from araradock.bounded import PIECE, bounded

COVER = 'https://i.scdn.co/image/ab67616d0000b273'


def png(width, height, rows=None):
    """A flat colour; with fewer rows than declared, the file ends before the image does."""
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    packer = zlib.compressobj(1)
    row = b'\0' + b'\x20\x80\xc0' * width
    data = b''.join(packer.compress(row) for _ in range(height if rows is None else rows)) + packer.flush()
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', data) + chunk(b'IEND', b''))


class Bounded(unittest.TestCase):
    def test_lengths_around_the_limit(self):
        limit = 3 * PIECE + 5
        for size, kept in [(0, 0), (10, 10), (PIECE, PIECE), (limit - 1, limit - 1), (limit, limit),
                           (limit + 1, limit + 1), (9 * limit, limit + 1)]:
            data = os.urandom(size)
            self.assertEqual(bounded(io.BytesIO(data), limit), data[:kept], size)

    def test_never_asks_for_more_than_a_piece_and_stops_past_the_limit(self):
        response = Mock(read=Mock(side_effect=lambda size: b'x' * size))
        self.assertEqual(len(bounded(response, 2 * PIECE)), 2 * PIECE + 1)
        self.assertEqual([call[0][0] for call in response.read.call_args_list], [PIECE, PIECE, 1])

    def test_no_declared_length(self):
        """Such an answer comes in parts of any size and ends with an empty one."""
        parts = [b'abc', b'd' * 100, b'e', b'']
        response = Mock(length=None, read=Mock(side_effect=parts))
        self.assertEqual(bounded(response, 1000), b''.join(parts))

    def test_failure_half_way(self):
        with self.assertRaises(ConnectionResetError):
            bounded(Mock(read=Mock(side_effect=[b'abc', ConnectionResetError])), 1000)


class Answers(unittest.TestCase):
    """The callers refuse what they refused before."""

    def setUp(self):
        patcher = patch('http.client.HTTPSConnection')
        self.connection = patcher.start()
        self.addCleanup(patcher.stop)

    def answer(self, read):
        response = Mock(status=200, read=read)
        response.headers.get_content_type.return_value = 'image/png'
        self.connection.return_value.getresponse.return_value = response

    def test_cover(self):
        data = png(4, 4)
        self.answer(io.BytesIO(data).read)
        self.assertEqual(covers.download(COVER), data)
        with patch.object(covers, 'LIMIT', len(data)):
            self.answer(io.BytesIO(data).read)
            self.assertEqual(covers.download(COVER), data)
            self.answer(io.BytesIO(data + b'x').read)
            self.assertIsNone(covers.download(COVER))
        self.answer(Mock(side_effect=[data, ConnectionResetError]))
        self.assertIsNone(covers.download(COVER))
        self.connection.return_value.close.assert_called_with()

    def test_lyrics(self):
        data = b'{"plainLyrics": "x"}'
        with patch.object(lyrics, 'LIMIT', len(data)), patch.object(lyrics, 'blocked_until', 0):
            for body, kind in [(data, 'plain'), (data + b' ', 'failed')]:
                self.answer(io.BytesIO(body).read)
                self.assertEqual(lyrics.fetch('/api/get?x').kind, kind)
            self.answer(Mock(side_effect=[data[:5], ConnectionResetError]))
            self.assertEqual(lyrics.fetch('/api/get?x'), lyrics.FAILED)


if __name__ == '__main__':
    unittest.main()
