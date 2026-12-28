import os
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib

if os.environ.get('ARARA_ISOLATED') == 'yes':
    GLib.set_prgname('arara-window-fixture')
    windows = [Gtk.Window(title=s) for s in ('Lago', 'Mar')]
    for w in windows:
        w.show_all()
    GLib.timeout_add_seconds(15, Gtk.main_quit)
    Gtk.main()
