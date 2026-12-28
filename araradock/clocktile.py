"""Clock tile: wakes once a minute, when the minute turns."""
from datetime import datetime
from .widgets import Gtk, GLib, line, styled

WEEKDAYS = ('seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom')


def face(now):
    """(time, date) as the tile writes them."""
    return f'{now:%H:%M}', f'{WEEKDAYS[now.weekday()]} {now:%d/%m}'


def until_next_minute(now):
    """Milliseconds to the next minute, a little past it: an early timer would fire twice."""
    return (60 - now.second) * 1000 - now.microsecond // 1000 + 20


class Clock(Gtk.Box):
    def __init__(self, now=datetime.now):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        styled(self, 'clock')
        self.now, self.timer = now, None
        self.time = line('', 'number')
        self.date = line('', 'minor')
        for label in (self.time, self.date):
            label.set_xalign(.5)
            label.set_width_chars(9)  # Fits "sáb 00/00", so the bar does not move.
            self.add(label)
        self.connect('destroy', self.closed)
        self.tick()

    def tick(self):
        now = self.now()
        time, date = face(now)
        if self.time.get_text() != time:
            self.time.set_text(time)
        if self.date.get_text() != date:
            self.date.set_text(date)
            self.set_tooltip_text(f'{now:%d/%m/%Y}')
        # One shot each time: a repeating timer would drift away from the minute.
        self.timer = GLib.timeout_add(until_next_minute(now), self.tick)
        return False

    def closed(self, *_):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
