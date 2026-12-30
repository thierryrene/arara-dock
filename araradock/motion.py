"""Movement: a value on its way somewhere, one step per frame and none once it is there. No GTK."""
LEAVE, ARRIVE, TRAVEL = 100, 160, 200  # milliseconds: to go away, to appear, to change places


def out(t):
    """Fast at first, then settling."""
    return 1 - (1 - t)**3


class Tween:
    """Calls apply(value) at the frames of a widget until the value reaches its goal.

    Sent elsewhere on its way, it goes on from wherever it is. Where moves() says no, or while
    the widget is not on the screen, it is there at once.
    """
    def __init__(self, widget, apply, moves, value=0):
        self.widget, self.apply, self.moves, self.value = widget, apply, moves, value
        self.tick = self.goal = self.done = None
        widget.connect('unmap', lambda *_: self.finish())

    @property
    def running(self):
        return self.tick is not None

    def to(self, goal, ms, done=None, curve=out):
        """Go there in that many milliseconds and then call done()."""
        self.stop()
        self.goal, self.done = goal, done
        if self.value == goal or not (self.moves() and self.widget.get_mapped()):
            self.finish()
            return
        start, began = self.value, None

        def step(_, clock):
            nonlocal began
            now = clock.get_frame_time()
            if began is None:  # Counted from the first frame, which what came before may delay.
                began = now
            part = (now - began) / (ms * 1000)
            if part >= 1:
                self.tick = None
                self.finish()
                return False
            self.value = start + (goal - start) * curve(part)
            self.apply(self.value)
            return True

        self.tick = self.widget.add_tick_callback(step)

    def at(self, value):
        """Be there now, and forget where it was going."""
        self.goal, self.done = value, None
        self.finish()

    def finish(self):
        """Arrive now."""
        self.stop()
        if self.goal is not None:
            goal, done = self.goal, self.done
            self.goal = self.done = None
            self.value = goal
            self.apply(goal)
            if done:
                done()

    def stop(self):
        """Stay here."""
        if self.tick is not None:
            self.widget.remove_tick_callback(self.tick)
            self.tick = None
