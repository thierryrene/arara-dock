"""X11 task list and local desktop entries. No Plank or browser profile access."""
import os
from collections import namedtuple
import gi
gi.require_version('Wnck', '3.0')
from gi.repository import Gio, GLib, Wnck
from .widgets import Gtk, Gdk, styled
from .overview import Overview
from .tabs import family
from .entries import asks_again, place
from .core import Entry, Matcher, ambiguous_executables, is_pwa, window_group
from .pins import (clean_uris, desktop_id, files_to_open, following, insert, is_separator, move,
                   openable, runs_code)
from .glass import paint_icon, texture
from .motion import ARRIVE, Tween
from .stacks import pin_dropped
from .themes import indicator, look_of, progress
from .bar import rule
from .bounce import PATIENCE
from .bouncer import Bouncer
from .edges import level, upright
from .lens import eased, largest, slot
from .i18n import tr, trn
from .placement import monitor_of
from .gsettings import stored
from . import launcher, recents

Monitor = namedtuple('Monitor', 'model geometry area main')  # In the device pixels of Wnck.

ATTENTION = Wnck.WindowState.DEMANDS_ATTENTION | Wnck.WindowState.URGENT


def desktop(key):
    try:
        return Gio.DesktopAppInfo.new(key)
    except TypeError:  # PyGObject 3.36 returns NULL for uninstalled favorites
        return None


def initial_pins():
    shell = stored('org.gnome.shell', 'favorite-apps')
    pins = [f for f in shell.get_strv('favorite-apps') if desktop(f)] if shell else []
    if pins:
        return pins[:6]
    return [i for i in ('org.gnome.Nautilus.desktop', 'firefox.desktop', 'org.gnome.Terminal.desktop',
                        'spotify_spotify.desktop') if desktop(i)]


PIN_TARGET = 'application/x-arara-pin'
NEXT = 90  # ms on an icon while the panel of another is open
# The corner of a launcher and the one of its menu that meet, for each edge of the screen.
MENU = dict(top=(Gdk.Gravity.SOUTH, Gdk.Gravity.NORTH),
            bottom=(Gdk.Gravity.NORTH, Gdk.Gravity.SOUTH),
            left=(Gdk.Gravity.NORTH_EAST, Gdk.Gravity.NORTH_WEST),
            right=(Gdk.Gravity.NORTH_WEST, Gdk.Gravity.NORTH_EAST))


def application_folders():
    return [os.path.join(data, 'applications')
            for data in [GLib.get_user_data_dir()] + list(GLib.get_system_data_dirs())]


def dropped_apps(uris):
    """Ids of the installed entries the dropped items name; None if any names something else."""
    keys = [desktop_id(uri, application_folders()) for uri in uris]
    return keys if keys and all(key and desktop(key) for key in keys) else None


def accepted(app, uris):
    """Those of these files an application may receive. A terminal would run them."""
    if (not app or not (app.supports_files() or app.supports_uris())
            or 'TerminalEmulator' in str(app.get_categories() or '').split(';')):
        return []
    return files_to_open([uri for uri in uris if openable(uri)], app.get_commandline(),
                         app.get_supported_types(), app.supports_uris())


def recent_files(app):
    """What the menu lists is what a click on it opens."""
    if not app or runs_code(app.get_commandline()):
        return []
    files = recents.files(app)
    allowed = accepted(app, [uri for uri, _, _ in files])
    return [file for file in files if file[0] in allowed]


def workspace_names():
    """The names the user gave the workspaces; Wnck's own stand-ins would not be translated."""
    settings = stored('org.gnome.desktop.wm.preferences', 'workspace-names')
    return settings.get_strv('workspace-names') if settings else []


def only_main_has_workspaces(manager):
    """Whether this window manager keeps what is on the other monitors on every workspace,
    whatever it is asked. GNOME comes like that."""
    settings = stored('org.gnome.mutter', 'workspaces-only-on-primary')
    return bool(manager in ('GNOME Shell', 'Mutter') and settings
                and settings.get_boolean('workspaces-only-on-primary'))


def only(found):
    """The value they all share, or None."""
    return found.pop() if len(found) == 1 else None


def everywhere(win):
    """On every workspace: mutter may keep the state sticky without reporting it as pinned."""
    return win.is_pinned() or win.is_sticky()


def leave_everywhere(win):
    if everywhere(win):
        win.unpin()
        win.unstick()


def move_window(win, rect):
    """Move a window's frame, putting back what a window manager only moves when undone."""
    full = win.is_fullscreen()
    across, down = win.is_maximized_horizontally(), win.is_maximized_vertically()
    states = [name for name, on in (('', across and down), ('_horizontally', across and not down),
                                    ('_vertically', down and not across)) if on]
    if full:
        win.set_fullscreen(False)
    for state in states:
        getattr(win, 'unmaximize' + state)()
    mask = Wnck.WindowMoveResizeMask.X | Wnck.WindowMoveResizeMask.Y
    if not (full or across):  # The size it has now is not the one it will go back to.
        mask |= Wnck.WindowMoveResizeMask.WIDTH
    if not (full or down):
        mask |= Wnck.WindowMoveResizeMask.HEIGHT
    # Static gravity is the one with which Wnck puts a frame where get_geometry would read it.
    win.set_geometry(Wnck.WindowGravity.STATIC, mask, *rect)
    for state in states:
        getattr(win, 'maximize' + state)()
    if full:
        win.set_fullscreen(True)


