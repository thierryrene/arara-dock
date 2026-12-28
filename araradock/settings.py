from .widgets import Gtk, Gio, button, column, line, styled
from .apps import desktop
from .glass import miniature
from .core import save, validate, THEMES, PROFILE, CORNERS
from .integrate import LOGIN, shortcut


def selector(options, value):
    combo = Gtk.ComboBoxText()
    for key, label in options.items():
        combo.append(str(key), label)
    combo.set_active_id(str(value))
    return combo


def monitor_id(display, index):
    monitor = display.get_monitor(index) if 0 <= index < display.get_n_monitors() else None
    monitor = monitor or display.get_primary_monitor() or display.get_monitor(0)
    return monitor, f'{index}:{monitor.get_manufacturer()}:{monitor.get_model()}'


class Settings(Gtk.Window):
    def __init__(self, dock):
        super().__init__(title='Arara Dock', transient_for=dock)
        self.dock = dock
        styled(self, 'preferences')
        self.set_default_size(574, min(607, max(390, dock.workarea().height - 130)))
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name('preferences-desktop')
        prefs = dock.prefs
        self.pins = prefs['pins'].copy()
        self.profiles = prefs['profiles'].copy()
        self.pending_monitors = set()
        self.current = prefs['monitor']
        header = Gtk.HeaderBar(title='Arara Dock', show_close_button=True)
        styled(header, 'arara-header')
        self.set_titlebar(header)
        apply_btn = styled(Gtk.Button(label='Aplicar'), 'apply')
        apply_btn.connect('clicked', self.apply)
        header.pack_end(apply_btn)
        outer = column(12)
        outer.set_border_width(16)
        self.add(outer)
        stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE
                          if prefs['animations'] else Gtk.StackTransitionType.NONE)
        self.stack = stack
        switcher = styled(Gtk.StackSwitcher(stack=stack, halign=Gtk.Align.FILL), 'segmented')
        switcher.set_homogeneous(True)
        outer.pack_start(switcher, False, False, 0)
        outer.pack_start(stack, True, True, 0)
        self.fields = {}
        self.apply_btn = apply_btn

        def page(key, title):
            group = column(12)
            if key == 'look':
                preview = Gtk.DrawingArea()
                preview.set_size_request(-1, 104)
                preview.connect('draw', miniature, self)
                group.pack_start(preview, False, False, 0)
                self.preview = preview
            grid = styled(Gtk.Grid(row_spacing=5, column_spacing=12, valign=Gtk.Align.START), 'sheet')
            group.pack_start(grid, False, False, 0)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(group)
            stack.add_titled(scroll, key, title)
            return grid

        def row(key, title, options=None, tip=None):
            n = len(grid.get_children()) // 2
            value = LOGIN.exists() if key == 'login' else prefs[key]
            widget = selector(options, value) if options else Gtk.Switch(active=value)
            widget.set_halign(Gtk.Align.END)
            widget.set_valign(Gtk.Align.CENTER)
            label = line(title)
            label.set_hexpand(True)
            label.set_mnemonic_widget(widget)
            if tip:
                widget.set_tooltip_text(tip)
                label.set_tooltip_text(tip)
            grid.attach(label, 0, n, 1, 1)
            grid.attach(widget, 1, n, 1, 1)
            self.fields[key] = widget
            if key in ('theme', 'opacity', 'edge', 'size', 'corners'):
                widget.connect('changed', lambda *_: self.preview.queue_draw())

        display = dock.get_display()
        monitors = {-1: 'Principal'}
        for i in range(display.get_n_monitors()):
            dev = display.get_monitor(i)
            monitors[i] = f'{i+1} · {dev.get_model() or "Monitor"}'[:28]
        if self.current not in monitors:
            monitors[self.current] = 'Desconectado · usar principal'
        grid = page('look', 'Aparência')
        row('monitor', 'Monitor', monitors)
        row('theme', 'Tema', THEMES)
        row('edge', 'Posição', {'top': 'Em cima', 'bottom': 'Embaixo'})
        row('size', 'Tamanho dos ícones', {32: '32 px', 42: '42 px', 52: '52 px'})
        row('corners', 'Cantos da barra', {v: f'{name} · {v} px' for v, name in CORNERS.items()})
        row('opacity', 'Opacidade do fundo', {i: f'{i}%' for i in (65, 80, 90, 98)})
        row('zoom', 'Ampliação ao passar o mouse', {100: 'Desligada', 115: '115%', 130: '130%', 150: '150%'})
        row('hide', 'Ocultar o dock', {'none': 'Nunca', 'smart': 'Quando sobreposto', 'auto': 'Automaticamente'})
        row('animations', 'Animações e ampliação')
        self.fields['monitor'].connect('changed', self.profile_changed)
        grid = page('behavior', 'Interação')
        row('fullscreen', 'Ocultar em tela cheia')
        row('workspace', 'Só janelas do espaço atual')
        row('hover', 'Mostrar painel ao passar o mouse')
        row('delay', 'Tempo até mostrar o painel', {n: f'{n} ms' for n in (150, 350, 600, 1000)})
        row('titles', 'Exibir títulos de janelas e guias')
        row('tabs', 'Consultar extensão de guias')
        row('login', 'Iniciar ao entrar no sistema')
        note = line('Guias exigem a extensão opcional. Sem títulos, o Arara não consulta\no navegador. Passe pela borda escolhida para revelar o dock.', 'minor')
        grid.attach(note, 0, 7, 2, 1)
        grid = page('widgets', 'Widgets')
        row('media', 'Mídia em reprodução')
        row('remote', 'Carregar capas HTTPS do Spotify', tip='Acessa apenas i.scdn.co e i.spotifycdn.com')
        row('metrics', 'CPU e memória em tempo real')
        row('alerts', 'Alertas de uso elevado')
        grid.attach(line('Alertas: CPU ≥ 95% ou RAM ≥ 90% por três amostras consecutivas.\n'
                         'As capas externas ficam só em memória. A rede do provedor\n'
                         'recebe seu IP e o identificador da imagem solicitada.', 'minor'), 0, 4, 2, 1)
        for source, target in [('media', 'remote'), ('metrics', 'alerts'),
                               ('titles', 'tabs'), ('hover', 'delay'), ('animations', 'zoom')]:
            self.fields[source].bind_property('active', self.fields[target], 'sensitive', 2)
        apps = styled(column(10), 'sheet')
        self.catalog = None  # Load desktop entries only on the first search.
        self.search = Gtk.SearchEntry(placeholder_text='Buscar aplicativo para fixar…')
        self.search.connect('search-changed', self.pinned_rows)
        self.search.connect('stop-search', lambda entry: entry.set_text(''))
        self.search.connect('activate', self.pin_first)
        apps.pack_start(self.search, False, False, 0)
        self.list_title = line('', 'minor')
        apps.pack_start(self.list_title, False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.listing = column()
        scroll.add(self.listing)
        apps.pack_start(scroll, True, True, 0)
        self.pinned_rows()
        stack.add_titled(apps, 'apps', 'Aplicativos')
        footer = Gtk.Box(spacing=8)
        reset = styled(Gtk.Button(label='Desfazer alterações'), 'quit')
        reset.set_tooltip_text('Voltar aos valores salvos sem gravar nada')
        reset.connect('clicked', self.discard)
        self.reset = reset
        footer.pack_start(reset, False, False, 0)
        quit_btn = styled(Gtk.Button(label='Encerrar Arara Dock'), 'quit')
        quit_btn.connect('clicked', lambda *_: dock.destroy())
        footer.pack_end(quit_btn, False, False, 0)
        outer.pack_end(footer, False, False, 0)
        self.initial = {k: self.read(k) for k in self.fields}
        for field in self.fields.values():
            signal = 'notify::active' if isinstance(field, Gtk.Switch) else 'changed'
            field.connect(signal, self.update_dirty)
        self.update_dirty()

    def update_dirty(self, *_):
        changed = (self.pins != self.dock.prefs['pins'] or
                   bool(self.pending_monitors) or
                   any(self.read(k) != v for k, v in self.initial.items()))
        self.reset.set_sensitive(changed)
        self.apply_btn.set_sensitive(changed)

    def discard(self, *_):
        self.fields['monitor'].set_active_id(str(self.initial['monitor']))
        self.profiles = self.dock.prefs['profiles'].copy()
        self.pending_monitors.clear()
        for key, value in self.initial.items():
            field = self.fields[key]
            if isinstance(field, Gtk.Switch):
                field.set_active(value)
            else:
                field.set_active_id(str(value))
        self.pins = self.dock.prefs['pins'].copy()
        self.search.set_text('')
        self.pinned_rows()

    def matches(self, term):
        if self.catalog is None:
            self.catalog = sorted(
                ((app.get_display_name().casefold(), app.get_id()) for app in Gio.AppInfo.get_all()
                 if app.should_show() and app.get_id() and app.get_id().endswith('.desktop')))
        return [key for name, key in self.catalog if term in name or term in key.casefold()]

    def pin_first(self, entry):
        term = entry.get_text().strip().casefold()
        if term:
            results = self.matches(term)
            if results:
                self.pin(results[0])

    def pin(self, key):
        if key not in self.pins:
            self.pins.append(key)
        self.search.set_text('')
        self.pinned_rows()

    def pinned_rows(self, *_):
        for child in self.listing.get_children():
            child.destroy()
        term = self.search.get_text().strip().casefold()
        keys = self.matches(term) if term else self.pins
        if term:
            heading = 'Resultados' if len(keys) <= 30 else 'Primeiros 30 resultados · refine a busca'
            keys = keys[:30]
        else:
            heading = f'Fixados no dock · {len(keys)}'
        self.list_title.set_text(heading)
        if not keys:
            self.listing.add(line('Nenhum resultado.' if term else 'Use a busca para fixar o primeiro aplicativo.'))
        for i, key in enumerate(keys):
            row = styled(Gtk.Box(spacing=8), 'app-row')
            app = desktop(key)
            icon = (app.get_icon() if app else None) or Gio.ThemedIcon.new('application-x-executable')
            image = Gtk.Image.new_from_gicon(icon, Gtk.IconSize.LARGE_TOOLBAR)
            image.set_pixel_size(26)
            row.add(image)
            name = app.get_display_name() if app else key
            label = line(name, width=30)
            label.set_tooltip_text(key)
            row.pack_start(label, True, True, 0)
            if term:
                if key in self.pins:
                    row.add(line('Já fixado', 'minor'))
                else:
                    row.add(button('list-add', 'Fixar ' + name, lambda _, k=key: self.pin(k)))
            else:
                for symbol, tip, step in [('go-up', 'Subir', -1), ('go-down', 'Descer', 1),
                                          ('list-remove', 'Desafixar', 0)]:
                    btn = button(symbol, tip + ' ' + name, lambda _, ix=i, offset=step: self.move_pin(ix, offset))
                    btn.set_sensitive(0 <= i + step < len(self.pins))
                    row.add(btn)
            self.listing.add(row)
        self.listing.show_all()
        if hasattr(self, 'initial'):
            self.update_dirty()

    def move_pin(self, index, step):
        key = self.pins.pop(index)
        if step:
            self.pins.insert(index + step, key)
        self.pinned_rows()

    def read(self, key):
        field = self.fields[key]
        if isinstance(field, Gtk.Switch):
            return field.get_active()
        text = field.get_active_id()
        return int(text) if type(self.dock.prefs[key]) is int else text

    def save_profile(self):
        _, name = monitor_id(self.get_display(), self.current)
        values = {key: self.read(key) for key in PROFILE}
        self.profiles[name] = values
        original = self.dock.prefs['profiles'].get(name, {})
        if any(value != original.get(key, self.dock.prefs[key]) for key, value in values.items()):
            self.pending_monitors.add(name)
        else:
            self.pending_monitors.discard(name)

    def profile_changed(self, *_):
        self.save_profile()
        self.current = self.read('monitor')
        _, name = monitor_id(self.get_display(), self.current)
        # A new or legacy profile must not inherit uncommitted edits from another display.
        self.pending_monitors.discard(name)  # Current edits are tracked by the controls.
        saved = self.profiles.get(name, {})
        for key in PROFILE:
            self.fields[key].set_active_id(str(saved.get(key, self.dock.prefs[key])))

    def apply(self, *_):
        self.save_profile()
        new = {key: self.read(key) for key in self.fields if key != 'login'}
        new.update(pins=self.pins, profiles=self.profiles)
        login = self.read('login')
        try:
            new = validate(new)
            if login != LOGIN.exists():
                shortcut(LOGIN, login)
            save(self.dock.path, new)
        except (OSError, ValueError) as exc:
            self.dock.error(str(exc))
            return
        self.dock.prefs = new
        self.dock.build()
        self.destroy()
