"""Small, toolkit-free models for Arara Dock."""
import json
import os
import re
import threading
import time
import unicodedata
from collections import Counter, deque, namedtuple
from datetime import date, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

from .edges import EDGES, leading, level, upright
from .i18n import LANGUAGES, later, tr
from .pins import is_separator
from .registry import SWITCHES, arrange
from .themes import ACCENTS, SHIPPED, USER_ID, find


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
        raise ValueError(tr('Contadores incompletos'))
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
                raise ValueError(tr('Unidade inesperada'))
            fields[key] = int(value)
            if len(fields) == 2:
                break
    total, avail = fields['MemTotal'], fields['MemAvailable']
    if not 0 <= avail <= total or total <= 0:
        raise ValueError(tr('Contadores inválidos'))
    return 100 * (total - avail) / total, total - avail, total


def read_cores(source):
    ticks = {}
    for row in source:
        if not row.startswith('cpu'):
            break
        name, counts = row.split(None, 1)
        ticks[int(name[3:])] = cpu_times('cpu ' + counts)
    return ticks


Process = namedtuple('Process', 'name count cpu memory')
TOP_PROCESSES = 5


def read_text(path):
    """Stripped contents of a /proc or /sys file, or None if it cannot be read."""
    try:
        return path.read_text(errors='replace').strip()
    except OSError:
        return None


def parse_stat(data):
    """(name, start time, user + system ticks, resident pages) from /proc/[pid]/stat bytes."""
    # The name may hold spaces and parentheses, so only the outermost pair delimits it.
    head, closed, tail = data.rpartition(b')')
    _, opened, name = head.partition(b'(')
    fields = tail.split()
    if not closed or not opened or len(fields) < 22:
        raise ValueError(tr('Linha de processo incompleta'))
    name = name.decode('utf-8', 'replace')
    name = ''.join(char if char.isprintable() else '?' for char in name)
    return name, int(fields[19]), int(fields[11]) + int(fields[12]), int(fields[21])


def scan_processes(root):
    """{pid: parse_stat(...)} of every readable process. Command lines are never read."""
    found = {}
    try:
        entries = os.listdir(str(root))
    except OSError:
        return found
    for pid in entries:
        if pid.isdigit():
            try:
                with open('%s/%s/stat' % (root, pid), 'rb') as source:
                    found[int(pid)] = parse_stat(source.read())
            except (OSError, ValueError):
                continue  # It ended meanwhile, or belongs to someone we may not inspect.
    return found


def rank_processes(previous, current, total, page_size, limit=TOP_PROCESSES):
    """Heaviest process names: by share of the whole machine's CPU, then by memory.

    previous and current are scan_processes() results and total is how many ticks the whole
    machine advanced between them. Without both, CPU is None and memory alone decides.
    """
    groups = {}
    measured = previous is not None and total is not None and total > 0
    for pid, (name, start, ticks, pages) in current.items():
        group = groups.setdefault(name, [0, 0, 0])
        group[0] += 1
        group[2] += max(0, pages) * page_size
        if measured:
            before = previous.get(pid)
            # A new or reused pid started during the interval: all of its ticks belong to it.
            group[1] += max(0, ticks - before[2]) if before and before[1] == start else ticks
    found = [Process(name, count, min(100, 100 * ticks / total) if measured else None, size)
             for name, (count, ticks, size) in groups.items()]
    # Compared as displayed, so an idle machine is ordered by memory and not by noise.
    found.sort(key=lambda item: (-round(item.cpu or 0, 1), -item.memory, item.name))
    return found[:limit]


def load_average(root):
    try:
        values = tuple(map(float, read_text(root / 'loadavg').split()[:3]))
    except (AttributeError, ValueError):
        return None
    return values if len(values) == 3 else None


def uptime(root):
    try:
        return float(read_text(root / 'uptime').split()[0])
    except (AttributeError, IndexError, ValueError):
        return None


def celsius(path):
    try:
        value = int(read_text(path)) / 1000
    except (TypeError, ValueError):
        return None
    return value if 0 < value < 150 else None


