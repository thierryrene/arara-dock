"""Compact music and resource widgets, rendered by GTK and Cairo."""
import io
import math
import os
import stat
import time
from datetime import date
import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango
from .afterimage import linger
from .appearance import tone
from .core import TOP_PROCESSES, bit_rate, bit_total, decimal_bits
from .edges import beside, leading, upright
from .glass import DEPTH, cast, engrave, surface, rounded
from .i18n import later, short_date, tr, trn
from .lyrics import MISSING, Recent, current, fetch, request
from .media import Players, choose
from .memory import release_soon
from .motion import ARRIVE, TRAVEL, Tween
from .symbols import PAINTS, symbol
from .themes import look_of


def styled(widget, *classes):
    for name in classes:
        widget.get_style_context().add_class(name)
    return widget


def column(gap=4):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=gap)


def line(text, kind='main', width=None):
    label = styled(Gtk.Label(label=text, xalign=0), kind)
    if width:
        label.set_max_width_chars(width)
        label.set_ellipsize(Pango.EllipsizeMode.END)
    return label


def button(name, tip, action, size=18):
    btn = styled(Gtk.Button(image=symbol(name, size), tooltip_text=tip), 'action')
    btn.get_accessible().set_name(tip)
    btn.connect('clicked', action)
    return btn


def warning(parent, text):
    """A dialog with a sign of our own: that of GTK is an SVG file of the icon theme."""
    sign = symbol('warning', 48)
    sign.show()
    return Gtk.MessageDialog(transient_for=parent, modal=True, text=text, image=sign,
                             message_type=Gtk.MessageType.WARNING)


class Search(Gtk.SearchEntry):
    """With our own lens and cross, painted where GTK keeps the room for those of the theme."""
    SIDES = {'search': Gtk.EntryIconPosition.PRIMARY, 'close': Gtk.EntryIconPosition.SECONDARY}
    NOTHING = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 16, 16)
    NOTHING.fill(0)

    def __init__(self, hint, **properties):
        super().__init__(placeholder_text=hint, **properties)
        self.clear()
        self.connect_after('changed', self.clear)  # GTK names the cross again at each change.
        self.connect_after('draw', self.paint)

    def shown(self):
        return [name for name in self.SIDES if name == 'search' or self.get_text()]

    def clear(self, *_):
        for name in self.shown():
            self.set_icon_from_pixbuf(self.SIDES[name], self.NOTHING)

    def paint(self, _, cr):
        context = self.get_style_context()
        color = context.get_color(context.get_state())
        cr.set_source_rgba(color.red, color.green, color.blue, color.alpha * .72)
        for name in self.shown():
            area = self.get_icon_area(self.SIDES[name])
            engrave(cr, PAINTS[name], area.x, area.y + (area.height - 16) / 2, 16)


PANEL_GAP = 10  # between the bar and a panel: clear of the bar's shadow, on any edge
RISE = 4  # how far a panel comes from the side of the bar: window managers allow no more
GLIDE = 160  # at most, from the place of the panel that closed for it to open
NEARBY = .25  # seconds between both: a click closes one as it goes down and opens the other after


def untold(widget, *_):
    """No tooltip now. Unlike has-tooltip, this outlives a new text, such as the next track."""
    GObject.signal_stop_emission_by_name(widget, 'query-tooltip')
    return False


