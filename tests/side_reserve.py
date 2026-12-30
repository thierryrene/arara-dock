"""The dock on the side edges, under the window manager and with real input."""
import subprocess
import sys

from gi.repository import Gdk

KEPT = 10 + 6  # from the edge of the screen to the bar, and from it to a maximised window


def until(condition, what, limit=15000):
    for _ in range(limit // 50):
        if condition():
            return
        yield 50
    raise AssertionError('esperando: ' + what)


def rect(area):
    return area.x, area.y, area.width, area.height


def live(display):
    """What the window manager leaves for windows now."""
    return rect((display.get_primary_monitor() or display.get_monitor(0)).get_workarea())


def move_to(dock, saved, edge, **changes):
    """Put the dock on that edge and wait for its space; returns the area before and after."""
    display, whole = dock.get_display(), rect(dock.workarea())
    dock.saved = dict(saved, edge=edge, profiles={}, hide='none', **changes)
    dock.update_layout()

    def reserved():
        if not dock.strut.values or not dock.bounds or dock.bounds[3] < dock.bounds[2]:
            return False
        x, y, width, height = whole
        taken = dock.bounds[2] + KEPT
        return live(display) == (x + taken if edge == 'left' else x, y, width - taken, height)
    yield from until(reserved, 'espaço ao lado: ' + edge)
    return whole


def check(dock, fake):
    saved, screen = dock.saved, dock.apps.screen
    pointer = dock.get_display().get_default_seat().get_pointer()
    fixture = subprocess.Popen([sys.executable, '-m', 'tests.windows'])

    def window():
        return next((w for w in screen.get_windows()
                     if w.get_pid() == fixture.pid and w.get_name() == 'Lago'), None)

    def tile():
        return next((t for t in dock.apps.launchers()
                     if window() and window().get_xid() in t.xids), None)

    def tile_centre():
        left, top = dock.get_position()
        x, y = tile().translate_coordinates(dock, 0, 0)
        return left + x + tile().get_allocated_width() // 2, \
            top + y + tile().get_allocated_height() // 2

    try:
        yield from until(window, 'janela da simulação')
        for edge in ('left', 'right'):
            # A bar without a body keeps windows off like any other.
            theme = 'transparente' if edge == 'right' else saved['theme']
            whole = yield from move_to(dock, saved, edge, theme=theme)
            yield from until(tile, 'lançador da janela')
            window().maximize()
            dock.apps.activate(window().get_xid())
            area = live(dock.get_display())
            yield from until(lambda: window().is_maximized()
                             and window().get_geometry() == area, 'maximizada ao lado do dock')
            x, y, width, height = dock.bounds
            left, right = area[0] - x - width, x - area[0] - area[2]
            assert (left if edge == 'left' else right) == 6, (dock.bounds, area)

            dock.apps.open_list(tile(), False)
            view = dock.apps.overview

            def beside():
                at = view.get_position()[0] + view.margin
                wide = view.get_size()[0] - 2*view.margin
                return view.get_mapped() and 10 == (at - x - width if edge == 'left'
                                                    else x - at - wide)
            yield from until(beside, 'prévias ao lado da barra')
            view.destroy()

            pointer.warp(dock.get_screen(), *tile_centre())
            yield from until(lambda: dock.apps.hovered is tile(), 'ponteiro no lançador')
            fake.button(3)
            yield from until(lambda: dock.apps.menu and dock.apps.menu.get_mapped(), 'menu')
            menu = dock.apps.menu.get_toplevel()
            at, wide = menu.get_window().get_origin()[1], menu.get_window().get_width()
            middle = tile_centre()[0]
            assert at > middle if edge == 'left' else at + wide < middle, (at, wide, middle)
            fake.key(Gdk.KEY_Escape)
            yield from until(lambda: dock.apps.menu is None, 'menu fechado')

            # Without reserved space the maximised window takes the whole screen and the dock
            # goes away; the column of the screen edge brings it back.
            pointer.warp(dock.get_screen(), 800, 500)
            dock.saved = dict(dock.saved, hide='dodge')
            dock.update_layout()
            yield from until(lambda: dock.hidden and live(dock.get_display()) == whole,
                             'esquiva da janela maximizada')
            column = whole[0] if edge == 'left' else whole[0] + whole[2] - 1
            pointer.warp(dock.get_screen(), column, y + height // 2)
            yield from until(lambda: not dock.hidden, 'a borda lateral revela o dock')
            pointer.warp(dock.get_screen(), 800, 500)
            yield from until(lambda: dock.hidden, 'esquiva outra vez')
            window().unmaximize()
            yield from until(lambda: not dock.hidden and dock.visibility_timer is None,
                             'nada cobre o dock')
            dock.saved = dict(dock.saved, hide='none')
            dock.update_layout()
            window().set_fullscreen(True)
            dock.apps.activate(window().get_xid())
            yield from until(lambda: dock.hidden, 'tela cheia')
            window().set_fullscreen(False)
            yield from until(lambda: not dock.hidden, 'fora da tela cheia')
    finally:
        fixture.terminate()
        fixture.wait(timeout=3)
    yield from until(lambda: tile() is None, 'simulação encerrada')
    dock.saved = saved
    dock.update_layout()
    yield from until(lambda: dock.strut.values and dock.bounds and dock.bounds[2] > dock.bounds[3],
                     'de volta à posição anterior')
    print('Mutter: nas laterais, espaço reservado, painéis ao lado da barra e borda que revela',
          flush=True)


def leave(app):
    """Quitting from a side edge gives its space back at once."""
    dock, display = app.dock, app.dock.get_display()
    whole = yield from move_to(dock, dock.saved, 'left')
    app.hold()  # The application ends with its last window, and this still has to look.
    dock.destroy()
    yield from until(lambda: live(display) == whole, 'espaço devolvido')
    app.release()
    print('Mutter: o espaço da lateral é devolvido ao encerrar', flush=True)