def cpu_temperature(system):
    """Package temperature from coretemp or k10temp, else from a CPU thermal zone."""
    for chip in sorted(system.glob('class/hwmon/hwmon*')):
        if read_text(chip / 'name') not in ('coretemp', 'k10temp'):
            continue
        readings = {}
        for source in sorted(chip.glob('temp*_input')):
            value = celsius(source)
            if value is not None:
                label = source.with_name(source.name.replace('_input', '_label'))
                readings[read_text(label) or source.name] = value
        for label in ('Package id 0', 'Tctl', 'Tdie'):
            if label in readings:
                return readings[label]
        if readings:
            return max(readings.values())
    for zone in sorted(system.glob('class/thermal/thermal_zone*')):
        kind = (read_text(zone / 'type') or '').lower()
        if kind == 'x86_pkg_temp' or 'cpu' in kind:
            value = celsius(zone / 'temp')
            if value is not None:
                return value
    return None


def disk_usage(path):
    """(used, total, available to this user) in bytes."""
    try:
        info = os.statvfs(path)
    except OSError:
        return None
    if not info.f_blocks:
        return None
    return tuple(blocks * info.f_frsize for blocks in
                 (info.f_blocks - info.f_bfree, info.f_blocks, info.f_bavail))


def network_counters(root, system, known=None, every=False):
    """{interface: (received, sent)} bytes, without the loopback.

    Containers, bridges and tunnels repeat traffic, several times over between containers,
    so when there are physical interfaces only they are counted, unless every asks for all.
    A caller that samples all the time passes a dict as known, so /sys is only asked about
    interfaces that are new.
    """
    counters = {}
    for row in (read_text(root / 'net/dev') or '').splitlines():
        name, colon, values = row.partition(':')
        fields = values.split()
        if colon and name.strip() != 'lo' and len(fields) >= 9:
            try:
                counters[name.strip()] = int(fields[0]), int(fields[8])
            except ValueError:
                continue
    if every:
        return counters
    known = {} if known is None else known
    for name in [name for name in known if name not in counters]:
        del known[name]  # The name may come back as another device.
    for name in counters:
        if name not in known:
            known[name] = (system / 'class/net' / name / 'device').exists()
    physical = {name: value for name, value in counters.items() if known[name]}
    return physical or counters


def network_rate(previous, current, seconds):
    """(download, upload) in bytes per second over the interfaces present in both samples."""
    if not previous or not current or seconds <= 0:
        return None
    shared = previous.keys() & current.keys()
    if not shared:
        return None
    return tuple(sum(max(0, current[name][i] - previous[name][i]) for name in shared) / seconds
                 for i in (0, 1))


BIT_UNITS = ('b', 'kb', 'mb', 'gb')


def decimal_bits(size, decimals):
    """size bytes written as bits with base 1000 units, as GNOME top bar monitors do."""
    value, index = size * 8, 0
    # Rounded before comparing: 999.96 kb must read 1.0 mb and never 1000.0 kb.
    while round(value, decimals) >= 1000 and index < len(BIT_UNITS) - 1:
        value, index = value / 1000, index + 1
    return f'{value:.{decimals}f} {BIT_UNITS[index]}'


def bit_rate(rate):
    """A rate given in bytes per second."""
    return decimal_bits(rate, 1) + '/s'


def bit_total(size):
    return decimal_bits(size, 2)


TRAFFIC_DAYS = 400  # A year to compare months with, and some slack.
TRAFFIC_SAVE = 60  # seconds between writes of the history
TRAFFIC_STALE = 5  # seconds without samples after which there is no rate to show


def byte_pair(value):
    """(received, sent) from stored JSON; raises ValueError for anything else."""
    if (not isinstance(value, list) or len(value) != 2
            or not all(type(n) is int and 0 <= n < 2**63 for n in value)):
        raise ValueError(tr('Contadores inválidos'))
    return tuple(value)


