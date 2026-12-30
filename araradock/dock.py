import os
import signal
import sys
import time
from pathlib import Path
import cairo
from .widgets import Gtk, Gdk, GLib, Pango, styled, warning, Panel, PANEL_GAP
from .afterimage import linger
from .bar import Strip, populate, rule
from .edges import leading, placed, upright
from .motion import ARRIVE, LEAVE, TRAVEL, Tween
from .shelf import Column, Shelf
from .glass import bodiless, controls, surface, shadow, SHADOW
from .icons import IconButton
from .xstrut import Strut
from .appearance import Appearance, dress
from .apps import Apps, Wnck, initial_pins
from .entries import LauncherEntries
from .clipboard import service as clipboard_service
from .settings import Settings, monitor_id
from .tips import Tips
from .memory import release_soon
from .placement import Watch, dodged, on_monitor
from .i18n import tr, use
from .core import Monitor, Alert, load, save, resolve, reveal_hit, should_hide, overlaps, strut_values

GAP = 10  # between the bar and the edge of the work area
SINK = 14  # how far towards that edge the bar goes while it hides
FEWEST = 3  # launchers in sight however many widgets there are
CLEARANCE = 6  # kept free between the bar and maximised windows, so they never touch it
ATTENTION_SECONDS = 3  # how long a window asking for attention brings a hidden dock back
MAX_MESSAGE = 600  # characters of an error; its button must stay on the screen


def rect_tuple(rect):
    return rect.x, rect.y, rect.width, rect.height


