#!/usr/bin/env bash
# Builds RelayAudio.driver, Relay's virtual sound devices (the `hal` package), into out/mac:
#
#   bash scripts/mac/build-driver.sh [OUT_DIR]
#
# The engine looks for it next to itself or in Relay.app's Resources and installs it from there
# when the user asks. To install it by hand (needs an administrator's password):
#
#   sudo cp -R out/mac/RelayAudio.driver /Library/Audio/Plug-Ins/HAL/
#   sudo launchctl kickstart -k system/com.apple.audio.coreaudiod
#
# RELAY_SIGN names a codesigning identity; without it the bundle is signed ad hoc.
set -euo pipefail
cd "$(dirname "$0")/../.."
out="${1:-out/mac}"
version="${RELAY_VERSION:-$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' engine/main.blood)}"
bundle="$out/RelayAudio.driver"
# What the driver is made of, which the engine compares with the installed driver's to ask for a
# password only when the driver changed: its sources (not its tests), this script and Blood's version.
stamp="$( { blood --version; cat scripts/mac/build-driver.sh; find hal -maxdepth 1 -name '*.blood' ! -name '*_tests.blood' | LC_ALL=C sort | xargs cat; } | shasum -a 256 | cut -c1-16)"

blood pkg fetch >/dev/null
mkdir -p "$out"
rm -rf "$bundle"
mkdir -p "$bundle/Contents/MacOS" "$bundle/Contents/Resources"
blood build hal --emit cdylib -o "$bundle/Contents/MacOS/RelayAudio"
install_name_tool -id "@rpath/RelayAudio" "$bundle/Contents/MacOS/RelayAudio"

# The factory UUID is Relay's own; the type UUID is kAudioServerPlugInTypeUUID.
cat > "$bundle/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>en</string>
    <key>CFBundleExecutable</key>
    <string>RelayAudio</string>
    <key>CFBundleIdentifier</key>
    <string>io.github.bentsignal.relay.audio</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>RelayAudio</string>
    <key>CFBundlePackageType</key>
    <string>BNDL</string>
    <key>CFBundleShortVersionString</key>
    <string>$version</string>
    <key>CFBundleVersion</key>
    <string>$version</string>
    <key>RelayDriverStamp</key>
    <string>$stamp</string>
    <key>CFBundleSignature</key>
    <string>????</string>
    <key>LSMinimumSystemVersion</key>
    <string>15.0</string>
    <key>CFPlugInFactories</key>
    <dict>
        <key>CA48F5E8-DC20-4AA0-A8CC-1CFA8EA965F3</key>
        <string>RelayAudio_Create</string>
    </dict>
    <key>CFPlugInTypes</key>
    <dict>
        <key>443ABAB8-E7B3-491A-B985-BEB9187030DB</key>
        <array>
            <string>CA48F5E8-DC20-4AA0-A8CC-1CFA8EA965F3</string>
        </array>
    </dict>
</dict>
</plist>
PLIST
plutil -lint "$bundle/Contents/Info.plist" >/dev/null

if ! nm -gU "$bundle/Contents/MacOS/RelayAudio" | grep -q ' _RelayAudio_Create$'; then
    echo "the factory, RelayAudio_Create, is not exported" >&2
    exit 1
fi

if [[ -n "${RELAY_SIGN:-}" ]]; then
    codesign --force --options runtime --timestamp --sign "$RELAY_SIGN" "$bundle"
else
    codesign --force --sign - --timestamp=none "$bundle"
fi
codesign --verify --strict "$bundle"
echo "$bundle"