def iso_day(text):
    """The text of a YYYY-MM-DD day; raises ValueError for anything else."""
    if not isinstance(text, str) or len(text) != 10:
        raise ValueError(tr('Data inválida'))
    date(int(text[:4]), int(text[5:7]), int(text[8:]))
    if text[4] + text[7] != '--':
        raise ValueError(tr('Data inválida'))
    return text


def parse_traffic(data):
    """(record, complete): every usable part of a stored history."""
    record = dict(since=None, boot='', scope='physical', counters={}, days={})
    if not isinstance(data, dict) or data.get('version') != 1:
        return record, False
    complete = True
    for key, parse in (('days', iso_day), ('counters', str)):
        stored = data.get(key)
        if not isinstance(stored, dict):
            complete = False
            continue
        for name, value in stored.items():
            try:
                record[key][parse(name)] = byte_pair(value)
            except ValueError:
                complete = False
    if data.get('scope') == 'all':  # Absent in older files, which counted the physical ones.
        record['scope'] = 'all'
    if isinstance(data.get('boot'), str):
        record['boot'] = data['boot']
    try:
        record['since'] = None if data.get('since') is None else iso_day(data['since'])
    except ValueError:
        complete = False
    record['since'] = record['since'] or min(record['days'], default=None)
    return record, complete


def load_traffic(path):
    """(record, damaged, writable). Never raises: what cannot be used is kept as .bak.

    writable is False when that copy could not be made, so the original is left alone.
    """
    backup = path.with_name(path.name + '.bak')
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return parse_traffic({'version': 1, 'days': {}, 'counters': {}})[0], False, True
    except OSError:
        try:
            path.replace(backup)  # It cannot be copied, only set aside.
            writable = True
        except OSError:
            writable = False
        return parse_traffic(None)[0], True, writable
    try:
        data = json.loads(raw.decode('utf8'))
    except (ValueError, RecursionError):
        data = None
    record, complete = parse_traffic(data)
    writable = True
    if not complete:
        try:
            replace_private(backup, raw)
        except OSError:
            writable = False
    return record, not complete, writable


def save_traffic(path, record):
    payload = json.dumps(dict(record, version=1), separators=(',', ':'), sort_keys=True)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    replace_private(path, (payload + '\n').encode('utf8'))


def add_traffic(days, day, received, sent):
    """Add to one day, keeping only the newest TRAFFIC_DAYS days recorded.

    Counted in records and not from today's date: a clock set far ahead must not erase all.
    """
    before = days.get(day, (0, 0))
    days[day] = before[0] + received, before[1] + sent
    for old in sorted(days)[:-TRAFFIC_DAYS]:
        del days[old]


def traffic_totals(days, today):
    """(received, sent) of today, of this week (from Monday) and of this calendar month."""
    end = today.isoformat()
    totals = []
    for start in (today, today - timedelta(days=today.weekday()), today.replace(day=1)):
        first = start.isoformat()
        rows = [pair for day, pair in days.items() if first <= day <= end]
        totals.append(tuple(sum(pair[i] for pair in rows) for i in (0, 1)))
    return totals


