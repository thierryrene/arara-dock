"""A real click on the applications button, and a real shortcut that the window manager obeys.

There is no GNOME Shell on the test display, but Mutter takes its shortcuts the same way there: a
stand-in refuses the call, as GNOME Shell does from 41 on, and the shortcut sent instead is one
that Mutter itself answers to.
"""
from unittest.mock import patch

from araradock import xkeys
from araradock.dock import Gdk
from .shell import Shell


def check(dock, fake, over, window):
    shell, tile = Shell(grid=False), dock.widgets['appgrid']
    shell.showing = lambda: window('Mar').is_minimized()
    try:
        dock.apps.activate(window('Mar').get_xid())
        yield 400
        assert window('Mar').is_active() and not shell.calls, shell.calls
        with patch('araradock.appgrid.shortcut', return_value=['<Super>h']):
            over(tile, dock)
            yield 150
            fake.button(1)
            yield 1500
        assert not tile.opener.pending and window('Mar').is_minimized()
        assert shell.asked() == [('ShowApplications', ())], shell.asked()
        assert tile.get_sensitive() and tile.get_tooltip_text() == 'Mostrar aplicativos'
        x11, _ = xkeys.load()
        assert xkeys.state(x11, fake.display) == (0, 0)  # Every key went up again.
        window('Mar').unminimize(Gdk.CURRENT_TIME)
        yield 500
        code = fake.x11.XKeysymToKeycode(fake.display, Gdk.KEY_Shift_L)
        fake.tst.XTestFakeKeyEvent(fake.display, code, 1, 0)
        fake.x11.XSync(fake.display, 0)
        try:
            assert xkeys.press(['<Super>h']) is False  # Would be another shortcut.
        finally:
            fake.tst.XTestFakeKeyEvent(fake.display, code, 0, 0)
            fake.x11.XSync(fake.display, 0)
        yield 300
        assert not window('Mar').is_minimized()
        print('Mutter: clique na grade envia o atalho do usuário e nenhuma tecla fica presa', flush=True)
    finally:
        shell.close()
