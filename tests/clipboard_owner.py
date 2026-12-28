"""Another program owning the clipboard: offers TEXT under the targets named after it.

LENGTH, if named, answers with the size of the text, as ICCCM asks. TEXT may be N*C: C N times.
"""
import struct
import sys

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gtk

text, targets = sys.argv[1], sys.argv[2:]
if text.partition('*')[0].isdigit():
    text = text.partition('*')[2] * int(text.partition('*')[0])
owner = Gtk.Invisible()
for index, name in enumerate(targets):
    Gtk.selection_add_target(owner, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(name, False), index)


def answer(widget, data, *_):
    if data.get_target().name() == 'LENGTH':
        data.set(Gdk.Atom.intern('INTEGER', False), 32, struct.pack('l', len(text.encode())))
    else:
        data.set(data.get_target(), 8, text.encode())


owner.connect('selection-get', answer)
assert Gtk.selection_owner_set(owner, Gdk.SELECTION_CLIPBOARD, Gdk.CURRENT_TIME)
Gdk.Display.get_default().sync()
print('ready', flush=True)
Gtk.main()
