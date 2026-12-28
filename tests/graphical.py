"""Integration smoke test. ONLY under tests/check-ui.sh: never a real session."""
import os
import sys
import subprocess
from .render import capture, glass_preview

if not (os.environ.get('ARARA_ISOLATED') == 'yes' and os.environ['GSETTINGS_BACKEND'] == 'memory'
        and os.environ['HOME'].startswith('/tmp/')):
    sys.exit('Use tests/check-ui.sh')

from araradock.dock import Application, Gdk, GLib, Gtk
from gi.repository import Gio
from araradock.media import PLAYER, PATH, PREFIX
from araradock.apps import desktop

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


def check():
    dock = app.dock
    assert dock and not dock.music.get_visible()
    assert desktop('arara-does-not-exist.desktop') is None
    assert len(dock.apps.get_children()) > 0
    print('inicial:', dock.get_size(), dock.get_position(), flush=True)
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
    capture(dock, 'dock')
    glass_preview(dock)
    music.anchor.clicked()
    yield 800

    assert music.pop and music.bar.get_fraction() > .2
    print('player:', music.pop.get_window().get_origin(), music.pop.get_position())
    assert music.pop.get_position()[1] >= dock.get_position()[1] + dock.get_size()[1]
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
    yield 700
    assert dock.metrics.detail and 'GiB' in dock.metrics.usage.get_text()
    pop = dock.metrics.usage.get_toplevel()
    print('monitor:', pop.get_window().get_origin(), pop.get_position())
    assert pop.get_position()[1] >= dock.get_position()[1] + dock.get_size()[1]
    capture(pop, 'monitor')
    pop.destroy()
    yield 350
    original = dock.prefs
    dock.prefs = dict(original, theme='vidro', edge='bottom', opacity=80)
    dock.build()
    yield 1750
    assert dock.music.get_visible() and dock.metrics.monitor.cpu[-1] is not None
    glass_preview(dock, 'vidro.png')
    dock.prefs = original
    dock.build()
    yield 500
    music = dock.music
    assert music.get_visible()
    change('Stopped')
    yield 350
    assert not music.get_visible()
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
    assert pop.get_position()[1] + pop.get_size()[1] <= dock.get_position()[1]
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
            dock.apps.overview.destroy()
        finally:
            fixture.terminate()
            fixture.wait(timeout=3)
        yield 500
        assert len(dock.apps.get_children()) == before
    pins = dock.prefs['pins'].copy()
    if len(pins) >= 2:
        class Drag:
            def get_data(self):
                return pins[0].encode()
        dock.apps.receive_drag(dock.apps.get_children()[1], None, 0, 0, Drag(), 0, 0)
        yield 200
        assert dock.prefs['pins'][:2] == pins[:2][::-1]
    pointer = dock.get_display().get_default_seat().get_pointer()
    pointer.warp(dock.get_screen(), 80, 80)
    dock.prefs['hide'] = 'auto'
    dock.watch_visibility()
    dock.grace = 0
    yield 400
    assert dock.hidden
    pointer.warp(dock.get_screen(), 683, 767)
    yield 500
    assert dock.get_visible()
    print("encerrando janela")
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
