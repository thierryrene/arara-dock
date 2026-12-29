"""Clock tile: wakes once a minute, when the minute turns, and when the clock is changed."""
import time
from datetime import datetime
from .wallclock import Alarm
from .widgets import Gtk, line, styled

WEEKDAYS = ('seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom')


def face(now, narrow=False):
    """(time, date) as the tile writes them."""
    return f'{now:%H:%M}', f'{WEEKDAYS[now.weekday()]} {now:{"%d" if narrow else "%d/%m"}}'


def until_next_minute(now):
    """Milliseconds to the next minute, a little past it: an early timer would fire twice."""
    return (60 - now.second) * 1000 - now.microsecond // 1000 + 20


class Clock(Gtk.Box):
    def __init__(self, now=datetime.now, narrow=False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        styled(self, 'clock')
        self.now, self.narrow = now, narrow
        self.alarm = Alarm(self.tick)
        self.time = line('', 'number')
        self.date = line('', 'minor')
        for label in (self.time, self.date):
            label.set_xalign(.5)
            # Fits "sáb 00/00", or "sáb 00" on a side edge, so the bar does not move.
            label.set_width_chars(5 if narrow else 9)
            self.add(label)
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
            self.set_tooltip_text(f'{now:%d/%m/%Y}')
        self.alarm.set(time.time() + until_next_minute(now) / 1000)

    def closed(self, *_):
        self.alarm.close()
