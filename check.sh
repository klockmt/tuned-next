#!/bin/sh
# Runs every test. Nothing here touches the running system: no root, no profile
# switch, no install. Usage: ./check.sh
set -eu
cd "$(dirname "$0")"

python3 -B -m unittest discover -s tests

if command -v shellcheck >/dev/null; then
    shellcheck $(git grep -lE '^#!/bin/(ba)?sh')
    shellcheck --shell=bash --exclude=SC2034,SC2154 PKGBUILD
else
    echo "shellcheck: not installed, skipped"
fi
