import os
import signal
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib

COLOURS = {'Lago': (1, 0, 0), 'Mar': (0, 0, 1)}  # solid, so a thumbnail can be checked


def fill(window, cr, colour):
    cr.set_source_rgb(*colour)
    cr.paint()
    return True


if os.environ.get('ARARA_ISOLATED') == 'yes':
    GLib.set_prgname('arara-window-fixture')
    windows = {name: Gtk.Window(title=name) for name in COLOURS}
    for name, window in windows.items():
        window.set_default_size(420, 300)
        window.set_app_paintable(True)
        window.connect('draw', fill, COLOURS[name])
        window.show_all()

    def close_one():  # For the test of a window that goes away while a panel shows it.
        windows['Mar'].destroy()
        return False
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, close_one)
    def ask_attention():  # Mar, which the test leaves without focus, asks to be looked at.
        windows['Mar'].set_urgency_hint(False)  # A second request must be a change as well.
        GLib.timeout_add(150, windows['Mar'].set_urgency_hint, True)
        return True
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR2, ask_attention)
    asking = []

    def dialog():  # Opens a dialog of Lago that asks; the next signal closes it.
        if asking:
            asking.pop().destroy()
            return True
        window = Gtk.Dialog(title='Salvar?', transient_for=windows['Lago'])
        window.set_focus_on_map(False)
        window.show_all()
        window.set_urgency_hint(True)
        asking.append(window)
        return True
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGWINCH, dialog)
    GLib.timeout_add_seconds(90, Gtk.main_quit)  # Only if the suite dies without closing us.
    Gtk.main()
