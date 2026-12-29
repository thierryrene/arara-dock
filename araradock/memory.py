"""Gives the memory that large, short lived images leave behind back to the system.

A thumbnail reads a window at full size, 8 MiB for one of 1920x1080. Freeing the first of them
makes glibc take the next ones from its heap instead of from pages of their own, and it rarely
shortens that heap again: one use of the previews left 12 to 15 MiB in it, free but still counted
as used by the dock. A highlight does not read into the dock: its picture stays in the X server.
A fixed threshold would avoid that heap, but every reading of a window would then take about twice
as long. Asking for the memory back once, when a panel has closed, takes about 2 ms.
"""
import ctypes
from gi.repository import GLib


def find(load=ctypes.CDLL):
    """malloc_trim of the C library in use, or None: it is an extension of glibc, not of musl."""
    try:
        call = load(None).malloc_trim
    except (AttributeError, OSError):
        return None
    call.argtypes, call.restype = (ctypes.c_size_t,), ctypes.c_int
    return call


trim = find()
pending = None  # the idle callback that waits to run, if any


def release():
    """Return what is free in the heap to the system. Does nothing where that is not possible."""
    if trim:
        trim(0)


def release_soon(busy=lambda: False):
    """Release once the main loop has nothing better to do, however many times this is asked.

    If busy() by then, nothing is done: who keeps it busy has to ask again at the end.
    """
    global pending

    def run():
        global pending
        pending = None
        if not busy():
            release()
        return False
    if trim and pending is None:
        # Low priority: after the panel is off the screen and everything waiting to be drawn.
        pending = GLib.idle_add(run, priority=GLib.PRIORITY_LOW)
