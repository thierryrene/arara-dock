"""Integration smoke test. ONLY under tests/check-ui.sh: never a real session."""
import ctypes
import math
import os
import signal
import sys
import subprocess
from unittest.mock import patch
from .render import capture, glass_preview

if not (os.environ.get('ARARA_ISOLATED') == 'yes' and os.environ['GSETTINGS_BACKEND'] == 'memory'
        and os.environ['HOME'].startswith('/tmp/')):
    sys.exit('Use tests/check-ui.sh')

from araradock.dock import Application, Gdk, GLib, Gtk
from gi.repository import Gio
from araradock.media import PLAYER, PATH, PREFIX
from araradock.apps import Wnck, desktop
from araradock.overview import Overview
from araradock.settings import monitor_id
from tests import bouncing, dnd, grid_click, side_reserve

xml = """<node><interface name="org.mpris.MediaPlayer2.Player">
<method name="SetPosition"><arg type="o" direction="in"/><arg type="x" direction="in"/></method>
<property name="CanSeek" type="b" access="read"/>
<method name="PlayPause"/><method name="Next"/><method name="Previous"/>
<property name="Metadata" type="a{sv}" access="read"/>
<property name="Position" type="x" access="read"/>
<property name="PlaybackStatus" type="s" access="read"/>
<property name="CanPlay" type="b" access="read"/>
<property name="CanPause" type="b" access="read"/>
<property name="CanControl" type="b" access="read"/>
<property name="CanGoNext" type="b" access="read"/>
<property name="CanGoPrevious" type="b" access="read"/>
</interface></node>"""
props = dict(Metadata=GLib.Variant('a{sv}', {
    'xesam:title': GLib.Variant('s', 'Maré de verão'),
    'xesam:artist': GLib.Variant('as', ['Arara Sessions']),
    'mpris:trackid': GLib.Variant('o', '/demo/Track'),
    'mpris:length': GLib.Variant('x', 192000000)}),
    Position=GLib.Variant('x', 54000000), PlaybackStatus=GLib.Variant('s', 'Playing'),
    **{k: GLib.Variant('b', k != 'CanGoPrevious') for k in
       ('CanSeek', 'CanControl', 'CanPlay', 'CanPause', 'CanGoNext', 'CanGoPrevious')})
calls = []


def method(bus, sender, path, interface, command, arguments, invocation):
    calls.append(command)
    invocation.return_value(None)


def change(status):
    props['PlaybackStatus'] = GLib.Variant('s', status)
    bus.emit_signal(None, PATH, 'org.freedesktop.DBus.Properties', 'PropertiesChanged',
                    GLib.Variant('(sa{sv}as)', (PLAYER, {'PlaybackStatus': props['PlaybackStatus']}, [])))


def centre(shot):
    """RGB in the middle of a thumbnail."""
    data, stride = bytes(shot.get_data()), shot.get_stride()
    at = shot.get_height()//2 * stride + shot.get_width()//2 * 4
    return data[at+2], data[at+1], data[at]


def until(condition, what, limit=6000):
    """Wait for the window manager to get there instead of guessing how long it takes."""
    for _ in range(limit // 50):
        if condition():
            return
        yield 50
    raise AssertionError('esperando: ' + what)


class XTest:
    """Real input events on the nested server, which is what the window manager obeys."""
    def __init__(self):
        self.x11, self.tst = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXtst.so.6')
        self.x11.XOpenDisplay.restype = ctypes.c_void_p
        self.display = ctypes.c_void_p(self.x11.XOpenDisplay(None))
        self.x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]

    def button(self, number):
        for press in (1, 0):
            self.tst.XTestFakeButtonEvent(self.display, number, press, 0)
        self.x11.XFlush(self.display)

    def key(self, keyval):
        code = self.x11.XKeysymToKeycode(self.display, keyval)
        for press in (1, 0):
            self.tst.XTestFakeKeyEvent(self.display, code, press, 0)
        self.x11.XFlush(self.display)

    def close(self):
        self.x11.XCloseDisplay(self.display)


