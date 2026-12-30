"""Power tile: lock, suspend, log out, restart and power off."""
from .widgets import Gtk, Panel, column, line, styled
from .i18n import later, tr
from .icons import IconButton, switch
from .session import Session
from .symbols import symbol

ROW = 40  # px: easy to hit, one above the other.

# The harmless ones first; each group is separated from the next.
GROUPS = (
    (('lock', 'lock', later('Bloquear a tela')),
     ('suspend', 'moon', later('Suspender'))),
    (('logout', 'leave', later('Encerrar a sessão')),
     ('reboot', 'restart', later('Reiniciar')),
     ('shutdown', 'power', later('Desligar'))),
)
HARMLESS = tuple(action for action, _, _ in GROUPS[0])
PROBLEMS = {
    'lock': later('Não foi possível bloquear a tela.'),
    'suspend': later('Não foi possível suspender o computador.'),
    'logout': later('Não foi possível encerrar a sessão.'),
    'reboot': later('Não foi possível reiniciar o computador.'),
    'shutdown': later('Não foi possível desligar o computador.'),
}


def rule():
    """A line in the colour of the text: that of the desktop theme is lost on a panel."""
    def draw(area, cr):
        context = area.get_style_context()
        color = context.get_color(context.get_state())
        cr.set_source_rgba(color.red, color.green, color.blue, .22)
        cr.rectangle(6, 0, area.get_allocated_width() - 12, 1)
        cr.fill()

    area = Gtk.DrawingArea(margin_top=6, margin_bottom=6)
    area.set_size_request(-1, 1)
    area.connect('draw', draw)
    return area


def row(sign, title):
    button = styled(Gtk.Button(sensitive=False), 'action')
    content = Gtk.Box(spacing=12)
    content.set_margin_start(6)
    content.set_margin_end(6)
    content.add(symbol(sign, 18))
    content.add(line(title, 'main'))
    button.add(content)
    button.set_size_request(-1, ROW)
    button.get_accessible().set_name(title)
    return button


class PowerPanel(Panel):
    """Rows wait, insensitive, for the answer that says whether they can be used."""
    def __init__(self, anchor, choose):
        box = column(2)
        box.set_size_request(220, -1)
        self.rows, self.separator = {}, rule()
        for index, group in enumerate(GROUPS):
            if index:
                box.add(self.separator)
            for action, sign, title in group:
                item = self.rows[action] = row(sign, tr(title))
                item.connect('clicked', lambda _, action=action: choose(action))
                box.add(item)
        self.alive = True
        super().__init__(anchor, box)
        self.connect('destroy', lambda *_: setattr(self, 'alive', False))

    def report(self, action, usable):
        if not self.alive:
            return
        item = self.rows[action]
        item.set_sensitive(bool(usable))
        item.set_visible(usable is not None)
        self.separator.set_visible(all(
            any(self.rows[action].get_visible() for action, _, _ in group) for group in GROUPS))
        self.focus_first()

    def focus_first(self):
        """Only on a harmless row, so that Enter by mistake never ends anything."""
        if self.get_focus() not in (None, self.rows[HARMLESS[1]]):
            return
        for action in HARMLESS:
            if self.rows[action].get_sensitive():
                self.rows[action].grab_focus()
                return


class PowerTile(IconButton):
    def __init__(self, error, prefs, session=None):
        super().__init__(switch, prefs, tr('Bloquear, suspender ou desligar'))
        self.error, self.session = error, session or Session()
        self.pop, self.pending, self.alive = None, False, True
        self.connect('clicked', self.expand)
        self.connect('destroy', self.closed)

    def expand(self, *_):
        if self.pop:
            self.pop.destroy()
        elif not self.pending:
            self.pop = PowerPanel(self, self.choose)
            self.pop.connect('destroy', lambda *_: setattr(self, 'pop', None))
            self.session.ask(self.pop.report)

    def choose(self, action):
        if self.pending:
            return
        # The others wait for the dialog of GNOME, which keeps the user from asking twice.
        self.pending = action in HARMLESS
        # First: the dialog of GNOME needs the pointer and the keyboard.
        self.pop.destroy()
        self.session.run(action, lambda taken: self.done(action, taken))

    def done(self, action, taken):
        self.pending = False
        if not taken and self.alive:
            self.error(tr(PROBLEMS[action]))

    def closed(self, *_):
        self.alive = False
        if self.pop:
            self.pop.destroy()
