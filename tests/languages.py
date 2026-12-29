"""Component tests of the interface in each language: what it says and whether it fits."""
import os
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from string import Formatter
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from araradock import i18n
from araradock.dock import Gtk
from araradock.overview import Overview
from araradock.registry import KEYS
from araradock.trashbin import Trash
from araradock.workspaces import Workspaces
from tools import catalog
from .render import capture

PAGES = ('look', 'behavior', 'widgets', 'apps')
# How some of the strings look in the two languages, found by where they are.
SAMPLE = {
    'pt_BR': dict(config='Preferências do Arara', network='Rede', trash='Lixeira: 3 itens',
                  battery='Bateria: 57% · descarregando', clock='sáb 26/12', letters=['H', 'S', 'M'],
                  theme='Noite', hide='Nunca', apply='Aplicar', count='1 de 6 janelas',
                  pages=['Aparência', 'Interação', 'Widgets', 'Aplicativos']),
    'en': dict(config='Arara preferences', network='Network', trash='Trash: 3 items',
               battery='Battery: 57% · discharging', clock='Sat 26 Dec', letters=['T', 'W', 'M'],
               theme='Night', hide='Never', apply='Apply', count='1 of 6 windows',
               pages=['Appearance', 'Behavior', 'Widgets', 'Applications']),
}


def everything(widget):
    """The widget and all inside it, shown or not."""
    yield widget
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            yield from everything(child)


def texts(root):
    """Each line that the widgets show, offer as a tooltip or tell a screen reader."""
    found = set()
    for widget in everything(root):
        speaker = widget.get_accessible()
        said = [widget.get_tooltip_text(), speaker.get_name(), speaker.get_description()]
        if isinstance(widget, (Gtk.Window, Gtk.HeaderBar)):
            said.append(widget.get_title())
        for read in ('get_text', 'get_label', 'get_placeholder_text'):
            said.append(getattr(widget, read, str)())
        if isinstance(widget, Gtk.ComboBoxText):
            said += [row[0] for row in widget.get_model()]
        for text in filter(None, said):
            found.update([text], text.splitlines(), text.split(' · '))
    return found


def left_in_portuguese():
    """A pattern of every source string that reads otherwise in English."""
    path = catalog.PACKAGE / 'locale/en/LC_MESSAGES/arara-dock.po'
    patterns = []
    for one, entry in catalog.parse(path.read_text(encoding='utf8')).items():
        for source, text in zip((one, entry.plural), entry.texts):
            parts = list(Formatter().parse(source or ''))
            # Without a word of its own, as a date or the sign of decimals, it may be anything.
            if source != text and re.search(r'[^\W\d_]', ''.join(part[0] for part in parts)):
                patterns.append(''.join(
                    re.escape(words) + ('' if field is None else r'\d+' if field in ('count', 'number')
                                        else '.+') for words, field, _, _ in parts))
    return re.compile('|'.join(patterns))


def cell(combo):
    """The part of a drop-down list that shows the choice; GTK keeps it as an internal child."""
    found = []

    def look(widget):
        if isinstance(widget, Gtk.CellView):
            found.append(widget)
        elif isinstance(widget, Gtk.Container):
            widget.forall(look)
    combo.forall(look)
    return found[0]