class Dock(Gtk.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application, title='Arara Dock', decorated=False, resizable=False)
        self.path = Path(GLib.get_user_config_dir()) / 'arara-dock' / 'settings.json'
        issues = []
        # saved is what goes to disk; prefs is saved plus the profile of the monitor in use.
        self.saved = load(self.path, issues)
        use(self.saved['language'])
        if self.saved['pins'] is None:
            self.saved['pins'] = initial_pins()
        self.usage_history, self.alerts = Monitor(), (Alert(95), Alert(90))
        self.traffic = None  # Created only while the network tile is enabled.
        self.entries = None  # The LauncherEntry subscription, while badges are enabled.
        self.clipboard = None  # Only while its tile is on; it outlives rebuilds to keep the history.
        self.tips = Tips(self)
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
        self.sink = 0  # how far it goes on its way out
        self.presence = Tween(self, self.slide, lambda: self.margin and self.prefs['animations'], 1)
        self.visibility_timer = self.visibility_idle = self.layout_timer = None
        self.reread_timer = None
        self.watch = None  # Window signals, only in the dodge mode.
        # base holds each work area as it was before our own strut shrank it.
        self.strut = Strut(self.get_display().get_name())
        self.base, self.released = {}, float('-inf')
        self.signature = self.screen_signature()
        self.set_app_paintable(True)
        self.connect('draw', self.draw_shadow)
        self.first_frame = self.connect('draw', self.started)
        self.themes = Appearance(self.path.parent / 'themes', self.appearance_changed)
        self.desktop = self.get_settings()
        self.calmer = self.desktop.connect('notify::gtk-enable-animations',
                                           lambda *_: self.appearance_changed())
        self.build()
        self.wnck = self.apps.screen
        self.focus_handler = self.wnck.connect('active-window-changed', self.follow_active)
        self.followed, self.follow_handler = None, None
        self.follow_active()
        if issues:
            self.error(tr('Algumas preferências não foram reconhecidas e voltaram ao padrão. '
                          'Uma cópia foi salva em settings.json.bak.'))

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
        watching = self.visibility_timer is not None or self.watch is not None
        if watching and self.visibility_idle is None:
            self.visibility_idle = GLib.idle_add(self.check_visibility)

    def check_visibility(self):
        self.visibility_idle = None
        self.visibility()
        return False

    def watch_visibility(self):
        if self.visibility_timer is not None:
            GLib.source_remove(self.visibility_timer)
            self.visibility_timer = None
        self.unwatch()
        if self.prefs['hide'] == 'dodge':
            # Signals say when something covers the dock; visibility() polls only while it does.
            self.watch = Watch(self.apps.screen, self.queue_visibility, os.getpid())
            self.queue_visibility()
        elif self.prefs['hide'] != 'none':
            self.visibility_timer = GLib.timeout_add(180, self.visibility)
        elif self.prefs['fullscreen']:
            # Share the GLib heartbeat with Metrics; no pointer polling in this mode.
            self.visibility_timer = GLib.timeout_add_seconds(1, self.visibility)

    def unwatch(self):
        if self.watch:
            self.watch.stop()
            self.watch = None

    def poll_visibility(self, needed):
        """The pointer has no signal: follow it only while a window covers the dock.

        That is 5.5 wake-ups a second for as long as a maximised window is open, 0.2 to 0.4% of a
        core and the same as the smart mode. A strip along the edge that reports the pointer
        would need none, but it would take the clicks meant for the top of that window, and
        it would miss a pointer that goes past it into the panel of the desktop.
        """
        if needed and self.visibility_timer is None:
            self.visibility_timer = GLib.timeout_add(180, self.visibility)
        elif not needed and self.visibility_timer is not None:
            GLib.source_remove(self.visibility_timer)
            self.visibility_timer = None

    def save_traffic(self):
        if self.traffic:
            self.traffic.save()

    def closed(self, *_):
        self.save_traffic()
        self.clipboard = clipboard_service(self.clipboard, False)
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
        self.tips.close()
        self.themes.close()
        self.desktop.disconnect(self.calmer)
        self.wnck.disconnect(self.focus_handler)
        self.unfollow()
        self.unwatch()
        self.get_screen().disconnect(self.monitor_change)
        if self.panel:
            self.panel.destroy()
        self.apps.destroy()  # As in build().
        self.tray.destroy()

    def error(self, message):
        # What other programs and file names put in it need not be short or even valid text.
        if len(message) > MAX_MESSAGE:
            message = message[:MAX_MESSAGE - 1] + '…'
        message = message.encode('utf8', 'replace').decode('utf8')
        dialog = warning(self.panel or self, message)
        # Not one of GTK's own buttons, which speak the language of the session.
        dialog.add_button(tr('Fechar'), Gtk.ResponseType.CLOSE)
        for label in dialog.get_message_area().get_children():
            label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)  # An address has no spaces.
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
        return self.free_area(monitor_id(self.get_display(), self.prefs['monitor'])[0])

    def free_area(self, monitor):
        # Mutter takes a moment to give the space back after the strut is removed.
        if self.strut.values or time.monotonic() < self.released + 1:
            cached = self.base.get(rect_tuple(monitor.get_geometry()))
            if cached:
                return cached
        return monitor.get_workarea()

    def beside_width(self):
        """Width of the work area that a panel can use without covering the bar."""
        taken = self.bounds[2] + GAP + PANEL_GAP if upright(self.prefs['edge']) else 0
        return self.workarea().width - taken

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
            depth = self.bounds[2 if upright(self.prefs['edge']) else 3]
            if depth <= 1:  # Not allocated yet.
                return
            monitor, _ = monitor_id(self.get_display(), self.prefs['monitor'])
            values = strut_values(rect_tuple(self.workarea()),
                                  [rect_tuple(m.get_geometry()) for m in self.monitors()],
                                  self.prefs['edge'], depth + GAP + CLEARANCE,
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

    def started(self, *_):
        """The first frame is being drawn: what loading the icons and the theme left can go."""
        self.disconnect(self.first_frame)
        release_soon()
        return False

    def draw_shadow(self, window, cr):
        if self.margin and not bodiless(self.prefs['look'].theme, True):
            bar, body = self.shelf.get_allocation(), self.shelf.body()
            shadow(cr, bar.x + body[0], bar.y + body[1], *body[2:], self.prefs['corners'])
        return False

    def keep(self, **changes):
        """Save what was changed on the bar itself; False if it has to stay as it was."""
        if self.panel:
            self.error(tr('Feche as preferências antes de mudar os atalhos.'))
            return False
        try:
            save(self.path, dict(self.saved, **changes))
        except (OSError, ValueError) as exc:
            self.error(str(exc))
            return False
        self.saved.update(changes)
        self.prefs.update(changes)
        return True

    def reorder(self, pins):
        if self.keep(pins=pins):
            self.apps.schedule(self.apps.screen, None)

    def pin_folders(self, paths):
        """Folders dropped among the launchers; refused while the folders are off."""
        stacks = self.widgets.get('stacks')
        return bool(stacks and stacks.pin(paths))

    def reveal(self):
        self.grace = time.monotonic() + .8
        if self.hidden:
            self.hidden = False
            self.show()
            self.bounds = None  # Its place and what takes clicks have to be told again.
            self.place(self, self.get_allocation())
            self.presence.to(1, ARRIVE)
            self.apps.bouncer.resume()

    def signal_attention(self):
        """Show a hidden dock for a moment, unless it hides for a full screen window."""
        if not self.hidden or self.under_full_screen():
            return
        self.reveal()
        self.grace = time.monotonic() + ATTENTION_SECONDS

    def under_full_screen(self):
        """A film on another monitor must not keep this dock from announcing a request."""
        def covers(window):
            return window.is_fullscreen() and self.covered_by(window)

        if self.prefs['hide'] == 'dodge':  # Dodges any of them, focused or not.
            return self.any_window_over_dock(covers)
        active = self.apps.screen.get_active_window()
        return bool(self.prefs['fullscreen'] and active and covers(active))

    def visibility(self):
        mode = self.prefs['hide']
        if self.get_display().get_n_monitors() == 0:
            return True
        active = self.apps.screen.get_active_window()
        if mode == 'none' and (not active or not active.is_fullscreen()):
            if self.hidden:
                self.reveal()
            return True
        stacks = self.widgets.get('stacks')
        dragging = self.apps.dragging or bool(stacks and stacks.dragging)
        busy = self.panel or dragging or self.apps.menu is not None or any(
            isinstance(w, Panel) and w.get_visible() for w in self.get_application().get_windows())
        x, y, w, h = self.bounds
        full = overlap = False
        if active and not active.is_minimized():
            overlap = self.covered_by(active)
            full = self.prefs['fullscreen'] and active.is_fullscreen() and overlap
        if mode == 'smart':
            overlap = self.any_window_over_dock()
        elif mode == 'dodge':
            overlap = self.any_window_over_dock(self.dodges)
        hover = False
        if mode != 'none' and (mode == 'auto' or overlap or self.hidden):
            pointer = self.get_display().get_default_seat().get_pointer()
            _, px, py = pointer.get_position()
            monitor, _ = monitor_id(self.get_display(), self.prefs['monitor'])
            screen, area = monitor.get_geometry(), self.workarea()
            column = upright(self.prefs['edge'])
            start, length = (y, h) if column else (x, w)
            # Also counts while shown, or a pointer resting on a panel would make it blink.
            hover = reveal_hit(self.prefs['edge'], (screen.x, screen.y, screen.width, screen.height),
                               (area.x, area.y, area.width, area.height), start, length, px, py)
            if not self.hidden:
                # Further out across the bar, where the gap to the edge of the screen is.
                beyond, above = (15, 6) if column else (6, 15)
                hover = hover or (x - beyond <= px <= x + w + beyond
                                  and y - above <= py <= y + h + above)
                if hover:
                    self.grace = time.monotonic() + .45
        hide = should_hide(mode, full, overlap, hover or time.monotonic() < self.grace, busy)
        if hide and not self.hidden:
            self.hidden = True
            self.apps.cancel_hover()
            self.apps.zoom(None)
            self.apps.bouncer.clear()
            self.input_shape_combine_region(cairo.Region())
            self.sink = SINK
            self.presence.to(0, LEAVE, self.hide)
        elif not hide and self.hidden:
            self.reveal()
        if mode == 'dodge':
            self.poll_visibility(overlap or full or self.hidden)
        return True

    def window_rect(self, window):
        scale = self.get_scale_factor()  # Wnck reports device pixels.
        return tuple(int(n / scale) for n in window.get_geometry())

    def covered_by(self, window):
        return overlaps(self.bounds, self.window_rect(window))

    def dodges(self, window):
        return dodged(self.window_rect(window), window.is_maximized(), window.is_fullscreen(),
                      window.is_minimized(), self.bounds)

    def on_this_monitor(self, window):
        if not self.get_display().get_n_monitors():
            return True
        here, _ = monitor_id(self.get_display(), self.prefs['monitor'])
        return on_monitor(self.window_rect(window),
                          [rect_tuple(m.get_geometry()) for m in self.monitors()],
                          rect_tuple(here.get_geometry()))

    def any_window_over_dock(self, covers=None):
        covers = covers or self.covered_by
        workspace = self.wnck.get_active_workspace()
        return any(win.get_window_type() in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG)
                   and not win.is_minimized() and win.get_pid() != os.getpid()
                   and (workspace is None or win.is_visible_on_workspace(workspace))
                   and covers(win) for win in self.wnck.get_windows())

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
        prefs = resolve(self.saved, device, self.saved['monitor'])
        prefs['look'] = self.themes.look(prefs)  # A changed theme then rebuilds like any choice.
        if not self.desktop.get_property('gtk-enable-animations'):  # Asked of the whole desktop.
            prefs['animations'] = False
        # Without our own strut, which after a change of edge is still there for a moment.
        area = self.free_area(monitor)
        length = area.height if upright(prefs['edge']) else area.width
        return (prefs,
                (device, length, monitor.get_scale_factor(),
                 self.get_screen().is_composited()))

    def appearance_changed(self):
        """A theme file changed, or what the desktop says of light, dark and movement."""
        if self.panel:
            self.panel.themes_changed()
        if self.get_display().get_n_monitors():
            self.update_layout()

    def update_layout(self):
        """Rebuild only if something visible differs; otherwise just reposition."""
        prefs, target = self.layout()
        changed = {k for k in prefs if k != 'profiles' and prefs[k] != self.prefs[k]}
        # Another edge or monitor must not inherit a work area read before other panels changed.
        if changed & {'edge', 'monitor'} and self.strut.values:
            self.release_strut()
            if self.reread_timer is None:
                self.reread_timer = GLib.timeout_add(1100, self.reread)
        if target != self.built or changed - {'pins', 'folders'}:
            fading = prefs['animations'] and not self.hidden and linger(self, ms=TRAVEL)
            self.build()
            if fading:  # Over the new bar, which takes a frame or two to find its size.
                self.sink = self.presence.value = 0
                self.presence.to(1, LEAVE)
            return
        self.prefs.update(prefs)
        if 'folders' in changed and 'stacks' in self.widgets:
            self.widgets['stacks'].render(self.prefs['folders'])
        # New pins only need the launchers to be reconciled; so do monitors that moved.
        if changed or self.prefs['monitor_windows']:
            self.apps.schedule(self.apps.screen, None)
        self.bounds = None
        self.place(self, self.get_allocation())

    def reread(self):
        """Mutter has given the strut's space back by now: read the work areas again."""
        self.reread_timer = None
        if self.get_display().get_n_monitors():
            self.update_layout()  # Another panel may leave less room than the bar was built for.
        return False

    def place(self, widget, rect):
        area = self.workarea()
        margin = self.margin
        # bounds is the visible bar; the window adds the shadow margin around it.
        width, height = max(1, rect.width - 2*margin), max(1, rect.height - 2*margin)
        x, y = placed(self.prefs['edge'], rect_tuple(area), (width, height), GAP)
        bounds = x, y, width, height
        moved = getattr(self, 'bounds', None) != bounds
        self.bounds = bounds
        if moved or not self.get_mapped():
            self.slide(self.presence.value)
        if self.hidden:  # On its way out: what is behind has the clicks already.
            return
        if moved and self.watch:  # The bar itself changed: no window signal will say so.
            self.queue_visibility()
        self.input_shape_combine_region(  # Clicks on the shadow reach what is behind.
            cairo.Region(cairo.RectangleInt(margin, margin, width, height)))
        self.reserve()

    def slide(self, part):
        """That much of the way back from the edge, and as much in sight."""
        if self.get_window():
            self.get_window().set_opacity(part)
        if not self.bounds:  # Being built: it gets its place later.
            return
        spot, edge = [at - self.margin for at in self.bounds[:2]], self.prefs['edge']
        spot[not upright(edge)] += round((-self.sink if leading(edge) else self.sink) * (1 - part))
        self.move(*spot)

    def gliding(self):
        return self.prefs['animations'] and self.bounds and self.shelf.get_mapped()

    def reshaping(self, _):
        """A widget is about to change its length: the bar glides from where all of it is now."""
        if self.gliding():
            self.shelf.glide(self.shelf.places())

    def shifted(self, widget):
        """A widget came or went by itself: the rest of the bar makes room."""
        if self.gliding():
            places = self.shelf.places()
            if widget.get_visible():  # What it has is no place, or that of another time.
                places.pop(widget, None)
            self.shelf.glide(places)

    def build(self):
        use(self.saved['language'])  # Before the old bar goes: a failure here would leave none.
        if self.get_child():
            # Seen with GTK 3.24: the scrolled window lets go of the list without destroying it,
            # and a list left alive keeps answering every window and icon signal.
            self.apps.destroy()
            self.tray.destroy()
            self.get_child().destroy()
        self.prefs, self.built = self.layout()
        column = upright(self.prefs['edge'])
        area = self.workarea()
        shelf = Column(area.height) if column else Shelf(area.width)
        dress(styled(shelf, 'shelf', *(['side'] if column else [])), self.prefs['look'])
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
        self.apps = Apps(self.prefs, self.error, self.entries, self.on_this_monitor)
        launchers = Strip(self.apps, column)
        if column:  # It scrolls the way an ordinary wheel turns, over the gaps at least.
            launchers.connect('scroll-event', launchers.turn)
        shelf.add(launchers)
        self.tray = Gtk.Box(spacing=shelf.get_spacing(), orientation=shelf.get_orientation())
        strip = Strip(self.tray, column)
        strip.connect('scroll-event', strip.turn)
        shelf.add(strip)
        # Set before the widgets are built, and even with all of them off: the panels read it.
        every = self.prefs['netscope'] == 'all'
        self.usage_history.every = every
        self.widgets = populate(self, self.tray, strip)
        self.music, self.metrics, self.network = map(self.widgets.get,
                                                     ('media', 'metrics', 'network'))
        if not self.prefs['network']:
            self.save_traffic()  # Turned off: nothing of it keeps running.
        if not self.prefs['clipboard']:
            self.clipboard = clipboard_service(self.clipboard, False)
        shelf.add(rule(column))
        config = IconButton(controls, self.prefs, tr('Preferências do Arara'))
        config.connect('clicked', self.settings)
        shelf.add(config)
        self.hidden = False
        self.presence.at(1)
        self.grace = time.monotonic() + 1
        shelf.show_all()
        for widget in self.tray.get_children():
            for signal in ('show', 'hide'):
                widget.connect_after(signal, self.shifted)
        if self.music:
            self.music.connect('reshape', self.reshaping)
        shelf.share(launchers, strip, self.apps.room(FEWEST))
        self.show_all()
        self.watch_visibility()
        self.place(self, self.get_allocation())


class Application(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='io.github.thierryrene.AraraDock')
        self.dock = None
        use()  # Until the preferences are read, and in case they cannot be.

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
            print(tr('Arara Dock requer uma sessão X11.'), file=sys.stderr)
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
            print(tr('Verifique ~/.config/arara-dock/settings.json:'), exc, file=sys.stderr)
            self.quit()
