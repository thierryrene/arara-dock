import os
import signal
import sys
import time
from pathlib import Path
import cairo
from .widgets import Gtk, Gdk, GLib, Music, Metrics, Network, styled, Panel
from .glass import surface, symbol, shadow, SHADOW
from .xstrut import Strut
from .apps import Apps, Wnck, initial_pins
from .entries import LauncherEntries
from .settings import Settings, monitor_id
from .core import Monitor, Traffic, Alert, load, save, resolve, reveal_hit, should_hide, overlaps, dock_width, \
    strut_values

GAP = 10  # between the bar and the edge of the work area
CLEARANCE = 6  # kept free between the bar and maximised windows, so they never touch it
ATTENTION_SECONDS = 3  # how long a window asking for attention brings a hidden dock back


def rect_tuple(rect):
    return rect.x, rect.y, rect.width, rect.height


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
        issues = []
        # saved is what goes to disk; prefs is saved plus the profile of the monitor in use.
        self.saved = load(self.path, issues)
        if self.saved['pins'] is None:
            self.saved['pins'] = initial_pins()
        self.usage_history, self.alerts = Monitor(), (Alert(95), Alert(90))
        self.traffic = None  # Created only while the network tile is enabled.
        self.entries = None  # The LauncherEntry subscription, while badges are enabled.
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
        self.visibility_timer = self.visibility_idle = self.layout_timer = None
        self.reread_timer = None
        # base holds each work area as it was before our own strut shrank it.
        self.strut = Strut(self.get_display().get_name())
        self.base, self.released = {}, float('-inf')
        self.signature = self.screen_signature()
        self.set_app_paintable(True)
        self.connect('draw', self.draw_shadow)
        self.build()
        self.wnck = self.apps.screen
        self.focus_handler = self.wnck.connect('active-window-changed', self.follow_active)
        self.followed, self.follow_handler = None, None
        self.follow_active()
        if issues:
            self.error('Algumas preferências não foram reconhecidas e voltaram ao padrão. '
                       'Uma cópia foi salva em settings.json.bak.')

    def follow_active(self, *_):
        """React to focus and fullscreen at once; the timer stays as the fallback."""
        self.unfollow()
        self.followed = self.wnck.get_active_window()
        if self.followed:
            self.follow_handler = self.followed.connect('state-changed', self.queue_visibility)
        self.queue_visibility()

    def unfollow(self):
        if self.followed and self.followed.handler_is_connected(self.follow_handler):
            self.followed.disconnect(self.follow_handler)
        self.followed = None

    def queue_visibility(self, *_):
        if self.visibility_timer is not None and self.visibility_idle is None:
            self.visibility_idle = GLib.idle_add(self.check_visibility)

    def check_visibility(self):
        self.visibility_idle = None
        self.visibility()
        return False

    def watch_visibility(self):
        if self.visibility_timer is not None:
            GLib.source_remove(self.visibility_timer)
            self.visibility_timer = None
        if self.prefs['hide'] != 'none':
            self.visibility_timer = GLib.timeout_add(180, self.visibility)
        elif self.prefs['fullscreen']:
            # Share the GLib heartbeat with Metrics; no pointer polling in this mode.
            self.visibility_timer = GLib.timeout_add_seconds(1, self.visibility)

    def save_traffic(self):
        if self.traffic:
            self.traffic.save()

    def closed(self, *_):
        self.save_traffic()
        for source in (self.visibility_timer, self.visibility_idle, self.layout_timer,
                       self.reread_timer):
            if source is not None:
                GLib.source_remove(source)
        self.visibility_timer = self.visibility_idle = self.layout_timer = None
        self.reread_timer = None
        if self.get_realized():
            self.release_strut()
        self.strut.close()
        if self.entries:
            self.entries.close()
        self.wnck.disconnect(self.focus_handler)
        self.unfollow()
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
        # Mutter takes a moment to give the space back after the strut is removed.
        if self.strut.values or time.monotonic() < self.released + 1:
            cached = self.base.get(rect_tuple(monitor.get_geometry()))
            if cached:
                return cached
        return monitor.get_workarea()

    def monitors(self):
        display = self.get_display()
        return [display.get_monitor(i) for i in range(display.get_n_monitors())]

    def reserve(self):
        """Keep maximised windows off the bar, only while it never hides."""
        if (self.layout_timer is not None or self.reread_timer is not None
                or not self.get_realized()):
            return
        values = None
        if self.prefs['hide'] == 'none':
            height = self.bounds[3]
            if height <= 1:  # Not allocated yet.
                return
            monitor, _ = monitor_id(self.get_display(), self.prefs['monitor'])
            values = strut_values(rect_tuple(self.workarea()),
                                  [rect_tuple(m.get_geometry()) for m in self.monitors()],
                                  self.prefs['edge'], height + GAP + CLEARANCE,
                                  monitor.get_scale_factor())
        if values is None:
            self.release_strut()
        elif values != self.strut.values:
            if not self.strut.values and time.monotonic() >= self.released + 1:
                self.base = {rect_tuple(m.get_geometry()): m.get_workarea()
                             for m in self.monitors()}
            self.get_display().sync()  # Our own X connection must see the window.
            self.strut.set(self.get_window().get_xid(), values)

    def release_strut(self):
        if self.strut.values:
            self.strut.set(self.get_window().get_xid(), None)
            self.released = time.monotonic()

    def screen_signature(self):
        """What changes the monitors themselves; a work area change alone does not."""
        return (self.get_screen().is_composited(), tuple(
            (rect_tuple(m.get_geometry()), m.get_scale_factor(), m.is_primary())
            for m in self.monitors()))

    def draw_shadow(self, window, cr):
        if self.margin:
            bar = self.shelf.get_allocation()
            shadow(cr, bar.x, bar.y, bar.width, bar.height, self.prefs['corners'])
        return False

    def reorder(self, pins):
        if self.panel:
            self.error('Feche as preferências antes de mudar os atalhos.')
            return
        try:
            save(self.path, dict(self.saved, pins=pins))
        except (OSError, ValueError) as exc:
            self.error(str(exc))
            return
        self.saved['pins'] = self.prefs['pins'] = pins
        self.apps.schedule(self.apps.screen, None)

    def reveal(self):
        self.grace = time.monotonic() + .8
        if self.hidden:
            self.hidden = False
            self.show()
            self.place(self, self.get_allocation())

    def signal_attention(self):
        """Show a hidden dock for a moment, unless it hides for a full screen window."""
        active = self.apps.screen.get_active_window()
        if not self.hidden or (self.prefs['fullscreen'] and active and active.is_fullscreen()):
            return
        self.reveal()
        self.grace = time.monotonic() + ATTENTION_SECONDS

    def visibility(self):
        mode = self.prefs['hide']
        if self.get_display().get_n_monitors() == 0:
            return True
        active = self.apps.screen.get_active_window()
        if mode == 'none' and (not active or not active.is_fullscreen()):
            if self.hidden:
                self.reveal()
            return True
        busy = self.panel or self.apps.dragging or self.apps.menu is not None or any(
            isinstance(w, Panel) and w.get_visible() for w in self.get_application().get_windows())
        x, y, w, h = self.bounds
        full = overlap = False
        if active and not active.is_minimized():
            overlap = self.covered_by(active)
            full = self.prefs['fullscreen'] and active.is_fullscreen() and overlap
        if mode == 'smart':
            overlap = self.any_window_over_dock()
        hover = False
        if mode != 'none' and (mode == 'auto' or overlap or self.hidden):
            pointer = self.get_display().get_default_seat().get_pointer()
            _, px, py = pointer.get_position()
            monitor, _ = monitor_id(self.get_display(), self.prefs['monitor'])
            screen, area = monitor.get_geometry(), self.workarea()
            # Also counts while shown, or a pointer resting on a panel would make it blink.
            hover = reveal_hit(self.prefs['edge'], (screen.x, screen.y, screen.width, screen.height),
                               (area.x, area.y, area.width, area.height), x, w, px, py)
            if not self.hidden:
                hover = hover or (x - 6 <= px <= x + w + 6 and y - 15 <= py <= y + h + 15)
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

    def covered_by(self, window):
        scale = self.get_scale_factor()
        return overlaps(self.bounds, tuple(int(n / scale) for n in window.get_geometry()))

    def any_window_over_dock(self):
        workspace = self.wnck.get_active_workspace()
        return any(win.get_window_type() in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG)
                   and not win.is_minimized() and win.get_pid() != os.getpid()
                   and (workspace is None or win.is_visible_on_workspace(workspace))
                   and self.covered_by(win) for win in self.wnck.get_windows())

    def monitors_changed(self, *_):
        signature = self.screen_signature()
        if signature != self.signature:  # Read the work areas again, without our strut.
            self.signature = signature
            self.release_strut()
            self.base, self.released = {}, float('-inf')
        # One change emits several signals: wait for them to settle.
        if self.layout_timer is not None:
            GLib.source_remove(self.layout_timer)
        self.layout_timer = GLib.timeout_add(300, self.layout_settled)

    def layout_settled(self):
        self.layout_timer = None
        if self.get_display().get_n_monitors():
            self.update_layout()
        return False

    def layout(self):
        """Effective preferences and what else the widgets were built for."""
        monitor, device = monitor_id(self.get_display(), self.saved['monitor'])
        return (resolve(self.saved, device, self.saved['monitor']),
                (device, monitor.get_workarea().width, monitor.get_scale_factor(),
                 self.get_screen().is_composited()))

    def update_layout(self):
        """Rebuild only if something visible differs; otherwise just reposition."""
        prefs, target = self.layout()
        changed = {k for k in prefs if k != 'profiles' and prefs[k] != self.prefs[k]}
        # Another edge or monitor must not inherit a work area read before other panels changed.
        if changed & {'edge', 'monitor'} and self.strut.values:
            self.release_strut()
            if self.reread_timer is None:
                self.reread_timer = GLib.timeout_add(1100, self.reread)
        if target != self.built or changed - {'pins'}:
            self.build()
            return
        self.prefs.update(prefs)
        if changed:  # New pins only need the launchers to be reconciled.
            self.apps.schedule(self.apps.screen, None)
        self.bounds = None
        self.place(self, self.get_allocation())

    def reread(self):
        """Mutter has given the strut's space back by now: read the work areas again."""
        self.reread_timer = None
        self.bounds = None
        self.place(self, self.get_allocation())
        return False

    def place(self, widget, rect):
        area = self.workarea()
        margin = self.margin
        # bounds is the visible bar; the window adds the shadow margin around it.
        width, height = max(1, rect.width - 2*margin), max(1, rect.height - 2*margin)
        x = area.x + (area.width - width) // 2
        y = area.y + GAP if self.prefs['edge'] == 'top' else area.y + area.height - height - GAP
        bounds = x, y, width, height
        if getattr(self, 'bounds', None) != bounds or not self.get_mapped():
            self.move(x - margin, y - margin)
        self.bounds = bounds
        self.input_shape_combine_region(  # Clicks on the shadow reach what is behind.
            cairo.Region(cairo.RectangleInt(margin, margin, width, height)))
        self.reserve()

    def build(self):
        if self.get_child():
            # Seen with GTK 3.24: the scrolled window lets go of the list without destroying it,
            # and a list left alive keeps answering every window and icon signal.
            self.apps.destroy()
            self.get_child().destroy()
        self.prefs, self.built = self.layout()
        shelf = styled(Shelf(self.workarea().width), 'shelf', self.prefs['theme'])
        if self.prefs['animations']:
            styled(shelf, 'motion')
        surface(shelf, self.prefs)
        self.shelf = shelf
        self.margin = SHADOW if self.get_screen().is_composited() else 0
        for side in ('start', 'end', 'top', 'bottom'):
            getattr(shelf, 'set_margin_' + side)(self.margin)
        self.bounds = None
        self.add(shelf)
        if self.prefs['badges']:
            self.entries = self.entries or LauncherEntries()
        elif self.entries:
            self.entries.close()
            self.entries = None
        self.apps = Apps(self.prefs, self.error, self.entries)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        scroll.set_propagate_natural_width(True)
        scroll.set_overlay_scrolling(True)
        scroll.add(self.apps)
        shelf.add(scroll)
        self.music = self.metrics = self.network = None
        if self.prefs['media']:
            try:
                self.music = Music(self.error, self.prefs['remote'], self.prefs['lyrics'])
                shelf.add(self.music)
            except GLib.Error:
                print('MPRIS indisponível nesta sessão.', file=sys.stderr)
        if self.prefs['metrics'] or self.prefs['network']:
            shelf.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        bits, every = self.prefs['netunit'] == 'bits', self.prefs['netscope'] == 'all'
        self.usage_history.every = every
        if self.prefs['metrics']:
            self.metrics = Metrics(self.usage_history, self.alerts if self.prefs['alerts'] else (),
                                   bits)
            shelf.add(self.metrics)
        if self.prefs['network']:
            self.traffic = self.traffic or Traffic(
                Path(GLib.get_user_data_dir()) / 'arara-dock' / 'traffic.json')
            self.traffic.count(every)
            self.network = Network(self.traffic, bits)
            shelf.add(self.network)
        else:
            self.save_traffic()  # Turned off: nothing of it keeps running.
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

    def do_shutdown(self):
        if self.dock:  # Quitting without closing the window still keeps the traffic.
            self.dock.save_traffic()
        Gtk.Application.do_shutdown(self)

    def stop(self):
        self.quit()
        return False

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
        for number in (signal.SIGTERM, signal.SIGHUP):  # End of session, `kill`.
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, number, self.stop)
        try:
            self.dock = Dock(self)
        except (OSError, ValueError) as exc:
            print('Verifique ~/.config/arara-dock/settings.json:', exc, file=sys.stderr)
            self.quit()
