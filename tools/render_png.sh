#!/bin/sh
# Renders art/omice-map.svg to art/omice-map.png with headless Chromium.
cd "$(dirname "$0")/.." || exit 1
W=$(grep -o 'width="[0-9]*"' art/omice-map.svg | head -1 | tr -dc 0-9)
H=$(grep -o 'height="[0-9]*"' art/omice-map.svg | head -1 | tr -dc 0-9)
TMP=$(mktemp -d)
{ echo '<!DOCTYPE html><html><body style="margin:0">'; cat art/omice-map.svg; echo '</body></html>'; } > "$TMP/map.html"
chromium --headless=new --disable-gpu --no-sandbox --hide-scrollbars --window-size="$W,$H" --virtual-time-budget=6000 --screenshot="$PWD/art/omice-map.png" "file://$TMP/map.html" 2>/dev/null
rm -rf "$TMP"
