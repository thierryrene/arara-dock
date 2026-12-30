"""Component tests of the panels: what is really drawn in each one, in every theme."""
from unittest.mock import patch
import cairo
from gi.repository import Pango

from araradock.core import OPTIONS, Process
from araradock.dock import Gtk
from araradock.lyrics import Lyrics
from araradock.overview import Overview
from araradock.themes import SHIPPED_IDS, contrast, parse
from araradock.widgets import Panel
from .floating import HOVER, stripes
from .render import capture

VERSES = Lyrics('synced', tuple((n * 20, 'verso inventado %d' % n) for n in range(9)))
LIMIT = dict(text=4.5, symbol=3)
CORNER = 16  # px: the roundest a panel can be; all the rest of it is solid
KINDS = {'performance', 'network', 'music', 'players', 'folder', 'trash', 'clipboard', 'list', 'cards'}


class Monitor:
    """A made up machine, busy enough for every line of the panel."""
    every = False
    cpu, ram = [20, 60, 35] * 20, [50, 55, 70] * 20
    cores = {n: 15 + 10 * n for n in range(8)}
    used, total, swap, pressure = 9 * 2**20, 16 * 2**20, (2**19, 2**21), 1.2
    processes = [Process('programa %d' % n, n, 9.5 - n, 2**(30 - n)) for n in range(1, 6)]
    load, uptime, temperature = (.5, 1, 1.5), 90061, 54.4
    storage, network, battery = (2**37, 2**39, 2**38), (2**20, 2**16), (80, 'Charging')

    def sample(self, details=True):
        pass

    open_details = sample


def everything(widget):
    """The widget and all inside it, with what GTK keeps for itself, such as in a selector."""
    found = [widget]
    if isinstance(widget, Gtk.Container):
        widget.forall(lambda child: found.extend(everything(child)))
    return found


def kind_of(part):
    """'text', 'symbol' or None for what brings its own colours, is off or says nothing."""
    classes = set(part.get_style_context().list_classes())
    if not part.get_mapped() or not part.is_sensitive():
        return None
    if isinstance(part, Gtk.Label):
        return part.get_text().strip() and (
            'symbol' if classes & {'accent', 'download', 'upload'} else 'text')
    if isinstance(part, Gtk.CellView):
        return 'text'
    if isinstance(part, Gtk.Image):
        return 'symbol' if part.get_storage_type() == Gtk.ImageType.ICON_NAME else None
    if part.__gtype__.name in ('GtkIcon', 'GtkBuiltinIcon'):  # The arrow of a selector.
        return 'symbol'
    if isinstance(part, Gtk.DrawingArea):  # Not a picture.
        return 'symbol' if classes & {'curve', 'symbol'} else None
    return None


