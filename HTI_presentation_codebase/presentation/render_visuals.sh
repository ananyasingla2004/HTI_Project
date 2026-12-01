#!/usr/bin/env bash
# Render the two HTML visuals (project overview poster and 16:9 protocol slide) to PNG
# with headless Google Chrome. Run from the project root:  bash presentation/render_visuals.sh
set -euo pipefail

CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"

# 16:9 protocol slide: the HTML is a fixed 1600x900 canvas, rendered at 2x -> 3200x1800
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=2 \
  --window-size=1600,900 --virtual-time-budget=8000 \
  --screenshot="$ROOT/project_slide.png" "file://$ROOT/project_slide.html"

# Tall overview poster: wrap the page fragment in a light-theme document, render tall, then trim
{ echo '<!doctype html><html data-theme="light"><head><meta charset="utf-8"><style>body{margin:0}</style>'
  cat "$ROOT/project_overview.html"; echo '</html>'; } > "$TMP/render.html"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=2 \
  --window-size=1200,2600 --virtual-time-budget=8000 \
  --screenshot="$TMP/raw.png" "file://$TMP/render.html"
python3 - "$TMP/raw.png" "$ROOT/project_overview.png" <<'EOF'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB")
w, h = im.size
bg = im.getpixel((5, h - 5))
y = h - 1
while y > 0 and all(im.getpixel((x, y)) == bg for x in range(0, w, 7)):
    y -= 1
im.crop((0, 0, w, min(h, y + 80))).save(sys.argv[2], optimize=True)
EOF
echo "Rendered project_slide.png and project_overview.png"