def toggle(widget, name, on):
    context = widget.get_style_context()
    (context.add_class if on else context.remove_class)(name)


def extent(widget):
    area = widget.get_allocation()
    return area.x, area.y, area.width, area.height


def same_icon(a, b):
    return a.equal(b) if a and b else a is b


def entry(app):
    return Entry(app.get_id(), app.get_startup_wm_class(), app.get_name(),
                 app.get_executable(), app.should_show())


def describe(mark):
    """What a screen reader says about a tile's counter and progress."""
    parts = []
    if mark and mark.count:
        parts.append(tr('Contador: {count}').format(count=mark.count))
    if mark and mark.progress is not None:
        parts.append(tr('Progresso: {percent}%').format(percent=mark.progress))
    return ', '.join(parts)


class Apps(Gtk.Box):
    def __init__(self, prefs, error, entries=None, on_this_monitor=None):
        super().__init__(spacing=3, valign=Gtk.Align.CENTER)
        self.column = upright(prefs['edge'])  # The launchers one below the other.
        if self.column:
            self.set_orientation(Gtk.Orientation.VERTICAL)
            self.set_halign(Gtk.Align.CENTER)
        self.prefs, self.error = prefs, error
        self.entries = entries  # Owned by the dock, which outlives this list.
        if entries:
            entries.listener = self.show_marks
        self.on_this_monitor = on_this_monitor
        self.sides = {}  # xid -> was it on the dock's monitor, for the monitor filter
        self.screen = Wnck.Screen.get_default()
        self.screen.force_update()
        self.icons = Gtk.IconTheme.get_default()
        self.icon_handler = self.icons.connect('changed', self.refresh_icons)
        self.connect('notify::scale-factor', self.refresh_icons)
        self.handlers = [self.screen.connect('window-opened', self.window_opened),
                         self.screen.connect('window-closed', self.window_closed)]
        self.handlers.append(self.screen.connect('active-window-changed', self.focus_changed))
        self.pending = self.hover_timer = self.overview = None
        self.zoom_timer = self.unzoom_timer = self.hovered = self.drag_source = None
        self.menu = None  # the right click menu, only while it is open
        self.wheel, self.attention = launcher.Wheel(), launcher.Attention()
        # Window ids, most recently focused first; the stacking order is the best first guess.
        self.history = [w.get_xid() for w in self.screen.get_windows_stacked()][::-1]
        self.flagged = set()  # tiles whose application published its own urgent flag
        self.answered = set()  # those the user went to since; it may never take the flag back
        self.moving = []
        self.dragging = False
        if not prefs['animations'] or prefs['zoom'] == 100:
            styled(self, 'still')  # no lens: CSS marks the hovered launcher instead
        self.bouncer = Bouncer(self)
        self.accept_drops(self)  # the gaps between launchers and the separators' surroundings
        self.launching = {}  # desktop id -> timeout that gives up waiting for a window
        self.arrived = set()  # xids opened while a launch waits, in case a filter hides them
        self.watched = {}  # xid -> (window, handler ids), released when the window closes
        self.index = None
        self.app_monitor = Gio.AppInfoMonitor.get()
        self.monitor_handler = self.app_monitor.connect('changed', self.apps_changed)
        if prefs['workspace']:
            self.handlers.append(self.screen.connect('active-workspace-changed',
                                                      lambda *_: self.schedule(self.screen, None)))
        self.connect('destroy', self.closed)
        for win in self.screen.get_windows():
            self.watch(win)
            # Already asking when the dock started: marked, but nothing new to announce.
            self.note_request(win, signal=False)
        self.reload()
        self.bouncer.clear()  # What was already marked when the list was built stays put.

    def stop_zoom(self):
        if self.unzoom_timer is not None:
            GLib.source_remove(self.unzoom_timer)
            self.unzoom_timer = None
        if self.zoom_timer is not None:
            self.remove_tick_callback(self.zoom_timer)
            self.zoom_timer = None
        self.moving.clear()

    def closed(self, *_):
        if self.entries:
            self.entries.listener = None
        self.close_menu()
        self.stop_zoom()
        self.bouncer.clear()
        self.icons.disconnect(self.icon_handler)
        self.cancel_hover()
        for handler in self.handlers:
            self.screen.disconnect(handler)
        for xid in list(self.watched):
            self.unwatch(xid)
        self.app_monitor.disconnect(self.monitor_handler)
        for timer in self.launching.values():
            GLib.source_remove(timer)
        self.launching.clear()
        if self.pending:
            GLib.source_remove(self.pending)
            self.pending = None
        # This list waits for the cyclic collector. The catalogue, by far its largest part,
        # need not: a rebuild reads its own.
        self.index = None

    def watch(self, win):
        xid = win.get_xid()
        if xid in self.watched or win.get_pid() == os.getpid():
            return
        # Some apps set WM_CLASS only after mapping; windows also move and hide from tasklists.
        handlers = [win.connect('class-changed', self.window_changed),
                    win.connect('state-changed', self.state_changed),
                    win.connect('name-changed', self.title_changed)]
        if self.prefs['workspace']:
            handlers.append(win.connect('workspace-changed', self.window_changed))
        if self.prefs['monitor_windows']:
            self.sides[xid] = self.here(win)
            handlers.append(win.connect('geometry-changed', self.window_moved))
        self.watched[xid] = win, handlers

    def unwatch(self, xid):
        self.sides.pop(xid, None)
        win, handlers = self.watched.pop(xid, (None, ()))
        for handler in handlers:
            win.disconnect(handler)

    def here(self, win):
        """Does the monitor filter let this window through?"""
        return (not self.prefs['monitor_windows'] or self.on_this_monitor is None
                or self.on_this_monitor(win))

    def window_moved(self, win):
        # A dragged window reports every step: only crossing to another monitor matters.
        here = self.here(win)
        if self.sides.get(win.get_xid()) != here:
            self.sides[win.get_xid()] = here
            self.window_changed(win)

    def window_opened(self, screen, win):
        self.watch(win)
        if win.get_pid() != os.getpid():
            self.note_request(win)
            if self.launching or self.bouncer.bounces:
                self.arrived.add(win.get_xid())
        self.schedule(screen, win)

    def window_closed(self, screen, win):
        self.unwatch(win.get_xid())
        self.attention.update(win.get_xid(), False)
        launcher.forget(self.history, win.get_xid())
        self.schedule(screen, win)

    def window_changed(self, win):
        self.schedule(self.screen, win)

    def title_changed(self, win):
        # Only these tiles can be named after a title; other windows rename all the time.
        if is_pwa(None, win.get_class_instance_name()) or not win.get_class_group_name():
            self.window_changed(win)

    def state_changed(self, win, changed, state):
        if changed & Wnck.WindowState.SKIP_TASKLIST:
            self.schedule(self.screen, win)
        if changed & ATTENTION:
            self.note_request(win)
            self.mark_urgency()

    def listed(self, win):
        """The window in the task list that a dialog belongs to; any other stands for itself."""
        passed, parent = set(), win.get_transient()
        while parent and win.is_skip_tasklist() and win.get_xid() not in passed:
            passed.add(win.get_xid())
            win, parent = parent, parent.get_transient()
        return win

    def note_request(self, win, signal=True):
        owner = self.listed(win)  # Wnck reports a dialog's request on the dialog alone.
        asking = win.needs_attention() and not (win.is_active() or owner.is_active())
        self.attention.update(win.get_xid(), asking, signal, owner.get_xid())

    def in_use(self, button):
        """Is the user in a window of this application, or in a dialog of one?"""
        active = self.screen.get_active_window()
        return bool(active and self.listed(active).get_xid() in button.xids)

    def mark_urgency(self):
        fresh, published = False, set()
        # Tiles hold only the windows the workspace and monitor filters let through.
        for button in self.launchers():
            urgent, new = self.attention.check(button.xids)
            # The window manager and LauncherEntry are independent sources: either one marks.
            if button.mark and button.mark.urgent:
                published.add(button.group_key)
                if self.in_use(button):  # As with the window manager: seen, so answered.
                    self.answered.add(button.group_key)
                if button.group_key not in self.answered:
                    new = new or button.group_key not in self.flagged
                    urgent = True
            toggle(button, 'urgent', urgent)
            if new:
                self.bouncer.call(button.group_key)
            elif not urgent:
                self.bouncer.answered(button.group_key)
            fresh = fresh or new
        self.flagged = published
        self.answered &= published
        announce = getattr(self.get_toplevel(), 'signal_attention', None)
        if fresh and announce:
            announce()

    def apps_changed(self, *_):
        self.index = None
        self.schedule(self.screen, None)

    def catalog(self):
        """Every installed entry, read on first use and again after installs or removals."""
        if self.index is None:
            found = {a.get_id(): a for a in Gio.AppInfo.get_all()
                     if isinstance(a, Gio.DesktopAppInfo) and a.get_id()}
            entries = [entry(found[key]) for key in sorted(found)]
            ambiguous = ambiguous_executables(entries)
            self.index = found, Matcher(entries, ambiguous), ambiguous
        return self.index

    def focus_changed(self, *_):
        active = self.screen.get_active_window()
        xid = active.get_xid() if active else None
        launcher.touch(self.history, xid)
        self.attention.seen(xid)
        self.mark_urgency()
        for button in self.launchers():
            focused = xid in button.xids
            if focused != button.get_style_context().has_class('focused'):
                toggle(button, 'focused', focused)
                self.play(button, 'stretched', not focused, focused)
                button.image.queue_draw()

    def schedule(self, screen, window):
        if window and window.get_pid() == os.getpid():
            return
        if not self.pending:
            self.pending = GLib.timeout_add(80, self.reload)

    def reload(self):
        self.pending = None
        # Launcher widgets outlive window changes: their icon, zoom, hover and panel stay.
        before = self.get_children()
        existing = {btn.group_key: btn for btn in self.get_children()}
        known = set(existing)
        # On a bar already on the screen, what changes place glides there.
        shelf = (getattr(self.get_toplevel(), 'shelf', None)
                 if self.prefs['animations'] and self.get_mapped() else None)
        places = shelf and shelf.places()
        installed, catalog, ambiguous = self.catalog()
        groups = {}  # key -> (pinned entry, entry that names the tile, windows)
        for key in self.prefs['pins']:
            app = None if is_separator(key) else desktop(key)
            if app or is_separator(key):
                groups[key] = (app, app, [])
        pins = Matcher([entry(group[0]) for group in groups.values() if group[0]], ambiguous,
                       loose=True)

        def named(win):
            return window_group(win.get_class_group_name(), win.get_class_instance_name(),
                                pins, catalog) or str(win.get_xid())

        away = []
        for win in self.screen.get_windows():
            if win.is_skip_tasklist() or win.get_window_type() not in (
                    Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG):
                continue
            if (self.prefs['workspace'] and win.get_workspace()
                    and win.get_workspace() != self.screen.get_active_workspace()):
                away.append(win)
                continue
            if win.get_pid() == os.getpid():
                continue
            if self.prefs['monitor_windows']:
                here = self.sides[win.get_xid()] = self.here(win)
                if not here:
                    away.append(win)
                    continue
            key = named(win)
            groups.setdefault(key, (None, installed.get(key), []))[2].append(win)
        self.answer_launches(away, named)
        for index, (key, (app, info, windows)) in enumerate(groups.items()):
            if windows:
                self.end_launch(key)
            btn = existing.pop(key, None)
            if btn is not None and btn.desktop_id != (app.get_id() if app else None):
                self.discard(btn)
                btn = None
            if btn is None:
                btn = self.divider(key) if is_separator(key) else self.tile(app, windows, info)
                btn.group_key = key
                self.add(btn)
            elif not is_separator(key):
                if any(win.get_xid() not in btn.xids for win in windows):
                    self.bouncer.opened(key)
                self.refresh(btn, app, info, windows)
                if self.overview and self.overview.anchor is btn:
                    if windows:
                        self.overview.render(self.overview.groups)
                    else:
                        self.overview.destroy()
            self.reorder_child(btn, index)
        for obsolete in existing.values():
            if shelf and not is_separator(obsolete.group_key):
                shelf.part(obsolete, self.prefs['edge'])
            self.discard(obsolete)
        self.show_marks()
        self.show_all()
        if shelf and self.get_children() != before:
            shelf.glide(places)
            for btn in self.launchers():
                if btn.group_key not in known:
                    self.enter_bar(btn)
        self.mark_urgency()
        if self.hovered and self.get_mapped() and self.get_children() != before:
            self.zoom(self.hovered)

    def play(self, btn, name, start, goal):
        """Move one of the things painted on a tile; glass.py reads it by that name."""
        tween = getattr(btn, name, None)
        if tween is None:
            tween = Tween(btn.image, lambda _, image=btn.image: image.queue_draw(),
                          lambda: self.prefs['animations'])
            setattr(btn, name, tween)
        if not tween.running:  # One on its way goes on from where it is.
            tween.value = start
        tween.to(goal, ARRIVE)

    def enter_bar(self, btn):
        self.play(btn, 'arrival', 0, 1)
        if btn.xids:
            self.play(btn, 'opened', 0, 1)
        if btn.get_style_context().has_class('focused'):
            self.play(btn, 'stretched', 0, 1)

    def answer_launches(self, away, named):
        """A window that opens where a filter hides it is still the one its launch waits for."""
        self.arrived &= {win.get_xid() for win in away}
        for win in away:
            xid = win.get_xid()
            key = named(win) if xid in self.arrived else str(xid)
            if key != str(xid):  # Otherwise its class may still come.
                self.arrived.discard(xid)  # It answers one launch, not the next.
                self.end_launch(key)
                self.bouncer.opened(key)

    def show_marks(self):
        """Counters and progress on the tiles; only the ones that changed are redrawn."""
        if not self.entries:
            return
        buttons = self.launchers()
        marks = {}
        if self.entries.marks:
            installed, catalog, ambiguous = self.catalog()
            tiles = {b.group_key: entry(installed[b.group_key])
                     if b.group_key in installed else None for b in buttons}
            marks = place(self.entries.marks, tiles, installed, catalog, ambiguous)
        changed = False
        for btn in buttons:
            value = marks.get(btn.group_key)
            if value != btn.mark:
                changed = True
                if asks_again(btn.mark, value):
                    self.flagged.discard(btn.group_key)
                    self.answered.discard(btn.group_key)
                count = value.count if value else ''
                if count and count != (btn.mark.count if btn.mark else ''):
                    self.play(btn, 'popped', 0, 1)
                btn.mark = value
                btn.get_accessible().set_description(describe(value))
                btn.image.queue_draw()
        if changed:
            self.mark_urgency()

    def discard(self, btn):
        # A destroyed tile sends no leave or drag-end: drop every reference to it.
        if self.menu and self.menu.get_attach_widget() is btn:
            self.close_menu()
        if not is_separator(btn.group_key):
            self.bouncer.release(btn)
        btn.destroy()
        self.moving = [move for move in self.moving if move[0] is not btn]
        if btn is self.drag_source:
            self.drag_source, self.dragging = None, False
        if btn is self.hovered:
            self.hovered = None
            self.cancel_hover()
            self.zoom(None)

    def launchers(self):
        """The children that stand for applications, leaving the separators out."""
        return [child for child in self.get_children() if not is_separator(
            getattr(child, 'group_key', None))]

    def divider(self, key):
        # An event box, so the thin line can be dragged and dropped on like a launcher.
        box = styled(Gtk.EventBox(visible_window=False), 'divider')
        box.add(rule(self.column))
        box.desktop_id = box.info = None
        box.group_key = key
        box.xids = ()
        if not self.prefs['locked']:
            self.make_draggable(box)
        self.accept_drops(box)
        return box

    def refresh_icons(self, *_):
        for btn in self.launchers():
            self.load_icon(btn)

    def load_icon(self, btn):
        scale = self.get_scale_factor()
        btn.texture = texture(btn.gicon, btn.base, btn.limit, scale)
        # At rest the icon is copied pixel for pixel, not resampled from the zoom texture.
        btn.rest_texture = (btn.texture if btn.limit == btn.rest
                            else texture(btn.gicon, btn.base, btn.rest, scale))
        btn.image.queue_draw()

    def refresh(self, btn, app, info, windows):
        """Bring a tile up to date with its entry and windows, keeping the widget."""
        # info only names an unpinned tile; launching and dragging stay tied to pins.
        info = app or info
        gicon = info.get_icon() if info else None
        if app and not gicon:
            gicon = Gio.ThemedIcon.new('application-x-executable')
        # Wnck's stand-in is a 32 px bitmap: the themed generic icon stays sharp at any size.
        base = None if app or windows[0].get_icon_is_fallback() else windows[0].get_icon()
        new_art = base != btn.base or not same_icon(gicon, btn.gicon)
        btn.gicon, btn.base, btn.app = gicon, base, app
        btn.info = info  # the entry that opens what is dropped on the tile
        wm = windows[0].get_class_group_name() if windows else None
        instance = windows[0].get_class_instance_name() if windows else None
        pwa = is_pwa(info.get_id() if info else None, instance)
        if info:
            name = info.get_display_name()
        else:  # An unknown web app carries the browser's class: its title says more.
            name = (None if pwa else wm) or (windows[0].get_name() if self.prefs['titles']
                                             else tr('Aplicativo web') if pwa else tr('Aplicativo'))
        # A web app window is not the browser: it must not list the browser's tabs.
        btn.family = None if pwa else family(info.get_id() if info else None, wm)
        btn.display_name = name
        btn.get_accessible().set_name(name)
        # Wnck owns window lifetimes. Never hold wrappers in closures after close.
        xids = tuple(w.get_xid() for w in windows)
        focused = any(w.is_active() for w in windows)
        ran, was = bool(btn.xids), btn.get_style_context().has_class('focused')
        redraw = xids != btn.xids or focused != was
        btn.xids = xids
        toggle(btn, 'running', bool(windows))
        toggle(btn, 'focused', focused)
        if ran != bool(windows):
            self.play(btn, 'opened', ran, bool(windows))
        if was != focused:
            self.play(btn, 'stretched', was, focused)
        btn.set_has_tooltip(not (windows and self.prefs['hover']))
        if new_art:
            self.load_icon(btn)
        elif redraw:
            btn.image.queue_draw()

    def room(self, count):
        """Length of that many launchers in a row, or in a column."""
        return count * (slot(self.prefs)[0] + self.get_spacing()) - self.get_spacing()

    def tile(self, app, windows, info=None):
        btn = styled(Gtk.Button(), 'launcher')
        btn.desktop_id = app.get_id() if app else None
        btn.icon_size = btn.rest = self.prefs['size']
        btn.limit = largest(self.prefs)
        btn.image = Gtk.DrawingArea()
        room = slot(self.prefs)
        btn.image.set_size_request(*(room[::-1] if self.column else room))
        look = look_of(self.prefs)
        btn.image.connect('draw', paint_icon, btn, indicator(look), self.prefs['edge'],
                          progress(look), look.theme.floating)
        btn.add(btn.image)
        btn.xids, btn.gicon, btn.base = (), None, None
        btn.mark = None
        btn.rise = None  # how far a bounce takes the icon off the tile; None at rest
        btn.column = None  # the part of the window that bounce was last drawn in
        self.refresh(btn, app, info, windows)
        self.load_icon(btn)
        if btn.desktop_id in self.launching and not windows:
            styled(btn, 'launching')
        btn.connect('enter-notify-event', self.enter)
        btn.connect('leave-notify-event', self.leave)
        # Without the smooth mask GDK reports whole notches, touchpads included.
        btn.add_events(Gdk.EventMask.SCROLL_MASK)
        btn.connect('scroll-event', self.scroll)
        btn.connect('button-press-event', self.press)
        btn.connect('button-release-event', self.release)
        if app and not self.prefs['locked']:
            self.make_draggable(btn)
        self.accept_drops(btn)
        # After the other handlers: a panel of this tile has one that keeps the tooltip away.
        btn.connect_after('query-tooltip', lambda b, *args: self.tooltip(b, *args, b.display_name))
        btn.connect('clicked', lambda b: self.clicked(b, b.app, b.display_name))
        return btn

    def tooltip(self, widget, x, y, keyboard, tip, name):
        windows = self.live(widget)
        if not self.prefs['titles'] or (widget.family and self.prefs['tabs']):
            tip.set_text(name)
            return True
        titles = [w.get_name()[:62] for w in windows[:6]]
        more = len(windows) - 6
        if more > 0:
            titles.append(trn('Mais {count} janela', 'Mais {count} janelas', more)
                          .format(count=more))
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
            # Slow starters take seconds to map: a second click must not open a second copy.
            if not app or btn.desktop_id in self.launching:
                return
            key = btn.desktop_id
            self.expect_window(btn)
            try:
                app.launch([], Gdk.Display.get_default().get_app_launch_context())
            except GLib.Error as exc:
                self.end_launch(key)
                self.error(exc.message)
        elif len(windows) == 1:
            win = windows[0]
            if win.is_active():
                win.minimize()
            else:
                self.activate(win.get_xid())
        else:
            self.open_list(btn, False)

    def expect_window(self, btn):
        """Mark the tile as launching, which also holds back a second click."""
        key = btn.desktop_id
        if key in self.launching:
            GLib.source_remove(self.launching[key])
        self.launching[key] = GLib.timeout_add(PATIENCE * 1000, self.launch_expired, key)
        styled(btn, 'launching')
        self.bouncer.open(btn.group_key)

    def dismiss_popups(self):
        self.cancel_hover()
        if self.overview:
            self.overview.destroy()
        self.close_menu()

    def scroll(self, btn, event):
        # Sideways is left alone: it still scrolls a bar too long for the screen.
        step = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(event.direction)
        if not step or not btn.xids:
            return False
        self.dismiss_popups()
        active = self.screen.get_active_window()
        xid = self.wheel.turn(btn.group_key, btn.xids, self.history,
                              active.get_xid() if active else None, step, event.time)
        if xid is not None:
            self.activate(xid)
        return True

    def press(self, btn, event):
        if event.triggers_context_menu() and event.type == Gdk.EventType.BUTTON_PRESS:
            self.open_menu(btn, event)
            return True
        return False

    def release(self, btn, event):
        # GtkButton only reports the first button; releasing outside cancels, as it does there.
        if (event.button == 2 and 0 <= event.x < btn.get_allocated_width()
                and 0 <= event.y < btn.get_allocated_height()):
            self.dismiss_popups()
            if btn.info:
                self.open_new(btn, btn.info)
            return True
        return False

    def open_new(self, btn, info):
        """An explicit request for one more window, so the launch guard does not apply."""
        action = launcher.new_window_action(info.list_actions())
        if not btn.xids and btn.desktop_id:
            self.expect_window(btn)
        self.bouncer.open(btn.group_key)
        if not self.launch(info, action):
            self.end_launch(btn.desktop_id)
            self.bouncer.opened(btn.group_key)

    def launch(self, info, action=None):
        context = Gdk.Display.get_default().get_app_launch_context()
        try:
            if action:
                info.launch_action(action, context)
            else:
                info.launch([], context)
        except GLib.Error as exc:
            self.error(exc.message)
            return False
        return True

    def menu_items(self, btn):
        info, windows = btn.info, self.live(btn)
        # The same rule as the tooltip: a browser's titles stay out of sight with tabs on.
        private = not self.prefs['titles'] or (btn.family and self.prefs['tabs'])
        listed = [(w.get_xid(), tr('Janela {number}').format(number=n) if private else w.get_name(),
                   w.is_active())
                  for n, w in enumerate(windows, 1)]
        actions = [(key, info.get_action_name(key)) for key in info.list_actions()] if info else []
        pin = None
        if info:
            pin = 'unpin' if btn.desktop_id in self.prefs['pins'] else 'pin'
        files = recent_files(info) if self.prefs['recents'] else []
        return launcher.menu_model(actions, listed, pin, info is not None,
                                   self.places([xid for xid, _, _ in listed]), files)

    def find_windows(self, xids):
        return [w for w in self.screen.get_windows() if w.get_xid() in xids]

    def monitor_areas(self):
        display, scale = self.get_display(), self.get_scale_factor()
        monitors = [display.get_monitor(i) for i in range(display.get_n_monitors())]
        return [Monitor(m.get_model() or '',
                        *(tuple(n * scale for n in (r.x, r.y, r.width, r.height))
                          for r in (m.get_geometry(), m.get_workarea())), m.is_primary())
                for m in monitors]

    def monitor_number(self, win, monitors):
        geometries = [monitor.geometry for monitor in monitors]
        found = monitor_of(tuple(win.get_geometry()), geometries)
        return geometries.index(found) if found else None

    def places(self, xids):
        """Where the windows of a menu are and where they could go."""
        windows = self.find_windows(xids)
        if not windows:
            return launcher.Places()
        monitors = self.monitor_areas()
        monitor = only({self.monitor_number(w, monitors) for w in windows})
        spaces, on_space = (), set()
        if monitor is None or monitors[monitor].main or not only_main_has_workspaces(
                self.screen.get_window_manager_name()):
            names, found = workspace_names(), self.screen.get_workspaces()
            spaces = tuple(names[n] if n < len(names) else '' for n in range(len(found)))
            on_space = {None if everywhere(w) or not w.get_workspace()
                        else w.get_workspace().get_number() for w in windows}
        return launcher.Places(spaces, only(on_space), tuple(m.model for m in monitors), monitor,
                               all(map(everywhere, windows)))

    def move_to_space(self, xids, number):
        space = self.screen.get_workspace(number)
        for win in self.find_windows(xids) if space else ():
            leave_everywhere(win)
            win.move_to_workspace(space)

    def keep_everywhere(self, xids, keep):
        for win in self.find_windows(xids):
            if keep:
                win.pin()
            else:
                leave_everywhere(win)

    def move_to_monitor(self, xids, number):
        monitors = self.monitor_areas()
        if number >= len(monitors):  # Unplugged while the menu was open.
            return
        for win in self.find_windows(xids):
            source = self.monitor_number(win, monitors)
            if source != number:
                move_window(win, launcher.place(tuple(win.get_geometry()),
                                                monitors[source or 0].area, monitors[number].area))

    def open_menu(self, btn, event):
        self.dismiss_popups()
        items = self.menu_items(btn)
        if not items:
            return
        menu = self.build_menu(items, btn.group_key)
        menu.attach_to_widget(btn, None)
        menu.connect('hide', self.menu_done)
        menu.connect('destroy', self.menu_gone)
        self.menu = menu
        menu.popup_at_widget(btn, *MENU[self.prefs['edge']], event)
        if not menu.get_visible():  # Another grab got there first: nothing to keep alive.
            menu.destroy()

    def build_menu(self, items, group_key):
        menu = Gtk.Menu()
        for item in items:
            if item.kind == 'separator':
                row = Gtk.SeparatorMenuItem()
            else:
                label = ('● ' if item.active else '') + item.label
                if item.mark is None:
                    row = Gtk.MenuItem(label=label)
                else:
                    row = Gtk.CheckMenuItem(label=label, draw_as_radio=item.kind != 'everywhere')
                    row.set_active(item.mark)  # Before the handler: this emits activate.
                if item.sub:
                    row.set_submenu(self.build_menu(item.sub, group_key))
                else:
                    # The tile may be rebuilt while the menu is open: only its identity is kept.
                    row.connect('activate', self.run_item, item, group_key)
                if item.tip:
                    row.set_tooltip_text(item.tip)
                here = item.mark and item.kind in ('space', 'monitor')  # Already there.
                locked = self.prefs['locked'] and item.kind in ('pin', 'unpin')
                row.set_sensitive(not (here or locked))
            row.show()
            menu.append(row)
        return menu

    def menu_done(self, menu):
        # A chosen item is activated after the menu hides: destroy on the next turn.
        GLib.idle_add(lambda: menu.destroy())

    def menu_gone(self, menu):
        if menu is self.menu:
            self.menu = None

    def close_menu(self):
        if self.menu:
            self.menu.destroy()

    def run_item(self, row, item, group_key):
        btn = next((b for b in self.launchers() if b.group_key == group_key), None)
        if item.kind == 'window':
            self.activate(item.arg)
        elif item.kind == 'close':
            for xid in item.arg:
                self.close_window(xid)
        elif item.kind == 'space':
            self.move_to_space(*item.arg)
        elif item.kind == 'monitor':
            self.move_to_monitor(*item.arg)
        elif item.kind == 'everywhere':
            self.keep_everywhere(*item.arg)
        elif btn is None or btn.info is None:
            return
        elif item.kind == 'action':
            if not btn.xids and btn.desktop_id:
                self.expect_window(btn)
            if not self.launch(btn.info, item.arg):
                self.end_launch(btn.desktop_id)
        elif item.kind == 'open':
            self.open_new(btn, btn.info)
        elif item.kind == 'recent':
            self.open_with(btn, [item.arg], Gtk.get_current_event_time())
        elif not self.prefs['locked']:
            key = btn.info.get_id()
            pins = [pin for pin in self.prefs['pins'] if pin != key]
            self.get_toplevel().reorder(pins + [key] if item.kind == 'pin' else pins)

    def close_window(self, xid):
        win = next((w for w in self.screen.get_windows() if w.get_xid() == xid), None)
        if win:
            win.close(Gtk.get_current_event_time())

    def launch_expired(self, key):
        del self.launching[key]
        self.unmark_launch(key)
        return False

    def end_launch(self, key):
        timer = self.launching.pop(key, None)
        if timer:
            GLib.source_remove(timer)
            self.unmark_launch(key)

    def unmark_launch(self, key):
        for btn in self.launchers():
            if btn.desktop_id == key:
                btn.get_style_context().remove_class('launching')
                self.bouncer.opened(btn.group_key)

    def open_list(self, btn, passive):
        self.cancel_hover()
        if self.overview:
            self.overview.destroy()
        if not self.dragging and not self.menu and btn.get_parent() and self.live(btn):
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
        buttons = self.launchers()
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
        done = eased(clock.get_frame_time() - self.zoom_start)
        for child, start, end in self.moving:
            px = round(start + (end-start)*done, 1)
            if px != child.icon_size:
                child.icon_size = px
                child.image.queue_draw()
        if done == 1:
            self.zoom_timer = None
            self.moving.clear()
            return False
        return True

    def enter(self, btn, event):
        if self.dragging or event.detail == Gdk.NotifyType.INFERIOR:
            return
        self.hovered = btn
        self.cancel_hover()
        self.zoom(btn)  # also drops a pending unzoom
        if self.overview and self.overview.anchor == btn:
            self.overview.stay()
        elif self.prefs['hover'] and btn.xids:
            # With one panel open, that of the neighbour takes over almost at once.
            wait = min(NEXT, self.prefs['delay']) if self.overview else self.prefs['delay']
            self.hover_timer = GLib.timeout_add(wait, self.hover_ready, btn)

    def hover_ready(self, btn):
        self.hover_timer = None
        return self.open_list(btn, True)

    def leave(self, btn, event):
        if event.detail != Gdk.NotifyType.INFERIOR:
            self.hovered = None
            self.cancel_hover()
            # Crossing the gap to a neighbour must not start the lens shrinking.
            self.stop_zoom()
            self.unzoom_timer = GLib.timeout_add(60, self.unzoom)
            if self.overview:
                self.overview.leave()

    def unzoom(self):
        self.unzoom_timer = None
        self.zoom(None)
        return False

    def start_drag(self, btn, context):
        self.dragging, self.drag_source = True, btn
        self.hovered = None
        self.cancel_hover()
        if self.overview:
            self.overview.destroy()
        self.zoom(None)

    def end_drag(self, *_):
        self.dragging, self.drag_source = False, None

    def make_draggable(self, widget):
        targets = [Gtk.TargetEntry.new(PIN_TARGET, Gtk.TargetFlags.SAME_APP, 0)]
        widget.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, targets, Gdk.DragAction.MOVE)
        widget.connect('drag-begin', self.start_drag)
        widget.connect('drag-end', self.end_drag)
        widget.connect('drag-data-get', self.encode_drag)

    def accept_drops(self, widget):
        targets = [Gtk.TargetEntry.new(PIN_TARGET, Gtk.TargetFlags.SAME_APP, 0),
                   Gtk.TargetEntry.new('text/uri-list', 0, 1)]
        # No default behaviours: GTK would finish a "move" drop by asking the file manager
        # to delete the file that was only meant to be opened.
        widget.drag_dest_set(0, targets, Gdk.DragAction.MOVE | Gdk.DragAction.COPY
                             | Gdk.DragAction.LINK)
        widget.connect('drag-motion', self.drag_over)
        widget.connect('drag-leave', lambda w, *_: w.drag_unhighlight())
        widget.connect('drag-drop', self.drop)
        widget.connect('drag-data-received', self.receive_drag)

    def drag_action(self, widget, target, offered):
        """What dropping here would do; 0 refuses the drag."""
        if target == PIN_TARGET:
            unpinned = widget is not self and widget.desktop_id is None and not is_separator(
                widget.group_key)
            return 0 if self.prefs['locked'] or unpinned else Gdk.DragAction.MOVE
        # Without a launcher under the pointer the only possible outcome is pinning.
        if self.prefs['locked'] and (widget is self or not widget.info):
            return 0
        for action in (Gdk.DragAction.COPY, Gdk.DragAction.LINK):
            if offered & action:
                return action
        return 0

    def drag_over(self, widget, context, x, y, timestamp):
        target = widget.drag_dest_find_target(context, None)
        if target is None:
            return False
        action = self.drag_action(widget, target.name(), context.get_actions())
        if action and widget is not self:
            widget.drag_highlight()
        Gdk.drag_status(context, action, timestamp)
        return True

    def drop(self, widget, context, x, y, timestamp):
        target = widget.drag_dest_find_target(context, None)
        if target is None:
            return False
        widget.drag_get_data(context, target, timestamp)
        return True

    def encode_drag(self, btn, context, selection, info, timestamp):
        selection.set(selection.get_target(), 8, btn.group_key.encode())

    def receive_drag(self, widget, context, x, y, selection, info, timestamp):
        along = y if self.column else x
        if info == 1:
            done = self.receive_uris(widget, along, selection.get_uris(), timestamp)
        else:
            done = self.receive_pin(widget, along, selection.get_data().decode('utf8', 'replace'))
        if context:
            Gtk.drag_finish(context, done, False, timestamp)  # never "delete the source"

    def place_before(self, widget, x):
        """The pin a drop at x, counted along the bar, goes in front of; None for the end of
        the pinned ones."""
        def span(widget):
            (left, _, width, _), = level(self.prefs['edge'], extent(widget))
            return left, width

        pins = self.prefs['pins']
        if widget is self:
            origin = span(self)[0]
            for child in self.get_children():
                left, width = span(child)
                if x < left - origin + width / 2:
                    return child.group_key if child.group_key in pins else None
            return None
        if widget.group_key not in pins:
            return None
        if x > span(widget)[1] / 2:
            return following(pins, widget.group_key)
        return widget.group_key

    def receive_pin(self, widget, x, source):
        if self.prefs['locked'] or source not in self.prefs['pins']:
            return False
        if widget is self:
            before = self.place_before(widget, x)
            if before == source:
                return False
            pins = insert(self.prefs['pins'], [source], before)
        else:
            pins = move(self.prefs['pins'], source, widget.group_key)
        if pins == self.prefs['pins']:
            return False
        self.get_toplevel().reorder(pins)
        return True

    def receive_uris(self, widget, x, uris, timestamp):
        """Applications are pinned where they fall; anything else is opened by the launcher.

        Folders that fall beside the launchers are pinned too, with the other folders.
        """
        uris = clean_uris(uris)
        keys = dropped_apps(uris)
        if widget is self and not keys:  # Among other files, pin whatever is an application.
            keys = [key for uri in uris for key in dropped_apps([uri]) or ()]
        if keys:
            if self.prefs['locked']:
                return False
            before = self.place_before(widget, x)
            while before in keys:  # The place is kept by the next pin that stays put.
                before = following(self.prefs['pins'], before)
            pins = insert(self.prefs['pins'], keys, before)
            if pins == self.prefs['pins']:
                return False
            self.get_toplevel().reorder(pins)
            return True
        if widget is self or is_separator(widget.group_key):  # No launcher there to open them.
            return not self.prefs['locked'] and pin_dropped(uris, self.get_toplevel().pin_folders)
        return self.open_with(widget, uris, timestamp)

    def open_with(self, btn, uris, timestamp):
        app = btn.info
        uris = accepted(app, uris)
        if not uris:
            return False
        key = btn.desktop_id
        if key and not btn.xids and key not in self.launching:
            self.expect_window(btn)
        elif btn.xids:
            self.bouncer.open(btn.group_key)
        context = Gdk.Display.get_default().get_app_launch_context()
        context.set_timestamp(timestamp)
        try:
            app.launch_uris(uris, context)
        except GLib.Error as exc:
            self.end_launch(key)
            self.bouncer.opened(btn.group_key)
            self.error(exc.message)
            return False
        return True

    def activate(self, xid):
        win = next((w for w in self.screen.get_windows() if w.get_xid() == xid), None)
        if win is None:
            return
        timestamp = Gtk.get_current_event_time()
        workspace = win.get_workspace()
        if workspace and workspace != win.get_screen().get_active_workspace():
            workspace.activate(timestamp)
        win.activate(timestamp)
