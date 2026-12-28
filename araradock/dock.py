import sys
import time
from pathlib import Path
from .widgets import Gtk, Gdk, GLib, Music, Metrics, styled, Panel
from .glass import surface, symbol
from .apps import Apps, initial_pins
from .settings import Settings, monitor_id
from .core import load, save, should_hide, overlaps, dock_width


class Shelf(Gtk.Box):
    """Constrain the whole bar; only its launcher scroller can shrink."""
    def __init__(self, available):
        super().__init__(spacing=6)
        self.available = available

    def do_get_preferred_width(self):
        minimum, natural = Gtk.Box.do_get_preferred_width(self)
        return minimum, max(minimum, min(natural, dock_width(self.available)))


class Dock(Gtk.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application, title='Arara Dock', decorated=False, resizable=False)
        self.path = Path(GLib.get_user_config_dir()) / 'arara-dock' / 'settings.json'
        self.prefs = load(self.path)
        if self.prefs['pins'] is None:
            self.prefs['pins'] = initial_pins()
        self.panel = None
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_keep_above(True)
        self.stick()
        styled(self, 'arara')
        screen = self.get_screen()
        if screen.get_rgba_visual():
            self.set_visual(screen.get_rgba_visual())
        self.monitor_change = screen.connect('monitors-changed', self.monitors_changed)
        self.connect('destroy', self.closed)
        self.connect('size-allocate', self.place)
        self.connect('map', lambda *_: self.place(self, self.get_allocation()))
        self.hidden = False
        self.visibility_timer = None
        self.build()

    def watch_visibility(self):
        if self.visibility_timer is not None:
            GLib.source_remove(self.visibility_timer)
            self.visibility_timer = None
        if self.prefs['hide'] != 'none':
            self.visibility_timer = GLib.timeout_add(180, self.visibility)
        elif self.prefs['fullscreen']:
            # Share the GLib heartbeat with Metrics; no pointer polling in this mode.
            self.visibility_timer = GLib.timeout_add_seconds(1, self.visibility)

    def closed(self, *_):
        if self.visibility_timer is not None:
            GLib.source_remove(self.visibility_timer)
        self.get_screen().disconnect(self.monitor_change)
        if self.panel:
            self.panel.destroy()

    def error(self, message):
        dialog = Gtk.MessageDialog(transient_for=self.panel or self, modal=True,
                                   message_type=Gtk.MessageType.WARNING,
                                   buttons=Gtk.ButtonsType.CLOSE, text=message)
        dialog.connect('response', lambda w, _: w.destroy())
        dialog.show()

    def settings(self, *_):
        self.reveal()
        if not self.panel:
            self.panel = Settings(self)
            self.panel.connect('destroy', lambda *_: setattr(self, 'panel', None))
            self.panel.show_all()
        self.panel.present()

    def workarea(self):
        monitor, _ = monitor_id(self.get_display(), self.prefs['monitor'])
        return monitor.get_workarea()

    def reorder(self, pins):
        if self.panel:
            self.error('Feche as preferências antes de arrastar.')
            return
        try:
            save(self.path, dict(self.prefs, pins=pins))
        except (OSError, ValueError) as exc:
            self.error(str(exc))
            return
        self.prefs['pins'] = pins
        self.apps.schedule(self.apps.screen, None)

    def reveal(self):
        self.grace = time.monotonic() + .8
        if self.hidden:
            self.hidden = False
            self.show()
            self.place(self, self.get_allocation())

    def visibility(self):
        mode = self.prefs['hide']
        if self.get_display().get_n_monitors() == 0:
            return True
        active = self.apps.screen.get_active_window()
        if mode == 'none' and (not active or not active.is_fullscreen()):
            if self.hidden:
                self.reveal()
            return True
        busy = self.panel or self.apps.dragging or any(isinstance(w, Panel)
                    and w.get_visible() for w in self.get_application().get_windows())
        x, y, w, h = self.bounds
        full = overlap = False
        if active and not active.is_minimized():
            scale = self.get_scale_factor()
            geo = tuple(int(n / scale) for n in active.get_geometry())
            overlap = overlaps((x, y, w, h), geo)
            full = self.prefs['fullscreen'] and active.is_fullscreen() and overlap
        hover = False
        if mode != 'none' and (mode == 'auto' or overlap or self.hidden):
            pointer = self.get_display().get_default_seat().get_pointer()
            _, px, py = pointer.get_position()
            if self.hidden:
                area = self.workarea()
                edge = area.y if self.prefs['edge'] == 'top' else area.y + area.height - 1
                hover = x <= px <= x + w and abs(py - edge) <= 6
            else:
                hover = x - 6 <= px <= x + w + 6 and y - 15 <= py <= y + h + 15
                if hover:
                    self.grace = time.monotonic() + .45
        hide = should_hide(mode, full, overlap, hover or time.monotonic() < self.grace, busy)
        if hide and not self.hidden:
            self.hidden = True
            self.apps.cancel_hover()
            self.apps.zoom(None)
            self.hide()
        elif not hide and self.hidden:
            self.reveal()
        return True

    def monitors_changed(self, *_):
        if self.get_display().get_n_monitors():
            self.build()

    def place(self, widget, rect):
        area = self.workarea()
        x = area.x + (area.width - rect.width) // 2
        y = area.y + 10 if self.prefs['edge'] == 'top' else area.y + area.height - rect.height - 10
        bounds = x, y, rect.width, rect.height
        if getattr(self, 'bounds', None) != bounds or not self.get_mapped():
            self.move(x, y)
        self.bounds = bounds

    def build(self):
        if self.get_child():
            self.get_child().destroy()
        shelf = styled(Shelf(self.workarea().width), 'shelf', self.prefs['theme'])
        if self.prefs['animations']:
            styled(shelf, 'motion')
        surface(shelf, self.prefs)
        self.shelf = shelf
        self.add(shelf)
        self.apps = Apps(self.prefs, self.error)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        scroll.set_propagate_natural_width(True)
        scroll.set_overlay_scrolling(True)
        scroll.add(self.apps)
        shelf.add(scroll)
        self.music = self.metrics = None
        if self.prefs['media']:
            try:
                self.music = Music(self.error, self.prefs['remote'])
                shelf.add(self.music)
            except GLib.Error:
                print('MPRIS indisponível nesta sessão.', file=sys.stderr)
        if self.prefs['metrics']:
            shelf.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
            self.metrics = Metrics(self.prefs['alerts'])
            shelf.add(self.metrics)
        shelf.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        config = styled(Gtk.Button(tooltip_text='Preferências do Arara'), 'config')
        config.get_accessible().set_name('Preferências do Arara')
        glyph = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
        glyph.set_size_request(38, 38)
        glyph.connect('draw', symbol)
        config.add(glyph)
        config.connect('clicked', self.settings)
        shelf.add(config)
        self.hidden = False
        self.grace = time.monotonic() + 1
        self.show_all()
        self.watch_visibility()
        self.place(self, self.get_allocation())


class Application(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='io.github.thierryrene.AraraDock')
        self.dock = None

    def do_activate(self):
        if self.dock:
            self.dock.settings()
            return
        if not Gdk.Display.get_default().__class__.__name__.startswith('X11'):
            print('Arara Dock requer uma sessão X11.', file=sys.stderr)
            self.quit()
            return
        css = Gtk.CssProvider()
        css.load_from_path(str(Path(__file__).with_name('theme.css')))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        try:
            self.dock = Dock(self)
        except (OSError, ValueError) as exc:
            print('Verifique ~/.config/arara-dock/settings.json:', exc, file=sys.stderr)
            self.quit()
