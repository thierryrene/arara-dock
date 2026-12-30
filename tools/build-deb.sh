#!/bin/sh
# Build dist/arara-dock_<version>_all.deb with dpkg-deb alone: no root, no network, no debhelper.
# Usage: tools/build-deb.sh [output-directory]
# The same sources and SOURCE_DATE_EPOCH give the same bytes. In a git checkout only tracked files enter.
set -eu
export LC_ALL=C
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE  # They may name another repository.
umask 022

root=$(cd "$(dirname "$0")/.." && pwd)
out=${1:-$root/dist}
mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$root"

name=arara-dock
app=io.github.thierryrene.AraraDock
maintainer='Thierry Rene Matos <1225308+thierryrene@users.noreply.github.com>'
homepage=https://github.com/thierryrene/arara-dock
version=$(sed -n "s/^__version__ = '\(.*\)'$/\1/p" araradock/__init__.py)
[ -n "$version" ] || { echo 'No version in araradock/__init__.py' >&2; exit 1; }
# Timestamps come from the last commit; the fixed value is for copies without git.
epoch=${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct 2>/dev/null || echo 1798416000)}
export SOURCE_DATE_EPOCH="$epoch"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
stage=$work/root
lib=$stage/usr/lib/$name
doc=$stage/usr/share/doc/$name

put() {  # mode source destination
    install -D -m "$1" "$2" "$3"
}

# Everything the dock needs at run time, including data files added beside the modules.
# Core dumps are left out by name; core.py is a module. The dock reads the .mo of a language,
# made from the .po by tools/catalog.py.
find araradock browser -type f ! -path '*/__pycache__/*' ! -name '*.py[co]' ! -name '.*' \
    ! -name '*~' ! -name '*.po' ! -name core ! -name 'core.[0-9]*' | sort > "$work/files"
# A used checkout has notes and other strays that no pattern foresees. Without git, or with nothing
# tracked here, as in the extracted zip, the folder itself is the list. When git is here but cannot
# read this checkout (another owner, a damaged index), that would let the strays in, so stop.
if git ls-files -z araradock browser > "$work/tracked" 2>/dev/null && [ -s "$work/tracked" ]; then
    tr '\0' '\n' < "$work/tracked" | sort -u | comm -12 "$work/files" - > "$work/both"
    mv "$work/both" "$work/files"
elif [ -e .git ] && command -v git >/dev/null; then
    echo 'build-deb: git does not list the files of this checkout; see git status' >&2
    exit 1
fi
while IFS= read -r path; do
    put 644 "$path" "$lib/$path"
done < "$work/files"
chmod 755 "$lib/browser/host"
put 755 arara-dock "$lib/arara-dock"
put 755 integrar "$lib/integrar"
mkdir -p "$stage/usr/bin"
ln -s ../lib/$name/arara-dock "$stage/usr/bin/$name"
put 644 arara-dock.desktop "$stage/usr/share/applications/$app.desktop"
put 644 docs/assets/logo.svg "$stage/usr/share/icons/hicolor/scalable/apps/$app.svg"

mkdir -p "$doc" "$stage/usr/share/man/man1" "$stage/DEBIAN"
{
    cat <<EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: Arara Dock
Source: $homepage

Files: *
$(grep '^Copyright' LICENSE | sed 's/^Copyright (c)/Copyright:/')
License: Expat
EOF
    # The MIT text, in the indented form the format asks for.
    sed -n '/^Permission is hereby granted/,$p' LICENSE | sed 's/^$/./; s/^/ /'
} > "$doc/copyright"

gzip -9n > "$doc/changelog.gz" <<EOF
$name ($version) unstable; urgency=medium

  * Release $version. The list of changes is in CHANGELOG.md at
    $homepage

 -- $maintainer  $(date -u -R -d "@$epoch")
EOF

gzip -9n > "$stage/usr/share/man/man1/$name.1.gz" <<EOF
.TH ARARA\\-DOCK 1 "$(date -u +%Y-%m-%d -d "@$epoch")" "Arara Dock $version"
.SH NAME
arara\\-dock \\- dock for X11 with media, system and network widgets
.SH SYNOPSIS
.B arara\\-dock
.RB [ \\-\\-version ]
.SH DESCRIPTION
Starts the dock. Running it again while it is open shows its preferences.
.PP
Menu, login and browser registrations for the current user are made with
.B /usr/lib/arara\\-dock/integrar
followed by menu, login, no\\-login, uninstall, Firefox, or Chrome or Chromium
and the extension ID.
.SH FILES
.I ~/.config/arara\\-dock/settings.json
EOF

