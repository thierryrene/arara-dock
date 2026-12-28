"""X11 task list and local desktop entries. No Plank or browser profile access."""
import os
import gi
gi.require_version('Wnck', '3.0')
from gi.repository import Gio, GLib, Wnck
from .widgets import Gtk, Gdk, styled
from .overview import Overview
from .tabs import family
from .glass import paint_icon, texture


def desktop(key):
    try:
        return Gio.DesktopAppInfo.new(key)
    except TypeError:  # PyGObject 3.36 returns NULL for uninstalled favorites
        return None


def initial_pins():
    source = Gio.SettingsSchemaSource.get_default()
    if source.lookup('org.gnome.shell', True):
        favorites = Gio.Settings.new('org.gnome.shell').get_strv('favorite-apps')
        pins = [f for f in favorites if desktop(f)]
        if pins:
            return pins[:6]
    return [i for i in ('org.gnome.Nautilus.desktop', 'firefox.desktop', 'org.gnome.Terminal.desktop',
                        'spotify_spotify.desktop') if desktop(i)]


def normalize(name):
    return (name or '').lower().replace('_', '-')


class Apps(Gtk.Box):
    def __init__(self, prefs, error):
        super().__init__(spacing=3, valign=Gtk.Align.CENTER)
        self.prefs, self.error = prefs, error
        self.screen = Wnck.Screen.get_default()
        self.screen.force_update()
        self.icons = Gtk.IconTheme.get_default()
        self.icon_handler = self.icons.connect('changed', self.refresh_icons)
        self.connect('notify::scale-factor', self.refresh_icons)
        self.handlers = [self.screen.connect(signal, self.schedule) for signal in
                         ('window-opened', 'window-closed')]
        self.handlers.append(self.screen.connect('active-window-changed', self.focus_changed))
        self.pending = self.hover_timer = self.overview = None
        self.zoom_timer = None
        self.moving = []
        self.dragging = False
        if prefs['workspace']:
            self.handlers.append(self.screen.connect('active-workspace-changed',
                                                      lambda *_: self.schedule(self.screen, None)))
        self.connect('destroy', self.closed)
        self.reload()

    def stop_zoom(self):
        if self.zoom_timer is not None:
            self.remove_tick_callback(self.zoom_timer)
            self.zoom_timer = None
        self.moving.clear()

    def closed(self, *_):
        self.stop_zoom()
        self.icons.disconnect(self.icon_handler)
        self.cancel_hover()
        for handler in self.handlers:
            self.screen.disconnect(handler)
        if self.pending:
            GLib.source_remove(self.pending)

    def focus_changed(self, *_):
        active = self.screen.get_active_window()
        xid = active.get_xid() if active else None
        for button in self.get_children():
            context = button.get_style_context()
            if (xid in button.xids) != context.has_class('focused'):
                if xid in button.xids:
                    context.add_class('focused')
                else:
                    context.remove_class('focused')
                button.image.queue_draw()

    def schedule(self, screen, window):
        if window and window.get_pid() == os.getpid():
            return
        if not self.pending:
            self.pending = GLib.timeout_add(80, self.reload)

    def reload(self):
        self.stop_zoom()
        self.pending = None
        self.cancel_hover()
        # Preserve unchanged launcher widgets, including their decoded icon.
        existing = {btn.group_key: btn for btn in self.get_children()}
        groups, lookup = {}, {}
        for key in self.prefs['pins']:
            app = desktop(key)
            if not app:
                continue
            groups[key] = (app, [])
            for alias in (key[:-8], app.get_startup_wm_class(), app.get_name(),
                          key[:-8].split('.')[-1], key[:-8].split('_')[-1]):
                if alias:
                    lookup.setdefault(normalize(alias), key)
        for win in self.screen.get_windows():
            if win.is_skip_tasklist() or win.get_window_type() not in (
                    Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG):
                continue
            if (self.prefs['workspace'] and win.get_workspace()
                    and win.get_workspace() != self.screen.get_active_workspace()):
                continue
            wm = normalize(win.get_class_group_name())
            instance = normalize(win.get_class_instance_name())
            if win.get_pid() == os.getpid():
                continue
            key = lookup.get(wm) or lookup.get(instance) or wm or str(win.get_xid())
            groups.setdefault(key, (None, []))[1].append(win)
        for index, (key, (app, windows)) in enumerate(groups.items()):
            xids = tuple(w.get_xid() for w in windows)
            btn = existing.pop(key, None)
            if btn is not None and (btn.xids != xids or
                                    btn.desktop_id != (app.get_id() if app else None)):
                btn.destroy()
                btn = None
            if btn is None:
                btn = self.tile(app, windows)
                btn.group_key = key
                self.add(btn)
            elif btn.icon_size != self.prefs['size']:
                btn.icon_size = self.prefs['size']
                btn.image.queue_draw()
            self.reorder_child(btn, index)
        for obsolete in existing.values():
            obsolete.destroy()
        self.show_all()

    def refresh_icons(self, *_):
        for btn in self.get_children():
            btn.texture = texture(btn.gicon, btn.base, btn.limit, self.get_scale_factor())
            btn.image.queue_draw()

    def tile(self, app, windows):
        btn = styled(Gtk.Button(), 'launcher')
        # Wnck owns window lifetimes. Never hold wrappers in closures after close.
        btn.xids = tuple(w.get_xid() for w in windows)
        if windows:
            styled(btn, 'running')
        if any(w.is_active() for w in windows):
            styled(btn, 'focused')
        size = self.prefs['size']
        btn.gicon = (app.get_icon() or Gio.ThemedIcon.new('application-x-executable')) if app else None
        btn.base = None if app else windows[0].get_icon()
        name = app.get_display_name() if app else windows[0].get_class_group_name() or windows[0].get_name()
        btn.desktop_id = app.get_id() if app else None
        btn.family = family(btn.desktop_id, windows[0].get_class_group_name() if windows else None)
        btn.display_name = name
        btn.icon_size = btn.rest = size
        btn.limit = round(size * self.prefs['zoom']/100) if self.prefs['animations'] else size
        btn.texture = texture(btn.gicon, btn.base, btn.limit, self.get_scale_factor())
        btn.image = Gtk.DrawingArea()
        btn.image.set_size_request(max(size+8, btn.limit), max(size+14, btn.limit+8))
        btn.image.connect('draw', paint_icon, btn, self.prefs['theme'] == 'neve')
        btn.add(btn.image)
        btn.connect('enter-notify-event', self.enter)
        btn.connect('leave-notify-event', self.leave)
        if app:
            targets = [Gtk.TargetEntry.new('application/x-arara-pin', Gtk.TargetFlags.SAME_APP, 0)]
            btn.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, targets, Gdk.DragAction.MOVE)
            btn.drag_dest_set(Gtk.DestDefaults.ALL, targets, Gdk.DragAction.MOVE)
            btn.connect('drag-begin', self.start_drag)
            btn.connect('drag-end', self.end_drag)
            btn.connect('drag-data-get', self.encode_drag)
            btn.connect('drag-data-received', self.receive_drag)
        btn.get_accessible().set_name(name)

        btn.set_has_tooltip(not (windows and self.prefs['hover']))
        btn.connect('query-tooltip', self.tooltip, name)
        btn.connect('clicked', self.clicked, app, name)
        return btn

    def tooltip(self, widget, x, y, keyboard, tip, name):
        windows = self.live(widget)
        if not self.prefs['titles'] or (widget.family and self.prefs['tabs']):
            tip.set_text(name)
            return True
        titles = [w.get_name()[:62] for w in windows[:6]]
        if len(windows) > 6:
            titles.append('Mais %d janelas' % (len(windows) - 6))
        tip.set_text('\n'.join([name] + titles))
        return True

    def live(self, btn):
        return [w for w in self.screen.get_windows() if w.get_xid() in btn.xids]

    def clicked(self, btn, app, name):
        self.cancel_hover()
        if self.overview:
            self.overview.destroy()
        windows = self.live(btn)
        if not windows:
            if not app:
                return
            try:
                app.launch([], Gdk.Display.get_default().get_app_launch_context())
            except GLib.Error as exc:
                self.error(exc.message)
        elif len(windows) == 1:
            win = windows[0]
            if win.is_active():
                win.minimize()
            else:
                self.activate(win.get_xid())
        else:
            self.open_list(btn, False)

    def open_list(self, btn, passive):
        self.cancel_hover()
        if self.overview:
            self.overview.destroy()
        if not self.dragging and btn.get_parent() and self.live(btn):
            self.overview = Overview(self, btn, passive)
        return False

    def cancel_hover(self):
        if self.hover_timer:
            GLib.source_remove(self.hover_timer)
            self.hover_timer = None

    def zoom(self, btn):
        size = self.prefs['size']
        ratio = self.prefs['zoom'] / 100
        if not self.prefs['animations'] or ratio == 1:
            return
        buttons = self.get_children()
        center = buttons.index(btn) if btn in buttons else -5
        self.stop_zoom()
        self.moving = []
        for i, child in enumerate(buttons):
            factor = (1, .42, .11, 0)[min(abs(center-i), 3)]
            target = round(size * (1 + (ratio - 1) * factor))
            if child.icon_size != target:
                self.moving.append((child, child.icon_size, target))
        if self.moving and self.get_mapped():
            self.zoom_start = self.get_frame_clock().get_frame_time()
            self.zoom_timer = self.add_tick_callback(self.animate)
        else:
            for child, _, target in self.moving:
                child.icon_size = target
                child.image.queue_draw()
            self.moving.clear()

    def animate(self, widget, clock):
        t = min(1, (clock.get_frame_time() - self.zoom_start) / 170000)
        ease = 1 - (1-t)**3
        for child, start, end in self.moving:
            px = round(start + (end-start)*ease, 1)
            if px != child.icon_size:
                child.icon_size = px
                child.image.queue_draw()
        if t >= 1:
            self.zoom_timer = None
            self.moving.clear()
            return False
        return True

    def enter(self, btn, event):
        if self.dragging or event.detail == Gdk.NotifyType.INFERIOR:
            return
        self.cancel_hover()
        self.zoom(btn)
        if self.overview and self.overview.anchor == btn:
            self.overview.stay()
        elif self.prefs['hover'] and btn.xids:
            self.hover_timer = GLib.timeout_add(self.prefs['delay'], self.hover_ready, btn)

    def hover_ready(self, btn):
        self.hover_timer = None
        return self.open_list(btn, True)

    def leave(self, btn, event):
        if event.detail != Gdk.NotifyType.INFERIOR:
            self.cancel_hover()
            self.zoom(None)
            if self.overview:
                self.overview.leave()

    def start_drag(self, btn, context):
        self.dragging = True
        self.cancel_hover()
        if self.overview:
            self.overview.destroy()
        self.zoom(None)

    def end_drag(self, *_):
        self.dragging = False

    def encode_drag(self, btn, context, selection, info, timestamp):
        selection.set(selection.get_target(), 8, btn.desktop_id.encode())

    def receive_drag(self, btn, context, x, y, selection, info, timestamp):
        source = selection.get_data().decode('utf8', 'replace')
        pins = self.prefs['pins'].copy()
        if source in pins and source != btn.desktop_id:
            index = pins.index(btn.desktop_id)
            pins.remove(source)
            pins.insert(index, source)
            self.get_toplevel().reorder(pins)

    def activate(self, xid):
        win = next((w for w in self.screen.get_windows() if w.get_xid() == xid), None)
        if win is None:
            return
        timestamp = Gtk.get_current_event_time()
        workspace = win.get_workspace()
        if workspace and workspace != win.get_screen().get_active_workspace():
            workspace.activate(timestamp)
        win.activate(timestamp)
