#!/bin/sh
# Renders art/<name>.svg to art/<name>.png with headless Chromium.
# Usage: tools/render_png.sh [name]   (default: omice-map)
cd "$(dirname "$0")/.." || exit 1
N=${1:-omice-map}
W=$(grep -o 'width="[0-9]*"' "art/$N.svg" | head -1 | tr -dc 0-9)
H=$(grep -o 'height="[0-9]*"' "art/$N.svg" | head -1 | tr -dc 0-9)
TMP=$(mktemp -d)
{ echo '<!DOCTYPE html><html><body style="margin:0">'; cat "art/$N.svg"; echo '</body></html>'; } > "$TMP/map.html"
chromium --headless=new --disable-gpu --no-sandbox --hide-scrollbars --window-size="$W,$H" --virtual-time-budget=6000 --screenshot="$PWD/art/$N.png" "file://$TMP/map.html" 2>/dev/null
rm -rf "$TMP"