class Languages:
    """Mixed into Components, which provides the dock and the helpers."""
    def speaking(self, language, **changes):
        """The dock in that language with every widget on and something in each of them."""
        dock, screen, trash = self.dock, Mock(), Mock(spec=Trash)
        self.addCleanup(i18n.use, 'pt_BR')
        screen.get_workspaces.return_value = [
            Mock(**{'get_name.return_value': str(n), 'get_number.return_value': n})
            for n in range(4)]
        screen.get_active_workspace.return_value = screen.get_workspaces()[0]
        trash.count.return_value = 3
        trash.watched.return_value.monitor_directory.side_effect = lambda *_: Mock()
        with patch('araradock.workspaces.Workspaces',
                   lambda **options: Workspaces(screen, **options)), \
                patch('araradock.trashbin.Trash.of_user', return_value=trash), \
                patch('araradock.batterytile.battery', return_value=(57, 'Discharging')):
            self.switch(True, language=language, pins=self.icons[:5], **changes)
            self.until(lambda: dock.widgets['battery'].get_visible()
                       and dock.widgets['trash'].count == 3)
        clock = dock.widgets['clock']
        clock.now = lambda: datetime(2026, 12, 26, 20, 58)
        clock.tick()
        dock.music.registry.players = {'demo': self.fake_player()}
        dock.music.refresh()
        self.settled()
        self.assertEqual({key for key, w in dock.widgets.items() if w.get_visible()}, set(KEYS))
        return dock

    def panels(self):
        """Every panel of the bar, one after the other, each open and with its contents."""
        dock = self.dock
        apps, widgets = dock.apps, dock.widgets
        folder = widgets['stacks'].get_children()[-1]
        dock.music.lyrics, dock.music.fetch_lyrics = True, Mock()
        dock.music.player.song = lambda: ('', '', '', 0)  # Nothing to look up: "not found".
        for name, show, find in (
                ('player', widgets['media'].expand, lambda: widgets['media'].pop),
                ('monitor', widgets['metrics'].expand, lambda: widgets['metrics'].pop),
                ('network', widgets['network'].expand, lambda: widgets['network'].pop),
                ('folder', folder.expand, lambda: folder.pop),
                ('clipboard', widgets['clipboard'].expand, lambda: widgets['clipboard'].pop),
                ('trash', widgets['trash'].menu, lambda: widgets['trash'].pop)):
            show()
            yield name, find()
            find().destroy()
        with patch.object(apps, 'live', return_value=self.fake_windows(6)), \
                patch('araradock.preview.Camera.capture', side_effect=self.thumbnail):
            view = Overview(apps, apps.launchers()[0], False)
            view.search.set_text('documento 2')
            self.until(lambda: len([c for c in view.cards if c.get_visible()]) == 1)
            yield 'previews', view
            view.destroy()

    def picture(self, window, name):
        """A capture without the colours of a transition half way through."""
        if os.environ.get('ARARA_PREVIEW'):
            start = time.monotonic()
            self.until(lambda: time.monotonic() - start > .5)
        window.check_resize()  # The capture needs all of it allocated.
        capture(window, name)

    def assertReadable(self, root, name):
        """No text on the screen is cut, and none lacks the room it asks for."""
        for widget in everything(root):
            if isinstance(widget, Gtk.Label) and widget.get_mapped() and widget.get_text():
                self.assertFalse(widget.get_layout().is_ellipsized(), (name, widget.get_text()))
                self.assertLessEqual(widget.get_layout().get_pixel_size()[0],
                                     widget.get_allocated_width(), (name, widget.get_text()))
            elif isinstance(widget, Gtk.ComboBoxText) and widget.get_mapped():
                view = cell(widget)
                for option in [row[0] for row in widget.get_model()]:  # Whichever is chosen.
                    self.assertLessEqual(view.create_pango_layout(option).get_pixel_size()[0],
                                         view.get_allocated_width(), (name, option))

    def test_dock_and_panels_in_both_languages(self):
        source = left_in_portuguese()
        for language, sample in SAMPLE.items():
            with self.subTest(language=language):
                dock = self.speaking(language)
                widgets, config = dock.widgets, dock.shelf.get_children()[-1]
                self.assertEqual(config.get_tooltip_text(), sample['config'])
                self.assertEqual(config.get_accessible().get_name(), sample['config'])
                self.assertEqual(widgets['network'].get_accessible().get_name(), sample['network'])
                self.assertEqual(widgets['trash'].get_tooltip_text(), sample['trash'])
                self.assertEqual(widgets['battery'].get_tooltip_text(), sample['battery'])
                self.assertEqual(widgets['clock'].date.get_text(), sample['clock'])
                said = texts(dock)
                self.assertLessEqual(set(sample['letters']), said)
                self.assertReadable(dock.tray, 'bar')
                self.picture(dock, 'bar-' + language)
                for name, panel in self.panels():
                    self.until(panel.get_mapped)
                    if name == 'previews':
                        self.assertEqual(panel.count.get_text(), sample['count'])
                    said |= texts(panel)
                    self.settled()
                    self.picture(panel, '%s-%s' % (name, language))
                left = {text for text in said if source.fullmatch(text)}
                if language == 'en':
                    self.assertEqual(left, set())
                else:  # The same search does find them where they belong.
                    self.assertGreater(len(left), 60)

    def test_preferences_in_both_languages(self):
        source, sizes = left_in_portuguese(), {}
        for language, sample in SAMPLE.items():
            with self.subTest(language=language):
                dock = self.speaking(language)
                dock.settings()
                panel = dock.panel
                self.until(panel.get_mapped)
                self.assertEqual([panel.stack.child_get_property(child, 'title')
                                  for child in panel.stack.get_children()], sample['pages'])
                self.assertEqual(panel.apply_btn.get_label(), sample['apply'])
                for key in ('theme', 'hide'):
                    self.assertEqual(panel.fields[key].get_active_text(), sample[key])
                # Each language is offered by its own name, so that anyone can find the way back.
                self.assertEqual([row[0] for row in panel.fields['language'].get_model()][1:],
                                 ['Português (Brasil)', 'English'])
                left = {text for text in texts(panel) if source.fullmatch(text)}
                if language == 'en':
                    self.assertEqual(left, set())
                else:
                    self.assertGreater(len(left), 90)
                panel.stack.set_transition_type(Gtk.StackTransitionType.NONE)
                for page in PAGES:
                    panel.stack.set_visible_child_name(page)
                    child = panel.stack.get_visible_child()
                    self.until(lambda: child.get_mapped() and child.get_allocated_height() > 100)
                    if page != 'apps':  # Names of applications may be cut there.
                        self.assertReadable(child, page)
                    self.picture(panel, 'preferences-%s-%s' % (page, language))
                    if isinstance(child, Gtk.ScrolledWindow):
                        place = child.get_vadjustment()
                        place.set_value(place.get_upper())
                        self.picture(panel, 'preferences-%s-end-%s' % (page, language))
                sizes[language] = panel.get_size()
                panel.destroy()
        self.assertEqual(sizes['en'], sizes['pt_BR'])

    def test_dates_fit_in_both_languages(self):
        for language in SAMPLE:
            for edge in ('top', 'left'):
                dock = self.speaking(language, edge=edge)
                clock, before = dock.widgets['clock'], dock.bounds
                for day in range(0, 365, 16):  # Every weekday and every month.
                    clock.now = lambda: datetime(2026, 1, 1) + timedelta(days=day)
                    clock.tick()
                    dock.shelf.check_resize()
                    self.settled()
                    self.assertEqual(dock.bounds, before, clock.date.get_text())
                self.assertReadable(dock.tray, edge)

    def test_language_changes_with_the_preferences(self):
        dock = self.dock
        self.addCleanup(i18n.use, 'pt_BR')
        self.assertEqual(i18n.language, 'pt_BR')  # That of the session, pinned by check-ui.sh.

        def choose(value):
            dock.settings()
            dock.panel.fields['language'].set_active_id(value)
            self.assertTrue(dock.panel.apply_btn.get_sensitive())
            with patch('araradock.settings.save') as save:
                dock.panel.apply()
            self.assertEqual(save.call_args[0][1]['language'], value)
            self.assertIsNone(dock.panel)
            return dock.shelf.get_children()[-1].get_tooltip_text()

        self.assertEqual(choose('en'), 'Arara preferences')
        # Messages speak it as well, down to the button that closes them.
        dock.error(i18n.tr('Atalhos inválidos'))
        dialog = next(w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.MessageDialog))
        self.addCleanup(dialog.destroy)
        self.assertLessEqual({'Invalid launchers', 'Close'}, texts(dialog))
        self.assertEqual(choose('pt_BR'), 'Preferências do Arara')
        dock.saved = dict(dock.saved, language='en')
        dock.update_layout()
        with patch('araradock.i18n.session', return_value='pt_BR'):
            self.assertEqual(choose('auto'), 'Preferências do Arara')

    def test_a_damaged_catalog_keeps_the_bar(self):
        dock = self.dock
        self.addCleanup(i18n.use, 'pt_BR')
        with TemporaryDirectory() as folder, patch.object(i18n, 'FOLDER', Path(folder)):
            path = Path(folder, 'en/LC_MESSAGES/arara-dock.mo')
            path.parent.mkdir(parents=True)
            path.write_bytes((catalog.PACKAGE / 'locale/en/LC_MESSAGES/arara-dock.mo')
                             .read_bytes()[:2000])
            dock.settings()
            dock.panel.fields['language'].set_active_id('en')
            with patch('araradock.settings.save'):
                dock.panel.apply()
        self.assertIsNone(dock.panel)
        self.assertEqual(dock.saved['language'], 'en')  # Kept, for when the file is repaired.
        self.assertEqual(dock.shelf.get_children()[-1].get_tooltip_text(), 'Preferências do Arara')
