"""Interactive, transient window/tab list. The pointer alone never requests focus."""
from .widgets import Panel, Gdk, Gtk, GLib, line, column, styled
from .tabs import Query


class Overview(Panel):
    def __init__(self, apps, anchor, passive):
        self.apps = apps
        self.passive = passive
        self.provider = None
        self.records = []
        self.kind = 'janela'
        self.digest = None
        self.close_timer = None
        self.box = column(8)
        head = Gtk.Box(spacing=10)
        head.pack_start(line(anchor.display_name, 'heading', 24), True, True, 0)
        self.count = line('', 'minor')
        head.add(self.count)
        self.box.add(head)
        self.search = styled(Gtk.SearchEntry(placeholder_text='Buscar nas janelas e guias…'), 'search')
        self.search.connect('search-changed', self.filter_rows)
        self.search.connect('stop-search', lambda *_: self.destroy())
        self.search.connect('button-press-event', self.interact)
        self.search.connect('activate', lambda *_: self.run_selected())
        self.box.add(self.search)
        self.listing = styled(Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE), 'results')
        self.listing.connect('row-activated', self.run_selected)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_size_request(352, -1)
        self.scroll.set_min_content_height(44)
        self.scroll.add(self.listing)
        self.box.add(self.scroll)
        self.empty = line('Nenhum resultado. Tente outro título.', 'minor')
        self.box.add(self.empty)
        super().__init__(anchor, self.box, passive=passive)
        self.connect('destroy', self.finish)
        self.connect('enter-notify-event', self.stay)
        self.connect('leave-notify-event', self.leave)
        # A click anywhere takes focus: short lists have no search entry to click.
        self.connect('button-press-event', self.interact)
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK
                        | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.render({})
        if anchor.family and apps.prefs['tabs'] and apps.prefs['titles']:
            self.provider = Query(apps.get_toplevel().get_application().get_dbus_connection(),
                                  anchor.family, self.render)

    def finish(self, *_):
        self.stay()
        if self.provider:
            self.provider.close()
        self.records.clear()
        self.digest = None
        if self.apps.overview is self:
            self.apps.overview = None

    def stay(self, *_):
        if self.close_timer:
            GLib.source_remove(self.close_timer)
            self.close_timer = None

    def leave(self, widget=None, event=None):
        if event and event.detail == Gdk.NotifyType.INFERIOR:
            return
        if self.passive:
            self.stay()
            self.close_timer = GLib.timeout_add(340, self.expire)

    def expire(self):
        self.close_timer = None
        self.destroy()
        return False

    def interact(self, *_):
        self.stay()
        self.passive = False
        self.set_accept_focus(True)
        self.present()
        target = self.search if self.search.get_visible() else self.listing.get_selected_row()
        if target:
            target.grab_focus()
        return False

    def render(self, groups):
        self.groups = groups  # kept so a window change can redraw without a new query
        records = []
        windows = {}
        for idx, (session, tabs) in enumerate(sorted(groups.items()), 1):
            for win, tab, title, active, playing in sorted(tabs, key=lambda row: row[0]):
                number = windows.setdefault((session, win), len(windows) + 1)
                prefix = f'P{idx} · ' if len(groups) > 1 else ''
                label = prefix + f'J{number}'
                records.append((label, title, active, playing, (session, win, tab)))
        tabs = bool(records)
        live = self.apps.live(self.anchor)
        # Fewer provider windows than X11 ones: some profile has no extension or timed out.
        # The match is by count only, so every window is listed, without its title.
        if not tabs or len(windows) < len(live):
            for idx, win in enumerate(live, 1):
                private = tabs or not self.apps.prefs['titles'] or (
                    self.anchor.family and self.apps.prefs['tabs'])
                if tabs:  # Listed among tabs, the row says what choosing it does.
                    title = 'Ir para a janela %d' % idx
                else:
                    title = 'Janela %d' % idx if private else win.get_name()
                records.append(('' if tabs else str(idx), title, win.is_active(), False,
                                win.get_xid()))
        if self.digest == records:
            return
        self.digest = records
        self.records = records.copy()
        selected = self.listing.get_selected_row()
        previous = selected.action if selected else None
        self.kind = 'guia' if tabs else 'janela'
        for item in self.listing.get_children():
            item.destroy()
        for label, title, active, audible, action in records:
            row = Gtk.ListBoxRow()
            row.action = action
            row.text = title.casefold()
            body = styled(Gtk.Box(spacing=10), 'choice')
            body.add(line(label, 'minor'))
            body.pack_start(line(title, 'main' if active else 'normal', 31), True, True, 0)
            if audible:
                body.add(Gtk.Image.new_from_icon_name('audio-volume-high-symbolic', Gtk.IconSize.MENU))
            if active:
                body.add(line('●', 'accent'))
            row.add(body)
            self.listing.add(row)
        self.listing.show_all()
        self.search.set_visible(tabs or len(records) > 4 or bool(self.search.get_text()))
        if self.search.get_visible() and not self.passive:
            self.search.grab_focus()
        self.filter_rows(preferred=previous)

    def filter_rows(self, *_, preferred=None):
        term = self.search.get_text().casefold().strip()
        shown = []
        for item in self.listing:
            visible = term in item.text
            item.set_visible(visible)
            if visible:
                shown.append(item)
        self.scroll.set_visible(bool(shown))
        self.empty.set_visible(not shown)
        # With tabs listed, the extra window rows are not counted as tabs.
        counts = lambda action: self.kind == 'janela' or isinstance(action, tuple)
        total = sum(counts(record[-1]) for record in self.records)
        kind = self.kind if total == 1 else self.kind + 's'
        count = f'{sum(counts(row.action) for row in shown)} de {total}' if term else str(total)
        self.count.set_text(f'{count} {kind}')
        if shown:
            target = next((row for row in shown if row.action == preferred), shown[0])
            self.listing.select_row(target)
            self.scroll_to_selected()
        else:
            self.listing.unselect_all()
        self.scroll.set_min_content_height(max(44, min(310, 41 * len(shown))))

    def scroll_to_selected(self):
        # Wait until GTK has allocated freshly filtered rows, even if search retains focus.
        self.add_tick_callback(self.reveal_selection)

    def reveal_selection(self, widget, clock):
        target = self.listing.get_selected_row()
        if target:
            rect = target.get_allocation()
            self.scroll.get_vadjustment().clamp_page(rect.y, rect.y + rect.height)
        return False

    def key(self, widget, event):
        if event.keyval in (Gdk.KEY_Down, Gdk.KEY_Up):
            items = [item for item in self.listing if item.get_visible()]
            if items:
                current = self.listing.get_selected_row()
                i = items.index(current) if current in items else 0
                target = items[(i + (1 if event.keyval == Gdk.KEY_Down else -1)) % len(items)]
                self.listing.select_row(target)
                self.scroll_to_selected()
            return True
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.run_selected()
            return True
        return super().key(widget, event)

    def run_selected(self, widget=None, row=None):
        item = row or self.listing.get_selected_row()
        if not item or not item.get_visible():
            return
        action = item.action
        if isinstance(action, tuple):
            name, win, tab = action
            error = self.apps.error
            self.provider.request(name, dict(op='activate', window=win, id=tab),
                                  lambda _, ok: None if ok is True else
                                  error('A guia não está mais disponível.'))
        else:
            self.apps.activate(action)
        self.destroy()
