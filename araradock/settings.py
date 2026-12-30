import os

from .widgets import Gtk, Gdk, Gio, Pango, Search, button, column, line, styled
from .appgrid import offered
from .apps import desktop
from .glass import miniature
from .i18n import LANGUAGES, tr
from .core import save, validate, resolve, search, PROFILE, CORNERS, THEME_KEYS
from .pins import is_separator, new_separator
from .themes import ACCENTS, unavailable
from .integrate import LOGIN, shortcut
from .registry import WIDGETS
from .orderlist import OrderList
from .stacks import FolderList
from .symbols import symbol


def selector(options, value):
    combo = Gtk.ComboBoxText()
    # Themes are named by their files: a long name must not dictate the width of the window.
    combo.get_cells()[0].set_property('ellipsize', Pango.EllipsizeMode.END)
    for key, label in options.items():
        combo.append(str(key), label)
    combo.set_active_id(str(value))
    return combo


def monitor_id(display, index):
    monitor = display.get_monitor(index) if 0 <= index < display.get_n_monitors() else None
    monitor = monitor or display.get_primary_monitor() or display.get_monitor(0)
    return monitor, f'{monitor.get_manufacturer()}:{monitor.get_model()}'


class Settings(Gtk.Window):
    def __init__(self, dock):
        super().__init__(title='Arara Dock', transient_for=dock)
        self.dock = dock
        styled(self, 'preferences')
        self.set_default_size(574, min(607, max(390, dock.workarea().height - 130)))
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name('preferences-desktop')
        saved = dock.saved
        self.pins = saved['pins'].copy()
        self.profiles = saved['profiles'].copy()
        self.pending_monitors = set()
        self.current = saved['monitor']
        prefs = resolve(saved, monitor_id(dock.get_display(), self.current)[1], self.current)
        header = Gtk.HeaderBar(title='Arara Dock')
        styled(header, 'arara-header')
        self.set_titlebar(header)
        close = button('close', tr('Fechar'), lambda *_: self.close(), 14)
        close.set_valign(Gtk.Align.CENTER)
        # On the side where the desktop has it: "close,minimize:" or ":minimize,close".
        left = self.get_settings().get_property('gtk-decoration-layout').partition(':')[0]
        (header.pack_start if 'close' in left else header.pack_end)(close)
        apply_btn = styled(Gtk.Button(label=tr('Aplicar')), 'apply')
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
        self.grid_offered = offered(os.environ)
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
            widget.bind_property('sensitive', label, 'sensitive', 2)
            if tip:
                widget.set_tooltip_text(tip)
                label.set_tooltip_text(tip)
            grid.attach(label, 0, n, 1, 1)
            grid.attach(widget, 1, n, 1, 1)
            self.fields[key] = widget
            if key in THEME_KEYS + ('accent', 'follow_system', 'opacity', 'edge', 'size', 'corners'):
                signal = 'changed' if options else 'notify::active'
                widget.connect(signal, lambda *_: self.preview.queue_draw())

        display = dock.get_display()
        monitors = {-1: tr('Principal')}
        for i in range(display.get_n_monitors()):
            dev = display.get_monitor(i)
            monitors[i] = f'{i+1} · {dev.get_model() or tr("Monitor")}'[:28]
        if self.current not in monitors:
            monitors[self.current] = tr('Desconectado · usar principal')
        grid = page('look', tr('Aparência'))
        row('monitor', tr('Monitor'), monitors)
        themes = self.theme_options()
        row('theme', tr('Tema'), themes,
            tip=tr('Temas próprios: arquivos .json em ~/.config/arara-dock/themes'))
        row('follow_system', tr('Seguir claro ou escuro do sistema'),
            tip=tr('Usa o tema claro ou o escuro conforme a aparência do sistema, em todos os '
                   'monitores'))
        row('theme_light', tr('Tema no modo claro'), themes)
        row('theme_dark', tr('Tema no modo escuro'), themes)
        row('accent', tr('Cor de destaque'), {key: tr(name) for key, name in ACCENTS.items()})
        row('edge', tr('Posição'), {'top': tr('Em cima'), 'bottom': tr('Embaixo'),
                                    'left': tr('Esquerda'), 'right': tr('Direita')})
        row('size', tr('Tamanho dos ícones'), {32: '32 px', 42: '42 px', 52: '52 px'})
        row('corners', tr('Cantos da barra'), {
            v: f'{tr(name)} · {v} px' for v, name in CORNERS.items()})
        row('opacity', tr('Opacidade do fundo'), {i: f'{i}%' for i in (65, 80, 90, 98)},
            tip=tr('Num tema sem barra, como o Transparente, vale para a placa atrás de cada '
                   'bloco. Os painéis são sempre opacos'))
        row('zoom', tr('Ampliação ao passar o mouse'), {
            100: tr('Desligada'), 115: '115%', 130: '130%', 150: '150%'})
        row('hide', tr('Ocultar o dock'), {
            'none': tr('Nunca'), 'smart': tr('Quando sobreposto'),
            'dodge': tr('Com janela maximizada'), 'auto': tr('Automaticamente')})
        row('animations', tr('Animações e ampliação'))
        row('bounce', tr('Ícones saltam ao abrir e ao pedir atenção'))
        self.fields['monitor'].connect('changed', self.profile_changed)
        grid = page('behavior', tr('Interação'))
        row('fullscreen', tr('Ocultar em tela cheia'))
        row('workspace', tr('Só janelas do espaço atual'))
        row('monitor_windows', tr('Só janelas deste monitor'),
            tip=tr('Indicadores, listas e prévias consideram só o monitor em que o dock está'))
        row('badges', tr('Contadores e progresso nos ícones'),
            tip=tr('Mostra o que os aplicativos publicam pelo barramento de sessão'))
        row('locked', tr('Travar ícones'),
            tip=tr('Impede reordenar e fixar aplicativos e pastas arrastando; '
                   'arquivos ainda podem ser soltos sobre um aplicativo'))
        row('hover', tr('Mostrar painel ao passar o mouse'))
        row('delay', tr('Tempo até mostrar o painel'), {n: f'{n} ms' for n in (150, 350, 600, 1000)})
        row('previews', tr('Prévia das janelas no painel'),
            tip=tr('O conteúdo das janelas é lido localmente, só enquanto o painel está aberto'))
        row('highlight', tr('Destacar a janela na tela ao passar pelo cartão'),
            tip=tr('Escurece o resto da tela enquanto o ponteiro está sobre uma prévia ou ela é '
                   'escolhida com as setas'))
        row('recents', tr('Arquivos recentes no menu do ícone'),
            tip=tr('Os últimos que o aplicativo abriu, lidos da lista do sistema só quando o menu abre'))
        row('titles', tr('Exibir títulos de janelas e guias'))
        row('tabs', tr('Consultar extensão de guias'))
        row('language', tr('Idioma'), {'auto': tr('Do sistema'), **LANGUAGES})
        row('login', tr('Iniciar ao entrar no sistema'))
        note = line(tr('Guias exigem a extensão opcional. Sem títulos, o Arara não consulta\n'
                       'o navegador. Passe pela borda escolhida para revelar o dock.\n'
                       'Prévias são lidas localmente, só com o painel aberto.'), 'minor')
        grid.attach(note, 0, len(grid.get_children()) // 2, 2, 1)
        grid = page('widgets', tr('Widgets'))
        for spec in WIDGETS:
            row(spec.key, tr(spec.title), tip=spec.tip and tr(spec.tip))
            if spec.key == 'appgrid':
                row('appgrid_place', tr('Grade: posição do botão'), {
                    'start': tr('Início da barra'), 'order': tr('Entre os widgets')},
                    tip=tr('No início, fica antes dos aplicativos. Entre os widgets, segue a lista '
                           'Ordem na barra, no fim desta página.'))
            elif spec.key == 'media':
                row('media_idle', tr('Mídia: manter o bloco sem nada tocando'),
                    tip=tr('Fica só o ícone. Desligado, o bloco some até uma música começar'))
                row('remote', tr('Carregar capas HTTPS do Spotify'),
                    tip=tr('Acessa apenas i.scdn.co e i.spotifycdn.com'))
                row('lyrics', tr('Mostrar letra da música (LRCLIB)'),
                    tip=tr('Envia título, artista, álbum e duração para lrclib.net com o painel do '
                           'player aberto'))
            elif spec.key == 'metrics':
                row('alerts', tr('Alertas de uso elevado'))
            elif spec.key == 'network':
                row('netunit', tr('Rede: unidades'), {
                    'bytes': tr('Bytes (MiB)'), 'bits': tr('Bits (mb)')},
                    tip=tr('Bits em base 1000, como nos monitores da barra superior: divida por 8 '
                           'para bytes'))
                row('netscope', tr('Rede: interfaces contadas'),
                    {'physical': tr('Somente físicas'), 'all': tr('Todas (inclui Docker)')},
                    tip=tr('Todas, exceto loopback: inclui interfaces virtuais como as do Docker, '
                           'e o tráfego entre contêineres passa a contar'))
        widgets_page = grid.get_parent()
        grid.attach(line(tr('Alertas: CPU ≥ 95% ou RAM ≥ 90% por três amostras consecutivas.\n'
                            'As capas externas ficam só em memória. A rede do provedor\n'
                            'recebe seu IP e o identificador da imagem solicitada.\n'
                            'Letra: com o painel do player aberto, o título, o artista, o álbum\n'
                            'e a duração da faixa são enviados para lrclib.net.\n'
                            'Todas as interfaces: inclui as virtuais, como as do Docker,\n'
                            'e o tráfego entre contêineres passa a contar.'), 'minor'),
                    0, len(grid.get_children()) // 2, 2, 1)
        self.order_list = OrderList(saved['widget_order'], self.ordered, self.update_dirty)
        widgets_page.pack_start(self.order_list, False, False, 0)
        for spec in WIDGETS:
            self.fields[spec.key].connect('notify::active', self.order_list.refresh)
        self.fields['appgrid_place'].connect('changed', self.order_list.refresh)
        for source, target in [('appgrid', 'appgrid_place'), ('media', 'remote'), ('media', 'lyrics'),
                               ('media', 'media_idle'), ('metrics', 'alerts'),
                               ('titles', 'tabs'), ('hover', 'delay'), ('previews', 'highlight'),
                               ('animations', 'zoom'), ('animations', 'bounce')]:
            self.fields[source].bind_property('active', self.fields[target], 'sensitive', 2)
        if not self.grid_offered:  # The tooltip of the row says why. The preference is kept.
            for key in ('appgrid', 'appgrid_place'):
                self.fields[key].set_sensitive(False)
        for target, flags in [('theme', 6), ('theme_light', 2), ('theme_dark', 2)]:  # 6 inverts.
            self.fields['follow_system'].bind_property('active', self.fields[target], 'sensitive', flags)
        apps = styled(column(10), 'sheet')
        self.catalog = None  # Load desktop entries only on the first search.
        self.search = Search(tr('Buscar aplicativo para fixar…'))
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
        self.separator_btn = styled(Gtk.Button(label=tr('Adicionar separador')), 'secondary')
        self.separator_btn.set_tooltip_text(tr('Cria uma linha divisória no fim dos fixados'))
        self.separator_btn.connect('clicked', self.add_separator)
        apps.pack_start(self.separator_btn, False, False, 0)
        self.folders = FolderList(saved['folders'], lambda: self.update_dirty())
        self.fields['stacks'].bind_property('active', self.folders, 'sensitive', 2)
        apps.pack_start(self.folders, False, False, 0)
        self.pinned_rows()
        stack.add_titled(apps, 'apps', tr('Aplicativos'))
        footer = Gtk.Box(spacing=8)
        reset = styled(Gtk.Button(label=tr('Desfazer alterações')), 'secondary')
        reset.set_tooltip_text(tr('Voltar aos valores salvos sem gravar nada'))
        reset.connect('clicked', self.discard)
        self.reset = reset
        footer.pack_start(reset, False, False, 0)
        quit_btn = styled(Gtk.Button(label=tr('Encerrar Arara Dock')), 'quit')
        quit_btn.connect('clicked', lambda *_: dock.destroy())
        footer.pack_end(quit_btn, False, False, 0)
        outer.pack_end(footer, False, False, 0)
        self.initial = {k: self.read(k) for k in self.fields}
        for field in self.fields.values():
            signal = 'notify::active' if isinstance(field, Gtk.Switch) else 'changed'
            field.connect(signal, self.update_dirty)
        self.update_dirty()
        self.connect('key-press-event', self.key)
        # As in Dock.build: a scrolled window lets go of what it holds without destroying it, and
        # the buttons of these rows would keep the whole closed window in memory.
        self.connect('destroy', lambda window: (window.listing.destroy(),
                                                window.folders.rows.destroy()))

    def key(self, widget, event):
        """Escape clears the search, then closes; pending edits keep the window open."""
        if event.keyval != Gdk.KEY_Escape:
            return False
        if self.search.get_text():
            self.search.set_text('')
        elif not self.apply_btn.get_sensitive():
            self.destroy()
        else:
            return False
        return True

    def ordered(self, key):
        """On, and neither kept at the start of the bar whatever the order nor missing from it."""
        return self.fields[key].get_active() and (
            key != 'appgrid' or self.grid_offered and self.read('appgrid_place') == 'order')

    def update_dirty(self, *_):
        changed = (self.pins != self.dock.saved['pins'] or
                   self.order_list.order != self.dock.saved['widget_order'] or
                   self.folders.paths != self.dock.saved['folders'] or
                   bool(self.pending_monitors) or
                   any(self.read(k) != v for k, v in self.initial.items()))
        self.reset.set_sensitive(changed)
        self.apply_btn.set_sensitive(changed)

    def theme_options(self):
        """Every theme there is, plus any the preferences still name but no file provides."""
        names = self.dock.themes.library.names()
        stored = [self.dock.saved, *self.dock.saved['profiles'].values(), *self.profiles.values()]
        for values in stored:
            for key in THEME_KEYS:
                theme = values.get(key)
                if theme and theme not in names:
                    names[theme] = unavailable(theme)
        return names

    def themes_changed(self):
        """A theme file appeared, changed or left while this window is open."""
        chosen = {key: self.fields[key].get_active_id() for key in THEME_KEYS}
        names = self.theme_options()
        for key, value in chosen.items():
            options = dict(names)
            options.setdefault(value, unavailable(value))
            combo = self.fields[key]
            combo.remove_all()
            for option, label in options.items():
                combo.append(option, label)
            combo.set_active_id(value)
        self.preview.queue_draw()

    def look(self):
        """What the controls ask for, for the miniature."""
        keys = THEME_KEYS + ('follow_system', 'accent')
        return self.dock.themes.preview({key: self.read(key) for key in keys})

    def discard(self, *_):
        self.fields['monitor'].set_active_id(str(self.initial['monitor']))
        self.profiles = self.dock.saved['profiles'].copy()
        self.pending_monitors.clear()
        for key, value in self.initial.items():
            field = self.fields[key]
            if isinstance(field, Gtk.Switch):
                field.set_active(value)
            else:
                field.set_active_id(str(value))
        self.order_list.reset(self.dock.saved['widget_order'])
        self.pins = self.dock.saved['pins'].copy()
        self.search.set_text('')
        self.folders.reset(self.dock.saved['folders'])
        self.pinned_rows()

    def matches(self, term):
        if self.catalog is None:
            self.catalog = [(app.get_display_name(), app.get_id()) for app in Gio.AppInfo.get_all()
                            if app.should_show() and app.get_id() and app.get_id().endswith('.desktop')]
        return search(self.catalog, term)

    def pin_first(self, entry):
        term = entry.get_text().strip()
        if term:
            results = self.matches(term)
            if results:
                self.pin(results[0])

    def pin(self, key):
        if key not in self.pins:
            self.pins.append(key)
        self.search.set_text('')
        self.pinned_rows()

    def add_separator(self, *_):
        self.pins.append(new_separator(self.pins))
        self.pinned_rows()

    def pinned_rows(self, *_):
        for child in self.listing.get_children():
            child.destroy()
        term = self.search.get_text().strip()
        keys = self.matches(term) if term else self.pins
        if term:
            heading = (tr('Resultados') if len(keys) <= 30
                       else tr('Primeiros 30 resultados · refine a busca'))
            keys = keys[:30]
        else:
            heading = tr('Fixados no dock · {count}').format(
                count=sum(not is_separator(key) for key in keys))
        self.list_title.set_text(heading)
        self.separator_btn.set_sensitive(not term)
        if not keys:
            self.listing.add(line(tr('Nenhum resultado.') if term else
                                  tr('Use a busca para fixar o primeiro aplicativo.')))
        for i, key in enumerate(keys):
            row = styled(Gtk.Box(spacing=8), 'app-row')
            app = None if is_separator(key) else desktop(key)
            if is_separator(key):
                row.add(symbol('remove', 26))
            else:
                icon = app.get_icon() if app else None
                image = Gtk.Image.new_from_gicon(
                    icon or Gio.ThemedIcon.new('application-x-executable'), Gtk.IconSize.LARGE_TOOLBAR)
                image.set_pixel_size(26)
                row.add(image)
            name = app.get_display_name() if app else tr('Separador') if is_separator(key) else key
            label = line(name, width=30)
            label.set_tooltip_text(None if is_separator(key) else key)
            row.pack_start(label, True, True, 0)
            if term:
                if key in self.pins:
                    row.add(line(tr('Já fixado'), 'minor'))
                else:
                    row.add(button('add', tr('Fixar {name}').format(name=name),
                                   lambda _, k=key: self.pin(k)))
            else:
                for image, tip, step in [('up', tr('Subir {name}'), -1),
                                         ('down', tr('Descer {name}'), 1),
                                         ('remove', tr('Remover {name}') if is_separator(key)
                                          else tr('Desafixar {name}'), 0)]:
                    btn = button(image, tip.format(name=name),
                                 lambda _, ix=i, offset=step: self.move_pin(ix, offset))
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
        """Draft the controls as the profile of the monitor they describe.

        A disconnected monitor is shown with the principal's settings. No profile is created
        from that; one the principal already has is updated, or the edit would have no effect.
        """
        _, device = monitor_id(self.get_display(), self.current)
        values = {key: self.read(key) for key in PROFILE}
        original = resolve(self.dock.saved, device, self.current)
        stored = self.dock.saved['profiles']
        keys = (device, f'{self.current}:{device}', f'-1:{device}')
        if (self.current >= self.get_display().get_n_monitors()
                and not any(key in self.profiles for key in keys)):
            return None, values, original
        if any(value != original[key] for key, value in values.items()):
            self.profiles[device] = values
            self.pending_monitors.add(device)
        else:
            self.pending_monitors.discard(device)
            if device in stored:
                self.profiles[device] = stored[device]
            else:
                self.profiles.pop(device, None)
        return device, values, original

    def profile_changed(self, *_):
        self.save_profile()
        self.current = self.read('monitor')
        _, device = monitor_id(self.get_display(), self.current)
        self.pending_monitors.discard(device)  # Current edits are tracked by the controls.
        shown = resolve(dict(self.dock.saved, profiles=self.profiles), device, self.current)
        for key in PROFILE:
            self.fields[key].set_active_id(str(shown[key]))

    def apply(self, *_):
        device, values, original = self.save_profile()
        new = dict(self.dock.saved)
        new.update({key: self.read(key) for key in self.fields
                    if key != 'login' and key not in PROFILE})
        # Only what was changed here becomes a default; values inherited from a profile do not.
        new.update({key: value for key, value in values.items() if value != original[key]})
        profiles = dict(self.profiles)
        if device:
            profiles[device] = values
        new.update(pins=self.pins, folders=self.folders.paths, profiles=profiles,
                   widget_order=self.order_list.order)
        try:
            new = validate(new)
            save(self.dock.path, new)
        except (OSError, ValueError) as exc:
            self.dock.error(str(exc))
            return
        login, problem = self.read('login'), None
        try:
            if login != LOGIN.exists():
                shortcut(LOGIN, login)
        except (OSError, ValueError) as exc:
            problem = str(exc)
        dock = self.dock
        dock.saved = new
        dock.update_layout()
        self.destroy()
        if problem:  # After destroy, so the dialog is not parented to the closing window.
            dock.error(problem)
