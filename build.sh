#!/usr/bin/env bash
# Builds Relay into out/relay: `bash build.sh`. Windows only for now. Relay.exe is the window,
# relay-engine.exe the engine, relayctl.exe the command line (docs/CLI.md).
# Needs Blood 0.0.23 and its LLVM on PATH (AGENTS.md). RELAY_VERSION sets the version the
# programs and their file properties show; it defaults to the one in engine/main.blood.
set -euo pipefail
cd "$(dirname "$0")"
out=out/relay
mkdir -p "$out" out/res
# A fresh checkout builds the codec libraries first (a few minutes, once).
[[ -f codec/out/native/opus.lib ]] || bash codec/native/build.sh
version="${RELAY_VERSION:-$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' engine/main.blood)}"
numbers="$(echo "$version" | sed 's/[^0-9.].*//')"
IFS=. read -r a b c <<<"$numbers"
fileversion="${a:-0},${b:-0},${c:-0},0"

# The icon, and the name and version Windows shows for each program, as a file the linker takes.
resource() {
  local name="$1" title="$2"
  cat > "out/res/$name.rc" <<R
1 ICON "../../assets/relay.ico"
1 VERSIONINFO
FILEVERSION $fileversion
PRODUCTVERSION $fileversion
{
  BLOCK "StringFileInfo" { BLOCK "040904b0" {
    VALUE "CompanyName", "Bent Signal"
    VALUE "FileDescription", "$title"
    VALUE "ProductName", "Relay"
    VALUE "FileVersion", "$version"
    VALUE "ProductVersion", "$version"
    VALUE "OriginalFilename", "$name.exe"
  } }
  BLOCK "VarFileInfo" { VALUE "Translation", 0x409, 0x04b0 }
}
R
  llvm-rc -fo "out/res/$name.res" "out/res/$name.rc"
}

blood pkg fetch >/dev/null
resource Relay "Relay"
resource relay-engine "Relay engine"
resource relayctl "Relay command line"
# Windowed programs, so starting them brings no console along. Blood adds a name and version
# of its own to every program: of two, the linker keeps the first, which is ours.
gui="/SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup /FORCE:MULTIPLERES"
LINK="$gui $(cygpath -w "$PWD/out/res/relay-engine.res")" blood build engine.main --release -o "$out/relay-engine.exe"
LINK="$gui $(cygpath -w "$PWD/out/res/Relay.res")" blood build app.main --release -o "$out/Relay.exe"
# A console program, so a terminal shows what it prints.
LINK="/FORCE:MULTIPLERES $(cygpath -w "$PWD/out/res/relayctl.res")" blood build relayctl.main --release -o "$out/relayctl.exe"
