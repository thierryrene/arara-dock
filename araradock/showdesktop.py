"""Button that shows the desktop and brings the windows back. Nothing runs until clicked."""
from .i18n import tr
from .icons import IconButton, desktop
from .apps import Wnck


class ShowDesktop(IconButton):
    def __init__(self, prefs, screen=None):
        super().__init__(desktop, prefs, tr('Mostrar a área de trabalho'))
        self.screen = screen or Wnck.Screen.get_default()
        self.connect('clicked', self.toggle)

    def toggle(self, *_):
        # Asked from the window manager's current state, which other tools may have changed.
        self.screen.toggle_showing_desktop(not self.screen.get_showing_desktop())
