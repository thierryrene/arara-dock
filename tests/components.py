"""GTK layout tests using a virtual screen, in-memory settings and no browser or player."""
import os
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

if os.getenv('ARARA_ISOLATED') != 'yes' or os.getenv('GSETTINGS_BACKEND') != 'memory':
    raise RuntimeError('Use ARARA_COMPONENTS=yes ./tests/check-ui.sh')

from araradock.dock import Dock, Gtk, Gdk, GLib, Shelf
from araradock.core import validate
from araradock.settings import monitor_id
from araradock.overview import Overview
from araradock.apps import desktop
from .render import capture, glass_preview


def settle(ms=100):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


class Components(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        css = Gtk.CssProvider()
        css.load_from_path('araradock/theme.css')
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        cls.icons = [key+'.desktop' for key in ('org.gnome.Nautilus', 'firefox',
                     'org.gnome.Terminal', 'org.strawberrymusicplayer.strawberry',
                     'org.gnome.Calculator', 'google-chrome') if desktop(key+'.desktop')]

    def setUp(self):
        self.prefs = validate(dict(pins=self.icons))
        mock = patch('araradock.dock.load', return_value=self.prefs)
        mock.start()
        self.addCleanup(mock.stop)
        players = patch('araradock.widgets.Players')
        players.start()
        self.addCleanup(players.stop)
        self.dock = Dock(None)
        self.addCleanup(self.dock.destroy)
        settle()

    def test_width(self):
        # Compare the same shelf with and without a secondary widget.
        bar = Shelf(850)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        scroll.set_propagate_natural_width(True)
        icons = Gtk.DrawingArea()
        icons.set_size_request(700, 40)
        scroll.add(icons)
        bar.add(scroll)
        extra = Gtk.DrawingArea()
        extra.set_size_request(360, 40)
        bar.add(extra)
        bar.show_all()
        self.assertEqual(bar.get_preferred_width()[1], 826)
        extra.hide()
        self.assertEqual(bar.get_preferred_width()[1], 700)
        bar.destroy()

    def test_preferences(self):
        self.dock.settings()
        settings = self.dock.panel
        self.assertFalse(settings.apply_btn.get_sensitive())
        for value in (4, 20, 28):
            settings.fields['corners'].set_active_id(str(value))
            self.assertEqual(self.dock.prefs['corners'], 12)
            self.assertTrue(settings.reset.get_sensitive())
            settle(40)
        settings.discard()
        self.assertEqual(settings.read('corners'), 12)
        self.assertFalse(settings.apply_btn.get_sensitive())
        settings.fields['theme'].set_active_id('oceano')
        settings.fields['edge'].set_active_id('bottom')
        settings.fields['size'].set_active_id('52')
        settle(250)
        capture(settings, 'settings')
        for page in ['behavior', 'widgets', 'apps']:
            settings.stack.set_visible_child_name(page)
            settle(220)
            capture(settings, page)
        settings.destroy()
        self.assertEqual(self.dock.prefs['theme'], 'noite')

    def test_monitor_drafts(self):
        _, key = monitor_id(self.dock.get_display(), 0)
        self.dock.prefs['profiles'] = {key: {'theme': 'oceano'}}
        self.dock.settings()
        panel = self.dock.panel
        monitor = panel.fields['monitor']
        monitor.set_active_id('0')
        self.assertEqual(panel.read('theme'), 'oceano')
        monitor.set_active_id('-1')
        self.assertFalse(panel.apply_btn.get_sensitive())
        panel.fields['corners'].set_active_id('28')
        monitor.set_active_id('0')
        self.assertEqual(panel.read('corners'), 12)
        panel.fields['corners'].set_active_id('4')
        monitor.set_active_id('-1')
        self.assertEqual(panel.read('corners'), 28)
        panel.fields['corners'].set_active_id('12')
        self.assertTrue(panel.apply_btn.get_sensitive())
        panel.discard()
        self.assertFalse(panel.apply_btn.get_sensitive())
        self.assertEqual(panel.profiles, {key: {'theme': 'oceano'}})
        panel.destroy()

    def test_search_and_discard(self):
        self.dock.settings()
        panel = self.dock.panel
        first = panel.pins[0]
        panel.move_pin(0, 0)
        panel.search.set_text(first)
        panel.pin_first(panel.search)
        self.assertEqual(panel.pins[-1], first)
        self.assertEqual(panel.pins.count(first), 1)
        panel.pin(first)
        self.assertEqual(panel.pins.count(first), 1)
        panel.discard()
        self.assertEqual(panel.pins, self.icons)
        self.assertFalse(panel.apply_btn.get_sensitive())
        panel.destroy()

    def test_selection(self):
        button = self.dock.apps.get_children()[0]
        button.display_name = 'Firefox · Simulação'
        view = Overview(self.dock.apps, button, True)
        self.addCleanup(view.destroy)
        titles = ['Projeto Arara', 'Agenda da semana', 'Sessão de música', 'Documentação',
                  'Planejamento', 'Painel de métricas']
        rows = [(i//3, i, name, i % 3 == 0, i == 2) for i, name in enumerate(titles)]
        view.render({'A':rows, 'B':rows})
        settle()
        capture(view, 'tabs')
        view.listing.select_row(view.listing.get_row_at_index(7))
        before = view.listing.get_selected_row().action
        view.render({'A':rows[1:], 'B':rows})
        settle()
        self.assertEqual(view.listing.get_selected_row().action, before)
        view.search.set_text('música')
        settle(250)
        self.assertEqual(view.count.get_text(), '2 de 11 guias')
        view.search.set_text('sem correspondência')
        settle(250)
        self.assertIsNone(view.listing.get_selected_row())
        self.assertTrue(view.empty.get_visible())

    def test_materials(self):
        for theme in ['noite', 'vidro']:
            dock = self.dock
            if theme == 'vidro':
                dock.prefs = dict(self.prefs, theme=theme, opacity=80, edge='bottom')
                dock.build()
            music = dock.music
            player = SimpleNamespace(name='Demo', status='Playing', changed=0,
                track=('Maré de verão','Arara Sessions','',192), allowed=lambda key:key!='Previous',
                sync_position=Mock(), can_seek=lambda:True, elapsed=lambda:54)
            music.registry.players = {'demo':player}
            music.refresh()
            settle(1750)
            glass_preview(dock, 'vidro.png' if theme=='vidro' else 'arara.png')
            if theme == 'noite':
                capture(dock, 'dock')
                music.expand()
                settle()
                capture(music.pop, 'player')
                music.pop.destroy()
                dock.metrics.expand()
                settle(1200)
                pop = dock.metrics.usage.get_toplevel()
                capture(pop, 'monitor')
                pop.destroy()
