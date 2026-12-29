#!/usr/bin/env bash
# Checks and tests every package, as tools/dev.sh and tools/release.sh do before they build:
# bash tools/test.sh. Each package keeps its own store under .blood, so worktrees and agents don't wait
# on each other. codec needs its libraries first: bash codec/native/build.sh.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
blood check --all-errors
packages=(dsp mixer proto ipc usbip net codec win video engine app cli)
[[ "$(uname)" != Darwin ]] || packages+=(mac hal)
for p in "${packages[@]}"; do
  blood --db ".blood/db-$p" test "$p"
done
