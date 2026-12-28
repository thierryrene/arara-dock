"""One alarm on the wall clock, for what has to show the time of day.

GLib's timers count the time the machine is awake: one set before a suspend still waits for the
rest of its minute after it, and none notices that the clock was changed. A Linux timerfd knows
both, for the same single wake-up.
"""
import ctypes
import errno
import os

from gi.repository import GLib

CLOCK_REALTIME = 0
ABSOLUTE, CANCEL_ON_SET = 1, 2  # TFD_TIMER_ABSTIME and TFD_TIMER_CANCEL_ON_SET
FLAGS = os.O_NONBLOCK | os.O_CLOEXEC  # TFD_NONBLOCK and TFD_CLOEXEC have the same values.


class Timespec(ctypes.Structure):
    _fields_ = [('seconds', ctypes.c_long), ('nanoseconds', ctypes.c_long)]


class Setting(ctypes.Structure):
    _fields_ = [('interval', Timespec), ('value', Timespec)]


class Alarm:
    """Calls ring() at the time given to set(), or as soon as the clock itself is changed."""
    def __init__(self, ring):
        self.ring = ring
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.fd = self.check(self.libc.timerfd_create(CLOCK_REALTIME, FLAGS))
        self.source = GLib.io_add_watch(self.fd, GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN,
                                        self.ready)

    @staticmethod
    def check(result):
        if result < 0:
            number = ctypes.get_errno()
            raise OSError(number, os.strerror(number))
        return result

    def set(self, when):
        """when is in seconds of time.time(); it replaces the time set before."""
        if not self.arm(when):
            self.arm(1)  # Long past, so it rings at once and the time is read again.

    def arm(self, when):
        """False if the clock was changed at this very moment, which no read would tell."""
        seconds, rest = divmod(when, 1)
        setting = Setting(value=Timespec(int(seconds), int(rest * 1e9)))
        try:
            self.check(self.libc.timerfd_settime(self.fd, ABSOLUTE | CANCEL_ON_SET,
                                                 ctypes.byref(setting), None))
        except OSError as exc:
            if exc.errno != errno.ECANCELED:
                raise
            return False
        return True

    def ready(self, *_):
        try:
            os.read(self.fd, 8)
        except BlockingIOError:  # Set again meanwhile.
            return True
        except OSError:  # ECANCELED: the clock was changed.
            pass
        self.ring()
        return True

    def close(self):
        if self.source is not None:
            GLib.source_remove(self.source)
            os.close(self.fd)
            self.source = None
