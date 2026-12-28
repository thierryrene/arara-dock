"""Small, toolkit-free models for Arara Dock."""
import json
import re
import unicodedata
from collections import Counter, deque, namedtuple
from pathlib import Path
from tempfile import NamedTemporaryFile


def normalize(name):
    return (name or '').lower().replace('_', '-')


# What a desktop entry says about itself, without needing Gio.
Entry = namedtuple('Entry', 'id wm_class name executable shown', defaults=('', '', '', True))
PWA_ID = re.compile(r'chrome-([a-p]{32})-')
# Launchers and interpreters: their name says nothing about the window they open.
GENERIC = re.compile(r'(env|sh|bash|dash|python[\d.]*|perl|gjs|java|node|mono|wine|electron|'
                     r'snap|flatpak|sudo|pkexec|gtk-launch|xdg-open)')


def web_app(instance):
    """Key of a Chrome web app window, or None for any other window.

    Chrome names them crx_<id>; shortcuts made by older versions keep chrome-<id>-<profile>.
    """
    name = normalize(instance)
    return name if name.startswith('crx-') or PWA_ID.match(name) else None


def is_pwa(desktop_id, instance=None):
    return bool(PWA_ID.match(normalize(desktop_id))) or web_app(instance) is not None


def executable_alias(entry):
    name = normalize((entry.executable or '').rsplit('/', 1)[-1])
    return None if is_pwa(entry.id) or GENERIC.fullmatch(name) else name or None


def ambiguous_executables(entries):
    counts = Counter(executable_alias(e) for e in {e.id: e for e in entries if e.shown}.values())
    return {name for name, count in counts.items() if name and count > 1}


class Matcher:
    """Desktop entries indexed by what an X11 window reports: class and instance.

    Declared identities (desktop id, StartupWMClass) of every entry outrank guesses.
    With loose=True (the pins) the name and the last part of the id are guesses too.
    """
    def __init__(self, entries, ambiguous=(), loose=False):
        entries = sorted(entries, key=lambda e: not e.shown)  # Stable: pin order still counts.
        self.strong, self.weak = {}, {}
        for e in entries:
            stem = normalize(e.id[:-8])
            pwa = PWA_ID.match(stem)
            self.strong.setdefault(stem, e.id)
            if pwa:  # Chrome names app windows crx_<id>, whatever the entry declares.
                self.strong.setdefault('crx-' + pwa.group(1), e.id)
        for e in entries:
            if e.wm_class:
                self.strong.setdefault(normalize(e.wm_class), e.id)
        for e in entries:
            if is_pwa(e.id) or not (loose or e.shown):
                continue
            stem = e.id[:-8]
            aliases = [normalize(e.name), normalize(stem.split('.')[-1]),
                       normalize(stem.split('_')[-1])] if loose else []
            executable = executable_alias(e)
            if executable not in ambiguous:
                aliases.append(executable)
            for alias in filter(None, aliases):
                self.weak.setdefault(alias, e.id)

    def match(self, wm_class, instance):
        wm, instance = normalize(wm_class), normalize(instance)
        app = web_app(instance)
        if app:  # An installed web app is never its browser, whatever class it carries.
            legacy = PWA_ID.match(app)
            return self.strong.get(app) or (
                self.strong.get('crx-' + legacy.group(1)) if legacy else None)
        return (self.strong.get(instance) or self.strong.get(wm)
                or self.weak.get(wm) or self.weak.get(instance))


def fold(text):
    """Caseless and accentless form, for searching."""
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                   if not unicodedata.combining(c))


def search(catalog, term):
    """Ids of the (name, id) entries containing term; names that start with it come first."""
    term = fold(term.strip())
    hits = [(fold(name), key) for name, key in catalog]
    hits = [(name, key) for name, key in hits if term in name or term in fold(key)]
    return [key for name, key in sorted(hits, key=lambda hit: (not hit[0].startswith(term), hit[0]))]


def window_group(wm_class, instance, pins, catalog):
    """Desktop id of the window's app, or a class-based key when no entry claims it."""
    found = pins.match(wm_class, instance) or catalog.match(wm_class, instance)
    if found:
        return found
    return web_app(instance) or normalize(wm_class) or None


def cpu_times(line):
    # Linux includes the guest fields in user/nice already.
    key, *values = line.split()
    if key != 'cpu' or len(values) < 4:
        raise ValueError('Contadores incompletos')
    ticks = tuple(map(int, values[:8]))
    return sum(ticks), sum(ticks[3:5])


def utilization(previous, current):
    if previous is None or current is None:
        return None
    total = current[0] - previous[0]
    idle = current[1] - previous[1]
    if total <= 0 or not 0 <= idle <= total:
        return None
    return 100 * (total - idle) / total


def memory(text):
    fields = {}
    for line in text.splitlines():
        key, _, raw = line.partition(':')
        if key in ('MemTotal', 'MemAvailable'):
            value, unit = raw.split()
            if unit != 'kB':
                raise ValueError('Unidade inesperada')
            fields[key] = int(value)
            if len(fields) == 2:
                break
    total, avail = fields['MemTotal'], fields['MemAvailable']
    if not 0 <= avail <= total or total <= 0:
        raise ValueError('Contadores inválidos')
    return 100 * (total - avail) / total, total - avail, total


