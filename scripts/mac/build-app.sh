#!/usr/bin/env bash
# Builds Relay.app into out/mac: bash scripts/mac/build-app.sh
#
# Inside: the engine (Contents/MacOS/relay-engine), which is the app's own program, the window
# (Relay) and relayctl beside it, and the audio driver in Resources, which the engine installs when
# the user asks. The engine is the app's program because macOS's Local Network setting for an app
# covers that program (it caches its build UUID), and only programs answering to it; the engine
# outlives the window that may have started it. LaunchServices opens the window as
# `relay-engine --window`, which becomes the window. Needs Blood 0.0.23 and the
# Opus and RNNoise libraries (codec/native/build-macos.sh).
#
# RELAY_SIGN names a codesigning identity, such as "Developer ID Application: ..."; without it
# everything is signed ad hoc, which runs on this Mac only. RELAY_VERSION sets the version; it
# defaults to the one in engine/main.blood.
set -euo pipefail
cd "$(dirname "$0")/../.."
out=out/mac
app="$out/Relay.app"
version="${RELAY_VERSION:-$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' engine/main.blood)}"

# Give Blood its worker count at launch. Restarting with exec changes the process version
# LaunchServices registered, and macOS 27 then refuses the engine's menu bar item.
slots="$(sed -n 's/^priv const TASK_SLOTS: u32 = \([0-9]*\)$/\1/p' engine/main.blood)"
[[ "$slots" =~ ^[1-9][0-9]*$ ]] || { echo "Couldn't read TASK_SLOTS from engine/main.blood." >&2; exit 1; }

[[ -f codec/out/native/libopus.a ]] || bash codec/native/build-macos.sh
blood pkg fetch >/dev/null
mkdir -p "$out"
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
blood build app.main -o "$app/Contents/MacOS/Relay"
blood build engine.main -o "$app/Contents/MacOS/relay-engine"
blood build relayctl.main -o "$app/Contents/MacOS/relayctl"
bash scripts/mac/build-driver.sh "$app/Contents/Resources" >/dev/null
cp LICENSE THIRD-PARTY-NOTICES.md "$app/Contents/Resources/"

# The icon, from the 1024-pixel PNG.
icons="$out/relay.iconset"
rm -rf "$icons"
mkdir -p "$icons"
for size in 16 32 128 256 512; do
    sips -z $size $size assets/relay.png --out "$icons/icon_${size}x${size}.png" >/dev/null
    sips -z $((size * 2)) $((size * 2)) assets/relay.png --out "$icons/icon_${size}x${size}@2x.png" >/dev/null
done
# The small sizes as drawn for them, bolder than the big icon shrunk.
cp assets/icon/relay-16.png "$icons/icon_16x16.png"
cp assets/icon/relay-32.png "$icons/icon_16x16@2x.png"
cp assets/icon/relay-32.png "$icons/icon_32x32.png"
iconutil -c icns "$icons" -o "$app/Contents/Resources/Relay.icns"
# The menu bar item's picture, a template macOS draws in the menu bar's colour.
cp assets/icon/menubar.png assets/icon/menubar@2x.png "$app/Contents/Resources/"
rm -rf "$icons"

cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>en</string>
    <key>CFBundleExecutable</key>
    <string>relay-engine</string>
    <key>CFBundleIdentifier</key>
    <string>io.github.bentsignal.relay</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>Relay</string>
    <key>CFBundleDisplayName</key>
    <string>Relay</string>
    <key>CFBundleIconFile</key>
    <string>Relay</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>$version</string>
    <key>CFBundleVersion</key>
    <string>$version</string>
    <key>LSMinimumSystemVersion</key>
    <string>15.0</string>
    <key>LSApplicationCategoryType</key>
    <string>public.app-category.music</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>LSEnvironment</key>
    <dict>
        <key>BLOOD_THREADS</key>
        <string>$slots</string>
    </dict>
    <key>LSUIElement</key>
    <true/>
    <key>NSMicrophoneUsageDescription</key>
    <string>Relay mixes your microphones and other inputs, and sends them where you route them.</string>
    <key>NSAudioCaptureUsageDescription</key>
    <string>Relay can record what an app or a device plays, to mix it or send it to another computer.</string>
    <key>NSCameraUsageDescription</key>
    <string>Relay can send a camera to another computer.</string>
    <key>NSLocalNetworkUsageDescription</key>
    <string>Relay finds your other computers on the local network and sends sound and video to them.</string>
    <key>NSBonjourServices</key>
    <array>
        <string>_relay._udp</string>
    </array>
</dict>
</plist>
PLIST
plutil -lint "$app/Contents/Info.plist" >/dev/null

# Starting at login: the engine turns this agent on and off (SMAppService), and System Settings lists
# it under Login Items as Relay. It starts the engine apart and ends, so turning it off leaves Relay running.
mkdir -p "$app/Contents/Library/LaunchAgents"
cat > "$app/Contents/Library/LaunchAgents/io.github.bentsignal.relay.login.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>io.github.bentsignal.relay.login</string>
    <key>BundleProgram</key>
    <string>Contents/MacOS/relay-engine</string>
    <key>ProgramArguments</key>
    <array>
        <string>relay-engine</string>
        <string>--login</string>
    </array>
    <key>AssociatedBundleIdentifiers</key>
    <array>
        <string>io.github.bentsignal.relay</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>AbandonProcessGroup</key>
    <true/>
    <key>LimitLoadToSessionType</key>
    <string>Aqua</string>
    <key>ProcessType</key>
    <string>Interactive</string>
</dict>
</plist>
PLIST
plutil -lint "$app/Contents/Library/LaunchAgents/io.github.bentsignal.relay.login.plist" >/dev/null

# Inside out: the driver was signed by build-driver.sh, then the helper programs, then the bundle,
# which signs the engine as its program. With the hardened runtime a signed app needs entitlements
# for the microphone and camera. The window carries the app's identifier too, so everything is the
# one Relay in Privacy & Security, and a Developer ID identity keeps it granted from build to build.
# pack.sh keeps these signatures (vpk --signDisableDeep).
if [[ -n "${RELAY_SIGN:-}" ]]; then
    sign=(codesign --force --options runtime --timestamp --entitlements scripts/mac/relay.entitlements --sign "$RELAY_SIGN")
else
    sign=(codesign --force --sign - --timestamp=none)
fi
"${sign[@]}" --identifier io.github.bentsignal.relay "$app/Contents/MacOS/Relay"
"${sign[@]}" --identifier io.github.bentsignal.relay.relayctl "$app/Contents/MacOS/relayctl"
"${sign[@]}" "$app"
codesign --verify --strict --deep "$app"
echo "$app"
