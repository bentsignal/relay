#!/usr/bin/env bash
# Builds libopus and RNNoise as static libraries for the codec package on a Mac (Apple silicon):
# `bash codec/native/build-macos.sh`. The macOS twin of build.sh, from the same pinned sources.
#
# Downloads the sources into codec/out/download, checks their SHA-256, unpacks them into
# codec/out/src and compiles them with Xcode's clang into codec/out/native/lib{opus,rnnoise}.a,
# which codec/package.blood links (`lib_dirs: ["out/native"]`). Needs the Xcode Command Line Tools.
set -euo pipefail

here="$(cd "$(dirname "$0")/.." && pwd)"
out="$here/out"
dl="$out/download"
src="$out/src"
obj="$out/obj-macos"
lib="$out/native"

opus_ver=1.5.2
opus_url="https://downloads.xiph.org/releases/opus/opus-$opus_ver.tar.gz"
opus_sha=65c1d2f78b9f2fb20082c38cbe47c951ad5839345876e46941612ee87f9a7ce1
rnnoise_ver=0.2
rnnoise_url="https://github.com/xiph/rnnoise/releases/download/v$rnnoise_ver/rnnoise-$rnnoise_ver.tar.gz"
rnnoise_sha=90fce4b00b9ff24c08dbfe31b82ffd43bae383d85c5535676d28b0a2b11c0d37

cc="${CC:-clang}"
jobs="${JOBS:-8}"

fetch() {
  local url="$1" name="$2" sha="$3" file="$dl/$2"
  mkdir -p "$dl"
  if [ -f "$file" ] && echo "$sha  $file" | shasum -a 256 -c --status; then return; fi
  curl -fsSL --retry 3 "$url" -o "$file.part"
  if ! echo "$sha  $file.part" | shasum -a 256 -c --status; then
    echo "$name: SHA-256 mismatch (want $sha)" >&2
    rm -f "$file.part"
    exit 1
  fi
  mv "$file.part" "$file"
}

mk_list() {
  awk -v var="$2" '
    $1 == var && $2 == "=" { on = 1; $1 = ""; $2 = "" }
    on { line = $0; more = sub(/\\[ \t]*$/, "", line); n = split(line, w); for (i = 1; i <= n; i++) print w[i]; if (!more) on = 0 }
  ' "$1"
}

# Compiles the files on stdin (relative to $1) with flags $3... and archives them as $lib/lib$2.a.
build_lib() {
  local root="$1" name="$2"
  shift 2
  local dir="$obj/$name"
  rm -rf "$dir"
  mkdir -p "$dir" "$lib"
  printf '%s\n' "$@" > "$dir/flags.rsp"
  while read -r f; do
    printf '%s\0%s\0' "$root/$f" "$dir/$(echo "$f" | tr '/' '_' | sed 's/\.c$/.o/')"
  done | xargs -0 -n 2 -P "$jobs" sh -c '"$0" @"$1" -c "$2" -o "$3" || exit 255' "$cc" "$dir/flags.rsp"
  rm -f "$lib/lib$name.a"
  (cd "$dir" && ar rcs "$lib/lib$name.a" ./*.o)
  echo "built $lib/lib$name.a ($(ls "$dir"/*.o | wc -l | tr -d ' ') objects)"
}

fetch "$opus_url" "opus-$opus_ver.tar.gz" "$opus_sha"
fetch "$rnnoise_url" "rnnoise-$rnnoise_ver.tar.gz" "$rnnoise_sha"
rm -rf "$src"
mkdir -p "$src"
tar -xzf "$dl/opus-$opus_ver.tar.gz" -C "$src"
tar -xzf "$dl/rnnoise-$rnnoise_ver.tar.gz" -C "$src"

# macOS 15 on Apple silicon, as Blood's programs; no debug info.
common=(-arch arm64 -mmacosx-version-min=15.0 -O2 -w)

# libopus: float build, no DNN extensions. NEON is always there on arm64.
o="$src/opus-$opus_ver"
opus_flags=("${common[@]}" -DOPUS_BUILD -DVAR_ARRAYS -DHAVE_LRINTF -DENABLE_HARDENING
  -DOPUS_ARM_MAY_HAVE_NEON_INTR -DOPUS_ARM_PRESUME_NEON_INTR -DOPUS_ARM_PRESUME_AARCH64_NEON_INTR
  -I"$o" -I"$o/include" -I"$o/celt" -I"$o/silk" -I"$o/silk/float" -I"$o/src")
{
  (cd "$o" && mk_list opus_sources.mk OPUS_SOURCES && mk_list opus_sources.mk OPUS_SOURCES_FLOAT)
  for v in CELT_SOURCES CELT_SOURCES_ARM_NEON_INTR; do
    (cd "$o" && mk_list celt_sources.mk "$v")
  done
  for v in SILK_SOURCES SILK_SOURCES_ARM_NEON_INTR SILK_SOURCES_FLOAT; do
    (cd "$o" && mk_list silk_sources.mk "$v")
  done
} | build_lib "$o" opus "${opus_flags[@]}"

# RNNoise 0.2's release leaves out os_support.h, which it shares with Opus: it takes Opus's.
r="$src/rnnoise-$rnnoise_ver"
rnnoise_flags=("${common[@]}" -DRNNOISE_BUILD -DDISABLE_DEBUG_FLOAT -I"$r/include" -I"$r/src" -idirafter "$o/celt" -idirafter "$o/include")
(cd "$r" && mk_list Makefile.am RNNOISE_SOURCES) | build_lib "$r" rnnoise "${rnnoise_flags[@]}"

cp "$o/COPYING" "$lib/opus-COPYING.txt"
cp "$r/COPYING" "$lib/rnnoise-COPYING.txt"