def read_cores(source):
    ticks = {}
    for row in source:
        if not row.startswith('cpu'):
            break
        name, counts = row.split(None, 1)
        ticks[int(name[3:])] = cpu_times('cpu ' + counts)
    return ticks


class Monitor:
    def __init__(self, root=Path('/proc')):
        self.root = root
        self.previous = None
        self.cpu, self.ram = deque(maxlen=60), deque(maxlen=60)
        self.used = self.total = None

        self.cores, self.ticks = {}, {}
        self.swap = self.pressure = None

    def sample(self, details=True):
        try:
            with (self.root / 'stat').open() as source:
                current = cpu_times(source.readline())
                ticks = read_cores(source) if details else {}
        except (ValueError, OSError):
            current, ticks = None, {}
        self.cores = {i: utilization(self.ticks.get(i), v) for i, v in ticks.items()}
        self.ticks = ticks
        self.cpu.append(utilization(self.previous, current))
        self.previous = current
        mem = ''
        try:
            mem = (self.root / 'meminfo').read_text()
            percent, self.used, self.total = memory(mem)
        except (ValueError, OSError, KeyError):
            percent = self.used = self.total = None
        self.ram.append(percent)
        if not details:
            self.swap = self.pressure = None
            return
        self.extra(mem)

    def open_details(self):
        # Prime per-core counters without adding a duplicate to the history.
        try:
            with (self.root / 'stat').open() as source:
                next(source, '')
                self.ticks = read_cores(source)
            self.cores = dict.fromkeys(self.ticks)
            self.extra((self.root / 'meminfo').read_text())
        except (ValueError, OSError):
            self.ticks, self.cores = {}, {}

    def extra(self, mem):
        try:
            swap = {k: int(v.split()[0]) for k, _, v in
                    (row.partition(':') for row in mem.splitlines()) if k in ('SwapTotal', 'SwapFree')}
            self.swap = (swap['SwapTotal'] - swap['SwapFree'], swap['SwapTotal'])
        except (KeyError, IndexError, ValueError):
            self.swap = None
        try:
            row = (self.root / 'pressure/memory').read_text().splitlines()[0]
            self.pressure = float(dict(x.split('=') for x in row.split()[1:])['avg10'])
        except (KeyError, OSError, ValueError, IndexError):
            self.pressure = None


class Alert:
    """Three high samples to trigger, ten percentage points to rearm."""
    def __init__(self, high):
        self.high, self.count, self.armed = high, 0, True

    def push(self, value):
        if value is not None and value <= self.high - 10:
            self.armed = True
        self.count = self.count + 1 if value is not None and value >= self.high else 0
        if self.armed and self.count >= 3:
            self.armed = False
            return True
        return False


def overlaps(a, b):
    x, y, w, h = a
    left, top, width, height = b
    return x < left + width and x + w > left and y < top + height and y + h > top


def strut_values(area, monitors, edge, height, scale):
    """The twelve _NET_WM_STRUT_PARTIAL numbers, in device pixels.

    area is the (x, y, width, height) left free before the dock reserved anything, monitors
    are the monitor geometries and height is how far into area the bar reaches, all logical.
    Struts count from the edge of the whole screen: None if that would cross another monitor.
    """
    x, y, width, _ = area
    root = max(top + tall for _, top, _, tall in monitors)
    depth = y + height if edge == 'top' else root - (area[1] + area[3]) + height
    band = (x, 0 if edge == 'top' else root - depth, width, depth)
    if any(overlaps(band, m) and not overlaps(area, m) for m in monitors):
        return None
    ends = x * scale, (x + width) * scale - 1
    if edge == 'top':
        return (0, 0, depth * scale, 0, 0, 0, 0, 0, *ends, 0, 0)
    return (0, 0, 0, depth * scale, 0, 0, 0, 0, 0, 0, *ends)


def should_hide(mode, fullscreen, overlap, hovered, busy):
    return not busy and (fullscreen or (not hovered and
                         (mode == 'auto' or (mode == 'smart' and overlap))))


# Fixed radii in logical pixels; independent of zoom and the number of widgets.
CORNERS = {4: 'Quase retos', 12: 'Discretos', 20: 'Suaves', 28: 'Clássicos'}


def dock_width(available):
    # Keep 12 logical pixels free on either side of the dock.
    return max(1, available - 24)


THEMES = {'noite': 'Noite', 'oceano': 'Oceano', 'neve': 'Neve', 'vidro': 'Vidro',
          'ameixa': 'Ameixa'}
OPTIONS = dict(corners=tuple(CORNERS), theme=tuple(THEMES), edge=('top', 'bottom'), size=(32, 42, 52),
               hide=('none', 'smart', 'auto'), zoom=(100, 115, 130, 150),
               opacity=(65, 80, 90, 98), delay=(150, 350, 600, 1000))
