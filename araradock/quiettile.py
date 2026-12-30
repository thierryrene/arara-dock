"""Do Not Disturb tile: the banners of GNOME, the same switch as that of the Shell."""
from .widgets import Gio
from .i18n import tr
from .icons import IconButton, bell

SCHEMA = 'org.gnome.desktop.notifications'
KEY = 'show-banners'


def offered():
    """Asked of the schemas first: an unknown one would end the process."""
    source = Gio.SettingsSchemaSource.get_default()
    schema = source and source.lookup(SCHEMA, True)
    return bool(schema and schema.has_key(KEY))


class QuietTile(IconButton):
    def __init__(self, prefs, settings=None):
        super().__init__(self.paint, prefs, '')
        self.settings = settings or Gio.Settings.new(SCHEMA)
        self.hushed = None
        self.handlers = [self.settings.connect(signal + '::' + KEY, self.present_state)
                         for signal in ('changed', 'writable-changed')]
        self.present_state()  # GSettings only reports keys that have been read since connecting.
        self.connect('clicked', self.toggle)
        self.connect('destroy', self.closed)

    def paint(self, cr):
        cr.push_group()
        bell(cr, self.hushed)
        cr.pop_group_to_source()
        cr.paint_with_alpha(1 if self.get_sensitive() else .4)

    def present_state(self, *_):
        hushed = not self.settings.get_boolean(KEY)
        self.set_sensitive(self.settings.is_writable(KEY))  # An administrator may lock it.
        if hushed != self.hushed:
            if self.hushed is not None:
                self.swell()
            self.hushed = hushed
        text = tr('Não Perturbe: ligado') if hushed else tr('Não Perturbe: desligado')
        self.set_tooltip_text(text)
        self.get_accessible().set_name(text)
        self.image.queue_draw()

    def toggle(self, *_):
        self.settings.set_boolean(KEY, self.hushed)

    def closed(self, *_):
        for handler in self.handlers:
            self.settings.disconnect(handler)
        self.handlers = []