class Panel(Gtk.Window):
    """A real transient: GTK 3 popovers can be clipped by a narrow dock."""
    last = float('-inf'), None  # when one closed, and where it was

    def __init__(self, anchor, box, passive=False, narrow=None):
        """narrow(missing) is called for a box that many pixels too wide to fit beside the bar."""
        parent = anchor.get_toplevel()
        super().__init__(transient_for=parent, decorated=False, resizable=False,
                         destroy_with_parent=True, skip_taskbar_hint=True, skip_pager_hint=True)
        self.anchor = anchor
        self.bounds = self.start = None  # the panel without its shadow, and where it comes from
        composited = self.get_screen().is_composited()
        self.margin = DEPTH if composited else 0
        self.moves = parent.prefs['animations'] and composited
        self.arrival = Tween(self, self.approach, lambda: self.moves)
        self.set_accept_focus(not passive)
        self.set_focus_on_map(not passive)
        self.set_application(parent.get_application())
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)  # The Shell unfolds dialogs its own way.
        self.set_keep_above(True)
        self.set_title(tr('Arara • Detalhes'))
        styled(self, 'arara')
        tone(styled(box, 'panel'), look_of(parent.prefs).panel)
        surface(box, parent.prefs, panel=True)
        if self.moves:
            styled(box, 'motion')
        for side in ('start', 'end', 'top', 'bottom'):
            getattr(box, 'set_margin_' + side)(self.margin)
        if self.get_screen().get_rgba_visual():
            self.set_visual(self.get_screen().get_rgba_visual())
        self.add(box)
        if narrow and upright(parent.prefs['edge']):
            box.show_all()  # What is hidden has no width.
            missing = self.get_preferred_width()[1] - 2*self.margin - parent.beside_width()
            if missing > 0:
                narrow(missing)
        self.connect('size-allocate', self.place)
        self.connect('realize', self.prepare)
        self.connect('draw', self.draw_shadow)
        self.connect("focus-out-event", self.dismiss)
        self.connect('key-press-event', self.key)
        self.handler = anchor.connect('destroy', lambda *_: Gtk.Window.destroy(self))
        # Beside the bar and centred on the tile, as its tooltip: that would cover the panel.
        self.hush = anchor.connect('query-tooltip', untold)
        self.connect('destroy', self.cleanup)
        self.show_all()
        self.arrival.to(1, ARRIVE)
        anchor.trigger_tooltip_query()  # One may be there already.
        if not passive:
            self.present()

    def destroy(self):
        """Closed at once for everyone; only its looks linger."""
        if self.get_mapped():
            if self.moves:
                linger(self, self.arrival.value)
            Panel.last = time.monotonic(), self.bounds
        super().destroy()

    def cleanup(self, *_):
        for handler in (self.handler, self.hush):
            if self.anchor.handler_is_connected(handler):
                self.anchor.disconnect(handler)
        # From one icon to the next, a panel opens as another closes: only the last one counts.
        release_soon(busy=panel_open)

    def key(self, widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    def dismiss(self, *_):
        GLib.timeout_add(120, self.dismiss_if_inactive)
        return False

    def dismiss_if_inactive(self):
        if self.get_visible() and not self.is_active():
            self.destroy()
        return False

    def place(self, widget, rect):
        owner = self.get_transient_for()
        area = owner.workarea()
        # Not where the X server last saw it, which is late when the bar has just changed its size.
        x, y = (at - owner.margin for at in owner.bounds[:2])
        dx, dy = self.anchor.translate_coordinates(owner, 0, 0) or (0, 0)
        tile = (x + dx, y + dy, self.anchor.get_allocated_width(),
                self.anchor.get_allocated_height())
        margin, edge = self.margin, owner.prefs['edge']
        size = rect.width - 2*margin, rect.height - 2*margin
        # The bounds are the visible bar, not its shadow margin.
        self.bounds = (*beside(edge, owner.bounds, tile, size, PANEL_GAP,
                               (area.x, area.y, area.width, area.height)), *size)
        self.input_shape_combine_region(  # Clicks on the shadow reach what is behind.
            cairo.Region(cairo.RectangleInt(margin, margin, *size)))
        if self.start is None:
            self.start = self.departure(edge)
        self.approach(self.arrival.value)

    def departure(self, edge):
        """How far from its place it starts: by the bar, or where another panel has just closed."""
        when, last = Panel.last
        side = upright(edge)
        if last and time.monotonic() - when < NEARBY:
            step = last[side] - self.bounds[side] + (last[side+2] - self.bounds[side+2]) / 2
            step = max(-GLIDE, min(GLIDE, step))
            return (0, step) if side else (step, 0)
        step = -RISE if leading(edge) else RISE
        return (step, 0) if side else (0, step)

    def prepare(self, *_):
        """For the window manager, too, the shadow is not part of the panel."""
        self.get_window().set_shadow_width(*[self.margin] * 4)
        self.approach(self.arrival.value)

    def approach(self, part):
        """That much of the way there, and as much in sight. The compositor does it all."""
        if self.get_window():
            self.get_window().set_opacity(part)
        self.move(*(round(at - self.margin + step*(1-part))
                    for at, step in zip(self.bounds, self.start)))

    def draw_shadow(self, _, cr):
        if self.margin:
            corners = self.get_transient_for().prefs['corners']
            cast(cr, self.margin, self.margin, *self.bounds[2:], min(corners, 16))
        return False


def panel_open():
    return any(isinstance(window, Panel) and window.get_visible()
               for window in Gtk.Window.list_toplevels())


def popup(anchor, box, narrow=None):
    return Panel(anchor, box, narrow=narrow)


def graph(area, cr, series):
    """In the colour the stylesheet gives the area, which depends on the panel being light."""
    context = area.get_style_context()
    color = context.get_color(context.get_state())
    w, h = area.get_allocated_width(), area.get_allocated_height()
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_width(1.8)
    cr.set_source_rgba(color.red, color.green, color.blue, .2)
    cr.rectangle(0, h - 1, w, 1)
    cr.fill()
    Gdk.cairo_set_source_rgba(cr, color)
    length = 60 if w > 100 else 24
    segment = False
    for i, v in enumerate(list(series)[-length:][::-1]):
        if v is None:
            segment = False
            continue
        x, y = w - 1 - i * (w - 2) / (length - 1), h - 2 - v * (h - 4) / 100
        if not segment:
            cr.move_to(x, y)
            cr.rel_line_to(-1, 0)
        else:
            cr.line_to(x, y)
        segment = True
    cr.stroke()


def amount(size):
    return f'{size / 2**20:.0f} MiB' if size < 1023.5 * 2**20 else f'{size / 2**30:.1f} GiB'


def speed(rate):
    if rate < 1023.5:
        return f'{rate:.0f} B/s'
    return f'{rate / 2**10:.0f} KiB/s' if rate < 1023.5 * 2**10 else f'{rate / 2**20:.1f} MiB/s'


def span(seconds):
    hours, minutes = divmod(int(seconds) // 60, 60)
    days, hours = divmod(hours, 24)
    if days:
        text = tr('{days} d {hours} h {minutes} min')
    else:
        text = tr('{hours} h {minutes} min') if hours else tr('{minutes} min')
    return text.format(days=days, hours=hours, minutes=minutes)


BATTERY = {'Charging': later('carregando'), 'Discharging': later('descarregando'),
           'Full': later('completa'), 'Not charging': later('sem carregar')}


def fixed(chars, xalign=0, kind='figures'):
    """A label that keeps its width, so changing numbers do not resize the panel."""
    label = styled(Gtk.Label(width_chars=chars, max_width_chars=chars, xalign=xalign), kind)
    label.set_ellipsize(Pango.EllipsizeMode.END)
    return label


def system_lines(m, rate_text=speed):
    """Text of each optional system line; None hides the line."""
    load = m.load and ' · '.join(f'{value:.2f}' for value in m.load)
    if load and m.cores:
        cores = len(m.cores)
        load += '  ' + trn('({count} núcleo)', '({count} núcleos)', cores).format(count=cores)
    disk = m.storage and tr('{used:.0f} de {total:.0f} GiB  ·  {free:.0f} livres').format(
        **{name: size / 2**30 for name, size in zip(('used', 'total', 'free'), m.storage)})
    battery = m.battery and f'{m.battery[0]}%'
    if battery and m.battery[1] in BATTERY:
        battery += ' · ' + tr(BATTERY[m.battery[1]])
    return [load,
            None if m.uptime is None else span(m.uptime),
            None if m.temperature is None else f'{m.temperature:.0f} °C',
            disk,
            m.network and f'↓ {rate_text(m.network[0])}   ↑ {rate_text(m.network[1])}',
            battery]


CURVE = 237  # width of a graph in the performance panel
SHORTEST = 200  # and the least that still shows its minute


class Metrics(Gtk.Button):
    def __init__(self, monitor, alerts=(), bits=False, narrow=False):
        """monitor and alerts outlive this widget, so a rebuild keeps history and arming.

        narrow is the form for a side edge, no wider than the ring: the numbers go below it, in
        the colours of its arcs instead of beside their names.
        """
        super().__init__(tooltip_text=tr('Desempenho • últimos 60 registros'))
        styled(self, 'tile', 'usage')
        self.monitor, self.alerts = monitor, alerts
        self.rate_text = bit_rate if bits else speed  # The style of the network widget.
        self.set_valign(Gtk.Align.CENTER)  # Same band as the music tile.
        self.pop = None
        self.rows = [('CPU', self.monitor.cpu, (.33, .93, .78)),
                     ('RAM', self.monitor.ram, (.44, .74, 1))]
        self.mini = column(1) if narrow else Gtk.Box(spacing=9)
        self.mini.set_valign(Gtk.Align.CENTER)
        self.add(self.mini)
        if narrow:
            self.set_tooltip_text(self.get_tooltip_text() + '\n' +
                                  tr('De cima para baixo: CPU e RAM'))
        self.compact = []
        for title, series, color in self.rows:
            if narrow:
                value = styled(Gtk.Label(width_chars=4, max_width_chars=5), 'number', title.lower())
                self.mini.add(value)
                self.compact.append((series, value))
                continue
            cell = column(1)
            value = styled(Gtk.Label(width_chars=5, max_width_chars=5), 'number')  # Fits "100%".
            cell.add(value)
            kind = line(title, 'minor')
            kind.set_xalign(.5)
            cell.add(kind)
            self.mini.add(cell)
            self.compact.append((series, value))
        self.dial = Gtk.DrawingArea(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.dial.set_size_request(38, 38)
        self.dial.connect('draw', self.rings)
        self.mini.pack_start(self.dial, False, False, 0)
        self.mini.reorder_child(self.dial, 0)
        self.last = None
        self.detail = []
        self.connect('clicked', self.expand)
        self.timer = GLib.timeout_add_seconds(1, self.tick)
        self.connect('destroy', lambda *_: GLib.source_remove(self.timer))
        if monitor.cpu:
            self.refresh()  # An extra sample would cover almost no time.
        else:
            self.tick()

    def rings(self, area, cr):
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_width(3.9)
        light = look_of(self.get_toplevel().prefs).theme.mode == 'light'
        for i, (_, series, color) in enumerate(self.rows):
            r = 15.8 - 6.6*i
            cr.arc(19, 19, r, 0, math.tau)
            cr.set_source_rgba(*((0, .08, .16) if light else (1,1,1)), .19)
            cr.stroke()
            if series[-1] is not None:
                cr.arc(19, 19, r, -math.pi/2, -math.pi/2 + math.tau*series[-1]/100)
                cr.set_source_rgb(*(tuple(n*.65 for n in color) if light else color))
                cr.stroke()

    def build(self, box, width, height):
        widgets = []
        for title, series, _ in self.rows:
            row = Gtk.Box(spacing=8)
            row.add(line(title, 'minor'))
            curve = styled(Gtk.DrawingArea(), 'curve', title.lower())
            curve.set_size_request(width, height)
            curve.connect('draw', graph, series)
            row.add(curve)
            value = styled(Gtk.Label(width_chars=4, xalign=1), 'number')
            row.add(value)
            box.add(row)
            widgets.append((series, curve, value))
        return widgets

    def expand(self, *_):
        if self.pop:
            self.pop.destroy()
            return
        box = column(12)
        box.add(line(tr('Desempenho'), 'heading'))
        box.add(line(tr('Últimas 60 amostras  ·  intervalo de 1 s'), 'minor'))
        self.monitor.open_details()
        self.detail = self.build(box, CURVE, 57)
        self.usage = line('', 'minor')
        box.add(self.usage)
        self.extra = line('', 'minor')
        box.add(self.extra)
        box.add(line(tr('Processadores lógicos')))
        self.grid = Gtk.Grid(row_spacing=7, column_spacing=8, column_homogeneous=True)
        self.grid.set_margin_end(6)
        self.cores = {}
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(min(152, max(1,(len(self.monitor.cores) + 3)//4) * 39))
        scroll.add(self.grid)
        box.add(scroll)
        self.columns = columns = Gtk.Box(spacing=24)  # Side by side, to stay short on 1080 px.
        columns.add(box)
        columns.add(self.build_system())
        self.refresh()
        holder = Gtk.Box()
        holder.add(columns)
        self.pop = popup(self, holder, self.narrow)
        self.pop.connect('destroy', self.closed)

    def narrow(self, missing):
        """Shorter graphs if that is enough, or else one column over the other, scrolling."""
        if CURVE - missing >= SHORTEST:
            for _, curve, _ in self.detail:
                curve.set_size_request(CURVE - missing, 57)
            return
        holder = self.columns.get_parent()
        holder.remove(self.columns)
        self.columns.set_orientation(Gtk.Orientation.VERTICAL)
        self.columns.set_margin_end(6)  # Room for the scroll bar.
        scroll = Gtk.ScrolledWindow(propagate_natural_height=True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        # The padding of the panel, above and below, is not part of what scrolls.
        scroll.set_max_content_height(self.get_toplevel().workarea().height - 40)
        scroll.add(self.columns)
        holder.add(scroll)

    def build_system(self):
        side = column(8)
        side.add(line(tr('Processos mais pesados')))
        side.add(line(tr('CPU: % da máquina toda, como no anel'), 'minor'))
        table = Gtk.Grid(row_spacing=5, column_spacing=10)
        for x, (title, chars, align) in enumerate(((tr('Processo'), 20, 0), ('CPU', 6, 1),
                                                   (tr('Memória'), 8, 1))):
            head = fixed(chars, align, 'minor')
            head.set_text(title)
            table.attach(head, x, 0, 1, 1)
        head.set_tooltip_text(tr('Memória residente somada por nome; partes compartilhadas '
                                 'entre processos contam mais de uma vez'))
        self.processes = []
        for y in range(1, TOP_PROCESSES + 1):
            row = fixed(20), fixed(6, 1), fixed(8, 1)
            for x, label in enumerate(row):
                table.attach(label, x, y, 1, 1)
            self.processes.append(row)
        side.add(table)
        title = line(tr('Sistema'))
        title.set_margin_top(6)
        side.add(title)
        info = Gtk.Grid(row_spacing=5, column_spacing=10)
        self.system = []
        titles = (tr('Carga 1/5/15 min'), tr('Ligado há'), tr('Temperatura da CPU'),
                  tr('Disco (/)'), tr('Rede'), tr('Bateria'))
        for y, title in enumerate(titles):
            row = fixed(17, kind='minor'), fixed(29)
            row[0].set_text(title)
            for x, label in enumerate(row):
                label.set_no_show_all(True)  # Shown only when the machine provides it.
                info.attach(label, x, y, 1, 1)
            self.system.append(row)
        side.add(info)
        return side

    def refresh_system(self):
        rows = self.monitor.processes
        for i, (name, cpu, size) in enumerate(self.processes):
            item = rows[i] if i < len(rows) else None
            title = '' if item is None else item.name + (f' ×{item.count}' if item.count > 1 else '')
            name.set_text(title)
            name.set_tooltip_text(title or None)
            cpu.set_text('' if item is None else '—' if item.cpu is None else f'{item.cpu:.1f}%')
            size.set_text('' if item is None else amount(item.memory))
        for (title, value), text in zip(self.system, system_lines(self.monitor, self.rate_text)):
            value.set_text(text or '')
            title.set_visible(bool(text))
            value.set_visible(bool(text))

    def closed(self, *_):
        self.pop, self.columns, self.detail = None, None, []

    def refresh(self):
        current = tuple(None if not series or series[-1] is None else round(series[-1])
                        for series, _ in self.compact)
        if current != self.last:
            for val, (_, label) in zip(current, self.compact):
                label.set_text('—' if val is None else f'{val}%')
            self.dial.queue_draw()
            self.last = current
        for series, curve, label in self.detail:
            label.set_text('—' if series[-1] is None else f'{series[-1]:.0f}%')
            curve.queue_draw()
        if self.detail:
            self.refresh_system()
            m = self.monitor
            self.usage.set_text(tr('RAM indisponível') if not m.total else
                                tr('{used:.1f} de {total:.1f} GiB em uso').format(
                                    used=m.used / 2**20, total=m.total / 2**20))

            swap = '—' if not m.swap else (tr('desligada') if not m.swap[1] else
                    f'{m.swap[0]/2**20:.1f}/{m.swap[1]/2**20:.1f} GiB')
            psi = '—' if m.pressure is None else f'{m.pressure:.1f}%'
            self.extra.set_text(tr('Swap: {swap}   ·   Pressão (10 s): {pressure}').format(
                swap=swap, pressure=psi))
            self.extra.set_tooltip_text(
                tr('PSI: tempo com pelo menos uma tarefa aguardando memória'))
            if self.cores.keys() != m.cores.keys():
                for child in self.grid.get_children():
                    child.destroy()
                self.cores.clear()
                for i, number in enumerate(m.cores):
                    cell = column(2)
                    label, bar = line('', 'minor'), styled(Gtk.ProgressBar(), 'core')
                    cell.add(label)
                    cell.add(bar)
                    self.cores[number] = label, bar
                    self.grid.attach(cell, i % 4, i // 4, 1, 1)
                self.grid.show_all()
            for number, value in m.cores.items():
                label, bar = self.cores[number]
                status = '—' if value is None else f'{value:.0f}%'
                label.set_text(f'{number:02d}  {status}')
                bar.set_fraction((value or 0) / 100)

    def tick(self):
        self.monitor.sample(details=bool(self.detail))
        for alert, (label, series, _) in zip(self.alerts, self.rows):
            if alert.push(series[-1]):
                notification = Gio.Notification.new(
                    tr('Arara · Uso elevado de {name}').format(name=label))
                notification.set_body(
                    tr('{percent:.0f}% em uso agora.').format(percent=series[-1]))
                self.get_toplevel().get_application().send_notification('arara-' + label, notification)
        if self.get_mapped() or self.detail or self.last is None:
            self.refresh()
        return True


def compact(size, smallest=0):
    """At most four characters with a one-letter binary unit: 850M, 1,2G (1.2G in English).
    Nothing below the smallest unit (an index into BKMGT) is shown."""
    units = 'BKMGT'
    index = smallest
    size /= 1024 ** smallest
    while size >= 999.5 and index < len(units) - 1:
        size, index = size / 1024, index + 1
    decimals = 1 if index > smallest and size < 9.95 else 0
    return f'{size:.{decimals}f}'.replace('.', tr(',')) + units[index]


def short_bits(rate):
    """At most four characters for a rate in bytes per second: 850k, 1.6m, 16m.

    The small letters of the bits style tell it from compact(), which writes bytes as 1,6M.
    """
    value, unit = decimal_bits(rate, 1).split()
    if len(value) > 3 or unit == 'b':
        value, unit = decimal_bits(rate, 0).split()
    return value + unit[0]


def volume(size):
    return f'{size / 2**10:.0f} KiB' if size < 1023.5 * 2**10 else amount(size)


# Letters for the tile, in the order of Traffic.totals(); the tooltip spells them out.
PERIODS = (later('H'), later('S'), later('M'))


DIRECTIONS = (('↓', later('Download'), 'download'), ('↑', later('Upload'), 'upload'))


def reserved(value, template):
    """value in a cell as wide as template, measured by GTK with the same style."""
    cell = Gtk.Stack()
    cell.add(value)
    ghost = Gtk.Label(label=template)  # Never the visible child, so never drawn.
    for name in value.get_style_context().list_classes():
        ghost.get_style_context().add_class(name)
    cell.add(ghost)
    return cell


def put(label, text):
    """Only a new text is worth a redraw."""
    if label.get_text() != text:
        label.set_text(text)


class Network(Gtk.Button):
    def __init__(self, traffic, bits=False, narrow=False):
        """traffic outlives this widget, so a rebuild keeps the history.

        narrow is the form for a side edge: only the two rates, in the short notation.
        """
        super().__init__(
            tooltip_text=tr('Download e upload por segundo; os totais ficam no painel') if narrow
            else tr('H hoje, S semana, M mês: download + upload desde o início dos registros'))
        styled(self, 'tile', 'usage', 'network')
        self.get_accessible().set_name(tr('Rede'))
        self.traffic, self.bits, self.narrow = traffic, bits, narrow
        self.rate_text, self.total_text = (bit_rate, bit_total) if bits else (speed, volume)
        if bits:
            self.set_tooltip_text(self.get_tooltip_text() + '\n' +
                                  tr('Em bits: divida por 8 para bytes'))
        self.set_valign(Gtk.Align.CENTER)  # Same band as the other tiles.
        self.pop = None
        self.detail = False
        rates = column(0)
        rates.set_homogeneous(True)
        self.compact = []
        for arrow, _, kind in DIRECTIONS:
            if narrow:
                row = Gtk.Box(spacing=1)
                row.add(line(arrow, kind))
                value = styled(Gtk.Label(xalign=1), 'rate')
                row.pack_end(reserved(value, '999m' if bits else '999M'), False, False, 0)
            elif bits:  # "1.6 mb/s ↓": the number and unit, then the arrow.
                row = Gtk.Box(spacing=3)
                value = styled(Gtk.Label(xalign=1), 'rate')
                row.add(reserved(value, '999.9 mb/s'))
                row.add(line(arrow, kind))
            else:
                row = Gtk.Box()
                row.add(line(arrow, kind))
                value = fixed(6, 0, 'rate')  # Fits "999M/s".
                row.add(value)
            rates.add(row)
            self.compact.append(value)
        totals = column(0)  # Download plus upload, in the small print beside the rates.
        totals.set_homogeneous(True)
        self.period_totals = []
        for letter in () if narrow else PERIODS:
            row = Gtk.Box(spacing=1)
            name = line(tr(letter), 'period')
            name.set_size_request(8, -1)
            name.set_xalign(.5)
            row.add(name)
            if bits:  # Room for terabytes written in gb, the largest unit of this style.
                value = styled(Gtk.Label(xalign=1), 'total')
                row.pack_end(reserved(value, '99999.99 gb'), False, False, 0)
            else:
                value = fixed(5, 1, 'total')  # Fits "999M".
                row.pack_end(value, False, False, 0)
            totals.add(row)
            self.period_totals.append(value)
        self.face = Gtk.Box(spacing=6 if bits else 2, halign=Gtk.Align.CENTER)
        self.face.add(rates)
        if not narrow:
            self.face.add(totals)
        stack = Gtk.Stack(valign=Gtk.Align.CENTER)
        stack.set_size_request(-1, 38)  # The height of the dial beside it.
        stack.add(self.face)
        self.room = None
        if not bits and not narrow:  # The longer strings of the bits style need the width they need.
            # Never drawn: its size is what the tile had with the rates alone, and the stack
            # keeps it, so the totals did not widen the dock on any font.
            self.room = Gtk.Box(spacing=4)
            self.room.add(line(DIRECTIONS[0][0], 'download'))
            self.room.add(fixed(10, 0, 'number'))
            stack.add(self.room)
        self.add(stack)
        self.connect('clicked', self.expand)
        self.timer = GLib.timeout_add_seconds(1, self.tick)
        self.connect('destroy', lambda *_: GLib.source_remove(self.timer))
        if traffic.then is None or traffic.clock() - traffic.then >= .5:
            traffic.sample()  # An extra sample would cover almost no time.
        self.refresh()

    def tick(self):
        self.traffic.sample()
        self.refresh()
        return True

    def refresh(self):
        rate = self.traffic.rate
        for i, label in enumerate(self.compact):
            if rate is None:
                put(label, '—')
            elif self.narrow:
                put(label, (short_bits if self.bits else compact)(rate[i]))
            else:
                put(label, bit_rate(rate[i]) if self.bits else compact(rate[i]) + '/s')
        # Days already in memory; the history file is not read again.
        for label, (down, up) in zip(self.period_totals,
                                     () if self.narrow else self.traffic.totals()):
            # Bytes start at MiB, so that not every packet redraws the tile.
            put(label, bit_total(down + up) if self.bits else compact(down + up, smallest=2))
        if self.detail:
            self.refresh_panel()

    def scale(self):
        """Top of both graphs: the peak of either direction, never less than 1 KiB/s or kb/s."""
        return max([125 if self.bits else 1024] + [v for series in (self.traffic.down, self.traffic.up)
                             for v in series if v is not None])

    def curve(self, area, cr, series):
        top = self.scale()
        graph(area, cr, [None if v is None else 100 * v / top for v in series])

    def expand(self, *_):
        if self.pop:
            self.pop.destroy()
            return
        traffic = self.traffic
        box = column(10)
        box.add(line(tr('Rede'), 'heading'))
        box.add(line(tr('Últimas 60 amostras  ·  intervalo de 1 s'), 'minor'))
        if self.bits:
            box.add(line(tr('Valores em bits (base 1000): divida por 8 para obter bytes.'), 'minor'))
        self.curves = []
        for (arrow, title, kind), series in zip(DIRECTIONS, (traffic.down, traffic.up)):
            row = Gtk.Box(spacing=8)
            row.add(line(arrow, kind))
            area = styled(Gtk.DrawingArea(), 'curve', kind)
            area.set_size_request(330, 46)
            area.get_accessible().set_name(tr('Gráfico de {name}').format(
                name=tr(title).lower()))
            area.connect('draw', self.curve, series)
            row.add(area)
            box.add(row)
            self.curves.append(area)
        self.ceiling = fixed(40, kind='minor')
        box.add(self.ceiling)

        def table(heads, names, chars):
            grid = Gtk.Grid(row_spacing=5, column_spacing=10)
            for x, head in enumerate(heads):
                label = fixed(chars if x else 13, 1 if x else 0, 'minor')
                label.set_text(head)
                grid.attach(label, x, 0, 1, 1)
            cells = []
            for y, name in enumerate(names, 1):
                grid.attach(line(name, 'minor'), 0, y, 1, 1)
                cells.append([fixed(chars, 1) for _ in heads[1:]])
                for x, label in enumerate(cells[-1], 1):
                    grid.attach(label, x, y, 1, 1)
            box.add(grid)
            return cells

        self.now = table((tr('Velocidade'), tr('Atual'), tr('Pico (60 s)')),
                         (tr('Download'), tr('Upload')), 11)
        title = line(tr('Tráfego total'))
        title.set_margin_top(4)
        box.add(title)
        self.totals = table((tr('Período'), tr('Download'), tr('Upload'), tr('Total')),
                            (tr('Hoje'), tr('Esta semana'), tr('Este mês')),
                            11 if self.bits else 9)
        box.add(line(tr('Modo: todas, exceto loopback (inclui Docker)') if traffic.every
                     else tr('Modo: somente interfaces físicas'), 'minor'))
        self.interfaces = fixed(40, kind='minor')
        box.add(self.interfaces)
        self.since = line('', 'minor')
        box.add(self.since)
        if traffic.damaged:
            box.add(line(tr('O histórico anterior não pôde ser lido por inteiro.\n'
                            'Cópia guardada em traffic.json.bak.'), 'minor'))
        self.detail = True
        self.refresh_panel()
        self.pop = popup(self, box)
        self.pop.connect('destroy', self.closed)

    def closed(self, *_):
        self.pop, self.detail = None, False

    def refresh_panel(self):
        traffic = self.traffic
        for i, (cells, series) in enumerate(zip(self.now, (traffic.down, traffic.up))):
            peak = max((v for v in series if v is not None), default=None)
            put(cells[0], '—' if traffic.rate is None else self.rate_text(traffic.rate[i]))
            put(cells[1], '—' if peak is None else self.rate_text(peak))
        put(self.ceiling, tr('Topo dos gráficos: {rate}').format(rate=self.rate_text(self.scale())))
        for cells, (down, up) in zip(self.totals, traffic.totals()):
            for label, size in zip(cells, (down, up, down + up)):
                put(label, self.total_text(size))
        names = ', '.join(traffic.interfaces) or tr('nenhuma')
        put(self.interfaces, tr('Interfaces contadas: {names}').format(names=names))
        self.interfaces.set_tooltip_text(names)
        since = traffic.since and short_date(date(*map(int, traffic.since.split('-'))), year=True)
        put(self.since, tr('Registros desde {date}').format(date=since) if since
            else tr('Sem registros ainda'))
        for area in self.curves:
            area.queue_draw()


RESTING = .7  # how much of the note shows while nothing plays
CHARS = 11  # of the title and the artist on the tile; the buttons take the same room
UNSEEN = 60  # ms: no hand reaches a button so soon after the pointer reached the tile


def artwork(area, cr, owner):
    """The cover, over the one before it while they change places."""
    size = area.get_allocated_width()
    cr.scale(size / 100, size / 100)
    rounded(cr, 0, 0, 100, 100, min(12, 1200 / size))
    cr.clip()
    part = owner.turn.value
    if part < 1:
        face(cr, owner.faded)
        cr.push_group()
    if owner.form == 'idle':  # Nothing to tell: our note, stepped back.
        cr.push_group()
        face(cr, None)
        cr.pop_group_to_source()
        cr.paint_with_alpha(RESTING)
    else:
        face(cr, owner.pixbuf)
    if part < 1:
        cr.pop_group_to_source()
        cr.paint_with_alpha(part)


def face(cr, pixbuf):
    """A cover, or a picture of our own where there is none, on a square of 100."""
    gradient = cairo.LinearGradient(15, 0, 72, 100)
    gradient.add_color_stop_rgb(0, 1, .63, .36)
    gradient.add_color_stop_rgb(.52, .98, .24, .42)
    gradient.add_color_stop_rgb(1, .42, .14, .65)
    cr.set_source(gradient)
    cr.paint()
    if pixbuf:
        w, h = pixbuf.get_width(), pixbuf.get_height()
        ratio = 100 / min(w, h)
        cr.save()
        cr.scale(ratio, ratio)
        Gdk.cairo_set_source_pixbuf(cr, pixbuf, (min(w, h) - w) / 2, (min(w, h) - h) / 2)
        cr.paint()
        cr.restore()
    else:
        cr.set_source_rgba(1, 1, 1, .94)
        cr.set_line_width(6)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for x, height in enumerate((12, 31, 55, 24, 42, 14)):
            cr.move_to(20 + x * 12, 50 - height / 2)
            cr.rel_line_to(0, height)
        cr.stroke()


class Verses(Gtk.Box):
    """Rows that rise to their place when the song reaches the next one."""
    PITCH = 18  # about the height of a row

    def __init__(self, moves):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        self.climb = Tween(self, lambda _: self.queue_draw(), moves)

    def rise(self):
        self.climb.value = 1
        self.climb.to(0, TRAVEL)

    def do_draw(self, cr):
        cr.translate(0, self.climb.value * self.PITCH)
        return Gtk.Box.do_draw(self, cr)


def clock(seconds):
    return '%d:%02d' % divmod(int(seconds), 60)


class Music(Gtk.Box):
    """The cover and the two lines of the track; the buttons take the place of the text under the
    pointer. With idle, only the square of the cover stays while nothing plays."""
    __gsignals__ = {'reshape': (GObject.SignalFlags.RUN_FIRST, None, ())}  # before a new length

    def __init__(self, error, remote=False, lyrics=False, narrow=False, idle=False):
        """narrow is the form for a side edge: the cover alone, which opens the panel."""
        super().__init__(valign=Gtk.Align.CENTER)
        self.narrow = narrow
        self.set_no_show_all(True)
        self.player = self.pop = self.pixbuf = self.url = None
        self.cover_ticket = None
        self.faded = None  # the cover before this one
        self.turn = Tween(self, self.show_cover, self.moving, 1)
        styled(self, 'media')
        self.idle, self.form = idle, None  # 'idle', 'track' or, hidden, None
        self.choices = None  # the buttons of the panel that opens while nothing plays
        self.anchor = styled(Gtk.Button(tooltip_text=tr('Em reprodução')), 'tile')
        self.cover = self.art(36 if narrow else 40)
        self.anchor.add(self.cover)
        self.anchor.connect('clicked', self.expand)
        self.anchor.connect('button-release-event', self.middle)
        inside = styled(Gtk.Box(), 'inside')
        inside.add(self.anchor)
        self.title = line('', width=CHARS)
        self.artist = line('', 'muted', CHARS)
        for label in (self.title, self.artist):
            label.set_width_chars(CHARS)  # A new track must not recentre the shelf.
        self.buttons, self.room = {}, None
        if narrow:
            self.add(inside)
        else:
            inside.add(self.text_room())
            self.add(self.pointer_area(inside))
        for child in self.get_children():
            child.show_all()
        self.remote = remote
        self.preferred = None
        self.updating = False
        self.loader = None
        self.loading = None
        self.lyrics = lyrics
        self.fetch_lyrics = fetch
        self.recent_lyrics = Recent()
        self.lyrics_loader = self.lyrics_loading = self.lyrics_ticket = None
        self.lyrics_asked = None  # The path still being fetched.
        self.registry = Players(self.refresh, error)
        self.connect('destroy', self.shutdown)
        if idle:  # Before any player is known.
            self.rest()

    def text_room(self):
        """The text and, over it, the buttons: both in one room, so hovering moves nothing."""
        words = self.words = column(1)
        words.set_valign(Gtk.Align.CENTER)
        words.add(self.title)
        words.add(self.artist)
        row = Gtk.Box()
        self.buttons = self.controls(row, 15)
        for btn in self.buttons.values():
            Gtk.Widget.set_focus_on_click(btn, False)  # Or a click would keep them up once the pointer left.
            btn.connect('focus-in-event', self.focus, True)
            btn.connect('focus-out-event', self.focus, False)
            for touched in ('button-press-event', 'touch-event'):
                btn.connect(touched, self.unseen)
        self.over = Gtk.Box()
        self.over.set_center_widget(row)
        self.over.set_opacity(0)
        self.widths = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        self.widths.add_widget(words)
        self.widths.add_widget(self.over)
        self.room = styled(Gtk.Overlay(), 'room')
        self.room.add(words)
        self.room.add_overlay(self.over)
        self.pointed, self.entered, self.focused = False, 0, set()
        self.swap = Tween(self.room, self.show_controls, self.moving)
        return self.room

    def pointer_area(self, child):
        """A window around the tile, to know when the pointer is over any part of it."""
        area = Gtk.EventBox()
        area.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        area.connect('enter-notify-event', self.point, True)
        area.connect('leave-notify-event', self.point, False)
        area.connect('unmap', lambda *_: self.point(area, None, False))
        area.add(child)
        return area

    def point(self, _, event, over):
        # From the tile to one of its own buttons the pointer has not left.
        if not event or event.detail != Gdk.NotifyType.INFERIOR:
            self.pointed = over
            if over:
                self.entered = event.time
            self.reveal()
        return False

    def unseen(self, _, event):
        """A finger comes with no hover before it: its first touch only shows the buttons."""
        return 0 <= event.time - self.entered < UNSEEN

    def focus(self, btn, _, has):
        (self.focused.add if has else self.focused.discard)(btn)
        self.reveal()
        return False

    def reveal(self):
        self.swap.to(1 if self.pointed or self.focused else 0, ARRIVE)

    def show_controls(self, part):
        self.words.set_opacity(1 - part)
        self.over.set_opacity(part)

    def middle(self, widget, event):
        inside = (0 <= event.x < widget.get_allocated_width()
                  and 0 <= event.y < widget.get_allocated_height())
        if event.button != 2 or not inside or not self.player:
            return False
        self.player.send('PlayPause')  # Which asks first whether the player allows it.
        return True

    def shape(self, form):
        """Before what is on the tile changes, so that the bar can glide from where it is."""
        if form == self.form:
            return
        if self.form and self.get_visible():
            self.emit('reshape')
        self.form = form
        (styled(self, 'idle') if form == 'idle' else self.get_style_context().remove_class('idle'))
        if self.room:
            if form != 'track':  # A button that goes away says nothing about its focus.
                self.focused.clear()
                self.reveal()
            self.room.set_visible(form == 'track')
        self.cover.queue_draw()

    def rest(self):
        """Nothing plays or is paused."""
        self.shape('idle')
        for name in (self.anchor.set_tooltip_text, self.anchor.get_accessible().set_name):
            name(tr('Nada tocando'))
        self.show()
        if self.choices is not None:
            self.fill_choices()
        elif self.pop:
            self.pop.destroy()

    def shutdown(self, *_):
        self.cover_ticket = self.lyrics_ticket = None
        if self.lyrics_loading:
            self.lyrics_loading.cancel()
        if self.lyrics_loader:
            self.lyrics_loader.shutdown(wait=False)
        self.registry.close()
        if self.loading:
            self.loading.cancel()
        if self.loader:
            self.loader.shutdown(wait=False)
        if self.pop:
            self.pop.destroy()

    def art(self, size):
        area = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
        area.set_size_request(size, size)
        area.connect('draw', artwork, self)
        return area

    def controls(self, container, size):
        buttons = {}
        for action, image, label in [('Previous', 'previous', tr('Anterior')),
                                     ('PlayPause', 'play', tr('Reproduzir')),
                                     ('Next', 'next', tr('Próxima'))]:
            btn = button(image, label,
                         lambda _, cmd=action: self.player and self.player.send(cmd), size)
            btn.set_valign(Gtk.Align.CENTER)
            btn.icon_name = image
            if action == 'PlayPause':
                styled(btn, 'play')
            container.add(btn)
            buttons[action] = btn
        return buttons

    def update_buttons(self, buttons, size):
        if not buttons:  # The narrow tile has none.
            return
        playing = self.player.status == 'Playing'
        toggle = buttons['PlayPause']
        name = 'pause' if playing else 'play'
        if name != toggle.icon_name:
            toggle.set_image(symbol(name, size))
            toggle.icon_name = name
        tip = tr('Pausar') if playing else tr('Reproduzir')
        toggle.set_tooltip_text(tip)
        toggle.get_accessible().set_name(tip)
        for action, btn in buttons.items():
            btn.set_sensitive(self.player.allowed(action))

    def refresh(self):
        visible = {k: v for k, v in self.registry.players.items() if v.status in ('Playing', 'Paused')}
        if self.preferred not in visible:
            self.preferred = None
        self.player = visible.get(self.preferred) or choose(visible.values())
        if not self.player:
            self.cover_ticket = self.url = self.pixbuf = None
            if self.idle:
                self.rest()
                return
            if self.pop:
                self.pop.destroy()
            self.hide()
            self.form = None
            return
        if self.choices is not None:  # The track the panel was waiting for.
            self.pop.destroy()
        self.shape('track')
        title, artist, url, length = self.player.track
        self.title.set_text(title)
        self.artist.set_text(artist)
        # Where the track is read while the buttons cover it, or on a side edge.
        track = '\n'.join(filter(None, (title, artist))) or tr('Em reprodução')
        self.anchor.set_tooltip_text(track)
        self.anchor.get_accessible().set_name(track)
        self.update_buttons(self.buttons, 15)
        if url != self.url:
            self.load_cover(url)
        self.show()
        if self.pop:
            self.big_title.set_text(title)
            self.big_artist.set_text(artist)
            self.updating = True
            entries = [('auto', tr('Automático · {name}').format(name=self.player.name[:20]))]
            entries += [(key, f'{number} · {player.name[:24]}')
                        for number, (key, player) in enumerate(visible.items(), 1)]
            if entries != self.source_entries:  # Refilling would close an open dropdown.
                self.source.remove_all()
                for key, name in entries:
                    self.source.append(key, name)
                self.source_entries = entries
            self.source.set_active_id(self.preferred or 'auto')
            self.source.set_visible(len(visible) > 1)
            self.provider_name.set_text(self.player.name.upper()[:25])
            self.provider_name.set_visible(len(visible) == 1)
            self.updating = False
            self.update_buttons(self.full_buttons, 24)
            self.player.sync_position(self.on_position)
            shown = self.player, title, url, length
            if shown != self.shown_track:  # Never leave the previous track's progress up.
                self.shown_track = shown
                self.bar.set_fraction(0)
                self.time.set_text('—  /  ' + clock(length) if length > 0 else '')
            if self.lyrics:
                self.load_lyrics()
            self.progress()

    def moving(self):
        return getattr(self.get_toplevel(), 'prefs', {}).get('animations', False)

    def show_cover(self, part):
        self.cover.queue_draw()
        if self.pop:
            self.large.queue_draw()
        if part == 1:
            self.faded = None

    def change_cover(self, pixbuf):
        """One that comes while the last one still fades takes the place of what it fades to."""
        if not self.turn.running:
            self.faded, self.turn.value = self.pixbuf, 0
        self.pixbuf = pixbuf
        self.turn.to(1, TRAVEL)

    def load_cover(self, url):
        self.url = url
        ticket = self.cover_ticket = object()
        self.change_cover(None)
        if self.loading:
            self.loading.cancel()
        if not url:
            return
        from .artwork import scaled
        from .covers import download, LIMIT, COVER
        path = Gio.File.new_for_uri(url).get_path() if url.startswith('file:///') else None
        if not path and not (self.remote and COVER.fullmatch(url)):
            return

        def read():
            try:
                if path:
                    info = os.stat(path)
                    if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
                        return
                    with open(path, 'rb', buffering=0) as stream:
                        pixbuf = scaled(stream)
                else:
                    data = download(url)
                    if not data:
                        return
                    pixbuf = scaled(io.BytesIO(data))
                if pixbuf:
                    GLib.idle_add(loaded, pixbuf)
            except (GLib.Error, OSError, ValueError):
                return

        def loaded(pixbuf):
            if ticket is self.cover_ticket:
                self.change_cover(pixbuf)

        if self.loader is None:
            from concurrent.futures import ThreadPoolExecutor
            self.loader = ThreadPoolExecutor(max_workers=1)
        self.loading = self.loader.submit(read)

    def lyrics_view(self):
        """A fixed area: the lines around the current one, or a scroll with untimed lyrics."""
        stack = styled(Gtk.Stack(), 'lyrics')
        stack.set_size_request(260, 128)
        rows = self.verses = Verses(self.moving)
        self.lyric_lines = []
        for offset in range(-2, 3):
            label = styled(Gtk.Label(width_chars=1, max_width_chars=1),
                           'lyric-now' if offset == 0 else 'lyric')
            label.set_ellipsize(Pango.EllipsizeMode.END)
            if offset == 0:  # A long current line may take two rows, always reserved.
                label.set_line_wrap(True)
                label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                label.set_lines(2)
                label.set_justify(Gtk.Justification.CENTER)
                label.set_size_request(-1, 40)
            rows.add(label)
            self.lyric_lines.append(label)
        stack.add_named(rows, 'lines')
        self.plain_lyrics = styled(Gtk.Label(width_chars=1, max_width_chars=1, wrap=True,
                                             wrap_mode=Pango.WrapMode.WORD_CHAR, xalign=0,
                                             valign=Gtk.Align.START), 'lyric-plain')
        self.lyrics_scroll = Gtk.ScrolledWindow()
        self.lyrics_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.lyrics_scroll.add(self.plain_lyrics)
        stack.add_named(self.lyrics_scroll, 'plain')
        return stack

    def show_lyric_lines(self, texts):
        for label, text in zip(self.lyric_lines, texts):
            label.set_text(text)
        self.lyrics_box.set_visible_child_name('lines')

    def load_lyrics(self):
        """Ask once per track, and only while the panel is open."""
        path = request(*self.player.song())
        if self.lyrics_path == (path or ''):
            return
        self.lyrics_path = path or ''
        if not path:
            return self.present_lyrics(MISSING)
        if path in self.recent_lyrics:
            self.recent_lyrics.move_to_end(path)
            return self.present_lyrics(self.recent_lyrics[path])
        self.present_lyrics(None)
        if path == self.lyrics_asked:  # Reopened before the answer arrived.
            return
        if self.lyrics_loading:
            self.lyrics_loading.cancel()
        self.lyrics_asked = path
        ticket = self.lyrics_ticket = object()
        fetcher = self.fetch_lyrics

        def read():
            GLib.idle_add(loaded, fetcher(path))

        def loaded(result):
            self.recent_lyrics.remember(path, result)
            if ticket is self.lyrics_ticket:
                self.lyrics_asked = None
                if self.pop and self.lyrics_path == path:
                    self.present_lyrics(result)
                    self.progress()

        if self.lyrics_loader is None:
            from concurrent.futures import ThreadPoolExecutor
            self.lyrics_loader = ThreadPoolExecutor(max_workers=1)
        self.lyrics_loading = self.lyrics_loader.submit(read)

    def present_lyrics(self, result):
        """None is an answer still on its way."""
        self.synced = result.lines if result and result.kind == 'synced' else ()
        self.lyric_index = None
        if self.synced:
            self.follow_lyrics(-1)
        elif result and result.kind == 'plain':
            self.plain_lyrics.set_text(result.text)
            self.lyrics_scroll.get_vadjustment().set_value(0)
            self.lyrics_box.set_visible_child_name('plain')
        else:
            message = (tr('Buscando letra…') if result is None else
                       {'instrumental': tr('Faixa instrumental'),
                        'failed': tr('Letra indisponível no momento')}.get(
                            result.kind, tr('Letra não encontrada')))
            self.show_lyric_lines(['', '', message, '', ''])

    def follow_lyrics(self, position):
        index = current(self.synced, position)
        if index == self.lyric_index:
            return
        if self.lyric_index is not None and index == self.lyric_index + 1:
            self.verses.rise()
        self.lyric_index = index
        texts = [self.synced[i][1] if 0 <= i < len(self.synced) else ''
                 for i in range(index - 2, index + 3)]
        texts[2] = texts[2] or '♪'  # Before the first line and in instrumental breaks.
        self.show_lyric_lines(texts)

    def select_player(self, combo):
        if not self.updating and self.pop:
            choice = combo.get_active_id()
            self.preferred = None if choice == 'auto' else choice
            self.refresh()

    def move_position(self, area, event):
        if self.player and event.button == 1:
            self.player.seek(event.x / max(1, area.get_allocated_width()))
        return True

    def expand(self, *_):
        if self.pop:
            self.pop.destroy()
            return
        if not self.player:
            if self.form == 'idle':
                self.offer()
            return
        self.source_entries = self.shown_track = None
        box = column(8)
        self.provider_name = line('', 'caption')
        box.add(self.provider_name)
        self.source = Gtk.ComboBoxText()
        self.source.connect('changed', self.select_player)
        box.add(self.source)
        self.large = self.art(260)
        self.large.set_halign(Gtk.Align.CENTER)
        box.add(self.large)
        self.big_title = line('', 'heading', 22)
        self.big_artist = line('', 'minor', 28)
        box.add(self.big_title)
        box.add(self.big_artist)
        self.bar = Gtk.ProgressBar()
        self.seek_area = Gtk.EventBox()
        self.seek_area.connect('button-press-event', self.move_position)
        self.bar.set_valign(Gtk.Align.CENTER)
        self.seek_area.set_size_request(-1, 18)
        self.seek_area.add(self.bar)
        box.add(self.seek_area)
        self.last_sync = time.time()
        self.time = line('', 'minor')
        box.add(self.time)
        controls = Gtk.Box(spacing=21, halign=Gtk.Align.CENTER)
        self.full_buttons = self.controls(controls, 24)
        box.add(controls)
        if self.lyrics:
            self.lyrics_path, self.synced = None, ()
            self.lyrics_box = self.lyrics_view()
            box.add(self.lyrics_box)
        self.pop = popup(self.anchor, box)
        self.pop.connect('destroy', self.collapsed)
        self.timer = GLib.timeout_add_seconds(1, self.progress)
        self.refresh()

    def collapsed(self, *_):
        self.pop = None
        GLib.source_remove(self.timer)

    def offer(self):
        """The panel while nothing plays: the players that could."""
        box = column(8)
        box.add(line(tr('Nada tocando'), 'heading'))
        hint = line(tr('A faixa aparece aqui quando um aplicativo começar a tocar.'), 'minor')
        hint.set_line_wrap(True)
        hint.set_max_width_chars(30)
        box.add(hint)
        self.choices, self.offered = styled(column(4), 'players'), None
        box.add(self.choices)
        self.fill_choices()
        self.pop = popup(self.anchor, box)
        self.pop.connect('destroy', self.withdrawn)

    def withdrawn(self, *_):
        self.pop = self.choices = None

    def fill_choices(self):
        ready = [(key, player) for key, player in sorted(self.registry.players.items())
                 if player.status == 'Stopped' and player.allowed('PlayPause')]
        if ready == self.offered:  # Filling again would take the focus away.
            return
        self.offered = ready
        for child in self.choices.get_children():
            child.destroy()
        for _, player in ready:
            text = tr('Reproduzir em {player}').format(player=player.name[:24].capitalize())
            item = styled(Gtk.Button(label=text), 'action', 'choice')
            item.connect('clicked', self.start_player, player)
            self.choices.add(item)
        self.choices.show_all()

    def start_player(self, _, player):
        player.send('PlayPause')
        self.pop.destroy()

    def on_position(self, player):
        if self.pop and self.player is player:
            self.progress()

    def progress(self):
        elapsed, total = self.player.elapsed(), self.player.track[3]
        valid = total > 0  # An unknown position keeps the last values, so nothing jumps.
        if abs(time.time() - self.last_sync) > 12:
            self.player.sync_position()
            self.last_sync = time.time()
        self.seek_area.set_visible(valid)
        self.seek_area.set_sensitive(self.player.can_seek())
        self.seek_area.set_tooltip_text(tr('Clique para avançar ou retroceder')
                                        if self.player.can_seek() else None)
        self.bar.set_visible(valid)
        self.time.set_visible(valid)
        if valid and elapsed is not None:
            self.bar.set_fraction(min(1, elapsed / total))
            self.time.set_text(clock(min(elapsed, total)) + '  /  ' + clock(total))
        if self.lyrics and self.synced and elapsed is not None:
            self.follow_lyrics(elapsed)
        return True
