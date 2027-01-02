#!/usr/bin/env bash
# Makes the film that shows what Relay does, with Bloodshot (https://github.com/anomalyco/bloodshot).
#
#   BLOODSHOT=path/to/bloodshot bash tools/film/make.sh OUT.mp4
#   BLOODSHOT=path/to/bloodshot bash tools/film/make.sh --build     only builds target/relay_film
#
# Bloodshot's own setup (docs/setup.md there) comes first. Needs ffmpeg, Edge or Chrome, and Python
# with Pillow, NumPy, fontTools and brotli.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
studio="${BLOODSHOT:?the folder of a Bloodshot checkout}"
out="${1:?where the film goes}"
[[ "$out" == --build || "$out" == /* || "$out" == ?:* ]] || out="$PWD/$out"
mkdir -p "$studio/src/examples/relay/relay_film"
cp "$here"/*.blood "$studio/src/examples/relay/relay_film/"
python -B "$here/assets.py" "$studio/target/relay-film"
python -B "$here/sounds.py" "$studio/target/relay-film"
cd "$studio"
./scripts/bloodshot build relay_film
[ "$out" = --build ] && exit
./scripts/bloodshot verify relay_film
./scripts/bloodshot render relay_film "$out" --preset social-x --resume
