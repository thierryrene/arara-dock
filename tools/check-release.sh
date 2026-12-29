#!/bin/sh
# Check that this tree is ready to be published under a tag, and print the file with its notes.
# Usage: tools/check-release.sh v0.1.0
# Run it before pushing the tag; .github/workflows/release.yml runs it again before building.
set -eu
cd "$(dirname "$0")/.."

fail() { echo "check-release: $*" >&2; exit 1; }

[ $# -eq 1 ] && [ -n "$1" ] || fail 'usage: tools/check-release.sh v<version>'
tag=$1
version=$(sed -n "s/^__version__ = '\(.*\)'$/\1/p" araradock/__init__.py)
[ "$tag" = "v$version" ] || fail "the tag is $tag, but araradock/__init__.py says $version"
notes=docs/RELEASE-$tag.md
[ -s "$notes" ] || fail "no release notes in $notes"
heading="## \[$(echo "$version" | sed 's/\./\\./g')\] - [0-9]{4}-[0-9]{2}-[0-9]{2}"
grep -qxE "$heading" CHANGELOG.md || fail "CHANGELOG.md has no dated section for $version"
# What is still to be settled carries this mark in a comment, which the published page would not show.
if git grep -nIF "TODO-$version" >&2; then
    fail "TODO-$version is still in the files above"
elif [ $? -ne 1 ]; then
    fail 'git cannot search this checkout'
fi
echo "$notes"
