"""Clock tile: wakes once a minute, when the minute turns, and when the clock is changed."""
import time
from datetime import datetime
from .clockface import WIDEST, face, until_next_minute
from .i18n import short_date
from .wallclock import Alarm
from .widgets import Gtk, line, styled


class Clock(Gtk.Box):
    def __init__(self, now=datetime.now, narrow=False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        styled(self, 'clock')
        self.now, self.narrow = now, narrow
        self.alarm = Alarm(self.tick)
        self.time = line('', 'number')
        self.date = line('', 'minor')
        # Together in the middle where the tile is given more height than they need.
        for label, place in ((self.time, Gtk.Align.END), (self.date, Gtk.Align.START)):
            label.set_valign(place)
            label.set_xalign(.5)
            # Fits "sáb 00/00", or "sáb 00" on a side edge, so the bar does not move.
            label.set_width_chars(5 if narrow else len(face(WIDEST)[1]))
            self.pack_start(label, True, True, 0)
        self.connect('destroy', self.closed)
        self.tick()

    def tick(self):
        time.tzset()  # The process keeps the time zone it started with until told to look again.
        now = self.now()
        hour, date = face(now, self.narrow)
        if self.time.get_text() != hour:
            self.time.set_text(hour)
        if self.date.get_text() != date:
            self.date.set_text(date)
            self.set_tooltip_text(short_date(now, year=True))
        self.alarm.set(time.time() + until_next_minute(now) / 1000)

    def closed(self, *_):
        self.alarm.close()
