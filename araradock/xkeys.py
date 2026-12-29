"""Press one shortcut for the user through XTest, which is what the X11 window manager obeys.

libXtst is optional: loaded for the click that needs it, over a connection closed right after.
"""
import os
from ctypes import CDLL, POINTER, byref, c_char_p, c_int, c_uint, c_ulong, c_void_p

from .widgets import Gdk, Gtk

# Caps Lock and Num Lock change nothing for a shortcut. Any other modifier held down would turn it
# into a different one, which might then reach the application in use.
HARMLESS = 1 << 1 | 1 << 4
MODIFIERS = 0xff
# Pressed in this order, released in the opposite one.
KEYS = ((Gdk.ModifierType.CONTROL_MASK, Gdk.KEY_Control_L), (Gdk.ModifierType.MOD1_MASK, Gdk.KEY_Alt_L),
        (Gdk.ModifierType.SHIFT_MASK, Gdk.KEY_Shift_L), (Gdk.ModifierType.SUPER_MASK, Gdk.KEY_Super_L),
        (Gdk.ModifierType.MOD4_MASK, Gdk.KEY_Super_L))


def on_x11(environment):
    """XWayland offers XTest too, but there it reaches no shortcut of the shell."""
    return not environment.get('WAYLAND_DISPLAY') and environment.get('XDG_SESSION_TYPE') != 'wayland'


def keysyms(accelerator):
    """The keys of '<Super>a' and the like, modifiers first; None if one of them has no key here."""
    key, modifiers = Gtk.accelerator_parse(accelerator)
    if not key:
        return None
    wanted = [code for mask, code in KEYS if modifiers & mask]
    for mask, _ in KEYS:
        modifiers &= ~mask
    return None if modifiers else list(dict.fromkeys(wanted)) + [key]


def pick(entries, group):
    """The physical key of a symbol: in the layout in use if it is there, and the least shifted.

    entries are (keycode, layout, level). The window manager looks in the other layouts as well,
    so that a shortcut with a Latin letter works on a Greek keyboard.
    """
    usable = [entry for entry in entries if 8 <= entry[0] <= 255]  # Others are an X error.
    return min(usable, key=lambda entry: (entry[1] != group, entry[1], entry[2]))[0] if usable else None


def load():
    x11, tst = CDLL('libX11.so.6'), CDLL('libXtst.so.6')
    numbers = [POINTER(c_int)] * 4
    for function, result, arguments in (
            (x11.XOpenDisplay, c_void_p, (c_char_p,)),
            (x11.XDefaultRootWindow, c_ulong, (c_void_p,)),
            (x11.XQueryPointer, c_int, (c_void_p, c_ulong, POINTER(c_ulong), POINTER(c_ulong),
                                        *numbers, POINTER(c_uint))),
            (x11.XSync, c_int, (c_void_p, c_int)),
            (x11.XCloseDisplay, c_int, (c_void_p,)),
            (tst.XTestQueryExtension, c_int, (c_void_p, *numbers)),
            (tst.XTestFakeKeyEvent, c_int, (c_void_p, c_uint, c_int, c_ulong))):
        function.restype, function.argtypes = result, arguments
    return x11, tst


def state(x11, display):
    """(modifiers down or locked, layout in use), as the server sees them now."""
    mask, windows, numbers = c_uint(), (c_ulong(), c_ulong()), [c_int() for _ in range(4)]
    x11.XQueryPointer(display, x11.XDefaultRootWindow(display), *map(byref, windows),
                      *map(byref, numbers), byref(mask))
    return mask.value & MODIFIERS, mask.value >> 13 & 3


def keycodes(symbols, group):
    keymap = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
    found = [pick([(key.keycode, key.group, key.level)
                   for key in keymap.get_entries_for_keyval(symbol)[1]], group)
             for symbol in symbols]
    return None if None in found else found


def press(accelerators, environment=os.environ):
    """Press the first of them this keyboard has. False means that nothing was sent."""
    wanted = list(filter(None, map(keysyms, accelerators)))
    if not wanted or not on_x11(environment):
        return False
    try:
        x11, tst = load()
    except (OSError, AttributeError):
        return False
    display = x11.XOpenDisplay(Gdk.Display.get_default().get_name().encode())
    if not display:
        return False
    try:
        held, group = state(x11, display)
        keys = next(filter(None, (keycodes(symbols, group) for symbols in wanted)), None)
        if held & ~HARMLESS or not keys or not tst.XTestQueryExtension(
                display, *(byref(c_int()) for _ in range(4))):
            return False
        try:
            for key in keys:
                tst.XTestFakeKeyEvent(display, key, True, 0)
        finally:  # Whatever happens, no key stays down.
            for key in reversed(keys):
                tst.XTestFakeKeyEvent(display, key, False, 0)
            x11.XSync(display, False)
        return True
    finally:
        x11.XCloseDisplay(display)