# Bytecode belongs to one Python version and this package serves several, so it is made on the machine
# that installs it, by the interpreter in the first line of the launcher. py3compile is not used: for a
# private folder it takes the oldest supported version, which may not be the default one.
# dpkg leaves DPKG_ROOT empty, except when it installs into another folder, as the tests do.
cat > "$stage/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
case "$1" in
    configure|abort-upgrade|abort-remove|abort-deconfigure)
        # Only the start gets faster, so a failure must not leave the package half configured.
        /usr/bin/python3 -I -m compileall -q -f "${DPKG_ROOT:-}/usr/lib/arara-dock" || true ;;
esac
EOF
# On upgrades too: every file has the timestamp of the commit, and Python tells an old cache by
# timestamp and size. Whole folders go, so caches of an earlier Python leave with them.
cat > "$stage/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
lib=${DPKG_ROOT:-}/usr/lib/arara-dock
if [ -d "$lib" ]; then
    find "$lib" -type d -name __pycache__ -prune -exec rm -rf {} + || true
fi
EOF
# An upgrade of Ubuntu brings another Python and leaves this package, so its postinst, alone. The python3
# package runs this hook then: https://www.debian.org/doc/packaging-manuals/python-policy/
hook=$stage/usr/share/python3/runtime.d/$name.rtupdate
mkdir -p "$(dirname "$hook")"
cat > "$hook" <<'EOF'
#!/bin/sh
# Called as: rtupdate <old python> <new python>. A failure would leave python3 itself half configured.
lib=${DPKG_ROOT:-}/usr/lib/arara-dock
if [ "$1" = rtupdate ] && [ -d "$lib" ]; then
    find "$lib" -type d -name __pycache__ -prune -exec rm -rf {} +
    "$3" -I -m compileall -q -f "$lib"
fi
exit 0
EOF
chmod 755 "$stage/DEBIAN/postinst" "$stage/DEBIAN/prerm" "$hook"

find "$stage" -type d -exec chmod 755 {} +
chmod 644 "$doc/copyright" "$doc/changelog.gz" "$stage/usr/share/man/man1/$name.1.gz"

# Counted as Debian policy describes, so it does not depend on the build filesystem.
size=$(cd "$stage" && find usr -printf '%y %s\n' |
    awk '{ total += $1 == "f" ? int(($2 + 1023) / 1024) : 1 } END { print total }')
(cd "$stage" && find usr -type f | sort | xargs -d '\n' md5sum > DEBIAN/md5sums)
# Recommended because the dock works without them. ca-certificates is for covers and lyrics over HTTPS.
# libxtst6 is for the applications grid button: GNOME Shell 41 or later refuses the direct request, so the
# dock presses the shortcut through that library. Without it, the click opens only the overview.
cat > "$stage/DEBIAN/control" <<EOF
Package: $name
Version: $version
Architecture: all
Maintainer: $maintainer
Installed-Size: $size
Depends: python3 (>= 3.8), python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-3.0, gir1.2-gdkpixbuf-2.0, gir1.2-wnck-3.0, libx11-6, librsvg2-common
Recommends: ca-certificates, libpulse-mainloop-glib0, libxtst6
Section: x11
Priority: optional
Homepage: $homepage
Description: dock for GNOME on X11 with media, system and network widgets
 Pinned and running applications with window previews, an MPRIS media
 player, processor, memory and network monitors, and optional browser tab
 listing. The interface is in Brazilian Portuguese and English.
 .
 An X11 session is required.
EOF
chmod 644 "$stage/DEBIAN/control" "$stage/DEBIAN/md5sums"
find "$stage" -exec touch -h -d "@$epoch" {} +

deb=$out/${name}_${version}_all.deb
dpkg-deb --root-owner-group -Zxz --build "$stage" "$deb" >/dev/null
echo "$deb"
