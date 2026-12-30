"""Movement of the panels, the bar, the highlight and the player: each ends where it belongs."""
from types import SimpleNamespace
from unittest.mock import patch

from gi.repository import GdkPixbuf

from araradock.afterimage import Afterimage
from araradock.dock import Gtk, SINK
from araradock.lyrics import Lyrics
from araradock.motion import LEAVE, Tween
from araradock.overview import Overview
from araradock.widgets import GLIDE, RISE, Panel
from .moving_icons import settle


def lingering():
    return [top for top in Gtk.Window.list_toplevels() if isinstance(top, Afterimage)]


class MovingPanels:
    def stepped(self):
        """Every movement waits for the test to finish it."""
        def to(tween, goal, ms, done=None, *_):
            tween.goal, tween.done = goal, done
        return patch.object(Tween, 'to', to)

    def corner(self, window):
        """Where the panel is on the screen, whatever its shadow takes around it."""
        left, top = window.get_position()
        return left + window.margin, top + window.margin

    def test_panel_comes_from_the_bar_and_only_its_picture_lingers(self):
        metrics = self.dock.metrics
        for edge, way in (('top', (0, -RISE)), ('bottom', (0, RISE)), ('left', (-RISE, 0)),
                          ('right', (RISE, 0))):
            with self.subTest(edge=edge):
                self.moving_bar(edge=edge)
                Panel.last = float('-inf'), None
                metrics = self.dock.metrics
                with self.stepped():
                    metrics.clicked()
                    panel = metrics.pop
                    settle(200)
                    self.assertEqual((panel.arrival.value, panel.start), (0, way))
                    self.assertEqual(self.corner(panel),
                                     tuple(at + step for at, step in zip(panel.bounds, way)))
                panel.arrival.finish()
                settle(100)
                self.assertEqual(self.corner(panel), panel.bounds[:2])
                with self.stepped():
                    metrics.clicked()
                    self.assertIsNone(metrics.pop)  # Closed at once, for everyone.
                    self.assertFalse(panel.get_mapped())
                    picture, = lingering()
                    self.assertFalse(picture.get_accept_focus())
                    self.assertEqual((picture.area.width, picture.area.height),
                                     tuple(n + 2*panel.margin for n in panel.bounds[2:]))
                picture.destroy()
        settle(300)  # Or the click would be the one that has just closed it.
        metrics.clicked()
        settle(400)
        metrics.clicked()
        self.assertEqual(len(lingering()), 1)
        self.until(lambda: not lingering(), LEAVE * 10)

    def test_panel_is_at_its_place_at_once_without_animations(self):
        self.moving_bar(animations=False)
        metrics = self.dock.metrics
        metrics.clicked()
        self.assertEqual((metrics.pop.arrival.value, metrics.pop.arrival.running), (1, False))
        settle(200)
        self.assertEqual(self.corner(metrics.pop), metrics.pop.bounds[:2])
        metrics.clicked()
        self.assertEqual(lingering(), [])

    def test_the_whole_desktop_can_ask_for_calm(self):
        self.moving_bar()
        self.assertTrue(self.dock.prefs['animations'])
        settings = self.dock.get_settings()
        self.addCleanup(settings.reset_property, 'gtk-enable-animations')
        settings.set_property('gtk-enable-animations', False)
        self.assertFalse(self.dock.prefs['animations'])
        self.assertTrue(self.dock.saved['animations'])  # The choice of the user is kept.
        settings.set_property('gtk-enable-animations', True)
        self.assertTrue(self.dock.prefs['animations'])

    def test_previews_glide_from_one_icon_to_the_next(self):
        self.moving_bar(edge='bottom')
        apps = self.dock.apps
        tiles = apps.launchers()
        with patch.object(apps, 'live', return_value=self.fake_windows(2)), \
                patch.object(apps, 'reload'), \
                patch('araradock.preview.Camera.capture', side_effect=self.thumbnail):
            apps.overview = first = Overview(apps, tiles[0], True)
            settle(400)
            with self.stepped():
                first.destroy()
                apps.overview = second = Overview(apps, tiles[-1], True)
                settle(200)
                step = first.bounds[0] - second.bounds[0]
                self.assertLess(step, 0)
                self.assertEqual(second.start, (max(-GLIDE, step), 0))
            second.arrival.finish()
            second.destroy()
            settle(300)

    def test_previews_of_the_next_icon_need_no_long_rest(self):
        self.moving_bar(delay=700)
        apps = self.dock.apps
        first, second = apps.launchers()[:2]
        first.xids, second.xids = (1,), (2,)
        waits = []
        with patch('araradock.apps.GLib.timeout_add', lambda ms, *_: waits.append(ms)), \
                patch.object(apps, 'overview', None):
            apps.enter(first, SimpleNamespace(detail=None))
            apps.hover_timer = None
            apps.overview = SimpleNamespace(anchor=first, passive=True, stay=lambda: None,
                                            leave=lambda: None)
            apps.enter(second, SimpleNamespace(detail=None))
            apps.hover_timer = apps.hovered = None
        first.xids = second.xids = ()
        self.assertEqual(waits[0], 700)
        self.assertLess(waits[-1], 100)

    def test_bar_leaves_and_returns(self):
        dock = self.dock
        alone = patch.object(dock, 'get_application',
                             lambda: SimpleNamespace(get_windows=lambda: []))
        alone.start()
        self.addCleanup(alone.stop)
        self.moving_bar(edge='bottom', hide='auto')
        place = tuple(dock.get_position())
        with self.stepped(), patch('araradock.dock.should_hide', return_value=True):
            dock.visibility()
            self.assertEqual((dock.hidden, dock.get_mapped()), (True, True))  # On its way.
            dock.slide(.5)
            settle(100)
            self.assertEqual(dock.get_position()[1], place[1] + SINK // 2)
            dock.presence.finish()
            self.assertFalse(dock.get_mapped())
        with self.stepped():
            dock.reveal()
            self.assertEqual((dock.hidden, dock.get_mapped()), (False, True))
        dock.presence.finish()
        settle(200)
        self.assertEqual((tuple(dock.get_position()), dock.presence.value), (place, 1))
        with patch('araradock.dock.should_hide', return_value=True):
            dock.visibility()
        dock.reveal()  # Called back before it was gone.
        settle(400)
        self.assertEqual((dock.get_mapped(), tuple(dock.get_position())), (True, place))

    def test_another_theme_fades_in(self):
        self.moving_bar()
        self.until(lambda: not lingering())  # Nor anything of an earlier test.
        self.dock.saved = dict(self.dock.saved, theme='vidro')
        self.dock.update_layout()
        self.assertEqual(len(lingering()), 1)
        self.until(lambda: not lingering())

    def test_cover_changes_places_with_the_last_one(self):
        self.moving_bar()
        music = self.dock.music
        music.registry.players = {'demo': self.fake_player()}
        music.refresh()
        settle()
        old, new = (GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 8, 8) for _ in 'ab')
        music.pixbuf = old
        with self.stepped():
            music.change_cover(None)
            self.assertEqual((music.faded, music.pixbuf, music.turn.value), (old, None, 0))
        music.turn.to(1, 50)
        music.change_cover(new)  # While the last one is still fading.
        self.assertEqual((music.faded, music.pixbuf), (old, new))
        self.until(lambda: not music.turn.running)
        self.assertEqual((music.faded, music.pixbuf, music.turn.value), (None, new, 1))

    def test_lyrics_climb_only_to_the_next_verse(self):
        self.moving_bar(lyrics=True)
        music = self.dock.music
        now = [0]
        player = self.fake_player()
        player.elapsed = lambda: now[0]
        player.song = lambda: ('Maré de verão', 'Arara Sessions', 'Demo', 192)
        music.registry.players = {'demo': player}
        verses = Lyrics('synced', tuple((n * 10, 'verso %d' % n) for n in range(6)))
        music.fetch_lyrics = lambda path: verses
        music.refresh()
        music.expand()
        self.addCleanup(lambda: music.pop and music.pop.destroy())
        self.until(lambda: any('verso' in label.get_text() for label in music.lyric_lines))
        settle(400)
        with patch.object(music.verses, 'rise') as rise:
            for at, climbs in ((11, None), (21, 1), (22, 1), (51, 1), (11, 1), (21, 2)):
                now[0] = at
                music.follow_lyrics(at)
                if climbs is None:
                    rise.reset_mock()
                else:
                    self.assertEqual(rise.call_count, climbs, at)
