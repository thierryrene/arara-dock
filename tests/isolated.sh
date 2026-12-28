#!/bin/sh
set -eu
test "$ARARA_ISOLATED" = yes
if command -v mutter >/dev/null && [ "${ARARA_WM:-yes}" = yes ]; then
    export LIBGL_ALWAYS_SOFTWARE=1 ARARA_WM=yes
    mutter --x11 --sm-disable > "$HOME/mutter.log" 2>&1 &
    wm=$!
    trap 'kill "$wm" 2>/dev/null || true' EXIT
    sleep 1
    if ! kill -0 "$wm"; then cat "$HOME/mutter.log"; exit 1; fi
else
    export ARARA_WM=no
fi
if [ "${ARARA_COMPONENTS:-no}" = yes ]; then
    /usr/bin/python3 -m unittest -v tests.components
elif [ "${ARARA_BENCH:-no}" = yes ]; then
    /usr/bin/python3 -m tests.bench
else
    /usr/bin/python3 -m tests.graphical
fi
