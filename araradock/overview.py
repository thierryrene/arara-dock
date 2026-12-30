"""Interactive, transient window/tab list. The pointer alone never requests focus."""
import os
from .afterimage import linger
from .appearance import tone_hint
from .widgets import Panel, Search, Gdk, Gtk, GLib, Pango, line, column, styled
from .tabs import Query
from .core import CARD, absence, card_columns, thumbnail_box
from .i18n import tr, trn
from .glass import bodiless, cross, emblem, glyph, rounded, texture
from .preview import Camera
from .symbols import symbol
from .themes import look_of
from .peek import SETTLE, Peek

GAP = 4  # between two cards
DELETE = Gdk.KEY_Delete, Gdk.KEY_KP_Delete


class Cards(Gtk.FlowBox):
    """A grid that answers to the same names as the text list, so both are driven alike."""
    def __init__(self):
        super().__init__(selection_mode=Gtk.SelectionMode.SINGLE, homogeneous=True,
                         row_spacing=GAP, column_spacing=GAP, halign=Gtk.Align.CENTER,
                         valign=Gtk.Align.START)

    def get_selected_row(self):
        return next(iter(self.get_selected_children()), None)

    def select_row(self, card):
        self.select_child(card)

    def get_row_at_index(self, index):
        return self.get_child_at_index(index)

    def card_at(self, x, y):
        """The card at a point; half of the gap around a card counts as that card."""
        def under(card):
            rect, margin = card.get_allocation(), GAP / 2
            return (rect.x - margin <= x < rect.x + rect.width + margin
                    and rect.y - margin <= y < rect.y + rect.height + margin)
        return next((card for card in self if card.get_visible() and under(card)), None)


class Card(Gtk.FlowBoxChild):
    """One window: its app and title above its thumbnail, or why there is none."""
    def __init__(self, title, active, icon, size, radius, close, hint):
        super().__init__()
        self.icon, self.size, self.radius = icon, size, radius
        self.shot = self.note = None
        body = column(6)
        head = Gtk.Box()
        head.set_size_request(-1, 22)
        badge = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
        badge.set_size_request(18, 18)
        badge.connect('draw', lambda _, cr: emblem(cr, self.icon, 0, 0, 18))
        head.pack_start(badge, False, False, 0)
        label = styled(line(title, 'main' if active else 'normal'), 'title')
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_max_width_chars(1)  # A long title must not widen the card.
        label.set_margin_start(8)
        label.set_margin_end(4)
        head.pack_start(label, True, True, 0)
        # The dot and the button share one place, always there, so that nothing moves.
        place = Gtk.Overlay(valign=Gtk.Align.CENTER)
        under = Gtk.Box()
        under.set_size_request(22, 22)
        if active:
            under.set_center_widget(styled(line('●', 'accent'), 'dot'))
        place.add(under)
        shut = styled(Gtk.Button(has_tooltip=True), 'action', 'shut')
        shut.connect('query-tooltip',
                     lambda _, x, y, keyboard, tip: tip.set_text(hint(self)) or True)
        shut.add(glyph(cross, 10))
        shut.get_accessible().set_name(tr('Fechar janela'))
        shut.connect('clicked', lambda _: close(self.action))
        # Reported by the overlay instead, GTK looks up the box and finds no tooltip there.
        shut.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
        place.add_overlay(shut)
        head.pack_start(place, False, False, 0)
        body.add(head)
        self.area = Gtk.DrawingArea(halign=Gtk.Align.CENTER)
        self.area.set_size_request(*size)
        self.area.connect('draw', self.paint)
        body.add(self.area)
        self.add(styled(body, 'card'))
        self.get_accessible().set_name(title)

    def show_shot(self, shot, note):
        self.shot, self.note = shot, note
        self.area.queue_draw()

    def paint(self, area, cr):
        width, height = area.get_allocated_width(), area.get_allocated_height()
        context = area.get_style_context()
        text = context.get_color(context.get_state())
        rounded(cr, 0, 0, width, height, self.radius)
        cr.set_source_rgba(text.red, text.green, text.blue, .07)
        cr.fill()
        cr.save()
        rounded(cr, 0, 0, width, height, self.radius)
        cr.clip()
        if self.shot:
            scale = self.shot.get_device_scale()[0]
            w, h = self.shot.get_width() / scale, self.shot.get_height() / scale
            # Read for a larger frame, before the application had a second window.
            ratio = min(1, width / w, height / h)
            cr.translate(round((width - w * ratio) / 2), round((height - h * ratio) / 2))
            cr.scale(ratio, ratio)
            cr.set_source_surface(self.shot, 0, 0)
            cr.paint()
        else:
            self.paint_absence(area, cr, width, height)
        cr.restore()
        # Without a line, a white window has no edge on a light panel, nor a black one on a dark.
        rounded(cr, .5, .5, width - 1, height - 1, self.radius)
        cr.set_line_width(1)
        cr.set_source_rgba(text.red, text.green, text.blue, .14)
        cr.stroke()

    def paint_absence(self, area, cr, width, height):
        """The icon and the note under it, centred together."""
        note = area.create_pango_layout(self.note or '')
        font = area.get_pango_context().get_font_description().copy()
        font.set_absolute_size(12 * Pango.SCALE)  # As the class "minor".
        font.set_weight(Pango.Weight.MEDIUM)
        note.set_font_description(font)
        w, h = note.get_pixel_size()
        top = round((height - 48 - (8 + h if self.note else 0)) / 2)
        emblem(cr, self.icon, round((width - 48) / 2), top, 48)
        if self.note:
            cr.push_group()
            Gtk.render_layout(area.get_style_context(), cr, round((width - w) / 2), top + 56, note)
            cr.pop_group_to_source()
            cr.paint_with_alpha(.88)


