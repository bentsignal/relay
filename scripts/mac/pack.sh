#!/usr/bin/env bash
# Builds, signs and packs Relay for macOS: bash scripts/mac/pack.sh VERSION FOLDER [DEV_JSON]
# (pack.sh hands over to this on a Mac.)
#
# What to publish ends up in FOLDER/release: Relay-Setup.pkg, the Velopack package and its feed,
# releases.osx.json. With DEV_JSON, which says what build it is, it is a build to try: it goes beside
# the programs as dev.json (ipc.dev_env), a link to Contents/Resources/dev.json.
#
# Needs what scripts/mac/build-app.sh needs, and vpk (dotnet tool install -g vpk). Signing, named once
# per checkout, is optional: without it everything is signed ad hoc, which only runs where macOS lets
# it (on the Mac that built it, or after right-clicking Open).
#   git config relay.macSign "Developer ID Application: ..."   the identity, already in the keychain
#   git config relay.macInstallerSign "Developer ID Installer: ..."
#   git config relay.notaryProfile NAME                        a notarytool keychain profile, or
#   git config relay.notaryKey FILE.p8                         an App Store Connect API key, with
#   git config relay.notaryKeyId ID; git config relay.notaryIssuer ISSUER
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
version="${1:?which version?}"
work="${2:?into which folder?}"
dev="${3:-}"

command -v vpk >/dev/null || { echo "Needs vpk: dotnet tool install -g vpk" >&2; exit 1; }
[[ ! -e "$work" ]] || { echo "$work is already there." >&2; exit 1; }
mkdir -p "$work/packed"
identity="$(git config --get relay.macSign || true)"
installer="$(git config --get relay.macInstallerSign || true)"
notary="$(git config --get relay.notaryProfile || true)"
notary_key="$(git config --get relay.notaryKey || true)"

RELAY_VERSION="$version" RELAY_SIGN="$identity" bash scripts/mac/build-app.sh >/dev/null
app="$work/Relay.app"
cp -R out/mac/Relay.app "$app"
# dev.json lives in Resources, linked from MacOS as vpk does sq.version: a plain file in MacOS keeps its
# signature in extended attributes, which vpk's zip loses, and the bundle is then no longer sealed.
if [[ -n "$dev" ]]; then
  cp -- "$dev" "$app/Contents/Resources/dev.json"
  ln -s ../Resources/dev.json "$app/Contents/MacOS/dev.json"
fi
cp LICENSE THIRD-PARTY-NOTICES.md "$app/Contents/Resources/"

# vpk puts its updater (UpdateMac) and sq.version into the bundle, so it signs UpdateMac and the bundle
# again: with the identity, or ad hoc ("-"), always with Relay's entitlements under the hardened runtime.
# Not deep, which would sign the engine again under a name made up per build (see build-app.sh).
sign=(--signAppIdentity "${identity:--}" --signEntitlements scripts/mac/relay.entitlements --signDisableDeep)
[[ -z "$installer" ]] || sign+=(--signInstallIdentity "$installer")
# vpk notarizes only through a keychain profile, which can't be stored where nobody answers the keychain's
# prompt; given an API key instead, an xcrun only vpk sees swaps the profile for the key.
if [[ -n "$notary_key" ]]; then
  export RELAY_NOTARY_KEY="${notary_key/#\~/$HOME}"
  export RELAY_NOTARY_KEY_ID="$(git config --get relay.notaryKeyId)" RELAY_NOTARY_ISSUER="$(git config --get relay.notaryIssuer)"
  shim="$(cd "$work" && pwd)/xcrun"
  mkdir -p "$shim"
  cat > "$shim/xcrun" <<'SHIM'
#!/usr/bin/env bash
[[ "$1 $2" == "notarytool submit" ]] || exec /usr/bin/xcrun "$@"
args=()
while [[ $# -gt 0 ]]; do
  if [[ "$1" == --keychain-profile ]]; then shift 2; else args+=("$1"); shift; fi
done
exec /usr/bin/xcrun "${args[@]}" --key "$RELAY_NOTARY_KEY" --key-id "$RELAY_NOTARY_KEY_ID" --issuer "$RELAY_NOTARY_ISSUER"
SHIM
  chmod +x "$shim/xcrun"
  export PATH="$shim:$PATH"
  notary=relay-api-key
fi
[[ -z "$notary" || -z "$identity" ]] || sign+=(--notaryProfile "$notary")
vpk pack -u Relay -v "$version" -p "$app" -e relay-engine --packTitle Relay --packAuthors "Bent Signal" \
  -o "$work/packed" --delta None --noPortable --skip-updates -x "${sign[@]}"

out="$work/release"
mkdir -p "$out"
cp -- "$work/packed/Relay-osx-Setup.pkg" "$out/Relay-Setup.pkg"
cp -- "$work/packed/Relay-$version-osx-full.nupkg" "$work/packed/releases.osx.json" "$out/"
# What the package holds is what updates install: it must open, and be sealed.
check="$work/check"
mkdir -p "$check"
unzip -q -o "$out/Relay-$version-osx-full.nupkg" -d "$check"
mv "$check/lib/app" "$check/Relay.app"
# Velopack stores links as files that say where they point.
find "$check/Relay.app" -name '*.__symlink' | while read -r f; do ln -s "$(cat "$f")" "${f%.__symlink}"; rm "$f"; done
codesign --verify --strict --deep "$check/Relay.app" || { echo "The packed Relay.app isn't sealed." >&2; exit 1; }
# The engine is the app's program (Local Network covers only that), and everything is signed as Relay.
[[ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleExecutable' "$check/Relay.app/Contents/Info.plist")" == relay-engine ]] \
  || { echo "The app's program isn't the engine." >&2; exit 1; }
# Without this the engine would exec itself and lose its menu bar item on macOS 27.
[[ "$(/usr/libexec/PlistBuddy -c 'Print :LSEnvironment:BLOOD_THREADS' "$check/Relay.app/Contents/Info.plist")" =~ ^[1-9][0-9]*$ ]] \
  || { echo "The package lost the engine's worker count." >&2; exit 1; }
for f in Relay relay-engine; do
  id="$(codesign -dv "$check/Relay.app/Contents/MacOS/$f" 2>&1 | sed -n 's/^Identifier=//p')"
  [[ "$id" == io.github.bentsignal.relay ]] || { echo "$f is signed as $id." >&2; exit 1; }
done
for f in Relay relay-engine relayctl UpdateMac sq.version; do
  [[ -e "$check/Relay.app/Contents/MacOS/$f" ]] || { echo "The package has no Contents/MacOS/$f." >&2; exit 1; }
done
[[ -n "$identity" ]] || echo "Signed ad hoc: say git config relay.macSign IDENTITY to sign for other Macs."
ls -l "$out"
