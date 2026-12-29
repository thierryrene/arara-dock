#!/bin/sh
# Install a built package with apt, start it, upgrade it and remove it, checking each step.
# Usage, as root on a clean and disposable system: tools/test-deb.sh file.deb
# It adds and removes packages and creates a user: never run it on a machine in use.
# CI runs it in containers; ARARA_START=no leaves out the start, which needs xvfb and an ordinary user.
set -eu
export LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive

fail() { echo "test-deb: $*" >&2; exit 1; }
step() { echo; echo "== $*"; }

[ $# -eq 1 ] && [ -f "$1" ] || fail 'usage: tools/test-deb.sh file.deb'
[ "$(id -u)" -eq 0 ] || fail 'run it as root in a disposable container'
[ ! -e /usr/lib/arara-dock ] || fail 'Arara Dock is installed here; use a clean system'
here=$(cd "$(dirname "$0")" && pwd)
lib=/usr/lib/arara-dock
app=io.github.thierryrene.AraraDock

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
chmod 755 "$work"  # apt reads the package as its own user.
cp "$1" "$work/arara-dock.deb"
chmod 644 "$work/arara-dock.deb"
cd /

# Only what the package declares as required, so a missing dependency shows.
install() { apt-get install -y --no-install-recommends "$@"; }

says() {  # version
    said=$(arara-dock --version)
    [ "$said" = "Arara Dock $1" ] || fail "--version answered '$said', not $1"
}

# postinst hides a failed compilation from dpkg on purpose, so it has to be noticed here. Run before
# anything else as root: root could write the missing files just by starting the dock.
compiled() {
    /usr/bin/python3 -I -B - "$lib" <<'EOF'
import sys
from importlib.util import cache_from_source
from pathlib import Path
root = Path(sys.argv[1])
wanted = {Path(cache_from_source(str(path))) for path in root.rglob('*.py')}
found = set(root.rglob('*.pyc'))
if not wanted or wanted != found:
    sys.exit('bytecode: missing %s, unexpected %s'
             % (sorted(map(str, wanted - found)), sorted(map(str, found - wanted))))
print(len(found), 'modules compiled for Python', sys.version.split()[0])
EOF
}

gone() {
    [ ! -e "$lib" ] || fail "left behind: $(find "$lib")"
    while IFS= read -r path; do
        if [ -e "$path" ] || [ -L "$path" ]; then fail "left behind: $path"; fi
    done < "$work/files"
    left=$(find /etc /usr /var -xdev \( -iname '*arara-dock*' -o -iname '*araradock*' \) || true)
    [ -z "$left" ] || fail "left behind: $left"
    if dpkg -s arara-dock >/dev/null 2>&1; then fail 'dpkg still knows the package'; fi
}

step 'Install'
# A container image comes without package lists.
[ -n "$(find /var/lib/apt/lists -name '*_Packages*' 2>/dev/null | head -n 1)" ] || apt-get update
install "$work/arara-dock.deb"
compiled
version=$(dpkg-query -W -f '${Version}' arara-dock)
says "$version"
dpkg -L arara-dock | while IFS= read -r path; do
    if [ -L "$path" ] || [ ! -d "$path" ]; then echo "$path"; fi
done > "$work/files"
[ -s "$work/files" ] || fail 'the package has no files'

step 'Modules, menu entry and icon'
/usr/bin/python3 -I -B - "$lib" "$app" <<'EOF'
import importlib
import pkgutil
import sys
lib, app = sys.argv[1:]
sys.path.insert(0, lib)
import araradock.dock  # First: it chooses the GTK version for the others.
from gi.repository import Gio
names = [module.name for module in pkgutil.iter_modules(araradock.__path__)]
for name in names:
    module = importlib.import_module('araradock.' + name)
    assert module.__file__.startswith(lib + '/'), module.__file__
print(len(names), 'modules imported from', lib)
# GLib refuses an entry whose command does not exist.
entry = Gio.DesktopAppInfo.new_from_filename('/usr/share/applications/%s.desktop' % app)
assert entry.get_executable() == 'arara-dock' and entry.get_icon().to_string() == app
EOF
[ -s "/usr/share/icons/hicolor/scalable/apps/$app.svg" ] || fail 'no icon'

if [ "${ARARA_START:-yes}" = yes ]; then
    step 'Start as an ordinary user, without a window manager'
    install xvfb xauth dbus
    useradd --create-home arara-test
    log=$work/start.log
    [ -d /tmp/.X11-unix ] || mkdir -m 1777 /tmp/.X11-unix
    code=0
    # 124 is timeout ending a dock that was still running.
    timeout 60 runuser -u arara-test -- env -i PATH="$PATH" HOME=/home/arara-test LC_ALL=C.UTF-8 \
        NO_AT_BRIDGE=1 dbus-run-session --config-file="$here/../tests/bus.conf" -- \
        xvfb-run -a -s '-screen 0 1366x768x24 -nolisten tcp' sh -c \
        'code=0; timeout 10 arara-dock || code=$?; echo "exit code $code"; exit "$code"' \
        > "$log" 2>&1 || code=$?
    cat "$log"
    grep -qx 'exit code 124' "$log" || fail "the dock did not stay open (code $code)"
    if grep -q '^Traceback' "$log"; then fail 'the dock reported an error'; fi
    userdel --remove arara-test 2>/dev/null || true
fi

step 'Install again'
install --reinstall "$work/arara-dock.deb"
compiled
step 'Another default Python'
# Configuring python3 calls the hooks of the other packages, as when an upgrade of Ubuntu changes it.
: > "$lib/araradock/__pycache__/dock.cpython-30.pyc"
dpkg-reconfigure python3
compiled

says "$version"

step 'Upgrade'
# Same size and same timestamp in the changed module: the old bytecode would pass for current.
next=$(echo "$version" | tr 0-9 9)
dpkg-deb -R "$work/arara-dock.deb" "$work/next"
module=$work/next$lib/araradock/__init__.py
touch -r "$module" "$work/stamp"
sed -i "s/^__version__ = .*/__version__ = '$next'/" "$module"
touch -r "$work/stamp" "$module"
sed -i "s/^Version: .*/Version: $next/" "$work/next/DEBIAN/control"
dpkg-deb -b "$work/next" "$work/next.deb" >/dev/null
chmod 644 "$work/next.deb"
install "$work/next.deb"
compiled
says "$next"

step 'Remove'
apt-get remove -y arara-dock
gone

step 'Install and purge'
install "$work/arara-dock.deb"
says "$version"
apt-get purge -y arara-dock
gone

echo
echo "test-deb: $version passed on $(. /etc/os-release && echo "$PRETTY_NAME")"