class Traffic:
    """Network speed now and bytes per day, from counters that restart at every boot."""
    def __init__(self, path, root=Path('/proc'), system=Path('/sys'), clock=time.monotonic,
                 today=date.today):
        self.path, self.root, self.system = path, root, system
        self.clock, self.today = clock, today
        record, self.damaged, self.writable = load_traffic(path)
        self.days, self.since = record['days'], record['since']
        self.boot = read_text(root / 'sys/kernel/random/boot_id') or ''
        # Within the same boot the stored counters still hold, so what passed while the dock
        # was closed is added to today. After a reboot they mean nothing.
        self.counters = record['counters'] if self.boot and record['boot'] == self.boot else {}
        self.every = record['scope'] == 'all'
        self.known = {}
        self.then = self.rate = None
        self.down, self.up = deque(maxlen=60), deque(maxlen=60)
        self.interfaces = ()
        self.saved_at, self.dirty = clock(), False

    def count(self, every):
        """Choose the interfaces to count: all of them, or the physical ones.

        The stored counters belong to one set, so another set starts from a new baseline
        instead of adding the difference between the two to today.
        """
        if every == self.every:
            return
        self.every, self.counters, self.dirty = every, {}, True
        self.known.clear()  # Not kept up to date while every interface was counted.
        self.then = self.rate = None
        self.down.clear()  # The graphs would compare the peaks of two different sets.
        self.up.clear()

    def sample(self):
        current = network_counters(self.root, self.system, self.known, self.every)
        now, day = self.clock(), self.today().isoformat()
        self.rate = None
        self.interfaces = tuple(sorted(current))
        if current:  # A failed read keeps the last counters as the baseline.
            # network_rate ignores new interfaces and counts a counter that went back as zero.
            delta = network_rate(self.counters, current, 1)
            if delta and any(delta):
                add_traffic(self.days, day, *map(int, delta))
                self.since = max(self.since or day, min(self.days))  # Pruning moves it.
            if self.then is not None and now - self.then <= TRAFFIC_STALE:
                self.rate = network_rate(self.counters, current, now - self.then)
            if current != self.counters or self.since is None:
                self.since = self.since or day
                self.counters, self.dirty = current, True
            self.then = now
        self.down.append(self.rate and self.rate[0])
        self.up.append(self.rate and self.rate[1])
        if now - self.saved_at >= TRAFFIC_SAVE:
            self.save()

    def totals(self):
        return traffic_totals(self.days, self.today())

    def save(self):
        """Write if anything changed; a failure is retried a minute later."""
        if not self.dirty or not self.writable:
            return
        self.saved_at = self.clock()
        try:
            save_traffic(self.path, dict(since=self.since, boot=self.boot,
                                         scope='all' if self.every else 'physical',
                                         counters=self.counters, days=self.days))
        except OSError:
            return
        self.dirty = False


def battery(system):
    """(percent, kernel status) of the machine's own battery, not of a mouse or headset."""
    for supply in sorted(system.glob('class/power_supply/*')):
        if read_text(supply / 'type') != 'Battery' or read_text(supply / 'scope') == 'Device':
            continue
        try:
            percent = int(read_text(supply / 'capacity'))
        except (TypeError, ValueError):
            continue
        return max(0, min(100, percent)), read_text(supply / 'status')
    return None


class Monitor:
    def __init__(self, root=Path('/proc'), system=Path('/sys'), disk='/', clock=time.monotonic):
        self.root, self.system, self.disk, self.clock = root, system, disk, clock
        self.page_size = os.sysconf('SC_PAGE_SIZE')
        self.every = False  # Count every interface but the loopback, not only physical ones.
        self.battery = self.battery_reader = None
        self.forget_details()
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
            self.forget_details()
            return
        self.extra(mem)
        self.system_details(current)

    def open_details(self):
        # Prime per-core and process counters without adding a duplicate to the history.
        self.forget_details()
        current = None
        try:
            with (self.root / 'stat').open() as source:
                current = cpu_times(next(source, ''))
                self.ticks = read_cores(source)
            self.cores = dict.fromkeys(self.ticks)
            self.extra((self.root / 'meminfo').read_text())
        except (ValueError, OSError):
            self.ticks, self.cores = {}, {}
        self.system_details(current)

    def forget_details(self):
        # Stale counters would average over all the time the panel stayed closed.
        self.scanned = None
        self.processes = []
        self.load = self.uptime = self.temperature = None
        self.storage = self.network = self.battery_due = None

    def system_details(self, current):
        now = self.clock()
        # A tick right after opening would measure too short an interval to mean anything.
        if self.scanned is None or now - self.scanned[0] >= .5:
            total = current and current[0]
            processes = scan_processes(self.root)
            network = network_counters(self.root, self.system, every=self.every)
            then, before_total, before, counters = self.scanned or (now, None, None, None)
            delta = total - before_total if total is not None and before_total is not None else None
            self.processes = rank_processes(before, processes, delta, self.page_size)
            self.network = network_rate(counters, network, now - then)
            self.scanned = now, total, processes, network
        self.load, self.uptime = load_average(self.root), uptime(self.root)
        self.temperature = cpu_temperature(self.system)
        self.storage = disk_usage(self.disk)
        if self.battery_due is None or now >= self.battery_due:
            self.battery_due = now + 10
            self.read_battery()

    def read_battery(self):
        # A laptop's embedded controller can take over 100 ms to answer: keep that off the UI.
        if self.battery_reader and self.battery_reader.is_alive():
            return

        def read():
            self.battery = battery(self.system)

        self.battery_reader = threading.Thread(target=read, daemon=True)
        self.battery_reader.start()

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
    area, *monitors = level(edge, area, *monitors)
    x, y, width, _ = area
    root = max(top + tall for _, top, _, tall in monitors)
    depth = y + height if leading(edge) else root - (area[1] + area[3]) + height
    band = (x, 0 if leading(edge) else root - depth, width, depth)
    if any(overlaps(band, m) and not overlaps(area, m) for m in monitors):
        return None
    values, place = [0] * 12, EDGES.index(edge)  # Four depths, then where each starts and ends.
    values[place] = depth * scale
    values[4 + 2*place:6 + 2*place] = x * scale, (x + width) * scale - 1
    return tuple(values)


