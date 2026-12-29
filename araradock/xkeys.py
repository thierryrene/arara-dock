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
# One of these at least, or the key would write in the application in use if nobody took it.
CHORD = (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK
         | Gdk.ModifierType.MOD4_MASK)
# Where each letter is on a plain US keyboard.
US = {ord(letter): code for first, row in ((24, 'qwertyuiop'), (38, 'asdfghjkl'), (52, 'zxcvbnm'))
      for code, letter in enumerate(row, first)}


def on_x11(environment):
    """XWayland offers XTest too, but there it reaches no shortcut of the shell."""
    return not environment.get('WAYLAND_DISPLAY') and environment.get('XDG_SESSION_TYPE') != 'wayland'


def modifier(key):
    """Shift, Caps Lock and their like. Alone they open nothing, and a lock would stay on."""
    return (Gdk.KEY_Shift_L <= key <= Gdk.KEY_Hyper_R
            or Gdk.KEY_ISO_Lock <= key <= Gdk.KEY_ISO_Level5_Lock
            or key in (Gdk.KEY_Mode_switch, Gdk.KEY_Num_Lock, Gdk.KEY_Scroll_Lock))


def keysyms(accelerator):
    """The keys of '<Super>a' and the like, modifiers first; None if it is not one to send."""
    key, modifiers = Gtk.accelerator_parse(accelerator)
    if not key or modifier(key):
        return None
    special = Gdk.KEY_F1 <= key <= Gdk.KEY_F35 or key >> 16 == 0x1008  # XF86: the media keys.
    if not modifiers & CHORD and not special:
        return None
    wanted = [code for mask, code in KEYS if modifiers & mask]
    for mask, _ in KEYS:
        modifiers &= ~mask
    return None if modifiers else list(dict.fromkeys(wanted)) + [key]


def pick(symbol, entries):
    """The physical key the window manager listens to for a symbol, or None.

    entries are (keycode, level) in the layout in use, and the least shifted wins. Mutter does not
    look in the other layouts of the user: for a layout without the Latin letters, such as the
    Greek one, it takes their places on a US keyboard. A key it does not listen to would reach the
    application in use.
    """
    usable = [entry for entry in entries if 8 <= entry[0] <= 255]  # Others are an X error.
    return min(usable, key=lambda entry: entry[1])[0] if usable else US.get(symbol)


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

    def in_use(key):
        """F2 or Super have a single layout, whichever the keyboard is in: ask which one applies."""
        known, _, layout, *_ = keymap.translate_keyboard_state(
            key.keycode, Gdk.ModifierType(0), group)
        return known and key.group == layout

    found = [pick(symbol, [(key.keycode, key.level)
                           for key in keymap.get_entries_for_keyval(symbol)[1] if in_use(key)])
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
