"""Battery tile, read once a minute; hidden on a machine without a battery."""
import threading
from pathlib import Path
from .widgets import BATTERY, Gtk, GLib, line, styled
from .core import battery
from .glass import glyph
from .i18n import tr
from .symbols import battery as drawing

INTERVAL = 60  # seconds


class Battery(Gtk.Box):
    def __init__(self, system=Path('/sys'), narrow=False):
        super().__init__(spacing=3, valign=Gtk.Align.CENTER)
        if narrow:  # On a side edge the number goes below the icon.
            self.set_orientation(Gtk.Orientation.VERTICAL)
            self.set_spacing(0)
        styled(self, 'battery')
        self.system, self.shown, self.reader, self.alive = system, None, None, True
        self.image = glyph(lambda cr: drawing(cr, self.shown[0], self.shown[1] == 'Charging'), 20)
        self.label = line('', 'number')
        self.label.set_width_chars(4)  # Fits "100%".
        self.label.set_xalign(.5 if narrow else 0)
        for child in (self.image, self.label):
            child.show()
            self.add(child)
        self.set_no_show_all(True)  # Stays hidden until a battery answers.
        self.connect('destroy', self.closed)
        self.timer = GLib.timeout_add_seconds(INTERVAL, self.tick)
        self.tick()

    def tick(self):
        # An embedded controller can take over 100 ms to answer: keep that off the interface.
        if not (self.reader and self.reader.is_alive()):
            self.reader = threading.Thread(
                target=lambda: GLib.idle_add(self.present, battery(self.system)), daemon=True)
            self.reader.start()
        return True

    def present(self, reading):
        if not self.alive or reading == self.shown:
            return False
        self.shown = reading
        if reading is None:
            self.hide()
            return False
        percent, status = reading
        self.image.queue_draw()
        self.label.set_text(f'{percent}%')
        text = tr('Bateria: {percent}%').format(percent=percent)
        if status in BATTERY:
            text += ' · ' + tr(BATTERY[status])
        self.set_tooltip_text(text)
        self.show()
        return False

    def closed(self, *_):
        self.alive = False
        GLib.source_remove(self.timer)
