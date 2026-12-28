"""Short observation on a private X11 display; not an application ranking."""
import json
import os
import subprocess
import time
from pathlib import Path
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Wnck', '3.0')
from gi.repository import Gtk, Wnck, Gio, GLib

assert os.environ['ARARA_ISOLATED'] == 'yes' and os.environ['HOME'].startswith('/tmp/arara-ui.')
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
info = Gio.DBusNodeInfo.new_for_xml("""<node><interface name="org.mpris.MediaPlayer2.Player">
<property name="Metadata" type="a{sv}" access="read"/>
<property name="PlaybackStatus" type="s" access="read"/></interface></node>""")
props = dict(Metadata=GLib.Variant('a{sv}', {'xesam:title': GLib.Variant('s', 'Teste')}),
             PlaybackStatus=GLib.Variant('s', 'Playing'))
bus.register_object('/org/mpris/MediaPlayer2', info.interfaces[0], None, lambda *a: props[a[-1]], None)
screen = Wnck.Screen.get_default()
ctx = GLib.MainContext.default()


def wait(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(.01)


def voluntary(status):
    return next(int(l.split()[1]) for l in status.read_text().splitlines()
                if l.startswith('voluntary_ctxt_switches'))


def thread_switches(proc):
    total = 0
    for task in (proc / 'task').iterdir():
        try:
            total += voluntary(task / 'status')
        except OSError:  # The thread ended while being read.
            pass
    return total


def snapshot(pid):
    proc = Path('/proc') / str(pid)
    cpu = sum(map(int, (proc / 'stat').read_text().split()[13:15]))
    switches = voluntary(proc / 'status'), thread_switches(proc)
    mem = {row.split()[0]: int(row.split()[1]) for row in (proc / 'smaps_rollup').read_text().splitlines()
           if row.startswith(('Rss:', 'Pss:'))}
    return time.monotonic(), cpu / os.sysconf('SC_CLK_TCK'), switches, mem


def measure(cmd):
    start = time.monotonic()
    proc = subprocess.Popen([cmd])
    try:
        while time.monotonic() - start < 4:
            wait(.02)
            screen.force_update()
            if any(w.get_pid() == proc.pid and w.get_window_type() == Wnck.WindowType.DOCK
                   for w in screen.get_windows()):
                break
        else:
            print(cmd, 'sem janela reconhecida')
            return
        print(cmd, 'detecção X11 (ms)', round(1000*(time.monotonic()-start)))
        for mode in ('idle', 'MPRIS'):
            if mode == 'MPRIS':
                owner = Gio.bus_own_name_on_connection(bus, 'org.mpris.MediaPlayer2.Test',
                                                       Gio.BusNameOwnerFlags.NONE, None, None)
            wait(.7)
            t, c, s, _ = snapshot(proc.pid)
            wait(float(os.getenv('ARARA_SECONDS', '5')))
            t2, c2, s2, mem = snapshot(proc.pid)
            print(mode, 'CPU %', round(100*(c2-c)/(t2-t), 2),
                  'alternâncias voluntárias/s: principal', round((s2[0]-s[0])/(t2-t), 1),
                  'todas as threads', round((s2[1]-s[1])/(t2-t), 1),
                  'RSS/PSS MiB', round(mem['Rss:']/1024, 1), round(mem['Pss:']/1024, 1))
            if mode == 'MPRIS':
                Gio.bus_unown_name(owner)
    finally:
        proc.terminate()
        proc.wait(timeout=3)


config = Path(os.environ['XDG_CONFIG_HOME']) / 'arara-dock' / 'settings.json'  # Sandboxed.
config.parent.mkdir(parents=True, exist_ok=True)
for name, prefs in [('padrão', {}), ('metrics=false', {'metrics': False}),
                    ('network=false', {'network': False}), ('fullscreen=false', {'fullscreen': False})]:
    config.write_text(json.dumps(prefs))
    print('configuração:', name)
    for _ in range(int(os.getenv('ARARA_RUNS', '1'))):
        measure('./arara-dock')
if os.getenv('ARARA_ONLY') == 'yes':
    raise SystemExit(0)
bamf = Path('/usr/lib/x86_64-linux-gnu/bamf/bamfdaemon')
if bamf.exists() and Path('/usr/bin/plank').exists():
    helper = subprocess.Popen([str(bamf)])
    try:
        wait(.6)
        measure('/usr/bin/plank')
    finally:
        helper.terminate()
        helper.wait(timeout=3)