class ThemedPanels:
    """Mixed into Components, which provides the dock and the helpers."""
    def every_panel(self, theme, **changes):
        """Each kind of panel on a dock with that theme, open and with something of everything."""
        self.dock.usage_history = Monitor()
        dock = self.column('bottom', theme=theme, lyrics=True, animations=False, **changes)
        apps, widgets, music = dock.apps, dock.widgets, dock.music
        down, up = dock.traffic.down, dock.traffic.up
        down.extend([2**20, 2**21, 2**19] * 20)
        up.extend([2**19, 2**18, 2**20] * 20)
        dock.clipboard.history.add('um texto copiado')
        dock.clipboard.history.add('outro texto copiado')
        players = [self.fake_player(name) for name in ('Demo', 'Outro')]
        for player in players:
            player.song = lambda: ('Maré de verão', 'Arara Sessions', 'Demo', 192)
        music.fetch_lyrics = lambda path: VERSES
        folder = widgets['stacks'].get_children()[0]

        def play(count):
            music.registry.players = {player.name: player for player in players[:count]}
            music.refresh()
            music.expand()
            self.until(lambda: 'verso' in music.lyric_lines[2].get_text())

        def rubbish():
            widgets['trash'].present_count(3)  # The real one is empty, so nothing could be emptied.
            widgets['trash'].menu()

        def windows(passive, previews):
            apps.prefs['previews'] = previews
            views.append(Overview(apps, apps.launchers()[0], passive))
        views = []  # Not known to the list of launchers, which has no such windows.

        # Losing the focus to another program would close them half way through.
        # And the real traffic, once a second, would now and then leave a panel waiting to be laid
        # out again, when GTK draws nothing at all.
        with patch.object(Panel, 'dismiss', lambda *_: False), \
                patch.object(dock.traffic, 'sample', lambda: None), \
                patch.object(apps, 'live', return_value=self.fake_windows(6)), \
                patch('araradock.preview.Camera.capture', side_effect=self.thumbnail):
            for name, show, find in (
                    ('performance', widgets['metrics'].expand, lambda: widgets['metrics'].pop),
                    ('network', widgets['network'].expand, lambda: widgets['network'].pop),
                    ('music', lambda: play(1), lambda: music.pop),
                    ('players', lambda: play(2), lambda: music.pop),
                    ('folder', folder.expand, lambda: folder.pop),
                    ('trash', rubbish, lambda: widgets['trash'].pop),
                    ('clipboard', widgets['clipboard'].expand, lambda: widgets['clipboard'].pop),
                    ('list', lambda: windows(False, False), views.pop),
                    # Under a resting pointer, which leaves the hint of the search in sight.
                    ('cards', lambda: windows(True, True), views.pop)):
                show()
                panel = find()
                self.opened(folder, panel)
                yield name, panel
                panel.destroy()

    def clipped(self, panel, part, pixels):
        """The pixels of a part, without what its list has scrolled out of sight."""
        found, scroll = pixels(part), part.get_ancestor(Gtk.ScrolledWindow)
        while scroll:
            left, top = scroll.translate_coordinates(panel, 0, 0)
            right, bottom = (left + scroll.get_allocated_width(), top + scroll.get_allocated_height())
            found = {(x, y): rgb for (x, y), rgb in found.items()
                     if left <= x < right and top <= y < bottom}
            scroll = scroll.get_parent().get_ancestor(Gtk.ScrolledWindow)
        return found

    def assertReads(self, window, parts, figures, **case):
        """Every part shows on what is behind it: in the worst place, not on the average."""
        # A solid panel is the same over any backdrop, so one is enough: see assertSolid.
        drawn = self.seen(stripes, window)
        for part, _ in parts:
            part.set_opacity(0)
        bare = self.seen(stripes, window)
        for part, _ in parts:
            part.set_opacity(1)
        for part, kind in parts:
            over, behind = (self.clipped(window, part, pixels) for pixels in (drawn, bare))
            if len({y for _, y in over}) < part.get_allocated_height():
                continue  # Cut by the end of the list.
            name = getattr(part, 'get_text', lambda: ' '.join(
                part.get_style_context().list_classes()) or part.__gtype__.name)()
            self.assertShows(over, behind, kind, figures, part=name, **case)

    def assertShows(self, over, behind, kind, figures, **case):
        with self.subTest(**case):
            over = {at: rgb for at, rgb in over.items() if rgb != behind[at]}  # Most are not ink.
            ratio = min(contrast(over[at], behind[at]) for at in self.ink(over, behind))
            key = case['theme'], kind
            figures[key] = min(figures.get(key, (99,)), (round(ratio, 2), case['panel'], case['part']))
            self.assertGreaterEqual(ratio, LIMIT[kind])

    def assertSolid(self, panel):
        """Nothing behind a panel is seen through it, but for its rounded corners. Its picture."""
        width, height = panel.bounds[2:]
        canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        cr = cairo.Context(canvas)
        cr.translate(-panel.margin, -panel.margin)  # Without its shadow.
        panel.draw(cr)
        canvas.flush()
        picture, stride = bytes(canvas.get_data()), canvas.get_stride()
        for y in range(height):
            edge = 0 if CORNER <= y < height - CORNER else CORNER
            alphas = picture[y*stride + 3 + edge*4:y*stride + (width - edge)*4:4]
            self.assertEqual(set(alphas), {255}, y)
        return picture

    def assertBars(self, window, **case):
        """The filled part of every progress bar shows on the rest of it."""
        bars = [part for part in everything(window)
                if isinstance(part, Gtk.ProgressBar) and .1 < part.get_fraction() < .9]
        pixels = self.seen(stripes, window)
        for bar in bars:
            left, top = bar.translate_coordinates(window, 0, 0)
            row = top + bar.get_allocated_height() // 2
            face = pixels(bar)
            with self.subTest(part='bar', **case):
                self.assertGreaterEqual(contrast(
                    face[left + 5, row], face[left + bar.get_allocated_width() - 5, row]), 3)
        return len(bars)

    def assertSearch(self, view, figures, **case):
        """The hint of the search field, then what is typed in it and the same text selected."""
        entry, hint = view.search, view.search.get_placeholder_text()

        def face(text='', hint='', selected=0):
            entry.set_placeholder_text(hint)
            entry.set_text(text)
            entry.select_region(0, selected)
            self.until(lambda: not entry.get_text() or len(view.count.get_text()) > 9)
            self.idle()
            left, top = entry.translate_coordinates(view, 0, 0)
            return {(x, y): rgb for (x, y), rgb in self.seen(stripes, view)(entry).items()
                    if 34 < x - left < entry.get_allocated_width() - 34
                    and 3 < y - top < entry.get_allocated_height() - 3}
        bare = face()
        self.assertShows(face(hint=hint), bare, 'text', figures, part='hint', **case)
        self.assertShows(face('documento'), bare, 'text', figures, part='typed', **case)
        chosen = face('documento', selected=-1)
        unwritten = Pango.AttrList()  # The same without the letters: only what is behind them.
        unwritten.insert(Pango.attr_foreground_alpha_new(1))
        entry.set_attributes(unwritten)
        fill = face('documento', selected=-1)
        entry.set_attributes(Pango.AttrList())
        self.assertGreater(sum(fill[at] != bare[at] for at in fill), 200)
        self.assertShows(chosen, fill, 'text', figures, part='selected', **case)
        face(hint=hint)

    def assertMenu(self, selector, figures, **case):
        """The list of a selector opens in a window of its own, solid and in the same colours."""
        selector.popup()
        menu = next(menu for menu in Gtk.Menu.get_for_attach_widget(selector))
        self.until(menu.get_mapped)
        self.idle()
        window = menu.get_toplevel()
        words = [(part, 'text') for part in everything(menu) if isinstance(part, Gtk.CellView)]
        self.assertEqual(len(words), 3)
        with self.subTest(part='menu', **case):
            at = menu.get_allocated_width() // 2, menu.get_allocated_height() - 6
            self.assertEqual(self.seen(stripes, window)(menu)[at],
                             self.dock.prefs['look'].panel.body)
            # The desktop theme would put an outline and a shadow of its own around it.
            self.assertEqual((window.get_allocated_width(), window.get_allocated_height()),
                             (menu.get_allocated_width(), menu.get_allocated_height()))
        self.assertReads(window, words, figures, state='menu', **case)
        selector.popdown()

    def idle(self):
        """Let GTK lay out and style what has just changed."""
        frames = []
        self.dock.add_tick_callback(lambda *_: frames.append(1) or len(frames) < 3)
        self.until(lambda: len(frames) == 3)

    def assertNotes(self, view, figures, **case):
        """What a card without a picture says, painted by the card itself."""
        for card in filter(lambda card: card.note, view.cards):
            over = self.seen(stripes, view)(card.area)
            with patch.object(card, 'note', ' '):
                behind = self.seen(stripes, view)(card.area)
            self.assertShows(over, behind, 'text', figures, part=card.note, **case)

    def assertPanels(self, theme, figures):
        """Every kind of panel with that theme, at rest and with its rows pointed at and chosen."""
        seen, bars = set(), 0
        for name, panel in self.every_panel(theme):
            seen.add(name)
            case = dict(theme=theme, panel=name)
            # From an icon theme they are SVG files: the first makes GTK load a whole library.
            self.assertEqual([part for part in everything(panel) if isinstance(part, Gtk.Image)
                              and part.get_storage_type() == Gtk.ImageType.ICON_NAME], [])
            parts = [(part, kind_of(part)) for part in everything(panel)]
            parts = [(part, kind) for part, kind in parts if kind]
            self.assertGreater(len(parts), 1)
            with self.subTest(**case):
                self.assertSolid(panel)
            # The button that closes a card is in sight only on the one pointed at or chosen.
            shown = [pair for pair in parts
                     if not pair[0].get_parent().get_style_context().has_class('shut')]
            self.assertReads(panel, shown, figures, state='rest', **case)
            bars += self.assertBars(panel, **case)
            capture(panel, 'panel-%s-%s' % (theme, name))
            # What is pointed at and what is chosen, one of them the window in use.
            rows = getattr(panel, 'listing', panel.get_child()).get_children()[:2]
            if name in ('folder', 'clipboard', 'list', 'cards', 'trash'):
                for row in rows:
                    row.set_state_flags(HOVER, False)
                if name != 'trash':
                    (panel.listing.select_child if name == 'cards'
                     else panel.listing.select_row)(rows[1])
                self.idle()
                inside = {part for row in rows for part in everything(row)}
                self.assertReads(panel, [pair for pair in parts if pair[0] in inside], figures,
                                 state='chosen', **case)
            if name == 'players':
                self.assertMenu(self.dock.music.source, figures, **case)
            if name == 'cards':
                panel.listing.select_child(panel.listing.get_child_at_index(2))
                self.idle()
                self.assertNotes(panel, figures, **case)
                self.assertSearch(panel, figures, **case)
        self.assertEqual(seen, KINDS)
        self.assertGreater(bars, 8)

    def report(self, figures):
        for (theme, kind), (ratio, panel, part) in sorted(figures.items()):
            print('panels, %s: %s at least %.2f:1 (%s, %r)' % (theme, kind, ratio, panel, part))

    def test_every_panel_reads_in_every_theme(self):
        figures = {}
        for theme in SHIPPED_IDS:
            self.assertPanels(theme, figures)
        self.report(figures)

    def test_the_panels_read_in_a_theme_that_does_not(self):
        """Files of the user: the text is lost on the rim, which only the panels show, or the mode
        is not what the colours are."""
        figures = {}
        for name, data in (
                ('borda', dict(mode='light', body='#f8fcff', rim='#102030', text='#112641',
                               reflection='#ffffff', panel='noite', floating=True)),
                ('modo', dict(mode='light', body='#202838', rim='#101828', text='#f7fbff',
                              reflection='#ffffff'))):
            theme = parse(data, 'user:' + name, name)[0]
            with patch.dict(self.dock.themes.library.user, {theme.id: theme}):
                self.assertPanels(theme.id, figures)
        self.report(figures)

    def test_no_opacity_makes_a_panel_see_through(self):
        for theme in ('transparente', 'vidro', 'neve'):
            pictures = set()
            for opacity in OPTIONS['opacity']:
                with self.subTest(theme=theme, opacity=opacity):
                    dock = self.column('bottom', theme=theme, opacity=opacity)
                    dock.widgets['trash'].present_count(3)
                    dock.widgets['trash'].menu()
                    panel = dock.widgets['trash'].pop
                    self.opened(dock.widgets['trash'], panel)
                    pictures.add(self.assertSolid(panel))
                    panel.destroy()
            self.assertEqual(len(pictures), 1)  # The choice is for the bar alone.
