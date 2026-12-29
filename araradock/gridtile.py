"""Button that opens the applications grid of GNOME Shell. Nothing runs until clicked."""
from .appgrid import ABSENT, CLOSED, FOREIGN, LASTING, LATE, OVERVIEW, REFUSED, Opener
from .glass import app_grid, glyph
from .i18n import later, tr
from .widgets import Gtk, styled

PROBLEMS = {
    ABSENT: later('O GNOME Shell não respondeu. Tente de novo em instantes.'),
    LATE: later('O GNOME Shell demorou a responder. Tente de novo em instantes.'),
    CLOSED: later('O GNOME Shell não abriu a grade de aplicativos desta vez. Tente de novo.'),
    REFUSED: later('Este GNOME Shell não deixa o dock abrir a grade de aplicativos.'),
    FOREIGN: later('A grade de aplicativos faz parte do GNOME Shell, que não está em uso aqui.'),
}


class GridTile(Gtk.Button):
    def __init__(self, error, size=24):
        super().__init__(valign=Gtk.Align.CENTER)
        styled(self, 'tile', 'apps-grid')
        self.error = error
        self.get_accessible().set_name(tr('Mostrar aplicativos'))
        self.set_tooltip_text(tr('Mostrar aplicativos'))
        image = glyph(app_grid, size)
        image.set_size_request(30, 30)  # The tile is as large with either size of the dots.
        self.add(image)
        self.opener = Opener(self.finished)
        # On the release: with the button still down the shell could not take the pointer.
        self.connect('clicked', lambda *_: self.opener.open())
        self.connect('destroy', lambda *_: self.opener.close())

    def finished(self, outcome):
        problem = PROBLEMS.get(outcome)
        self.set_tooltip_text(
            tr(problem) if outcome in LASTING
            # Do not promise the grid where the last click stopped short of it.
            else tr('Mostrar a visão geral, de onde se abre a grade de aplicativos')
            if outcome == OVERVIEW else tr('Mostrar aplicativos'))
        self.get_accessible().set_description(tr(problem) if outcome in LASTING else '')
        if outcome in LASTING:  # Until the bar is built again; asking again now would be the same.
            self.set_sensitive(False)
        if problem:
            self.error(tr(problem))
