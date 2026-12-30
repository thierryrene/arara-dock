"""The volume tile: the wheel and the middle button act on it, a click opens its panel."""
import math

from .apps import desktop
from .glass import engrave
from .i18n import tr
from .icons import IconButton, loudspeaker
from .slider import Slider, notch
from .sound import Sound, offered, turned  # noqa: F401  (offered is for the registry)
from .symbols import silent, symbol
from .widgets import Gdk, GLib, Gtk, Panel, column, line, styled

SETTINGS = 'gnome-sound-panel.desktop'


def waves(level):
    """How many waves the icon lights at that level: all it shows of the number."""
    return sum(level / 100 > n / 3 for n in range(3))


def microphone_off(cr):
    """A small mark at the bottom right corner of the icon, which is 48 units wide."""
    cr.new_path()
    cr.arc(36.5, 36.5, 11, 0, math.tau)
    cr.set_source_rgb(.09, .11, .15)
    cr.fill_preserve()
    cr.set_line_width(1.4)
    cr.set_source_rgba(1, 1, 1, .9)
    cr.stroke()
    cr.set_source_rgb(1, 1, 1)
    engrave(cr, silent, 28.5, 28.5, 16)


class SoundTile(IconButton):
    def __init__(self, error, prefs):
        super().__init__(self.paint_icon, prefs, tr('Som indisponível'))
        self.error = error
        self.sound = self.pop = None
        self.look = 0, True, False  # waves lit, muted, microphone muted
        self.add_events(Gdk.EventMask.SCROLL_MASK)
        self.connect('scroll-event', self.scrolled)
        self.connect('button-press-event', self.pressed)
        self.connect('clicked', self.expand)
        self.connect('destroy', self.closed)
        self.sound = Sound(self.update)

    def paint_icon(self, cr):
        level, muted, mic = self.look
        loudspeaker(cr, level / 3, muted)
        if mic:
            microphone_off(cr)

    def update(self):
        output, mic = self.sound.current('output'), self.sound.current('input')
        look = (waves(output.level) if output else 0, output.muted if output else True,
                bool(mic and mic.muted))
        if look != self.look:
            self.look = look
            self.image.queue_draw()
        said = (tr('Som indisponível') if not output else tr('Sem som') if output.muted
                else tr('Volume: {level}%').format(level=output.level))
        if said != self.get_tooltip_text():
            self.set_tooltip_text(said)
            self.get_accessible().set_name(said)
        self.get_accessible().set_description(tr('Microfone sem som') if look[2] else '')
        if self.pop:
            self.pop.follow()

    def scrolled(self, _, event):
        direction, output = notch(event), self.sound.current('output')
        if not direction or not output:
            return False
        if direction > 0 and output.muted:
            self.sound.set_muted('output', output.name, False)
        self.sound.set_level('output', output.name, turned(output.level, direction))
        return True

    def pressed(self, _, event):
        if event.button != 2 or event.type != Gdk.EventType.BUTTON_PRESS:
            return False
        self.toggle('output')
        return True

    def toggle(self, kind):
        device = self.sound.current(kind)
        if device:
            self.sound.set_muted(kind, device.name, not device.muted)

    def expand(self, *_):
        if self.pop:
            self.pop.destroy()
            return
        self.sound.wake()
        self.pop = SoundPanel(self)
        self.pop.connect('destroy', lambda *_: setattr(self, 'pop', None))

    def closed(self, *_):
        if self.pop:
            self.pop.destroy()
        if self.sound:
            self.sound.close()


# For each kind: the name of its slider, the signs when it sounds and when it does not,
# and what the button on the sign does in each case.
SIGNS = {'output': ('sound', 'muted'), 'input': ('microphone', 'silent')}


def wording(kind):
    if kind == 'output':
        return tr('Volume'), tr('Silenciar'), tr('Reativar o som')
    return tr('Volume do microfone'), tr('Silenciar o microfone'), tr('Reativar o microfone')


