"""Disk work that may hang, such as on a network mount whose server is gone."""
import threading

from gi.repository import GLib

GRACE = 50  # ms; nearly every folder answers within it, so nothing is drawn twice


def run(work, done, grace=GRACE):
    """Call done(work()): at once if the work is quick, or else later from the main loop.

    The work happens in a thread, so the interface never waits for it longer than the grace.
    Returns whether done was already called.
    """
    lock, ready, results, late = threading.Lock(), threading.Event(), [], []

    def deliver(result):
        done(result)
        return False

    def worker():
        result = work()
        with lock:
            results.append(result)
            if late:
                GLib.idle_add(deliver, result)
        ready.set()

    threading.Thread(target=worker, daemon=True).start()
    ready.wait(grace / 1000)
    with lock:
        if not results:
            late.append(True)
            return False
    done(results[0])
    return True
