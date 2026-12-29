"""How a launcher's icon bounces: pure functions of time and what each bounce waits for."""
import math

from .edges import leading

PERIOD = .65  # seconds from one landing to the next
REACH = .5  # height of a bounce, in icon sizes, where the dock leaves that much room
CALLS = 3  # bounces for one request for attention
PATIENCE = 4  # seconds a launch may take before the dock stops waiting for its window


def height(t):
    """Fraction of the peak t seconds after take-off: a ball under gravity, never below 0."""
    if t <= 0:
        return 0
    phase = t / PERIOD % 1
    return 4 * phase * (1 - phase)


def shift(edge, rise):
    """Offset, across the bar, that takes an icon away from the dock's screen edge."""
    return rise if leading(edge) else -rise


def peak(size, room):
    return max(0, min(size * REACH, room))


class Bounce:
    """One icon. Time only advances in rise(), and stopping always waits for the landing.

    Both reasons to bounce are kept as the number of the last bounce they ask for, so nothing
    can bounce forever: even a forgotten launch ends with the launch guard's own patience.
    """
    def __init__(self):
        self.start = self.now = None
        self.opening = self.calling = 0
        self.peak = 0  # In pixels, as last measured: a rebuilt tile has no size at first.

    def laps(self):
        """Bounces begun so far; the one in the air counts."""
        return 0 if self.start is None else math.ceil((self.now - self.start) / PERIOD)

    def open(self):
        """The application was asked for a window."""
        self.opening = self.laps() + math.ceil(PATIENCE / PERIOD)

    def opened(self):
        """The window is here, or nobody waits for it any more."""
        self.opening = min(self.opening, self.laps())

    def call(self):
        """A window started asking for attention."""
        self.calling = self.laps() + CALLS

    def answered(self):
        self.calling = min(self.calling, self.laps())

    def rise(self, now):
        """Fraction of the peak at this frame, or None once the icon rests for good."""
        # Counted from the first frame: starting a program may hold the main loop for a while.
        start = now if self.start is None else self.start
        if now - start >= max(self.opening, self.calling) * PERIOD:
            return None
        self.start, self.now = start, now
        return height(now - start)
