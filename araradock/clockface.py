"""What the clock tile writes, without the toolkit, so it can be tested without a display."""
from datetime import datetime
from .i18n import later, short_date, tr

WEEKDAYS = (later('seg'), later('ter'), later('qua'), later('qui'), later('sex'), later('sáb'),
            later('dom'))
WIDEST = datetime(2000, 1, 22)  # A Saturday: the longest date there is, near enough.


def face(now, narrow=False):
    """(time, date) as the tile writes them."""
    return f'{now:%H:%M}', ' '.join((tr(WEEKDAYS[now.weekday()]),
                                     f'{now:%d}' if narrow else short_date(now)))


def until_next_minute(now):
    """Milliseconds to the next minute, a little past it: an early timer would fire twice."""
    return (60 - now.second) * 1000 - now.microsecond // 1000 + 20