class Overview(Panel):
    def __init__(self, apps, anchor, passive):
        self.apps = apps
        self.passive = passive
        self.provider = None
        self.records = []
        self.kind = 'window'
        self.digest = None
        self.close_timer = None
        self.previews = apps.prefs['previews']
        self.awaiting = bool(anchor.family and apps.prefs['tabs'] and apps.prefs['titles'])
        self.capture_timer = self.capture_idle = self.camera = self.icon = None
        self.shots, self.queue = {}, []
        self.peek = Peek(self, apps.prefs['highlight'])
        self.pointer = None  # where it was last seen, in screen coordinates
        self.guide = None  # What chose the card last: 'pointer', 'keys' or neither.
        self.deleting = False  # Delete is held down.
        self.closing = None  # the window last asked to close
        self.frames = 0  # left until the cards are where a new layout puts them
        self.spot = None  # position and size of the panel when they were last told
        self.columns = 1
        self.box = column(8)
        if passive:
            styled(self.box, 'passive')
        # A grid, so that the search field can take the place of the name over the cards.
        self.head = Gtk.Grid(column_spacing=10, row_spacing=8)
        self.name = line(anchor.display_name, 'heading', 24)
        self.name.set_hexpand(True)
        self.head.attach(self.name, 0, 0, 1, 1)
        self.count = line('', 'minor')
        self.head.attach(self.count, 1, 0, 1, 1)
        self.box.add(self.head)
        self.search = styled(Search(tr('Buscar nas janelas e guias…'), hexpand=True), 'search')
        tone_hint(self.search, look_of(apps.prefs).panel)
        self.search.connect('search-changed', self.searched)
        self.search.connect('stop-search', lambda *_: self.destroy())
        self.search.connect('button-press-event', self.interact)
        self.search.connect('activate', lambda *_: self.run_selected())
        self.head.attach(self.search, 0, 1, 2, 1)
        self.text_list = styled(Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE), 'results')
        self.text_list.connect('row-activated', self.run_selected)
        self.cards = styled(Cards(), 'cards')
        self.cards.connect('child-activated', self.run_selected)
        for signal in ('enter', 'leave', 'motion'):
            self.cards.connect(signal + '-notify-event', self.point)
        self.listing = self.text_list
        holder = column(0)
        holder.add(self.text_list)
        holder.add(self.cards)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_size_request(352, -1)
        self.scroll.set_min_content_height(44)
        self.scroll.add(holder)
        self.box.add(self.scroll)
        self.empty = line(tr('Nenhum resultado. Tente outro título.'), 'minor')
        self.box.add(self.empty)
        super().__init__(anchor, self.box, passive=passive)
        self.connect('destroy', self.finish)
        self.connect('enter-notify-event', self.stay)
        self.connect('leave-notify-event', self.leave)
        self.connect('configure-event', self.placed)
        self.scroll.get_vadjustment().connect('value-changed', lambda _: self.follow())
        self.connect('key-release-event', self.release)
        # A click anywhere takes focus: short lists have no search entry to click.
        self.connect('button-press-event', self.interact)
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK
                        | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.render({})
        if self.awaiting:  # The text list stays until the browser says whether it has tabs.
            self.provider = Query(apps.get_toplevel().get_application().get_dbus_connection(),
                                  anchor.family, self.answered)

    def answered(self, groups):
        self.awaiting = False
        self.render(groups)

    def finish(self, *_):
        self.stay()
        self.peek.end()
        if self.provider:
            self.provider.close()
        self.stop_capture()
        self.shots.clear()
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
        self.box.get_style_context().remove_class('passive')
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
                label = tr('J{number}').format(number=number)
                if len(groups) > 1:
                    label = tr('P{number}').format(number=idx) + ' · ' + label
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
                    title = tr('Ir para a janela {number}').format(number=idx)
                else:
                    title = tr('Janela {number}').format(number=idx) if private else win.get_name()
                records.append(('' if tabs else str(idx), title, win.is_active(), False,
                                win.get_xid()))
        cards = self.previews and not tabs and not self.awaiting
        if self.digest == (cards, records):
            return
        if self.moves and self.digest and [row[-1] for row in records] != [
                row[-1] for row in self.digest[1]]:
            # One came or went: the old arrangement fades over the new one.
            linger(self, self.arrival.value)
        self.digest = cards, records
        self.records = records.copy()
        selected = self.listing.get_selected_row()
        previous = selected.action if selected else None
        around = self.neighbours(selected)
        self.kind = 'tab' if tabs else 'window'
        for item in self.text_list.get_children() + self.cards.get_children():
            item.destroy()
        self.listing = self.cards if cards else self.text_list
        if cards:
            self.fill_cards(records)
            records = []
        for label, title, active, audible, action in records:
            row = Gtk.ListBoxRow()
            row.action = action
            row.text = title.casefold()
            body = styled(Gtk.Box(spacing=10), 'choice')
            body.add(line(label, 'minor'))
            body.pack_start(line(title, 'main' if active else 'normal', 31), True, True, 0)
            if audible:
                body.add(symbol('sound', 16))
            if active:
                body.add(line('●', 'accent'))
            row.add(body)
            self.listing.add(row)
        self.listing.show_all()
        self.text_list.set_visible(not cards)
        self.cards.set_visible(cards)
        self.arrange(cards, tabs or len(self.records) > 4 or bool(self.search.get_text()))
        if self.search.get_visible() and not self.passive:
            self.search.grab_focus()
        self.filter_rows(preferred=around)
        if cards:
            chosen = self.listing.get_selected_row()
            if self.guide == 'keys' and chosen and chosen.action != previous:
                self.peek.aim(chosen.action, SETTLE)  # The next Delete is for this one.
            self.follow()
            self.start_capture()
        else:
            self.stop_capture()

    def arrange(self, cards, searching):
        """Over the cards, which say what they are, there is at most the search and the count."""
        context = self.box.get_style_context()
        (context.add_class if cards else context.remove_class)('previews')
        self.head.child_set_property(self.search, 'top-attach', 0 if cards else 1)
        self.head.child_set_property(self.search, 'width', 1 if cards else 2)
        self.name.set_visible(not cards)
        self.search.set_visible(searching)
        self.count.set_visible(searching or not cards)
        edge = 8 if cards else 0  # In line with the thumbnails.
        self.head.set_margin_top(edge)
        self.search.set_margin_start(edge)
        self.count.set_margin_end(edge)
        self.head.set_visible(searching or not cards)
        # As wide as the cards, so that the panel holds its size while a search hides some.
        width = self.columns * CARD + (self.columns - 1) * GAP if cards else -1
        self.head.set_size_request(width, -1)
        self.scroll.set_size_request(-1 if cards else 352, -1)

    def neighbours(self, selected):
        """What to select, in order of preference, should the selected row go away."""
        shown = [item for item in self.listing if item.get_visible()]
        at = shown.index(selected) if selected in shown else 0
        return [item.action for item in shown[at:] + shown[:at][::-1]]

    def fill_cards(self, records):
        owner = self.anchor.get_toplevel()
        if self.icon is None:
            self.icon = texture(self.anchor.gicon, self.anchor.base, 64,
                                self.anchor.get_scale_factor())
        self.columns = card_columns(len(records), owner.beside_width() - 80)
        self.cards.set_min_children_per_line(self.columns)
        self.cards.set_max_children_per_line(self.columns)
        size = thumbnail_box(len(records))
        radius = 2 if owner.prefs['corners'] == 4 else 5
        for _, title, active, _, xid in records:
            card = Card(title, active, self.icon, size, radius, self.close_window,
                        self.close_hint)
            card.action, card.text = xid, title.casefold()
            if xid in self.shots:  # A redraw must not blink back to the placeholder.
                card.show_shot(*self.shots[xid])
            self.cards.add(card)
        self.shots = {xid: shot for xid, shot in self.shots.items()
                      if any(xid == record[-1] for record in records)}

    def close_window(self, xid):
        self.peek.end()  # The window may answer with a question, which must be in sight.
        # The panel shrinks and may leave the pointer outside: keep it, as after any click.
        self.interact()
        self.closing = xid
        self.apps.close_window(xid)

    def close_hint(self, card):
        """Names the key only where it does the same as the button."""
        keyed = not self.passive and card.is_selected() and not self.editing()
        return tr('Fechar janela (Delete)') if keyed else tr('Fechar janela')

    def start_capture(self):
        if self.capture_timer is None:
            self.capture_timer = GLib.timeout_add(1000, self.refresh_shots)
        self.refresh_shots()

    def stop_capture(self):
        for source in (self.capture_timer, self.capture_idle):
            if source is not None:
                GLib.source_remove(source)
        self.capture_timer = self.capture_idle = None
        self.queue = []

    def refresh_shots(self):
        if self.capture_idle is None:
            self.queue = [card.action for card in self.cards if card.get_visible()]
            if self.queue:  # One window per idle turn, so many of them never stall the panel.
                self.capture_idle = GLib.idle_add(self.capture_next)
        return True

    def capture_next(self):
        if self.queue and self.get_visible():
            self.shoot(self.queue.pop(0))
            if self.queue:
                return True
        self.capture_idle = None
        return False

    def point(self, widget, event):
        """Follow the pointer over the cards, whichever of their parts reports it."""
        seen = event.x_root, event.y_root
        if self.pointer != seen:  # Cards that the arrow keys scroll under it do not count.
            self.pointer, self.guide = seen, 'pointer'
        self.hover(self.card_under(*seen))
        return False

    def placed(self, _, event):
        spot = event.x, event.y, event.width, event.height
        if self.spot != spot:  # Told again each time a card changes its looks.
            self.spot = spot
            self.follow()
        return False

    def follow(self):
        """The cards are being laid out anew: find out which one a still pointer ends up on."""
        if not self.frames:
            self.add_tick_callback(self.track)
        self.frames = 2  # GTK allocates in the first one, after its callbacks.

    def track(self, *_):
        self.frames -= 1
        if self.frames:
            return True
        if self.listing is self.cards:
            pointer = self.get_display().get_default_seat().get_pointer()
            under = pointer.get_window_at_position()[0]
            inside = under and under.get_toplevel() == self.get_window()
            card = self.card_under(*pointer.get_position()[1:]) if inside else None
            if card is None or card.action != self.closing:  # It may be asking a question.
                self.hover(card)
        return False

    def hover(self, card):
        """Mark the card the pointer is on and, if it is the pointer that guides, choose it."""
        for other in self.cards:  # GTK does not do it for the children of a flow box.
            if other is card:
                other.set_state_flags(Gtk.StateFlags.PRELIGHT, False)
            else:
                other.unset_state_flags(Gtk.StateFlags.PRELIGHT)
        if self.guide != 'pointer':
            return
        if card is None:
            self.peek.end()
        elif self.peek.enabled:
            self.peek.aim(card.action)
            # Enter and Delete must act on the window that is shown, not on another one.
            if self.cards.get_selected_row() is not card:
                self.cards.select_row(card)
                if isinstance(self.get_focus(), (Card, Gtk.Button)):  # Or a close button.
                    card.grab_focus()

    def card_under(self, x_root, y_root):
        _, left, top = self.get_window().get_origin()
        x, y = x_root - left, y_root - top
        at, port = self.scroll.translate_coordinates(self, 0, 0), self.scroll.get_allocation()
        if at and 0 <= x - at[0] < port.width and 0 <= y - at[1] < port.height:
            return self.cards.card_at(*self.translate_coordinates(self.cards, int(x), int(y)))
        return None

    def spared(self):
        """What a highlight must leave in sight: the bar and this panel, with their corners.

        A bar without a body is dimmed with the rest: sparing it would leave a lit rectangle of
        the desktop around the icons.
        """
        dock, corners = self.get_transient_for(), self.anchor.get_toplevel().prefs['corners']
        panel = self.bounds, min(corners, 16)
        if bodiless(dock.prefs['look'].theme, self.get_screen().is_composited()):
            return [panel]
        return [(dock.bounds, min(corners, *(n / 2 for n in dock.bounds[2:]))), panel]

    def dock_corner(self):
        """Of the dock's window, which is larger than its bar, on the screen."""
        dock = self.get_transient_for()
        return dock.bounds[0] - dock.margin, dock.bounds[1] - dock.margin

    def flying(self, cr):
        """The icons that bounce, in screen coordinates, for what is drawn over the dock."""
        cr.save()
        cr.translate(*self.dock_corner())
        self.apps.bouncer.draw(self.get_transient_for(), cr)
        cr.restore()

    def find(self, xid):
        window = next((w for w in self.apps.live(self.anchor) if w.get_xid() == xid), None)
        return None if window is None or window.get_pid() == os.getpid() else window

    def missing(self, window):
        workspace, active = window.get_workspace(), window.get_screen().get_active_workspace()
        return absence(window.is_minimized(),
                       bool(workspace and active and workspace != active))

    def lens(self):
        self.camera = self.camera or Camera()
        return self.camera

    def shoot(self, xid):
        card = next((card for card in self.cards if card.action == xid), None)
        window = self.find(xid)
        if not card or not window:
            return
        note = self.missing(window)
        shot = None
        if note is None:
            scale = self.get_scale_factor()
            shot = self.lens().capture(xid, card.size[0] * scale, card.size[1] * scale)
            if shot:
                shot.set_device_scale(scale, scale)
            else:
                note = tr('Sem prévia')
        self.shots[xid] = shot, note
        card.show_shot(shot, note)

    def searched(self, *_):
        self.guide = None  # Neither a still pointer nor the arrows chose what a search finds.
        self.peek.end()
        self.filter_rows()

    def filter_rows(self, preferred=()):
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
        counts = lambda action: self.kind == 'window' or isinstance(action, tuple)
        total = sum(counts(record[-1]) for record in self.records)
        if self.kind == 'window':
            text = (trn('{found} de {count} janela', '{found} de {count} janelas', total) if term
                    else trn('{count} janela', '{count} janelas', total))
        else:
            text = (trn('{found} de {count} guia', '{found} de {count} guias', total) if term
                    else trn('{count} guia', '{count} guias', total))
        self.count.set_text(text.format(found=sum(counts(row.action) for row in shown),
                                        count=total))
        if shown:
            rows = {row.action: row for row in shown}
            target = next((rows[action] for action in preferred if action in rows), shown[0])
            self.listing.select_row(target)
            self.peek.keep(target.action)
            self.scroll_to_selected()
        else:
            self.listing.unselect_all()
            self.peek.end()
        self.scroll.set_min_content_height(self.content_height(shown))

    def content_height(self, shown):
        if self.listing is self.text_list:
            return max(44, min(310, 41 * len(shown)))
        if not shown:
            return 44
        row = shown[0].get_preferred_height()[1]
        rows = (len(shown) + self.columns - 1) // self.columns
        room = self.anchor.get_toplevel().workarea().height - 220
        return max(44, min(rows * (row + GAP) - GAP, 2 * (row + GAP) + 24, room))

    def scroll_to_selected(self):
        # Wait until GTK has allocated freshly filtered rows, even if search retains focus.
        self.add_tick_callback(self.reveal_selection)

    def reveal_selection(self, widget, clock):
        target = self.listing.get_selected_row()
        if target:
            rect = target.get_allocation()
            self.scroll.get_vadjustment().clamp_page(rect.y, rect.y + rect.height)
        return False

    def editing(self):
        return self.search.is_focus() and bool(self.search.get_text())

    def release(self, _, event):
        if event.keyval in DELETE:
            self.deleting = False
        return False

    def key(self, widget, event):
        grid = self.listing is self.cards
        steps = {Gdk.KEY_Down: 1, Gdk.KEY_Up: -1}
        # Sideways arrows belong to the cursor while a search term is being edited.
        if grid and not self.editing():
            steps.update({Gdk.KEY_Right: 1, Gdk.KEY_Left: -1})
        if event.keyval in steps:
            items = [item for item in self.listing if item.get_visible()]
            if items:
                current = self.listing.get_selected_row()
                i = items.index(current) if current in items else 0
                step = steps[event.keyval]
                vertical = event.keyval in (Gdk.KEY_Down, Gdk.KEY_Up)
                if grid and vertical and len(items) > self.columns:  # A whole row at a time.
                    j = i + step * self.columns
                    j = j if 0 <= j < len(items) else i
                else:
                    j = (i + step) % len(items)
                self.listing.select_row(items[j])
                if grid and not self.search.is_focus():
                    items[j].grab_focus()
                self.scroll_to_selected()
                if grid:
                    self.guide = 'keys'
                    self.peek.aim(items[j].action, SETTLE)
            return True
        if event.keyval in DELETE:
            # Held down, the key repeats: it closes one window, and none if it was erasing text.
            repeated, self.deleting = self.deleting, True
            if grid and not self.editing():
                item = self.listing.get_selected_row()
                if item and not repeated:
                    self.close_window(item.action)
                return True
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if isinstance(self.get_focus(), Gtk.Button):  # The close button of a card.
                return super().key(widget, event)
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
                                  error(tr('A guia não está mais disponível.')))
        else:
            self.apps.activate(action)
        self.destroy()
