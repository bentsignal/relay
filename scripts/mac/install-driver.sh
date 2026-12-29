#!/usr/bin/env bash
# Installs RelayAudio.driver for every user and restarts Core Audio's server so it loads it. Asks
# for an administrator's password (sudo). Relay's window does the same from its Install button.
#
#   bash scripts/mac/install-driver.sh [path/to/RelayAudio.driver]     (default: out/mac/RelayAudio.driver)
#   bash scripts/mac/install-driver.sh --remove
#
# Sound stops for a moment while the server restarts.
set -euo pipefail
cd "$(dirname "$0")/../.."
dir=/Library/Audio/Plug-Ins/HAL
dst="$dir/RelayAudio.driver"
if [[ "${1:-}" == "--remove" ]]; then
    sudo rm -rf "$dst"
else
    src="${1:-out/mac/RelayAudio.driver}"
    if [[ ! -f "$src/Contents/Info.plist" ]]; then
        echo "no driver at $src: run scripts/mac/build-driver.sh first" >&2
        exit 1
    fi
    codesign --verify --strict "$src"
    sudo mkdir -p "$dir"
    sudo rm -rf "$dst"
    sudo cp -R "$src" "$dir/"
    sudo xattr -cr "$dst"
fi
sudo launchctl kickstart -k system/com.apple.audio.coreaudiod || sudo killall coreaudiod
echo "done; Relay and Relay Engine appear once the engine runs"