class Devices(Gtk.ListBox):
    """The devices of one kind, with a check on the one in use."""
    def __init__(self, sound, kind):
        super().__init__(selection_mode=Gtk.SelectionMode.SINGLE)
        styled(self, 'results')
        self.sound, self.kind, self.chosen = sound, kind, None
        for device in sound.devices(kind):
            row = Gtk.ListBoxRow()
            row.name = device.name
            content = styled(Gtk.Box(spacing=10), 'choice')
            content.pack_start(line(device.title, 'normal', 30), True, True, 0)
            row.check = symbol('check', 14)
            row.check.set_no_show_all(True)
            place = Gtk.Box(width_request=14)  # Kept for the check of every row.
            place.add(row.check)
            content.pack_end(place, False, False, 0)
            row.add(content)
            row.set_tooltip_text(device.title)
            self.add(row)
        self.connect('row-activated', lambda _, row: sound.set_current(kind, row.name))

    def follow(self):
        name = next((device.name for device in self.sound.devices(self.kind) if device.current),
                    None)
        for row in self.get_children():
            device = self.sound.find(self.kind, row.name)
            row.check.set_visible(row.name == name)
            said = device.title
            if row.name == name:
                said = tr('{device} (em uso)').format(device=device.title)
            row.get_accessible().set_name(said)
            if row.name == name and name != self.chosen:
                self.select_row(row)
        self.chosen = name


class SoundPanel(Panel):
    """Follows the server. It is filled again only when the devices themselves change."""
    def __init__(self, tile):
        self.tile, self.sound = tile, tile.sound
        self.box = column(8)
        self.box.set_size_request(320, -1)
        self.devices = None
        self.sliders, self.lists = {}, {}
        self.fill()
        super().__init__(tile, self.box)
        self.follow()
        self.focus_first()

    def signature(self):
        return (self.sound.ready,
                *([(device.name, device.title) for device in self.sound.devices(kind)]
                  for kind in SIGNS))

    def fill(self):
        for child in self.box.get_children():
            child.destroy()
        self.devices = self.signature()
        self.sliders, self.lists = {}, {}
        self.box.add(line(tr('Som'), 'heading'))
        if self.sound.current('output'):
            self.section('output')
        else:
            self.box.add(line(tr('Som indisponível'), 'minor'))
        if self.sound.current('input'):
            caption = line(tr('Microfone'), 'minor')
            caption.set_margin_top(6)
            self.box.add(caption)
            self.section('input')
        if desktop(SETTINGS):
            settings = styled(Gtk.Button(label=tr('Configurações de som')), 'tile')
            settings.set_margin_top(4)
            settings.connect('clicked', self.open_settings)
            self.box.add(settings)

    def section(self, kind):
        name = wording(kind)[0]
        slider = Slider(name, SIGNS[kind][0], lambda level: self.moved(kind, level),
                        pressed=lambda: self.tile.toggle(kind))
        self.sliders[kind] = slider
        self.box.add(slider)
        if len(self.sound.devices(kind)) > 1:
            self.lists[kind] = Devices(self.sound, kind)
            self.box.add(self.lists[kind])

    def follow(self):
        if self.signature() != self.devices:
            self.fill()
            self.box.show_all()
            self.follow_levels()
            self.focus_first()
        else:
            self.follow_levels()

    def follow_levels(self):
        for kind, slider in self.sliders.items():
            device = self.sound.current(kind)
            if not device:
                continue
            _, silence, restore = wording(kind)
            slider.show_level(device.level, SIGNS[kind][device.muted],
                              restore if device.muted else silence)
        for listing in self.lists.values():
            listing.follow()

    def focus_first(self):
        slider = self.sliders.get('output')
        if slider:
            slider.scale.grab_focus()

    def moved(self, kind, level):
        device = self.sound.current(kind)
        if device:
            if device.muted and level > device.level:
                self.sound.set_muted(kind, device.name, False)
            self.sound.set_level(kind, device.name, level)

    def open_settings(self, *_):
        tile = self.tile
        try:
            desktop(SETTINGS).launch([], tile.get_display().get_app_launch_context())
        except GLib.Error as error:
            tile.error(tr('Não foi possível abrir as configurações de som: {problem}')
                       .format(problem=error.message))
        self.destroy()
