#!/bin/sh
set -eu
ulimit -c 0
export PYTHONFAULTHANDLER=1 PYTHONUNBUFFERED=1
cd "$(dirname "$0")/.."
sandbox=$(mktemp -d /tmp/arara-ui.XXXXXXXX)
export XDG_RUNTIME_DIR="$sandbox" HOME="$sandbox" XDG_DATA_HOME="$sandbox/data"
export XDG_CACHE_HOME="$sandbox/cache" XDG_CONFIG_HOME="$sandbox/config"
export NO_AT_BRIDGE=1 GSETTINGS_BACKEND=memory GIO_USE_VFS=local GDK_BACKEND=x11 ARARA_ISOLATED=yes
unset DBUS_SESSION_BUS_ADDRESS XAUTHORITY SESSION_MANAGER
exec xvfb-run -a -s '-screen 0 1366x768x24 -nolisten tcp' dbus-run-session \
    --config-file=tests/bus.conf -- timeout "${ARARA_TIMEOUT:-45}" sh tests/isolated.sh
