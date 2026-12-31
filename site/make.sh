#!/usr/bin/env bash
# Remakes the site's pictures from a screenshot of the app: the mixer it shows, the favicons,
# og.jpg (the picture that is shared, also the README's header) and assets/download.svg. With a
# folder, also pictures of the site on a desktop and a phone, and of the README's top.
#
#   bash site/make.sh [SCREENSHOT.png] [PREVIEWS]
#   (cd site && vercel deploy --prod)
#
# Needs Python with Pillow, NumPy, fontTools and brotli, Blender (BLENDER=path/to/blender if it isn't on
# PATH), Chrome or Edge (BROWSER), and gh for the README's picture.
set -euo pipefail
here="$(dirname "${BASH_SOURCE[0]}")"
python "$here/art/make.py" ${1:+"$1"}
python "$here/art/hero_pack.py"
if [ -n "${2:-}" ]; then python "$here/art/preview.py" "$2"; fi