def should_hide(mode, fullscreen, overlap, hovered, busy):
    return not busy and (fullscreen or (not hovered and
                         (mode == 'auto' or (mode in ('smart', 'dodge') and overlap))))


# Fixed radii in logical pixels; independent of zoom and the number of widgets.
CORNERS = {4: later('Quase retos'), 12: later('Discretos'), 20: later('Suaves'),
           28: later('Clássicos')}


THUMBNAIL = (224, 140)  # logical pixels of the frame of a window preview
SOLO_THUMBNAIL = (288, 180)  # where the application has a single window
CARD = THUMBNAIL[0] + 16  # with the card's padding


def fit(width, height, box_width, box_height):
    """Size inside the box with the same proportions; a small window is never enlarged."""
    ratio = min(1, box_width / width, box_height / height)
    return max(1, round(width * ratio)), max(1, round(height * ratio))


def thumbnail_box(count):
    """The frame of each preview when an application has this many windows."""
    return SOLO_THUMBNAIL if count == 1 else THUMBNAIL


def card_columns(count, available, gap=4):
    """Up to four cards side by side, fewer where the screen is narrow."""
    return max(1, min(4, count, (available + gap) // (CARD + gap)))


def absence(minimized, elsewhere):
    """Why a window has no contents to preview, or None if it should have."""
    return tr('Minimizada') if minimized else tr('Em outro espaço') if elsewhere else None


def dock_width(available):
    # Keep 12 logical pixels free at either end of the dock; on a side edge that is its height.
    return max(1, available - 24)


THEMES = {key: theme.name for key, theme in SHIPPED.items()}
THEME_KEYS = ('theme', 'theme_light', 'theme_dark')  # These also accept a user theme id.
OPTIONS = dict(corners=tuple(CORNERS), theme=tuple(THEMES), theme_light=tuple(THEMES),
               theme_dark=tuple(THEMES), accent=tuple(ACCENTS), language=('auto', *LANGUAGES),
               edge=EDGES, size=(32, 42, 52),
               netunit=('bytes', 'bits'), netscope=('physical', 'all'),
               appgrid_place=('start', 'order'),
               hide=('none', 'smart', 'dodge', 'auto'), zoom=(100, 115, 130, 150),
               opacity=(65, 80, 90, 98), delay=(150, 350, 600, 1000))
DEFAULTS = dict(SWITCHES, widget_order=arrange(()),  # One switch per bar widget.
                netunit='bytes', netscope='physical', appgrid_place='start',
                corners=12, theme='noite', follow_system=False, theme_light='neve',
                theme_dark='noite', accent='theme', language='auto', edge='top', size=42,
                animations=True, bounce=True, pins=None, folders=[], hover=True, titles=True,
                tabs=False, alerts=False, remote=False, lyrics=False, media_idle=True, hide='none', zoom=130,
                delay=350,
                opacity=90, fullscreen=True, monitor=-1, profiles={}, workspace=False,
                monitor_windows=False, badges=True, locked=False, previews=True,
                highlight=True, recents=True)
PROFILE = ('size', 'theme', 'edge', 'zoom', 'hide', 'opacity', 'corners')

def body_alpha(theme, opacity, composited=True):
    """Of the bar. A panel is read, not glanced at, so it is always solid."""
    return opacity / 100 * (1 - find(theme).transparency) if composited else 1


def valid_option(k, v):
    # A user theme that is missing or broken for now must not reset the preference.
    if k in THEME_KEYS and isinstance(v, str) and USER_ID.fullmatch(v):
        return True
    return k in OPTIONS and type(v) is type(DEFAULTS[k]) and v in OPTIONS[k]


def is_pin(value):
    return is_separator(value) or (
        isinstance(value, str) and value.endswith('.desktop') and '/' not in value)


MAX_FOLDERS = 5  # folder tiles never shrink, so their number is bounded


def is_folder(value):
    """An absolute path that can be written to the settings file."""
    if not isinstance(value, str) or not value.startswith('/') or chr(0) in value:
        return False
    try:
        value.encode('utf8')
    except UnicodeEncodeError:  # A name that is not UTF-8 cannot be saved as JSON text.
        return False
    return True


def validate(data):
    if not isinstance(data, dict):
        raise ValueError(tr('Preferências inválidas'))
    prefs = {**DEFAULTS, **{k: data[k] for k in DEFAULTS if k in data}}
    if (not all(valid_option(k, prefs[k]) for k in OPTIONS)
            or type(prefs['monitor']) is not int or not -1 <= prefs['monitor'] < 128
            or not all(type(prefs[k]) is bool for k, v in DEFAULTS.items() if type(v) is bool)):
        raise ValueError(tr('Preferências inválidas'))
    profiles = prefs['profiles']
    if not isinstance(profiles, dict) or not all(
            isinstance(name, str) and isinstance(values, dict)
            and all(k in PROFILE and valid_option(k, v) for k, v in values.items())
            for name, values in profiles.items()):
        raise ValueError(tr('Perfil inválido'))
    prefs['profiles'] = {key: v.copy() for key, v in profiles.items()}
    order = prefs['widget_order']
    if not isinstance(order, list) or not all(isinstance(k, str) for k in order):
        raise ValueError(tr('Ordem dos widgets inválida'))
    prefs['widget_order'] = arrange(order)  # Unknown keys go, new widgets get a place.
    pins = prefs['pins']
    if pins is not None:
        if not isinstance(pins, list) or not all(map(is_pin, pins)):
            raise ValueError(tr('Atalhos inválidos'))
        prefs['pins'] = list(dict.fromkeys(pins))
    folders = prefs['folders']
    if not isinstance(folders, list) or not all(map(is_folder, folders)):
        raise ValueError(tr('Pastas inválidas'))
    prefs['folders'] = list(dict.fromkeys(folders))[:MAX_FOLDERS]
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
            # A list with nothing usable is damage, not a wish for an empty dock.
            value = list(filter(is_pin, value)) or (None if value else [])
        elif key == 'folders' and isinstance(value, list):
            value = list(filter(is_folder, value))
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

    screen and area are (x, y, width, height) of the monitor and of what panels leave free;
    left and width are where the dock starts and how long it is along its edge.
    """
    screen, area = level(edge, screen, area)
    if upright(edge):
        px, py = py, px
    if leading(edge):
        inside = screen[1] <= py <= area[1] + 6
    else:
        inside = area[1] + area[3] - 6 <= py < screen[1] + screen[3]
    return inside and left <= px <= left + width
