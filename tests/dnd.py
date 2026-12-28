"""Real drags with XTEST on the nested server: GTK's drag protocol, not direct handler calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from gi.repository import Gio

from araradock.dock import Gdk, Gtk
from araradock.pins import desktop_id
from araradock.apps import application_folders


def centre(widget):
    top = widget.get_toplevel()
    _, x, y = top.get_window().get_origin()
    ox, oy = widget.translate_coordinates(top, 0, 0)
    return x + ox + widget.get_allocated_width() // 2, y + oy + widget.get_allocated_height() // 2


def drag(fake, start, end):
    def motion(x, y):
        fake.tst.XTestFakeMotionEvent(fake.display, -1, int(x), int(y), 0)
        fake.x11.XFlush(fake.display)

    def button(press):
        fake.tst.XTestFakeButtonEvent(fake.display, 1, press, 0)
        fake.x11.XFlush(fake.display)

    motion(*start)
    yield 250
    button(1)
    yield 100
    for step in range(1, 11):
        motion(*(a + (b - a) * step / 10 for a, b in zip(start, end)))
        yield 60
    motion(end[0] - 2, end[1])
    yield 200
    button(0)
    yield 600


def until(condition, what):
    """The dropped data arrives asynchronously: wait for its effect, not for a guess."""
    for _ in range(80):
        if condition():
            return
        yield 50
    raise AssertionError('esperando: ' + what)


def folders(dock, fake, source, offered):
    """Folders dropped on a pinned one are pinned beside it, and pinned ones trade places."""
    stacks = dock.widgets['stacks']
    pins = dock.prefs['pins'].copy()
    with TemporaryDirectory() as root:
        paths = [str(Path(root) / name) for name in ('primeira', 'segunda')]
        for path in paths:
            Path(path).mkdir()
        assert not stacks.get_visible() and dock.pin_folders(paths[:1])
        tile, = stacks.get_children()
        yield from until(lambda: tile.get_mapped() and tile.get_allocated_width() > 1, 'pasta')
        yield 300  # The window manager moves the wider bar back to the middle.
        offered[0] = Path(paths[1]).as_uri()
        x, y = centre(tile)
        yield from drag(fake, centre(source), (x + tile.get_allocated_width() // 4, y))
        yield from until(lambda: dock.prefs['folders'] == paths, 'pasta vinda de outra janela')
        assert Path(paths[1]).is_dir()
        yield 300
        yield from drag(fake, *map(centre, stacks.get_children()))
        yield from until(lambda: dock.prefs['folders'] == paths[::-1], 'pastas trocam de lugar')
        assert not stacks.dragging and tile in stacks.get_children() and tile.pop is None
        # On a launcher the folder is opened, not pinned.
        launcher = dock.apps.launchers()[0]
        with patch.object(dock.apps, 'open_with', return_value=True) as opened:
            yield from drag(fake, centre(source), centre(launcher))
            yield from until(lambda: opened.called, 'pasta sobre um aplicativo')
        assert dock.prefs['folders'] == paths[::-1] and dock.prefs['pins'] == pins


def check(dock, fake):
    pins = dock.prefs['pins'].copy()
    first, second = dock.apps.get_children()[:2]
    yield from drag(fake, centre(first), centre(second))
    assert dock.prefs['pins'][:2] == pins[:2][::-1], (pins, dock.prefs['pins'])

    # A drag from another window, offering to move: the source must not be told to delete.
    new = next(app for app in Gio.AppInfo.get_all()
               if app.should_show() and app.get_id() not in dock.prefs['pins']
               and desktop_id(Path(app.get_filename()).as_uri(), application_folders())
               == app.get_id())
    window = Gtk.Window(title='origem')
    source = Gtk.Button(label='arraste')
    source.set_size_request(120, 60)
    window.add(source)
    source.drag_source_set(Gdk.ModifierType.BUTTON1_MASK,
                           [Gtk.TargetEntry.new('text/uri-list', 0, 1)],
                           Gdk.DragAction.MOVE | Gdk.DragAction.COPY)
    deleted, offered = [], [Path(new.get_filename()).as_uri()]
    source.connect('drag-data-delete', lambda *_: deleted.append(True))
    source.connect('drag-data-get', lambda w, c, selection, *_: selection.set_uris(offered))
    window.move(200, 350)
    window.show_all()
    yield 700
    target = dock.apps.get_children()[0]
    x, y = centre(target)
    yield from drag(fake, centre(source), (x - target.get_allocated_width() // 4, y))
    assert dock.prefs['pins'][0] == new.get_id(), (new.get_id(), dock.prefs['pins'])
    assert not deleted

    # Launchers and the Trash tile both take files: each drop must reach the one under it.
    offered[0] = Path(__file__).resolve().as_uri()
    pins, tile = dock.prefs['pins'].copy(), dock.widgets['trash']
    launcher = dock.apps.launchers()[0]
    # The source lives in this process, which the tile would take for one of our launchers.
    with patch.object(dock.apps, 'open_with', return_value=True) as opened, \
            patch.object(tile.trash, 'add', return_value=[]) as trashed, \
            patch('araradock.trashtile.Gtk.drag_get_source_widget', return_value=None):
        yield from drag(fake, centre(source), centre(tile))
        # The data arrives asynchronously and the trash works off the interface thread.
        for _ in range(30):
            if trashed.called:
                break
            yield 100
        trashed.assert_called_once_with(offered)
        opened.assert_not_called()
        yield from drag(fake, centre(source), centre(launcher))
        for _ in range(30):
            if opened.called:
                break
            yield 100
        assert opened.call_args[0][:2] == (launcher, offered), opened.call_args
        trashed.assert_called_once_with(offered)
    assert dock.prefs['pins'] == pins and not deleted
    yield from folders(dock, fake, source, offered)
    assert not deleted
    window.destroy()
    print('Arraste real: reordenar e fixar um aplicativo vindo de outra janela', flush=True)
    print('Arraste real: arquivo na lixeira e no lançador, cada um no seu alvo', flush=True)
    print('Arraste real: pastas fixadas e reordenadas, sem mover nada', flush=True)
