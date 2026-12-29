"""Decodes a cover at the size it is shown, a large or unusual one in a process of its own.

GdkPixbuf scales a JPEG while it decodes, but builds a PNG whole first, whatever size it is asked for:
26 MiB for 3000x3000. malloc then keeps that in the arena of the worker thread, where malloc_trim does
not reach, for the rest of the session. The end of a process always gives it back.
"""
import io
import sys
import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, GLib

SIDE = 400  # The longest side of a cover, in pixels.
# The formats that declare their real size before any pixel. A GIF can hold frames larger than it says and
# an XPM is built before its size is known, so everything else is decoded outside the dock, however small.
TRUSTED = (b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n')
HERE = 1024 * 1024  # Pixels decoded in the dock itself, at most 4 MiB. Common covers have 640x640.
# The limit on the file says nothing about the image: PNG can pack a flat one a thousand times. Large
# album art is about 3000x3000; past 6000x6000 the decoder would take over 137 MiB for a thumbnail.
ABSURD = 6000 * 6000
TIMEOUT = 10


def decode(stream, most):
    """(pixbuf, declared pixels). No pixbuf, and nothing decoded, when over most pixels are declared."""
    pixels = 0

    def prepared(loader, width, height):
        nonlocal pixels
        pixels = width * height
        if pixels > most:
            loader.set_size(0, 0)  # Makes the decoder stop before it sets the image aside.
        else:
            ratio = SIDE / max(width, height)
            loader.set_size(max(1, round(width * ratio)), max(1, round(height * ratio)))

    loader = GdkPixbuf.PixbufLoader()
    loader.connect('size-prepared', prepared)
    try:
        try:
            for piece in iter(lambda: stream.read(64 * 1024), b''):
                loader.write(piece)
                if pixels > most:
                    break
        finally:
            loader.close()
    except GLib.Error:
        if pixels <= most:
            raise
    return (loader.get_pixbuf() if pixels <= most else None), pixels


def scaled(stream):
    """The cover in an unbuffered file or a BytesIO, or None. Blocks: use a worker thread."""
    trusted = stream.read(8).startswith(TRUSTED)
    stream.seek(0)
    if trusted:
        pixbuf, pixels = decode(stream, HERE)
        if not HERE < pixels <= ABSURD:
            return pixbuf
        stream.seek(0)
    import subprocess  # On the first such cover: most sessions never see one.
    source = {'input': stream.getbuffer()} if isinstance(stream, io.BytesIO) else {'stdin': stream}
    try:
        done = subprocess.run([sys.executable, '-I', __file__], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=TIMEOUT, **source)
    except subprocess.TimeoutExpired:
        return None
    return decode(io.BytesIO(done.stdout), HERE)[0] if done.returncode == 0 else None


if __name__ == '__main__':  # The process of such a cover: the image on stdin, a small PNG on stdout.
    small = decode(sys.stdin.buffer, ABSURD)[0]
    sys.stdout.buffer.write(small.save_to_bufferv('png', ['compression'], ['1'])[1])
