"""Another program owning the clipboard: offers TEXT under the targets named after it."""
import sys

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gtk

text, targets = sys.argv[1], sys.argv[2:]
owner = Gtk.Invisible()
for index, name in enumerate(targets):
    Gtk.selection_add_target(owner, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(name, False), index)
owner.connect('selection-get', lambda widget, data, *_:
              data.set(data.get_target(), 8, text.encode()))
assert Gtk.selection_owner_set(owner, Gdk.SELECTION_CLIPBOARD, Gdk.CURRENT_TIME)
Gdk.Display.get_default().sync()
print('ready', flush=True)
Gtk.main()
