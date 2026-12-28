"""Which monitor a window belongs to, and when a maximised window pushes the dock away.

Rectangles are (x, y, width, height) in logical pixels. No GTK or Wnck import: screens and
windows are handed in, so every case can be tested without a display.
"""
from .core import overlaps


def shared_area(a, b):
    width = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    height = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(0, width) * max(0, height)


def monitor_of(window, monitors):
    """The monitor showing most of the window, or None if no monitor shows any of it."""
    best = max(monitors, key=lambda monitor: shared_area(window, monitor), default=None)
    return best if best and shared_area(window, best) else None


def on_monitor(window, monitors, here):
    """A window no monitor shows is kept, or no dock anywhere could bring it back."""
    return monitor_of(window, monitors) in (None, here)


def dodged(window, maximized, fullscreen, minimized, bar):
    """Would this window be covered by the bar in a way that must send the bar away?

    The overlap already places it on the dock's monitor: a maximised window never reaches
    into another one, and a full screen window spanning several does cover the bar.
    """
    return not minimized and (maximized or fullscreen) and overlaps(bar, window)


class Watch:
    """Calls changed() when any window may have started or stopped covering the dock.

    Signals only, so a dock that nothing covers needs no timer at all.
    """
    SIGNALS = ('state-changed', 'workspace-changed')

    def __init__(self, screen, changed, own_pid):
        self.screen, self.changed, self.own_pid = screen, changed, own_pid
        self.windows = {}  # xid -> (window, handler ids)
        self.handlers = [screen.connect('window-opened', self.opened),
                         screen.connect('window-closed', self.closed),
                         screen.connect('active-workspace-changed', self.notify)]
        for window in screen.get_windows():
            self.follow(window)

    def follow(self, window):
        xid = window.get_xid()
        if xid not in self.windows and window.get_pid() != self.own_pid:
            self.windows[xid] = window, [window.connect(name, self.notify)
                                         for name in self.SIGNALS] + [
                window.connect('geometry-changed', self.moved)]

    def forget(self, xid):
        window, handlers = self.windows.pop(xid, (None, ()))
        for handler in handlers:
            window.disconnect(handler)

    def opened(self, screen, window):
        self.follow(window)
        self.changed()

    def closed(self, screen, window):
        self.forget(window.get_xid())
        self.changed()

    def notify(self, *_):
        self.changed()

    def moved(self, window):
        # A dragged or animated window reports every step, and only these can cover the dock.
        # Leaving either state arrives as state-changed.
        if window.is_maximized() or window.is_fullscreen():
            self.changed()

    def stop(self):
        for handler in self.handlers:
            self.screen.disconnect(handler)
        self.handlers = []
        for xid in list(self.windows):
            self.forget(xid)
