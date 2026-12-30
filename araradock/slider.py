"""A level that can be dragged, for the panels of the sound and of the screen."""
from .symbols import symbol
from .widgets import Gdk, Gtk, button, fixed

WHEEL = {Gdk.ScrollDirection.UP: 1, Gdk.ScrollDirection.DOWN: -1}


def notch(event):
    """1 for a turn of the wheel upwards, -1 downwards, 0 for anything else."""
    return WHEEL.get(event.direction, 0)


class Slider(Gtk.Box):
    """From 0 to 100, after its sign and before its number.

    moved(value) is only for what the user does. While the slider is held, what comes from
    outside waits for the end, or it would pull the slider from under the pointer.
    """
    def __init__(self, name, sign, moved, pressed=None):
        """With pressed(), the sign is a button."""
        super().__init__(spacing=10)
        self.moved, self.level, self.held = moved, 0, False
        self.heard = None  # said by the system since the last movement, with the slider held
        self.sign = sign
        self.mark = button(sign, name, lambda *_: pressed()) if pressed else symbol(sign)
        self.add(self.mark)
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.scale.set_draw_value(False)
        self.scale.set_size_request(180, -1)
        self.scale.get_accessible().set_name(name)
        self.handler = self.scale.connect('value-changed', self.changed)
        self.scale.connect('button-press-event', self.hold, True)
        self.scale.connect('button-release-event', self.hold, False)
        self.pack_start(self.scale, True, True, 0)
        self.number = fixed(5, 1)
        self.add(self.number)

    def changed(self, scale):
        self.level, self.heard = round(scale.get_value()), None
        self.write()
        self.moved(self.level)

    def hold(self, scale, event, held):
        self.held = held
        if not held:
            if self.heard is not None:
                self.level, self.heard = self.heard, None
            self.put()
        return False

    def put(self):
        with self.scale.handler_block(self.handler):
            self.scale.set_value(self.level)
        self.write()

    def write(self):
        self.number.set_text(f'{self.level}%')

    def show_level(self, level, sign=None, tip=None):
        """Said by the system. The number may go past what the slider reaches."""
        if sign and sign != self.sign:
            self.sign = sign
            self.mark.set_image(symbol(sign))
        if tip:
            self.mark.set_tooltip_text(tip)
            self.mark.get_accessible().set_name(tip)
        if self.held:
            self.heard = level
        else:
            self.level = level
            self.put()
