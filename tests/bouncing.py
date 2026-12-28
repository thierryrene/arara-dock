"""The opening bounce of a real launch, under the window manager."""
import os
import signal
import subprocess
import sys
from pathlib import Path

from gi.repository import Gdk, GLib

KEY = 'arara-bounce-fixture.desktop'
PAST = 8  # rows between the bar and a panel, where only a bouncing icon gets


def geometry(dock):
    strut = subprocess.check_output(
        ['xprop', '-id', str(dock.get_window().get_xid()), '_NET_WM_STRUT_PARTIAL'], text=True)
    return tuple(dock.get_size()), tuple(dock.get_position()), dock.bounds, strut


def wait(condition, what, step=20, limit=15000):
    for _ in range(limit // step):
        if condition():
            return
        yield step
    raise AssertionError('timed out: ' + what)


def install():
    """A launcher for the fixture in the sandbox, slow enough to be seen while it opens."""
    script = Path(os.environ['HOME']) / 'fixture.sh'
    script.write_text('sleep 1\ncd "%s"\nexec "%s" -m tests.windows\n' % (
        Path(__file__).resolve().parents[1], sys.executable))
    entry = Path(GLib.get_user_data_dir()) / 'applications' / KEY
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text('[Desktop Entry]\nType=Application\nName=Fixture\nExec=/bin/sh %s\n'
                     'Icon=firefox\nStartupWMClass=arara-window-fixture\n' % script)


def past_the_bar(dock, tile):
    """RGB of the screen where a bouncing icon leaves the bar, short of a panel."""
    x, y, _, height = dock.bounds
    top = y + height if dock.prefs['edge'] == 'top' else y - PAST
    left = x - dock.margin + tile.image.translate_coordinates(dock, 0, 0)[0]
    shot = Gdk.pixbuf_get_from_window(Gdk.get_default_root_window(), left, top,
                                      tile.image.get_allocated_width(), PAST)
    data, step, stride = shot.get_pixels(), shot.get_n_channels(), shot.get_rowstride()
    return [tuple(data[at:at + 3]) for row in range(PAST)
            for at in range(row * stride, row * stride + shot.get_width() * step, step)]


def check(dock):
    apps, pins = dock.apps, dock.prefs['pins']
    install()

    def tile():
        return next((b for b in apps.launchers() if b.group_key == KEY), None)

    dock.prefs['pins'] = pins + [KEY]
    apps.apps_changed()
    yield from wait(lambda: tile() is not None, 'launcher of the fixture')
    yield 500
    assert apps.bouncer.tick is None and tile().rise is None
    before = geometry(dock)
    tile().clicked()
    yield from wait(lambda: (tile().rise or 0) > 10, 'icon off its rest position')
    assert not tile().xids and geometry(dock) == before
    yield from wait(lambda: tile().xids, 'first window of the fixture')
    pid = next(w.get_pid() for w in apps.live(tile()))
    try:
        yield from wait(lambda: apps.bouncer.tick is None, 'icon at rest', limit=3000)
        assert tile().rise is None and apps.bouncer.painter is None
        assert geometry(dock) == before
    finally:
        os.kill(pid, signal.SIGTERM)
    yield from wait(lambda: not tile().xids, 'fixture closed')
    dock.prefs['pins'] = pins
    apps.schedule(apps.screen, None)
    yield from wait(lambda: tile() is None, 'launcher removed')
    print('Mutter: o ícone salta enquanto o aplicativo abre e repousa com a janela', flush=True)
