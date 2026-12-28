#!/usr/bin/env bash
# Builds libopus and RNNoise as static libraries for the codec package: `bash codec/native/build.sh`.
#
# Downloads pinned release sources into codec/out/download, checks their SHA-256, unpacks them into
# codec/out/src and compiles them with Blood's clang into codec/out/native/{opus,rnnoise}.lib
# (all under out/, which .gitignore already covers). Run it from Git Bash on Windows with Blood's
# LLVM on PATH, or set CC. Needs the MSVC Build Tools and Windows SDK, which clang finds itself.
#
# Linking: codec/package.blood names `lib_dirs: ["out/native"]`, a directory inside the package,
# so `blood build` and `blood test` find the libraries with no LINK, LIB or /LIBPATH set. Build
# them once before the first `blood test codec` or `blood build` of a program that uses codec; a
# missing library shows up as a link error naming opus.lib or rnnoise.lib.
#
# Both libraries are compiled for x86-64-v3 (Haswell: AVX2 and FMA), the CPU Blood itself targets,
# so their SSE4.1 and AVX2 paths are always on and there is no run-time CPU detection.
set -euo pipefail

here="$(cd "$(dirname "$0")/.." && pwd)"
out="$here/out"
dl="$out/download"
src="$out/src"
obj="$out/obj"
lib="$out/native"

opus_ver=1.5.2
opus_url="https://downloads.xiph.org/releases/opus/opus-$opus_ver.tar.gz"
opus_sha=65c1d2f78b9f2fb20082c38cbe47c951ad5839345876e46941612ee87f9a7ce1
rnnoise_ver=0.2
rnnoise_url="https://github.com/xiph/rnnoise/releases/download/v$rnnoise_ver/rnnoise-$rnnoise_ver.tar.gz"
rnnoise_sha=90fce4b00b9ff24c08dbfe31b82ffd43bae383d85c5535676d28b0a2b11c0d37

# A path as Windows programs read it inside a response file.
win() { if command -v cygpath > /dev/null; then cygpath -m "$1"; else echo "$1"; fi; }

cc="${CC:-clang}"
# lld-link doubles as lib.exe when its first argument is -lib.
ar="${AR:-lld-link}"
jobs="${JOBS:-8}"

# Downloads $1 to $dl/$2 unless a copy with hash $3 is already there.
fetch() {
  local url="$1" name="$2" sha="$3" file="$dl/$2"
  mkdir -p "$dl"
  if [ -f "$file" ] && echo "$sha  $file" | sha256sum -c --status; then return; fi
  curl -fsSL --retry 3 "$url" -o "$file.part"
  if ! echo "$sha  $file.part" | sha256sum -c --status; then
    echo "$name: SHA-256 mismatch (want $sha)" >&2
    rm -f "$file.part"
    exit 1
  fi
  mv "$file.part" "$file"
}

# Prints the files a make variable lists, e.g. `mk_list opus_sources.mk OPUS_SOURCES`.
mk_list() {
  awk -v var="$2" '
    $1 == var && $2 == "=" { on = 1; $1 = ""; $2 = "" }
    on { line = $0; more = sub(/\\[ \t]*$/, "", line); n = split(line, w); for (i = 1; i <= n; i++) print w[i]; if (!more) on = 0 }
  ' "$1"
}

# Compiles the files on stdin (relative to $1) into $obj/$2 with flags $3..., then archives them as $lib/$2.lib.
build_lib() {
  local root="$1" name="$2"
  shift 2
  local dir="$obj/$name"
  rm -rf "$dir"
  mkdir -p "$dir" "$lib"
  # The flags go in a response file, so their paths must be spelled as Windows does (see win).
  printf '%s\n' "$@" > "$dir/flags.rsp"
  # One object per source; the path becomes the object name so equal basenames don't collide.
  while read -r f; do
    printf '%s\0%s\0' "$root/$f" "$dir/$(echo "$f" | tr '/' '_' | sed 's/\.c$/.obj/')"
  done | xargs -0 -n 2 -P "$jobs" sh -c '"$0" @"$1" -c "$2" -o "$3" || exit 255' "$cc" "$(win "$dir/flags.rsp")"
  (cd "$dir" && ls *.obj > files.rsp && "$ar" -lib -nologo -out:"$(win "$lib/$name.lib")" @files.rsp)
  echo "built $lib/$name.lib ($(wc -l < "$dir/files.rsp") objects)"
}

fetch "$opus_url" "opus-$opus_ver.tar.gz" "$opus_sha"
fetch "$rnnoise_url" "rnnoise-$rnnoise_ver.tar.gz" "$rnnoise_sha"
rm -rf "$src"
mkdir -p "$src"
tar -xzf "$dl/opus-$opus_ver.tar.gz" -C "$src"
tar -xzf "$dl/rnnoise-$rnnoise_ver.tar.gz" -C "$src"

# The dynamic UCRT, as Blood's own programs use; no debug info; x86-64-v3.
common=(--target=x86_64-pc-windows-msvc -march=x86-64-v3 -O2 -fms-runtime-lib=dll -w -D_CRT_SECURE_NO_WARNINGS)

# libopus: float build, no DNN extensions (deep PLC, DRED, OSCE), SIMD presumed.
o="$src/opus-$opus_ver"
opus_flags=("${common[@]}" -DOPUS_BUILD -DVAR_ARRAYS -DHAVE_LRINTF -DENABLE_HARDENING
  -DOPUS_X86_MAY_HAVE_SSE -DOPUS_X86_MAY_HAVE_SSE2 -DOPUS_X86_MAY_HAVE_SSE4_1 -DOPUS_X86_MAY_HAVE_AVX2
  -DOPUS_X86_PRESUME_SSE -DOPUS_X86_PRESUME_SSE2 -DOPUS_X86_PRESUME_SSE4_1 -DOPUS_X86_PRESUME_AVX2
  -I"$(win "$o")" -I"$(win "$o/include")" -I"$(win "$o/celt")" -I"$(win "$o/silk")" -I"$(win "$o/silk/float")" -I"$(win "$o/src")")
{
  (cd "$o" && mk_list opus_sources.mk OPUS_SOURCES && mk_list opus_sources.mk OPUS_SOURCES_FLOAT)
  for v in CELT_SOURCES CELT_SOURCES_SSE CELT_SOURCES_SSE2 CELT_SOURCES_SSE4_1 CELT_SOURCES_AVX2; do
    (cd "$o" && mk_list celt_sources.mk "$v")
  done
  for v in SILK_SOURCES SILK_SOURCES_SSE4_1 SILK_SOURCES_AVX2 SILK_SOURCES_FLOAT SILK_SOURCES_FLOAT_AVX2; do
    (cd "$o" && mk_list silk_sources.mk "$v")
  done
} | build_lib "$o" opus "${opus_flags[@]}"

# RNNoise with its bundled model (src/rnnoise_data.c), no x86 run-time dispatch.
r="$src/rnnoise-$rnnoise_ver"
rnnoise_flags=("${common[@]}" -DRNNOISE_BUILD -DDISABLE_DEBUG_FLOAT -I"$(win "$r/include")" -I"$(win "$r/src")")
(cd "$r" && mk_list Makefile.am RNNOISE_SOURCES) | build_lib "$r" rnnoise "${rnnoise_flags[@]}"

cp "$o/COPYING" "$lib/opus-COPYING.txt"
cp "$r/COPYING" "$lib/rnnoise-COPYING.txt"
