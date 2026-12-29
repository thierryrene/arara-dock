"""Decisions behind the gestures on a launcher: wheel, right click menu and urgency."""
from collections import namedtuple

from .i18n import tr

REPEAT_MS = 200  # a fast or free spinning wheel steps at most this often
SESSION_MS = 1500  # steps closer than this walk the same frozen order

# kind: 'action', 'window', 'open', 'pin', 'unpin', 'close' or 'separator'; arg depends on it.
Item = namedtuple('Item', 'kind label arg active', defaults=('', None, False))


def touch(history, xid):
    """Move a focused window to the front of the most recently used list."""
    if xid is not None:
        forget(history, xid)
        history.insert(0, xid)


def forget(history, xid):
    if xid in history:
        history.remove(xid)


def recent(xids, history):
    """The windows most recently used first; never focused ones keep their place at the end."""
    rank = {xid: place for place, xid in enumerate(history)}
    return sorted(xids, key=lambda xid: rank.get(xid, len(rank)))


class Wheel:
    """Which window each notch of the wheel over a launcher asks for.

    Activating a window makes it the most recent one, so the order is frozen while the wheel
    keeps turning: otherwise three windows would only ever swap the first two.
    """
    def __init__(self):
        self.key = self.target = self.origin = self.time = None
        self.order = []

    def turn(self, key, xids, history, active, step, time):
        """The window to activate, or None. step is 1 towards older windows, -1 back."""
        if key != self.key:
            self.key, self.time, self.order = key, None, []
        if not xids:
            return None
        elapsed = None if self.time is None else time - self.time
        if elapsed is not None and 0 <= elapsed < REPEAT_MS:
            return None
        # Activation is asynchronous and the user may click elsewhere between two notches.
        running = (elapsed is not None and 0 <= elapsed < SESSION_MS
                   and set(self.order) == set(xids) and active in (self.target, self.origin))
        if running:
            current = self.target
        else:
            self.order = recent(xids, history)
            current = active
        if current in self.order:
            target = self.order[(self.order.index(current) + step) % len(self.order)]
        else:  # The app is not focused: down starts at its last used window, up at the oldest.
            target = self.order[0 if step > 0 else -1]
        self.time, self.origin, self.target = time, active, target
        return None if target == active else target


def new_window_action(actions):
    """The desktop action that opens a new window, under any of the usual spellings."""
    for action in actions:
        if action.lower().replace('-', '').replace('_', '') in ('newwindow', 'newemptywindow'):
            return action
    return None


def shorten(text, limit=48):
    text = ' '.join((text or '').split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + '…'


def menu_model(actions, windows, pin=None, can_open=False):
    """Items of a launcher's right click menu.

    actions: (id, name) declared by the desktop entry; windows: (xid, title, active);
    pin: 'pin', 'unpin' or None when the tile has no entry to remember.
    """
    new_window = new_window_action([key for key, _ in actions])
    groups = [
        # The new window action is offered once, under the dock's own label.
        [Item('action', name, key) for key, name in actions if key != new_window],
        [Item('window', shorten(title) or tr('Janela'), xid, active)
         for xid, title, active in windows],
        [], []]
    if can_open:
        groups[2].append(Item('open', tr('Nova janela') if windows else tr('Abrir')))
    if pin:
        groups[2].append(Item(pin, tr('Desafixar') if pin == 'unpin' else tr('Fixar no dock')))
    if windows:
        groups[3].append(Item('close', tr('Fechar todas') if len(windows) > 1 else tr('Fechar'),
                              tuple(xid for xid, _, _ in windows)))
    items = []
    for group in filter(None, groups):
        items += ([Item('separator')] if items else []) + group
    return items


class Attention:
    """Windows asking for attention, and which of those requests were not signalled yet.

    A dialog is not in the task list: owner is the listed window that answers for it.
    """
    def __init__(self):
        self.asking = {}  # xid -> still to be signalled
        self.owners = {}  # xid -> the window whose launcher shows the request

    def update(self, xid, asking, signal=True, owner=None):
        if not asking:
            self.asking.pop(xid, None)
            self.owners.pop(xid, None)
        else:
            self.asking.setdefault(xid, signal)
            self.owners[xid] = xid if owner is None else owner

    def seen(self, xid):
        """The user went to this window: its request and those of its dialogs are answered."""
        for asking, owner in list(self.owners.items()):
            if xid in (asking, owner):
                self.update(asking, False)

    def check(self, xids):
        """(any of these windows is asking, one of them started since the last check)."""
        found = [xid for xid, owner in self.owners.items() if xid in xids or owner in xids]
        fresh = any(self.asking[xid] for xid in found)
        for xid in found:
            self.asking[xid] = False
        return bool(found), fresh
