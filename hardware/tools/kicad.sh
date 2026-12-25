#!/bin/sh
# Runs kicad-cli (or KiCad's Python with "python") with KiCad's own part libraries and
# without its font warnings. Its settings go to a temporary folder, not to yours.
APP="${KICAD_APP:-/Volumes/Extreme SSD/Applications/KiCad/KiCad.app}/Contents"
export KICAD_CONFIG_HOME="${TMPDIR:-/tmp}/tracker-kicad"
export KICAD10_SYMBOL_DIR="$APP/SharedSupport/symbols" KICAD10_FOOTPRINT_DIR="$APP/SharedSupport/footprints" KICAD10_3DMODEL_DIR="$APP/SharedSupport/3dmodels"
mkdir -p "$KICAD_CONFIG_HOME/10.0"
for t in fp-lib-table sym-lib-table; do
  [ -f "$KICAD_CONFIG_HOME/10.0/$t" ] || cp "$APP/SharedSupport/template/$t" "$KICAD_CONFIG_HOME/10.0/"
done
if [ "$1" = python ]; then shift; set -- "$APP/Frameworks/Python.framework/Versions/Current/bin/python3" "$@"
else set -- "$APP/MacOS/kicad-cli" "$@"; fi
log=$(mktemp); "$@" 2>"$log"; code=$?
grep -v -e "Fontconfig" -e "^$" "$log" >&2; rm -f "$log"; exit $code
