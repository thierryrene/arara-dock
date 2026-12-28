"""_NET_WM_STRUT(_PARTIAL) through libX11: PyGObject cannot set window properties."""
import ctypes
from ctypes import c_char_p, c_int, c_long, c_ulong, c_void_p

XA_CARDINAL, REPLACE = 6, 0
PROPERTIES = ((b'_NET_WM_STRUT_PARTIAL', 12), (b'_NET_WM_STRUT', 4))


def open_x11(name):
    try:
        x11 = ctypes.CDLL('libX11.so.6')
    except OSError:
        return None, None
    for function, result, arguments in (
            ('XOpenDisplay', c_void_p, (c_char_p,)),
            ('XInternAtom', c_ulong, (c_void_p, c_char_p, c_int)),
            ('XChangeProperty', c_int, (c_void_p, c_ulong, c_ulong, c_ulong, c_int, c_int,
                                        c_void_p, c_int)),
            ('XDeleteProperty', c_int, (c_void_p, c_ulong, c_ulong)),
            ('XSync', c_int, (c_void_p, c_int)),
            ('XCloseDisplay', c_int, (c_void_p,))):
        getattr(x11, function).restype = result
        getattr(x11, function).argtypes = arguments
    display = x11.XOpenDisplay(name.encode())
    return (x11, display) if display else (None, None)


class Strut:
    """values is what the window currently reserves, or None."""
    def __init__(self, name):
        self.x11, self.display = open_x11(name)
        self.values = None

    def set(self, xid, values):
        """The caller guarantees xid exists on the server: an X error would end the process."""
        if not self.display or values == self.values:
            return
        for name, count in PROPERTIES:
            atom = self.x11.XInternAtom(self.display, name, False)
            if values is None:
                self.x11.XDeleteProperty(self.display, xid, atom)
            else:  # Format 32 data is an array of C longs, whatever their size.
                self.x11.XChangeProperty(self.display, xid, atom, XA_CARDINAL, 32, REPLACE,
                                         (c_long * count)(*values[:count]), count)
        self.x11.XSync(self.display, False)
        self.values = values

    def close(self):
        if self.display:
            self.x11.XCloseDisplay(self.display)
        self.display = self.values = None
