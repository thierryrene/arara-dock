#!/bin/sh
# Keep the installed dock open for ten seconds and find its bar on the screen: a dock that blocks while it
# starts stays open too. tools/test-deb.sh runs this inside a virtual X server and reads the last line.
set -u
arara-dock &
dock=$!
sleep "${ARARA_SECONDS:-10}"
bar=$(xwininfo -name 'Arara Dock' 2>&1)
case $bar in
    *'Map State: IsViewable'*)
        kill "$dock"
        wait "$dock"
        echo 'the bar is on the screen' ;;
    *)
        echo "$bar"
        kill -KILL "$dock" 2>/dev/null
        wait "$dock"
        echo "no bar on the screen (the dock ended with code $?)"
        exit 1 ;;
esac
