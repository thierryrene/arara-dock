"""Reading and decoding of covers, with invented images: nothing here uses the network or a display."""
import io
import json
import os
import struct
import subprocess
import sys
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from gi.repository import GLib

from araradock import artwork, covers, lyrics
from araradock.bounded import PIECE, bounded

try:  # The player tile draws with pycairo, which the runner of the continuous integration does not have.
    import cairo  # noqa: F401
except ImportError:
    cairo = None
needs_tile = unittest.skipUnless(cairo, 'the player tile needs pycairo')

ROOT = Path(__file__).resolve().parents[1]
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


def child(code, *args):
    """What the code prints, as JSON, from an interpreter where nothing is loaded yet."""
    done = subprocess.run([sys.executable, '-c', code] + list(args), cwd=str(ROOT), timeout=60,
                          stdout=subprocess.PIPE, universal_newlines=True, check=True)
    return json.loads(done.stdout)


# The cover code of the player tile, without a display. Not a Mock: unittest.mock loads ssl by itself.
PLAYER = '''
import json, sys
from types import SimpleNamespace as Fake
from gi.repository import GLib
from araradock import covers
from araradock.widgets import Music
loop = GLib.MainLoop()
def change(pixbuf):
    music.pixbuf = pixbuf
    if pixbuf:
        loop.quit()
music = Fake(change_cover=change, loading=None, loader=None, remote=True)
GLib.timeout_add_seconds(50, lambda: sys.exit('no cover'))
def load(url):
    Music.load_cover(music, url)
    loop.run()
    return music.pixbuf and music.pixbuf.get_width()
'''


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
            # What came before the failure is a whole answer by itself, and still not used.
            self.answer(Mock(side_effect=[data, ConnectionResetError]))
            self.assertEqual(lyrics.fetch('/api/get?x'), lyrics.FAILED)


class Decoding(unittest.TestCase):
    def size(self, stream):
        pixbuf = artwork.scaled(stream)
        return pixbuf and (pixbuf.get_width(), pixbuf.get_height())

    def test_common_cover_needs_no_process(self):
        with patch('subprocess.run') as run:
            self.assertEqual(self.size(io.BytesIO(png(640, 640))), (400, 400))
            self.assertEqual(self.size(io.BytesIO(png(1000, 500))), (400, 200))
            self.assertEqual(self.size(io.BytesIO(png(1000, 1))), (400, 1))
        run.assert_not_called()

    def test_large_cover(self):
        data = png(1500, 3000)
        self.assertEqual(self.size(io.BytesIO(data)), (200, 400))
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'cover.png'
            path.write_bytes(data)
            with open(str(path), 'rb', buffering=0) as stream:
                self.assertEqual(self.size(stream), (200, 400))

    def test_absurd_size_is_refused_before_decoding(self):
        self.assertLess(3000 * 3000, artwork.ABSURD)
        for width, height in [(6001, 6000), (50000, 50000)]:
            with patch('subprocess.run') as run:
                self.assertIsNone(self.size(io.BytesIO(png(width, height, rows=1))))
            run.assert_not_called()

    def test_broken_images(self):
        with self.assertRaises(GLib.Error):
            artwork.scaled(io.BytesIO(png(640, 640)[:40]))
        for data in (b'', b'not an image'):
            self.assertIsNone(artwork.scaled(io.BytesIO(data)))

    def test_formats_that_may_lie_about_their_size_are_not_decoded_here(self):
        # A frame of 3x2 in a GIF that says 1x1, and an XPM, whose size comes after the image.
        gif = (b'GIF89a' + struct.pack('<HHBBB', 1, 1, 0x80, 0, 0) + b'\0\0\0\xff\xff\xff' +
               b',' + struct.pack('<HHHHB', 0, 0, 3, 2, 0) + b'\x02\x03\x84\x8f\x05\0;')
        xpm = b'/* XPM */\nstatic char *a[] = {\n"2 1 1 1",\n"a c #2080c0",\n"aa"};\n'
        for data, size in ((gif, (400, 400)), (xpm, (400, 200))):
            here = []
            with patch.object(artwork, 'decode', side_effect=lambda stream, most, real=artwork.decode: (
                    here.append(stream.getvalue()[:4]), real(stream, most))[1]):
                self.assertEqual(self.size(io.BytesIO(data)), size)
            self.assertEqual(here, [b'\x89PNG'])  # Only the small image that the process gave back.

    def test_process_that_fails_or_takes_too_long(self):
        for outcome in ({'return_value': Mock(returncode=1, stdout=b'')},
                        {'side_effect': subprocess.TimeoutExpired('x', 1)}):
            with patch('subprocess.run', **outcome):
                self.assertIsNone(artwork.scaled(io.BytesIO(png(1500, 1500))))

    @needs_tile
    def test_large_cover_leaves_no_memory_behind(self):
        """Through the player, from a file and from the network. Decoded here it would take 26 MiB."""
        with TemporaryDirectory() as folder:
            for name, side in (('small', 640), ('large', 3000)):
                (Path(folder) / name).write_bytes(png(side, side))
            for origin in ('file', 'network'):
                with self.subTest(origin):
                    widths, grown = child(PLAYER + '''
from pathlib import Path
folder, origin = Path(sys.argv[1]), sys.argv[2]
covers.download = lambda url: (folder / url.rsplit('/', 1)[1].strip('0')).read_bytes()
def show(name):
    return load((folder / name).as_uri() if origin == 'file' else
                'https://i.scdn.co/image/' + name.rjust(8, '0'))
def peak():
    return next(int(row.split()[1]) for row in open('/proc/self/status') if row.startswith('VmHWM'))
widths = [show('small')]
before = peak()
widths += [show('large') for _ in range(3)]
print(json.dumps([widths, peak() - before]))
''', folder, origin)
                    self.assertEqual(widths, [400] * 4)
                    self.assertLess(grown, 12 * 1024)  # kB, at the highest point and not only at the end.


class Imports(unittest.TestCase):
    @needs_tile
    def test_local_cover_loads_no_http_client(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'cover.png'
            path.write_bytes(png(640, 640))
            width, loaded = child(PLAYER + '''
print(json.dumps([load(sys.argv[1]), [name for name in ('http.client', 'ssl') if name in sys.modules]]))
''', path.as_uri())
        self.assertEqual((width, loaded), (400, []))


if __name__ == '__main__':
    unittest.main()
