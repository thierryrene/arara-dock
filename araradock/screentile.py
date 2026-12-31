"""Brightness and night light: a tile that tells them, and its panel."""
from pathlib import Path
from .widgets import Gtk, Gdk, Gio, GLib, Panel, column, line, styled
from .brightness import KEY, LOWEST, SCHEMA, Screen
from .gsettings import stored
from .i18n import tr
from .icons import IconButton, sunlight
from .slider import Slider, notch
from .symbols import symbol

BACKLIGHTS = Path('/sys/class/backlight')
DISPLAY_SETTINGS = 'gnome-display-panel.desktop'


def offered(backlights=BACKLIGHTS):
    """Is there a night light, or a backlight to dim?"""
    if stored(SCHEMA, KEY):
        return True
    try:
        return any(backlights.iterdir())
    except OSError:
        return False


def display_settings():
    try:
        return Gio.DesktopAppInfo.new(DISPLAY_SETTINGS)
    except TypeError:  # Not installed.
        return None


class ScreenTile(IconButton):
    def __init__(self, error, prefs, screen=None):
        super().__init__(lambda cr: sunlight(cr, bool(self.warm)), prefs, tr('Tela'))
        self.error, self.pop = error, None
        self.warm = None  # Unknown: what is first heard is not a change to show.
        self.screen = screen or Screen()
        self.screen.listeners.append(self.present_state)
        self.present_state()
        self.add_events(Gdk.EventMask.SCROLL_MASK)
        self.connect('clicked', self.expand)
        self.connect('scroll-event', self.scrolled)
        self.connect('destroy', self.closed)

    def present_state(self):
        warm, level = self.screen.active, self.screen.brightness
        if warm != self.warm:
            if self.warm is not None and warm is not None:
                self.swell()
            self.warm = warm
            self.image.queue_draw()
        text = tr('Tela') if level is None else tr('Brilho: {level}%').format(level=level)
        if warm:
            text += ' · ' + tr('Luz Noturna em uso')
        if text != self.get_tooltip_text():
            self.set_tooltip_text(text)
            self.get_accessible().set_name(text)

    def scrolled(self, _, event):
        """Without a brightness to change, the wheel is left to the bar."""
        turn = notch(event)
        if not turn or self.screen.brightness is None:
            return False
        self.screen.step(turn)
        return True

    def expand(self, *_):
        if self.pop:
            self.pop.destroy()
            return
        self.pop = ScreenPanel(self, self.screen, self.error)
        self.pop.connect('destroy', lambda *_: setattr(self, 'pop', None))

    def closed(self, *_):
        if self.pop:
            self.pop.destroy()
        self.screen.close()


def optional(widget):
    """Ready to be shown or hidden on its own, whatever is done to all the rest."""
    widget.show_all()
    widget.set_no_show_all(True)
    return widget


class ScreenPanel(Panel):
    def __init__(self, anchor, screen, error):
        self.screen, self.error = screen, error
        box = column(10)
        box.set_size_request(300, -1)
        box.add(line(tr('Tela'), 'heading'))
        self.slider = Slider(tr('Brilho'), 'sun', screen.set_brightness)
        with self.slider.scale.handler_block(self.slider.handler):
            self.slider.scale.set_range(LOWEST, 100)
        box.add(optional(self.slider))
        self.fixed = line(tr('O brilho desta tela não pode ser ajustado daqui.'), 'minor')
        self.fixed.set_line_wrap(True)
        self.fixed.set_max_width_chars(36)
        box.add(optional(self.fixed))
        self.switch = self.schedule = self.pause = None
        if screen.settings:
            box.add(self.night_row())
            self.pause = styled(Gtk.Button(label=tr('Desligar até amanhã')), 'tile')
            self.pause.connect('clicked', lambda *_: screen.pause())
            box.add(optional(self.pause))
        entry = display_settings()
        self.more = None
        if entry:
            self.more = styled(Gtk.Button(label=tr('Configurações de tela')), 'tile')
            self.more.connect('clicked', self.configure, entry)
            box.add(self.more)
        self.render()
        super().__init__(anchor, box)
        screen.listeners.append(self.render)
        self.connect('destroy', self.unlisten)

    def night_row(self):
        row = Gtk.Box(spacing=10)
        row.add(symbol('moon'))
        texts = column(2)
        texts.add(line(tr('Luz Noturna')))
        self.schedule = line('', 'minor')
        texts.add(self.schedule)
        row.pack_start(texts, True, True, 0)
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.get_accessible().set_name(tr('Luz Noturna'))
        self.screen.settings.bind(KEY, self.switch, 'active', Gio.SettingsBindFlags.DEFAULT)
        row.add(self.switch)
        return row

    def render(self):
        level = self.screen.brightness
        self.slider.set_visible(level is not None)
        self.fixed.set_visible(level is None)
        if level is not None:
            self.slider.show_level(level)
        if self.schedule:
            self.schedule.set_text(tr('Desligada até amanhã')
                                   if self.screen.paused and self.screen.settings.get_boolean(KEY)
                                   else self.screen.schedule())
            self.pause.set_visible(bool(self.screen.active))

    def configure(self, _, entry):
        context = self.get_display().get_app_launch_context()
        self.destroy()
        try:
            entry.launch([], context)
        except GLib.Error as error:
            self.error(tr('Não foi possível abrir as configurações de tela: {problem}')
                       .format(problem=error.message))

    def unlisten(self, *_):
        if self.switch:  # A destroyed switch that the setting still moves ends the process.
            Gio.Settings.unbind(self.switch, 'active')
        if self.render in self.screen.listeners:
            self.screen.listeners.remove(self.render)