def check():
    dock = app.dock
    assert dock and dock.music.form == 'idle'  # No player yet: only the cover.
    assert desktop('arara-does-not-exist.desktop') is None
    assert len(dock.apps.get_children()) > 0
    print('inicial:', dock.get_size(), dock.get_position(), flush=True)
    if os.environ.get('ARARA_WM') == 'yes':
        def strut():
            return subprocess.check_output(
                ['xprop', '-id', str(dock.get_window().get_xid()), '_NET_WM_STRUT_PARTIAL'], text=True)

        def live():
            return monitor_id(dock.get_display(), dock.prefs['monitor'])[0].get_workarea()

        yield 500
        base, (x, y, w, h) = dock.workarea(), dock.bounds
        assert dock.prefs['hide'] == 'none' and 'CARDINAL' in strut(), strut()
        # 10 px from the screen edge to the bar, 6 px from the bar to maximised windows.
        assert (y, live().y) == (base.y + 10, base.y + 10 + h + 6), (y, base.y, live().y, h)
        position = tuple(dock.get_position())
        assert position == (x - dock.margin, y - dock.margin), (position, dock.bounds)
        for _ in range(2):
            dock.place(dock, dock.get_allocation())
            yield 300
            assert dock.bounds == (x, y, w, h) and tuple(dock.get_position()) == position
        pointer = dock.get_display().get_default_seat().get_pointer()
        for py, ours in ((y + h // 2, True), (y + h + 6, False)):  # The shadow is click-through.
            pointer.warp(dock.get_screen(), x + w // 2, py)
            yield 150
            assert (pointer.get_window_at_position()[0] is not None) == ours, (py, ours)
        pointer.warp(dock.get_screen(), 80, 500)
        yield 300
        original = dock.saved
        dock.saved = dict(original, hide='auto')
        dock.update_layout()
        yield 500
        assert 'not found' in strut(), strut()
        assert live().y == base.y and dock.workarea().y == base.y
        dock.saved = original
        dock.update_layout()
        yield 500
        assert 'CARDINAL' in strut() and dock.bounds[1] == y, (strut(), dock.bounds, y)
        print('Mutter: espaço reservado e liberado, posição estável', flush=True)
    owner = Gio.bus_own_name_on_connection(bus, PREFIX + 'Demo', Gio.BusNameOwnerFlags.NONE, None, None)
    yield 1800
    music = dock.music
    assert music.get_visible() and music.title.get_text() == 'Maré de verão'
    assert not music.buttons['Previous'].get_sensitive()
    assert music.buttons['Next'].get_sensitive()
    assert dock.metrics.monitor.cpu[-1] is not None
    print('com mídia:', dock.get_size(), dock.get_position(), flush=True)
    music.buttons['PlayPause'].clicked()
    yield 250
    assert calls == ['PlayPause']
    change('Paused')
    yield 250
    assert music.player.status == 'Paused'
    change('Playing')
    yield 600
    tile = dock.apps.get_children()[0]
    publisher = Gio.DBusConnection.new_for_address_sync(
        os.environ['DBUS_SESSION_BUS_ADDRESS'],
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
        | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
    publisher.emit_signal(None, '/com/canonical/unity/launcherentry/1',
                          'com.canonical.Unity.LauncherEntry', 'Update',
                          GLib.Variant('(sa{sv})', ('application://' + tile.desktop_id, {
                              'count': GLib.Variant('x', 3),
                              'count-visible': GLib.Variant('b', True),
                              'progress': GLib.Variant('d', .6),
                              'progress-visible': GLib.Variant('b', True)})))
    yield 400
    assert tile.mark == ('3', 60, False), tile.mark
    capture(dock, 'badges')
    publisher.close_sync(None)  # The publisher leaves the bus: nothing of it stays.
    yield 400
    assert tile.mark is None and not dock.entries.watches, tile.mark
    print('LauncherEntry: contador e progresso publicados e esquecidos', flush=True)
    capture(dock, 'dock')
    glass_preview(dock)
    music.anchor.clicked()
    yield 800

    assert music.pop and music.bar.get_fraction() > .2
    print('player:', music.pop.get_window().get_origin(), music.pop.bounds)
    assert music.pop.bounds[1] == dock.bounds[1] + dock.bounds[3] + 10  # Not glued.
    capture(music.pop, 'player')
    music.player.seek(.6)
    yield 150
    assert calls[-1] == 'SetPosition'
    other = Gio.bus_own_name_on_connection(bus, PREFIX + 'Outro', Gio.BusNameOwnerFlags.NONE, None, None)
    yield 250
    assert music.source.get_visible()
    music.source.set_active_id(PREFIX + 'Demo')
    assert music.player.name == 'Demo'
    Gio.bus_unown_name(other)
    yield 250
    music.pop.destroy()
    yield 400
    dock.metrics.clicked()
    yield 2300  # Per-core bars need two samples, one second apart.
    assert dock.metrics.detail and 'GiB' in dock.metrics.usage.get_text()
    pop = dock.metrics.usage.get_toplevel()
    print('monitor:', pop.get_window().get_origin(), pop.bounds)
    assert pop.bounds[1] >= dock.bounds[1] + dock.bounds[3]
    if os.environ.get('ARARA_PREVIEW'):  # The picture goes into the docs: nothing of this machine.
        from araradock.core import Process
        monitor = dock.metrics.monitor
        monitor.sample = lambda *args, **kwargs: None  # Hold the picture's data still.
        monitor.cpu.extend([14 + 9*math.sin(n/5) + 5*math.sin(n/2.1) + 26*(30 <= n <= 33)
                            for n in range(59)] + [23])
        monitor.ram.extend([38 + n/20 for n in range(59)] + [41])
        monitor.used, monitor.total = round(.41 * (16 << 20)), 16 << 20  # KiB, as in /proc.
        monitor.swap, monitor.pressure = (1 << 19, 4 << 20), 0.
        monitor.cores = dict(enumerate((31, 18, 24, 12, 40, 22, 9, 28)))
        monitor.load, monitor.uptime, monitor.temperature = (1.2, .9, .6), 11520., 52.
        monitor.storage = 112 << 30, 240 << 30, 128 << 30
        monitor.network, monitor.battery = (1.8 * (1 << 20), 240 << 10), (80, None)
        monitor.processes = [
            Process('navegador', 12, 9.4, 1900 << 20), Process('editor', 5, 4.1, 820 << 20),
            Process('player', 3, 2.2, 410 << 20), Process('terminal', 2, .9, 96 << 20),
            Process('sincronizador', 1, .4, 58 << 20)]
        dock.metrics.refresh()
        yield 250  # The new texts need a layout pass before the picture.
        capture(pop, 'monitor')
        del monitor.sample
    else:
        capture(pop, 'monitor')
    pop.destroy()
    yield 350
    dock.network.clicked()
    yield 2300  # A few samples for the graphs.
    assert dock.network.detail and dock.traffic.interfaces
    pop = dock.network.since.get_toplevel()
    assert pop.bounds[1] >= dock.bounds[1] + dock.bounds[3]
    capture(pop, 'network')
    pop.destroy()
    yield 350
    original = dock.saved
    dock.saved = dict(original, theme='vidro', edge='bottom', opacity=80)
    dock.build()
    yield 1750
    assert dock.music.get_visible() and dock.metrics.monitor.cpu[-1] is not None
    glass_preview(dock, 'vidro.png')
    dock.saved = original
    dock.build()
    yield 500
    music = dock.music
    assert music.get_visible()
    change('Stopped')
    yield 350
    assert music.form == 'idle' and not music.room.get_visible()
    Gio.bus_unown_name(owner)
    yield 250
    assert not music.registry.players
    dock.settings()
    panel = dock.panel
    for theme in ('neve','vidro','ameixa','noite'):
        panel.fields['theme'].set_active_id(theme)
        yield 90
        assert dock.prefs['theme'] == 'noite'
    panel.fields['corners'].set_active_id('4')
    assert panel.apply_btn.get_sensitive()
    assert dock.prefs['corners'] == 12
    panel.discard()
    assert panel.read('corners') == 12 and not panel.apply_btn.get_sensitive()
    panel.fields['theme'].set_active_id('oceano')
    panel.fields['edge'].set_active_id('bottom')
    panel.fields['size'].set_active_id('52')
    panel.fields['media'].set_active(False)
    yield 550
    capture(panel, 'settings')
    panel.apply()
    yield 600
    assert dock.prefs['theme'] == 'oceano' and dock.path.exists()
    assert dock.music is None and dock.get_position()[1] > 500
    print('configurado:', dock.get_size(), dock.get_position(), flush=True)
    dock.metrics.clicked()
    yield 450
    pop = dock.metrics.usage.get_toplevel()
    assert pop.bounds[1] + pop.bounds[3] == dock.bounds[1] - 10  # Same below.
    pop.destroy()
    if os.environ.get('ARARA_WM') == 'yes':
        before = len(dock.apps.get_children())
        first_icon = dock.apps.get_children()[0]
        fixture = subprocess.Popen([sys.executable, '-m', 'tests.windows'])
        try:
            yield 1200
            children = dock.apps.get_children()
            assert len(children) == before + 1, (len(children), before)
            assert children[0] == first_icon
            grouped = children[-1]
            # Inspect only the two windows we created in the isolated display.
            names = [w.get_name() for w in dock.apps.screen.get_windows()
                     if w.get_pid() == fixture.pid]
            assert sorted(names) == ['Lago', 'Mar'], names
            assert not grouped.get_has_tooltip()
            class Tip:
                def set_text(self, text):
                    self.text = text
            tip = Tip()
            dock.apps.tooltip(grouped, 0, 0, False, tip, 'Teste')
            assert set(tip.text.splitlines()) == {'Teste', 'Lago', 'Mar'}
            grouped.clicked()
            yield 350
            assert any(w.get_title() == 'Arara • Detalhes' and w.get_visible()
                       for w in Gtk.Window.list_toplevels())
            print('Mutter: 2 janelas agrupadas, seletor visível')
            def cards():
                return {card.get_accessible().get_name(): card
                        for card in dock.apps.overview.cards}

            def window(name):
                return next(w for w in dock.apps.screen.get_windows()
                            if w.get_pid() == fixture.pid and w.get_name() == name)

            yield 1300
            assert sorted(cards()) == ['Lago', 'Mar']
            assert centre(cards()['Lago'].shot) == (255, 0, 0), centre(cards()['Lago'].shot)
            assert centre(cards()['Mar'].shot) == (0, 0, 255), centre(cards()['Mar'].shot)
            capture(dock.apps.overview, 'previews')
            window('Lago').minimize()
            yield 1500
            assert window('Lago').is_minimized()
            assert (cards()['Lago'].shot, cards()['Lago'].note) == (None, 'Minimizada')
            assert centre(cards()['Mar'].shot) == (0, 0, 255)
            capture(dock.apps.overview, 'previews-minimized')
            window('Lago').unminimize(Gtk.get_current_event_time())
            yield 600  # The restored window takes the focus, which closes a clicked panel.
            dock.apps.open_list(grouped, False)
            yield 900
            assert centre(cards()['Lago'].shot) == (255, 0, 0)
            print('Mutter: prévias com o conteúdo das janelas e aviso de minimizada')
            dock.apps.overview.destroy()
            from tests.provider import Browser
            providers = [Browser(), Browser()]
            try:
                grouped.family = 'Firefox'
                grouped.display_name = 'Firefox · Simulação'
                dock.prefs['tabs'] = True
                yield 350
                pointer = dock.get_display().get_default_seat().get_pointer()
                ox, oy = dock.get_position()
                dx, dy = grouped.translate_coordinates(dock, 0, 0)
                pointer.warp(dock.get_screen(), ox + dx + grouped.get_allocated_width() // 2,
                             oy + dy + grouped.get_allocated_height() // 2)
                yield 1050
                assert (ox, oy) == tuple(dock.get_position()), "Zoom deslocou o dock"
                assert dock.apps.zoom_timer is None
                assert grouped.icon_size > dock.prefs['size'], grouped.icon_size
                overview = dock.apps.overview
                assert overview and not overview.get_accept_focus()
                assert len(overview.records) == 12, [len(w.actions) for w in providers]
                capture(overview, 'tabs')
                overview.interact()
                pointer.warp(dock.get_screen(), 80, 80)
                overview.search.set_text('música')
                yield 320
                assert sum(row.get_visible() for row in overview.listing) == 2
                overview.run_selected()
                yield 300
                activations = [a for w in providers for a in w.actions if a['op'] == 'activate']
                assert len(activations) == 1 and activations[0]['id'] == 2
                print('Native Messaging: dois perfis, busca, filtro privado e ativação OK')
            finally:
                for provider in providers:
                    provider.close()
            dock.apps.open_list(grouped, False)
            yield 300
            assert len(dock.apps.overview.records) == 2
            overview = dock.apps.overview
            overview.destroy()
            yield 100
            # A short list has no search entry: a real click must still hand it the keyboard.
            overview = Overview(dock.apps, grouped, True)
            dock.apps.overview = overview
            yield 400
            assert not overview.search.get_visible() and not overview.is_active()
            ox, oy = overview.bounds[:2]
            dock.get_display().get_default_seat().get_pointer().warp(
                dock.get_screen(), ox + 8, oy + 8)
            yield 150
            fake = XTest()
            fake.button(1)
            yield 400
            assert overview.is_active() and not overview.passive
            fake.key(Gdk.KEY_Escape)
            yield 300
            assert dock.apps.overview is None
            fake.close()
            print('Mutter: clique dá o teclado ao painel e Esc fecha')
            def over(widget, top):
                """Put the real pointer on the middle of a widget."""
                ox, oy = top.get_window().get_origin()[1:]
                x, y = widget.translate_coordinates(top, widget.get_allocated_width() // 2,
                                                    widget.get_allocated_height() // 2)
                dock.get_display().get_default_seat().get_pointer().warp(
                    dock.get_screen(), ox + x, oy + y)

            def focused():
                active = dock.apps.screen.get_active_window()
                return active and active.get_name()

            fake = XTest()
            dock.apps.activate(window('Lago').get_xid())
            yield 400
            over(grouped, dock)
            yield 150
            fake.button(5)
            yield 500
            assert focused() == 'Mar', focused()
            fake.button(5)
            yield 500
            assert focused() == 'Lago', focused()
            fake.button(3)
            yield 500
            menu = dock.apps.menu
            assert menu and menu.get_mapped() and dock.apps.overview is None
            fake.key(Gdk.KEY_Escape)
            yield 300
            assert dock.apps.menu is None
            print('Mutter: rolagem alterna janelas, menu abre com o botão direito e fecha com Esc')
            yield from grid_click.check(dock, fake, over, window)
            def pixel(x, y):
                """RGB of the screen itself, as the compositor shows it."""
                shot = Gdk.pixbuf_get_from_window(Gdk.get_default_root_window(), x, y, 1, 1)
                return tuple(shot.get_pixels()[:3])

            def card(name):  # By window: a browser's cards, as simulated above, hide the titles.
                xid = window(name).get_xid()
                return next((item for item in dock.apps.overview.cards if item.action == xid), None)

            both = Wnck.WindowMoveResizeMask.X | Wnck.WindowMoveResizeMask.Y
            for name, left in (('Lago', 500), ('Mar', 600)):  # Mar covers most of Lago.
                window(name).set_geometry(Wnck.WindowGravity.CURRENT, both, left, 120, 0, 0)
            dock.apps.activate(window('Mar').get_xid())
            # The centre of Lago, what only Lago has, and what only Mar has.
            middle, lago, band = (710, 288), (550, 288), (980, 288)
            yield from until(lambda: focused() == 'Mar' and [pixel(*middle), pixel(*lago)]
                             == [(0, 0, 255), (255, 0, 0)], 'Mar cobre Lago')

            def stacking():  # Of the windows of others: the panel itself is a new one.
                return [w.get_name() for w in dock.apps.screen.get_windows_stacked()
                        if w.get_pid() != os.getpid()]

            order = stacking()
            assert order[-2:] == ['Lago', 'Mar'], order
            bouncer, other = dock.apps.bouncer, dock.apps.launchers()[0]
            assert other is not grouped
            ground = bouncing.past_the_bar(dock, other)
            aloft = patch('araradock.bounce.Bounce.rise', return_value=1)  # At its highest.
            aloft.start()
            bouncer.open(other.group_key)

            def icon():  # Where on that strip of the screen an icon is seen, and its colours.
                return {at: rgb for at, rgb in enumerate(bouncing.past_the_bar(dock, other))
                        if rgb != ground[at]}

            yield from until(lambda: len(icon()) > 40, 'ícone acima da barra')
            yield 200
            flying = icon()

            def whole():
                seen = bouncing.past_the_bar(dock, other)
                return sum(seen[at] == rgb for at, rgb in flying.items()) / len(flying)

            assert whole() == 1, whole()
            dock.apps.open_list(grouped, True)
            overview = dock.apps.overview
            yield from until(lambda: overview.get_mapped() and card('Lago')
                             and card('Lago').shot, 'cartões')
            over(card('Lago'), overview)
            yield from until(lambda: pixel(*middle) == (255, 0, 0), 'Lago em destaque')
            assert 60 < pixel(*band)[2] < 200, pixel(*band)  # The rest is dimmed, not hidden.
            assert card('Lago').is_selected() and overview.passive
            assert focused() == 'Mar' and not overview.is_active()
            assert stacking() == order, (stacking(), order)
            # Its soft edges are blended with a darker screen; the rest is as bright as ever.
            yield from until(lambda: whole() > .7, 'ícone no ar em destaque')
            aloft.stop()
            bouncer.opened(other.group_key)
            yield from until(lambda: other.rise is None and whole() < .05, 'ícone de volta à barra')
            assert overview.peek.veil and bouncer.tick is None
            over(card('Mar'), overview)
            yield from until(lambda: pixel(*band) == (0, 0, 255), 'Mar em destaque')
            assert dock.apps.overview is overview
            pointer = dock.get_display().get_default_seat().get_pointer()
            pointer.warp(dock.get_screen(), 80, 300)
            yield from until(lambda: overview.peek.veil is None
                             and pixel(*lago) == (255, 0, 0), 'sem destaque')
            assert (overview.peek.timer, overview.peek.refresher) == (None, None)
            yield from until(lambda: dock.apps.overview is None, 'painel fechado')
            dock.apps.open_list(grouped, True)
            overview = dock.apps.overview
            yield from until(lambda: overview.get_mapped() and card('Lago')
                             and card('Lago').shot, 'cartões')
            over(card('Lago'), overview)
            yield from until(lambda: overview.peek.veil and pixel(*middle) == (255, 0, 0),
                             'Lago em destaque outra vez')
            fake.button(1)  # Through the highlight: the card opens its window as ever.
            yield from until(lambda: focused() == 'Lago', 'o cartão ativa a janela')
            assert dock.apps.overview is None and overview.peek.veil is None
            yield from until(lambda: pixel(*middle) == (255, 0, 0)
                             and pixel(*band) == (0, 0, 255), 'tela sem destaque')
            print('Mutter: janela coberta em destaque no lugar dela, sem foco nem mudança de ordem')
            over(dock.apps.get_children()[0], dock)  # Away from the grouped tile.
            fixture.send_signal(signal.SIGUSR2)
            yield from until(lambda: grouped.get_style_context().has_class('urgent'), 'atenção')
            dock.apps.activate(window('Mar').get_xid())
            yield 600
            assert not grouped.get_style_context().has_class('urgent')
            pointer = dock.get_display().get_default_seat().get_pointer()
            pointer.warp(dock.get_screen(), 80, 300)
            fixture.send_signal(signal.SIGWINCH)
            yield from until(lambda: any(w.get_name() == 'Salvar?' and w.needs_attention()
                                         for w in dock.apps.screen.get_windows()),
                             'diálogo pede atenção')
            yield 200
            assert window('Salvar?').is_skip_tasklist() and not window('Lago').needs_attention()
            # Mar, of the same application, has the focus: the request is Lago's all the same.
            assert grouped.get_style_context().has_class('urgent'), dock.apps.attention.owners
            fixture.send_signal(signal.SIGWINCH)
            yield from until(lambda: not grouped.get_style_context().has_class('urgent'),
                             'diálogo fechado sem resposta')
            print('Mutter: pedido de atenção marca o ícone até a janela ganhar o foco, também '
                  'quando vem de um diálogo')
            pointer = dock.get_display().get_default_seat().get_pointer()
            pointer.warp(dock.get_screen(), 80, 300)
            previous = dock.prefs['hide']
            dock.prefs['hide'], dock.grace = 'dodge', 0
            dock.watch_visibility()

            def idle():  # In sight with nothing over it: no timer may be left.
                return not dock.hidden and dock.visibility_timer is None

            yield from until(idle, 'nada cobre o dock')
            window('Lago').maximize()
            dock.apps.activate(window('Lago').get_xid())
            yield from until(lambda: dock.hidden and focused() == 'Lago', 'maximizada')
            area = dock.workarea()
            x, _, width, _ = dock.bounds
            edge = x + width // 2, area.y if dock.prefs['edge'] == 'top' else area.y + area.height - 1
            pointer.warp(dock.get_screen(), *edge)
            yield from until(lambda: not dock.hidden, 'a borda revela o dock')
            over(grouped, dock)
            yield 150
            fake.button(3)
            yield from until(lambda: dock.apps.menu and dock.apps.menu.get_mapped(), 'menu')
            pointer.warp(dock.get_screen(), 80, 300)
            yield 900  # Longer than the grace after the pointer leaves.
            assert not dock.hidden, 'o menu aberto segura o dock'
            fake.key(Gdk.KEY_Escape)
            yield from until(lambda: dock.hidden, 'menu fechado')
            fixture.send_signal(signal.SIGUSR2)
            yield from until(lambda: not dock.hidden, 'um pedido de atenção revela o dock')
            assert grouped.get_style_context().has_class('urgent')
            yield from until(lambda: dock.hidden, 'o aviso termina')
            dock.apps.screen.toggle_showing_desktop(True)
            yield from until(idle, 'área de trabalho à mostra')
            dock.apps.screen.toggle_showing_desktop(False)
            yield from until(lambda: dock.hidden, 'janelas de volta')
            window('Lago').minimize()
            yield from until(idle, 'minimizada')
            window('Lago').unminimize(Gtk.get_current_event_time())
            yield from until(lambda: dock.hidden, 'de volta da minimização')
            window('Lago').unmaximize()
            yield from until(idle, 'restaurada')
            window('Lago').set_fullscreen(True)
            yield from until(lambda: dock.hidden, 'tela cheia')
            window('Lago').set_fullscreen(False)
            yield from until(idle, 'fora da tela cheia')
            dock.prefs['hide'] = previous
            dock.watch_visibility()
            print('Mutter: esquiva de janela maximizada e em tela cheia, com menu, atenção e '
                  'área de trabalho')
            dock.apps.open_list(grouped, False)
            yield 500
            assert len(dock.apps.overview.cards.get_children()) == 2
            fixture.send_signal(signal.SIGUSR1)  # One window closes under the open panel.
            yield 1500
            remaining = dock.apps.overview.cards.get_children()
            assert [card.get_accessible().get_name() for card in remaining] == ['Lago']
            assert centre(remaining[0].shot) == (255, 0, 0)
            print('Mutter: janela fechada com o painel aberto')
            found = [remaining[0].get_child()]
            while found and not found[0].get_style_context().has_class('shut'):
                widget = found.pop(0)
                found += widget.get_children() if isinstance(widget, Gtk.Container) else []
            over(found[0], dock.apps.overview)
            yield from until(lambda: any(type(w).__name__ == 'GtkTooltipWindow' and w.get_mapped()
                                         for w in Gtk.Window.list_toplevels()), 'dica do botão')
            assert dock.apps.overview.close_hint(remaining[0]) == 'Fechar janela (Delete)'
            fake.button(1)
            yield 800
            assert dock.apps.overview is None
            assert not any(w.get_pid() == fixture.pid for w in dock.apps.screen.get_windows())
            fake.close()
            print('Mutter: botão do cartão fecha a janela')
        finally:
            fixture.terminate()
            fixture.wait(timeout=3)
        yield 500
        assert len(dock.apps.get_children()) == before
        yield from bouncing.check(dock)
        fake = XTest()
        yield from side_reserve.check(dock, fake)
        fake.close()
    pins = dock.prefs['pins'].copy()
    if len(pins) >= 2:
        class Drag:
            def get_data(self):
                return pins[0].encode()
        dock.apps.receive_drag(dock.apps.get_children()[1], None, 0, 0, Drag(), 0, 0)
        yield 200
        assert dock.prefs['pins'][:2] == pins[:2][::-1]
        if os.environ.get('ARARA_WM') == 'yes':
            fake = XTest()
            yield from dnd.check(dock, fake)
            fake.close()
    pointer = dock.get_display().get_default_seat().get_pointer()
    pointer.warp(dock.get_screen(), 80, 80)
    dock.prefs['hide'] = 'auto'
    dock.watch_visibility()
    dock.grace = 0
    yield 400
    assert dock.hidden
    area = dock.workarea()  # The nested screen size varies between test servers.
    pointer.warp(dock.get_screen(), area.x + area.width // 2,
                 area.y if dock.prefs['edge'] == 'top' else area.y + area.height - 1)
    yield 500
    assert dock.get_visible()
    print("encerrando janela")
    if os.environ.get('ARARA_WM') == 'yes':
        yield from side_reserve.leave(app)
    else:
        dock.destroy()
    print("janela encerrada")


ok = False


def step():
    global ok
    try:
        GLib.timeout_add(next(checks), step)
    except StopIteration:
        ok = True
        app.quit()
    except Exception:
        app.quit()
        raise
    return False


if Gio.SettingsSchemaSource.get_default().lookup('org.gnome.shell', True):
    test_icons = ['org.gnome.Nautilus', 'firefox', 'org.gnome.Terminal',
                  'org.strawberrymusicplayer.strawberry', 'org.gnome.Calculator', 'google-chrome']
    Gio.Settings.new('org.gnome.shell').set_strv('favorite-apps',
                                                [key + '.desktop' for key in test_icons])
app = Application()
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
info = Gio.DBusNodeInfo.new_for_xml(xml)
bus.register_object(PATH, info.interfaces[0], method, lambda *args: props[args[-1]], None)
checks = check()
GLib.timeout_add(400, step)
app.run([])
sys.exit(0 if ok else 1)
