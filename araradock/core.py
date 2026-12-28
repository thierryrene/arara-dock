"""Small, toolkit-free models for Arara Dock."""
import json
from collections import deque
from pathlib import Path
from tempfile import NamedTemporaryFile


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


def valid_option(k, v):
    return k in OPTIONS and type(v) is type(DEFAULTS[k]) and v in OPTIONS[k]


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
        if not isinstance(pins, list) or not all(isinstance(p, str) and p.endswith('.desktop')
                                                  and '/' not in p for p in pins):
            raise ValueError('Atalhos inválidos')
        prefs['pins'] = list(dict.fromkeys(pins))
    return prefs


def load(path):
    try:
        return validate(json.loads(path.read_text(encoding='utf8')))
    except FileNotFoundError:
        return validate({})


def save(path, prefs):
    payload = json.dumps(validate(prefs), ensure_ascii=False, indent=2)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, mode='w', encoding='utf8', delete=False) as f:
        try:
            f.write(payload + '\n')
            f.close()
            Path(f.name).replace(path)
        finally:
            Path(f.name).unlink(missing_ok=True)
