#!/usr/bin/env bash
# Builds, signs and packs Relay for Windows: bash pack.sh VERSION FOLDER [DEV_JSON]
#
# What to publish ends up in FOLDER/release: Relay-Setup.exe, the Velopack package and its feed,
# releases.win.json. With DEV_JSON, which says what build it is, it is a build to try: it goes beside
# the programs as dev.json (ipc.dev_env), and tools/dev.sh publishes only its package.
# GitHub's runners run this (.github/workflows); run it alone only to try packing. On a Mac it hands over to
# scripts/mac/pack.sh, which packs for macOS.
#
# Needs what build.sh needs, the codec libraries (codec/native/build.sh), vpk (dotnet tool install -g vpk),
# python with binary-refinery (for the usbip-win2 files), the Relay Camera DLL
# (scripts/windows/build-camera.ps1), and the script that signs files, named once per checkout, such as
# scripts/windows/sign.ps1 with what it reads in the environment:
#   git config relay.sign C:/path/to/sign.ps1
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[[ "$(uname)" != Darwin ]] || exec bash scripts/mac/pack.sh "$@"
version="${1:?which version?}"
work="${2:?into which folder?}"
dev="${3:-}"

sign="$(git config --get relay.sign)" || { echo "Say what signs files: git config relay.sign PATH" >&2; exit 1; }
sign() { for f in "$@"; do powershell -NoProfile -ExecutionPolicy Bypass -File "$sign" -NoCache -Path "$(cygpath -w "$f")"; done; }
camera="target/camera/relay-camera.dll"
[[ -f "$camera" ]] || { echo "Build the camera first: powershell -File scripts/windows/build-camera.ps1" >&2; exit 1; }
[[ ! -e "$work" ]] || { echo "$work is already there." >&2; exit 1; }
mkdir -p "$work/app/usbip" "$work/app/camera" "$work/packed"
app="$work/app"

RELAY_VERSION="$version" bash build.sh
cp out/relay/Relay.exe out/relay/relay-engine.exe out/relay/relayctl.exe "$app/"
[[ -z "$dev" ]] || cp -- "$dev" "$app/dev.json"
python scripts/windows/fetch-usbip.py "$app/usbip"
cp scripts/windows/install-driver.ps1 scripts/windows/install-camera.ps1 "$app/usbip/"
cp "$camera" native/windows/virtual-camera/LICENSE-Windows-Camera-sample.txt "$app/camera/"
cp LICENSE THIRD-PARTY-NOTICES.md "$app/"
# Blood programs need Microsoft's C runtime, which a fresh Windows does not have.
# Build Tools install under Program Files (x86), Visual Studio itself (as on GitHub's runners) under Program Files.
runtime=("/c/Program Files"*"/Microsoft Visual Studio/"*/*/VC/Redist/MSVC/*/x64/*CRT/vcruntime140.dll)
cp -- "${runtime[-1]}" "$app/"
# What Windows runs elevated, and what Frame Server loads, are signed before they are packed.
sign "$app/usbip/install-driver.ps1" "$app/usbip/install-camera.ps1" "$app/camera/relay-camera.dll"

# vpk signs our programs, its updater and the installer as it makes them. The engine is the
# program Velopack starts: it opens the window, and runs from then on in the tray.
vpk pack -u Relay -v "$version" -p "$app" -e relay-engine.exe --packTitle Relay --packAuthors "Bent Signal" \
  -i assets/relay.ico -c win -r win-x64 -o "$work/packed" --delta None --noPortable --skipVeloAppCheck \
  --shortcuts StartMenuRoot \
  --signTemplate "powershell -NoProfile -ExecutionPolicy Bypass -File \"$sign\" -NoCache -Path {{file}}"

out="$work/release"
mkdir -p "$out"
cp -- "$work"/packed/*Setup.exe "$out/Relay-Setup.exe"
cp -- "$work"/packed/*-full.nupkg "$work/packed/releases.win.json" "$out/"
# vpk signs its own copies, so look at what the package holds.
check="$work/check"
mkdir -p "$check"
# GitHub's runners have no unzip.
python -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$(ls "$out"/*-full.nupkg)" "$check"
for f in "$out/Relay-Setup.exe" "$check"/lib/app/Relay.exe "$check"/lib/app/relay-engine.exe "$check"/lib/app/relayctl.exe "$check"/lib/app/camera/relay-camera.dll; do
  powershell -NoProfile -Command "if ((Get-AuthenticodeSignature -LiteralPath '$(cygpath -w "$f")').Status -ne 'Valid') { exit 1 }" \
    || { echo "$f is not signed." >&2; exit 1; }
done
ls -l "$out"
