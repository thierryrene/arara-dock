"""Button that shows the desktop and brings the windows back. Nothing runs until clicked."""
from .i18n import tr
from .widgets import Gtk, icon, styled
from .apps import Wnck


class ShowDesktop(Gtk.Button):
    def __init__(self, screen=None):
        super().__init__(valign=Gtk.Align.CENTER, tooltip_text=tr('Mostrar a área de trabalho'))
        styled(self, 'tile', 'show-desktop')
        self.get_accessible().set_name(tr('Mostrar a área de trabalho'))
        self.screen = screen or Wnck.Screen.get_default()
        image = icon('user-desktop', 24)
        image.set_size_request(30, 30)
        self.add(image)
        self.connect('clicked', self.toggle)

    def toggle(self, *_):
        # Asked from the window manager's current state, which other tools may have changed.
        self.screen.toggle_showing_desktop(not self.screen.get_showing_desktop())
