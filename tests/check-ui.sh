#!/bin/sh
set -eu
ulimit -c 0
export PYTHONFAULTHANDLER=1 PYTHONUNBUFFERED=1
cd "$(dirname "$0")/.."

fail() { echo "check-ui: $*" >&2; exit 1; }
display_number() { number=${1##*:}; echo "${number%%.*}"; }

command -v dbus-run-session >/dev/null 2>&1 || fail 'dbus-run-session not found; install dbus'
if command -v xvfb-run >/dev/null 2>&1; then
    mode=xvfb
elif [ -n "${ARARA_DISPLAY:-}" ]; then
    mode=nested
    case $ARARA_DISPLAY in *:*) ;; *) fail 'ARARA_DISPLAY must look like :N' ;; esac
    case $(display_number "$ARARA_DISPLAY") in
        ''|*[!0-9]*|0?*) fail 'ARARA_DISPLAY must look like :N' ;;
    esac
    # Compared before DISPLAY is overridden: the suite must never reach the session desktop.
    if [ -n "${DISPLAY:-}" ] && [ "$(display_number "$ARARA_DISPLAY")" = "$(display_number "$DISPLAY")" ]; then
        fail "ARARA_DISPLAY=$ARARA_DISPLAY is the session display; point it at a nested server such as Xephyr"
    fi
    command -v xdpyinfo >/dev/null 2>&1 || fail 'xdpyinfo not found; install x11-utils'
    XAUTHORITY=/dev/null timeout 10 xdpyinfo -display "$ARARA_DISPLAY" >/dev/null 2>&1 \
        || fail "no X server answers on ARARA_DISPLAY=$ARARA_DISPLAY"
    # A desktop has a window manager, whatever DISPLAY says. The root property can outlive a
    # killed one, so the window it names must still exist.
    command -v xprop >/dev/null 2>&1 || fail 'xprop not found; install x11-utils'
    wm=$(XAUTHORITY=/dev/null timeout 10 xprop -display "$ARARA_DISPLAY" -root _NET_SUPPORTING_WM_CHECK) \
        || fail 'cannot query ARARA_DISPLAY'
    case $wm in
        *'window id # '*)
            if XAUTHORITY=/dev/null timeout 10 xprop -display "$ARARA_DISPLAY" -id "${wm##* }" \
                    _NET_SUPPORTING_WM_CHECK >/dev/null 2>&1; then
                fail "ARARA_DISPLAY=$ARARA_DISPLAY already has a window manager"
            fi ;;
    esac
elif [ -n "${DISPLAY:-}" ] && command -v Xephyr >/dev/null 2>&1; then
    mode=xephyr
else
    fail 'no test display. Install xvfb and xauth (or xserver-xephyr, run from an X session), or set ARARA_DISPLAY to a running nested X server'
fi

server=
sandbox=$(mktemp -d /tmp/arara-ui.XXXXXXXX)
cleanup() {
    if [ -n "$server" ]; then
        kill "$server" 2>/dev/null || true
        wait "$server" 2>/dev/null || true
    fi
    rm -rf "$sandbox"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

# Xephyr opens its host window with the session DISPLAY and XAUTHORITY, so it starts before the sandbox.
if [ "$mode" = xephyr ]; then
    Xephyr -displayfd 3 -screen 1366x768 -nolisten tcp -title 'Arara Dock tests' \
        3>"$sandbox/display" >"$sandbox/xephyr.log" 2>&1 &
    server=$!
    tries=0
    while [ ! -s "$sandbox/display" ]; do
        tries=$((tries + 1))
        if [ "$tries" -gt 100 ] || ! kill -0 "$server" 2>/dev/null; then
            cat "$sandbox/xephyr.log" >&2
            fail 'Xephyr did not start'
        fi
        sleep 0.1
    done
    ARARA_DISPLAY=:$(cat "$sandbox/display")
fi

export XDG_RUNTIME_DIR="$sandbox" HOME="$sandbox" XDG_DATA_HOME="$sandbox/data"
export XDG_CACHE_HOME="$sandbox/cache" XDG_CONFIG_HOME="$sandbox/config"
export NO_AT_BRIDGE=1 GSETTINGS_BACKEND=memory GIO_USE_VFS=local GDK_BACKEND=x11 ARARA_ISOLATED=yes
# The suites read Portuguese labels, whatever the language of the machine.
export LC_ALL=C.UTF-8 LANGUAGE=pt_BR
# And expect every widget, one of which is only for this desktop.
export XDG_CURRENT_DESKTOP=ubuntu:GNOME XDG_SESSION_TYPE=x11
unset WAYLAND_DISPLAY
unset DBUS_SESSION_BUS_ADDRESS XAUTHORITY SESSION_MANAGER PULSE_SERVER PULSE_RUNTIME_PATH
# Nothing here may suspend or power off the machine that runs it.
export DBUS_SYSTEM_BUS_ADDRESS=unix:path=/nonexistent
limit=120  # The graphical suite takes about 70 s, mostly waiting for the window manager.
[ "${ARARA_COMPONENTS:-no}" = yes ] && limit=800  # The component suite takes about 480 s.
[ "${ARARA_BENCH:-no}" = yes ] && limit=180  # Four configurations, two states each.
set -- dbus-run-session --config-file=tests/bus.conf -- timeout "${ARARA_TIMEOUT:-$limit}" sh tests/isolated.sh
if [ "$mode" = xvfb ]; then
    xvfb-run -a -s '-screen 0 1366x768x24 -nolisten tcp' "$@"
else
    export DISPLAY="$ARARA_DISPLAY"
    "$@"
fi
