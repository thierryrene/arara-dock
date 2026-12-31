"""Component tests of the media tile: its idle form and the buttons that take the place of the text."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

from araradock.dock import Gdk, Gtk
from .render import capture


def crossing(detail=Gdk.NotifyType.NONLINEAR, time=0):
    return SimpleNamespace(detail=detail, time=time)


class MusicTile:
    def music_dock(self, **changes):
        self.dock.saved = dict(self.prefs, **changes)
        self.dock.build()
        self.settle_bar()
        return self.dock.music

    def settle_bar(self):
        self.until(lambda: not self.dock.shelf.held and not self.dock.shelf.travel.running)
        self.settled()

    def playing(self, **fields):
        music, player = self.dock.music, self.fake_player(**fields)
        player.send = Mock()
        music.registry.players = {'demo': player}
        music.refresh()
        self.settle_bar()
        return music, player

    def stopped(self, name='chromium', usable=True):
        player = self.fake_player(name=name)
        player.status, player.send = 'Stopped', Mock()
        player.allowed = lambda action: usable
        return player

    def nothing(self, *players):
        music = self.dock.music
        music.registry.players = {player.name: player for player in players}
        music.refresh()
        self.settle_bar()
        return music

    def size(self, widget):
        return widget.get_allocated_width(), widget.get_allocated_height()

    def test_idle_media_tile_is_the_square_of_the_cover(self):
        music = self.music_dock()
        self.nothing()
        self.assertTrue(music.get_visible())
        self.assertFalse(music.room.get_visible())
        width, height = self.size(music)
        self.assertEqual(width, height)
        self.assertEqual((music.anchor.get_tooltip_text(), music.anchor.get_accessible().get_name()),
                         ('Nada tocando', 'Nada tocando'))
        capture(self.dock, 'music-idle-dark')
        self.playing()
        self.assertEqual(music.get_allocated_height(), height)  # The same band.
        self.assertGreater(music.get_allocated_width(), width)
        self.assertEqual(music.anchor.get_accessible().get_name(), 'Maré de verão\nArara Sessions')

    def test_idle_media_panel_offers_the_stopped_players(self):
        music = self.music_dock()
        chrome, mute = self.stopped(), self.stopped('silent', usable=False)
        self.nothing(chrome, mute)
        music.anchor.clicked()
        self.addCleanup(lambda: music.pop and music.pop.destroy())
        self.settle_bar()
        buttons = music.choices.get_children()
        self.assertEqual([button.get_label() for button in buttons], ['Reproduzir em Chromium'])
        capture(music.pop, 'music-idle-panel')
        music.refresh()  # Nothing new: the same button keeps the focus.
        self.assertEqual(music.choices.get_children(), buttons)
        buttons[0].clicked()
        chrome.send.assert_called_once_with('PlayPause')
        self.assertEqual((music.pop, music.choices), (None, None))
        music.anchor.clicked()
        self.playing()  # What it was waiting for.
        self.assertEqual((music.pop, music.choices), (None, None))

    def test_idle_media_tile_can_be_turned_off(self):
        music = self.music_dock(media_idle=False)
        self.assertFalse(music.get_visible())
        self.playing()
        self.assertTrue(music.get_visible())
        self.nothing(self.stopped())
        self.assertFalse(music.get_visible())
        music.anchor.clicked()
        self.assertIsNone(music.pop)

    def test_media_buttons_take_the_room_of_the_text(self):
        music = self.music_dock(animations=False)
        self.playing()
        before = self.size(music), self.dock.bounds[2:]
        self.assertEqual((music.words.get_opacity(), music.over.get_opacity()), (1, 0))
        capture(self.dock, 'music-track-dark')
        music.point(None, crossing(), True)
        self.settle_bar()
        self.assertEqual((music.words.get_opacity(), music.over.get_opacity()), (0, 1))
        self.assertEqual((self.size(music), self.dock.bounds[2:]), before)
        row = music.over.get_center_widget()
        x, y = row.translate_coordinates(music.room, 0, 0)
        self.assertLessEqual(abs(2*x + row.get_allocated_width() - music.room.get_allocated_width()), 1)
        self.assertLessEqual(abs(2*y + row.get_allocated_height() - music.room.get_allocated_height()), 1)
        capture(self.dock, 'music-hover-dark')
        music.point(None, crossing(Gdk.NotifyType.INFERIOR), False)  # Onto one of the buttons.
        self.assertEqual(music.over.get_opacity(), 1)
        music.point(None, crossing(), False)
        self.assertEqual(music.over.get_opacity(), 0)
        first, second = music.buttons['Previous'], music.buttons['PlayPause']
        music.focus(first, None, True)
        self.assertEqual(music.over.get_opacity(), 1)
        music.focus(first, None, False)
        music.focus(second, None, True)
        self.assertEqual(music.over.get_opacity(), 1)
        music.focus(second, None, False)
        self.assertEqual(music.over.get_opacity(), 0)

    def test_media_first_touch_only_shows_the_buttons(self):
        music, player = self.music_dock(animations=False), self.playing()[1]
        btn, pointer = music.buttons['Next'], Gdk.Display.get_default().get_default_seat().get_pointer()

        def tap(time):
            for kind in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.BUTTON_RELEASE):
                event = Gdk.Event.new(kind)
                event.button.window, event.button.time = btn.get_event_window(), time
                event.button.button, event.button.x, event.button.y = 1, 5, 5
                event.set_device(pointer)
                Gtk.main_do_event(event)

        music.point(None, crossing(time=1000), True)  # The finger brings the pointer with it.
        tap(1000)
        player.send.assert_not_called()
        tap(1500)
        player.send.assert_called_once_with('Next')
        music.point(None, crossing(), False)

    def test_media_crossfade_ends_and_follows_the_pointer(self):
        music = self.music_dock(animations=True)
        self.playing()
        pointer = self.dock.get_display().get_default_seat().get_pointer()

        def warp(widget):
            x, y = widget.translate_coordinates(
                self.dock, widget.get_allocated_width()//2, widget.get_allocated_height()//2)
            left, top = self.dock.get_window().get_origin()[1:]
            pointer.warp(self.dock.get_screen(), left + x, top + y)

        away = lambda: pointer.warp(self.dock.get_screen(), 5, 600)
        self.addCleanup(away)
        away()
        warp(music.cover)
        self.until(lambda: music.over.get_opacity() == 1 and not music.swap.running)
        warp(music.buttons['Next'])
        self.until(lambda: music.pointed)
        self.assertEqual((music.swap.running, music.over.get_opacity()), (False, 1))
        away()
        self.until(lambda: music.over.get_opacity() == 0 and not music.swap.running)

    def test_media_cover_answers_the_middle_button(self):
        music = self.music_dock()
        _, player = self.playing()
        click = SimpleNamespace(button=2, x=5, y=5)
        self.assertTrue(music.middle(music.anchor, click))
        player.send.assert_called_once_with('PlayPause')
        self.assertFalse(music.middle(music.anchor, SimpleNamespace(button=2, x=-4, y=5)))
        self.assertFalse(music.middle(music.anchor, SimpleNamespace(button=1, x=5, y=5)))
        self.nothing()
        self.assertFalse(music.middle(music.anchor, click))
        music = self.music_dock(edge='left')
        _, player = self.playing()
        self.assertTrue(music.middle(music.anchor, click))
        player.send.assert_called_once_with('PlayPause')

    def test_media_tile_change_of_form_glides_the_bar(self):
        music = self.music_dock(animations=True)
        self.nothing()
        with patch.object(self.dock.shelf, 'glide', wraps=self.dock.shelf.glide) as glide:
            music.registry.players = {'demo': self.fake_player()}
            music.refresh()
            glide.assert_called_once()
            self.settle_bar()
            music.refresh()  # The same form: nothing moves.
            glide.assert_called_once()
            self.nothing()
            self.assertEqual(glide.call_count, 2)

    def test_media_pictures_light_and_side(self):
        for name, changes in (('light', dict(theme='neve')), ('side', dict(edge='left'))):
            music = self.music_dock(animations=False, **changes)
            self.nothing()
            capture(self.dock, 'music-idle-' + name)
            if name == 'side':
                self.assertEqual(music.get_allocated_width(), self.dock.metrics.get_allocated_width())
            self.playing()
            capture(self.dock, 'music-track-' + name)
            if music.room:
                music.point(None, crossing(), True)
                self.settle_bar()
                capture(self.dock, 'music-hover-' + name)

    def test_media_idle_row_follows_the_media_switch(self):
        self.dock.settings()
        panel = self.dock.panel
        self.addCleanup(panel.destroy)
        row = panel.fields['media_idle']
        self.assertTrue(row.get_active() and row.get_sensitive())
        panel.fields['media'].set_active(False)
        self.assertFalse(row.get_sensitive())