DEFAULTS = dict(corners=12, theme='noite', edge='top', size=42, metrics=True, media=True,
                animations=True, pins=None, hover=True, titles=True, tabs=False,
                alerts=False, remote=False, hide='none', zoom=130, delay=350,
                opacity=90, fullscreen=True, monitor=-1, profiles={}, workspace=False)
PROFILE = ('size', 'theme', 'edge', 'zoom', 'hide', 'opacity', 'corners')

# Body, lower rim and reflected light, RGB.
PALETTE = {
    'noite': ((37, 47, 68), (17, 23, 40), (169, 211, 255)),
    'oceano': ((17, 77, 99), (5, 39, 61), (122, 244, 240)),
    'vidro': ((48, 68, 96), (24, 39, 62), (200, 245, 255)),
    'ameixa': ((92, 54, 86), (44, 26, 57), (255, 190, 199)),
    'neve': ((248, 252, 255), (219, 230, 246), (255, 255, 255)),
}


def body_alpha(theme, opacity, composited=True, panel=False):
    if not composited:
        return 1
    alpha = opacity / 100
    if theme == 'vidro':
        alpha *= .85
    return max(.92, alpha) if panel else alpha


def valid_option(k, v):
    return k in OPTIONS and type(v) is type(DEFAULTS[k]) and v in OPTIONS[k]


def is_pin(value):
    return isinstance(value, str) and value.endswith('.desktop') and '/' not in value


def validate(data):
    if not isinstance(data, dict):
        raise ValueError('Preferências inválidas')
    prefs = {**DEFAULTS, **{k: data[k] for k in DEFAULTS if k in data}}
    if (not all(valid_option(k, prefs[k]) for k in OPTIONS)
            or type(prefs['monitor']) is not int or not -1 <= prefs['monitor'] < 128
            or not all(type(prefs[k]) is bool for k, v in DEFAULTS.items() if type(v) is bool)):
        raise ValueError('Preferências inválidas')
    profiles = prefs['profiles']
    if not isinstance(profiles, dict) or not all(
            isinstance(name, str) and isinstance(values, dict)
            and all(k in PROFILE and valid_option(k, v) for k, v in values.items())
            for name, values in profiles.items()):
        raise ValueError('Perfil inválido')
    prefs['profiles'] = {key: v.copy() for key, v in profiles.items()}
    pins = prefs['pins']
    if pins is not None:
        if not isinstance(pins, list) or not all(map(is_pin, pins)):
            raise ValueError('Atalhos inválidos')
        prefs['pins'] = list(dict.fromkeys(pins))
    return prefs


def recover(data):
    """Keep every usable preference; also say whether something had to be left out."""
    try:
        return validate(data), bool(set(data) - set(DEFAULTS))
    except ValueError:
        if not isinstance(data, dict):
            return validate({}), True
    kept = {}
    for key in DEFAULTS:
        if key not in data:
            continue
        value = data[key]
        if key == 'profiles' and isinstance(value, dict):
            value = {name: {k: v for k, v in values.items() if k in PROFILE and valid_option(k, v)}
                     for name, values in value.items() if isinstance(values, dict)}
            value = {name: values for name, values in value.items() if values}
        elif key == 'pins' and isinstance(value, list):
            value = list(filter(is_pin, value))
        try:
            validate({key: value})
        except ValueError:
            continue
        kept[key] = value
    return validate(kept), True


def resolve(prefs, device, index):
    """The preferences in effect on one monitor. The result is never what gets saved.

    device is 'manufacturer:model'; older files prefixed it with the selected index.
    """
    profiles = prefs['profiles']
    for key in (device, f'{index}:{device}', f'-1:{device}'):
        if profiles.get(key):
            return {**prefs, **profiles[key]}
    return dict(prefs)


def load(path, issues=None):
    """Never fails on content: bad parts fall back to defaults and the file is backed up."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return validate({})
    try:
        data = json.loads(raw.decode('utf8'))
    except (ValueError, RecursionError):  # Bad UTF-8, bad JSON or absurd nesting.
        data = None
    prefs, incomplete = recover(data)
    if incomplete:
        replace_private(path.with_name(path.name + '.bak'), raw)
        if issues is not None:
            issues.append(path)
    return prefs


def replace_private(path, data):
    """Atomically write a file only its owner can read."""
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(data)
            f.close()
            Path(f.name).replace(path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def save(path, prefs):
    payload = json.dumps(validate(prefs), ensure_ascii=False, indent=2)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    replace_private(path, (payload + '\n').encode('utf8'))


def reveal_hit(edge, screen, area, left, width, px, py):
    """Is the pointer between the screen edge and the work area, under the hidden dock?

    screen and area are (x, y, width, height) of the monitor and of what panels leave free.
    """
    if edge == 'top':
        inside = screen[1] <= py <= area[1] + 6
    else:
        inside = area[1] + area[3] - 6 <= py < screen[1] + screen[3]
    return inside and left <= px <= left + width
