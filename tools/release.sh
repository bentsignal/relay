#!/usr/bin/env bash
# Builds, signs and publishes a release of Relay. There is one track: every installed copy offers the
# newest release here as an update. Builds to try are published by tools/dev.sh.
#
#   bash tools/release.sh                    the next version, published on GitHub
#   bash tools/release.sh --pack VERSION     only packs into dist/VERSION, for trying out
#
# A release is made on Windows, and GitHub's Mac adds the Mac's files to it (tools/mac.sh) before it is
# published. On a Mac with the release's tag checked out (git checkout vVERSION), the same command packs
# the Mac's files there and adds them, as before.
#
# Needs gh, and what pack.sh needs.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [[ "${1:-}" == --pack ]]; then
  version="${2:?which version?}"
  exec bash pack.sh "$version" "dist/$version"
fi

[[ -z "$(git status --porcelain)" ]] || { echo "Commit everything first." >&2; exit 1; }
if [[ "$(uname)" == Darwin ]]; then
  git fetch --quiet --tags --force origin
  tag="$(git describe --exact-match --tags --match 'v0.2.*' HEAD 2>/dev/null)" ||
    { echo "Release on Windows first, then check its tag out here: git checkout vVERSION" >&2; exit 1; }
  gh release view "$tag" >/dev/null || { echo "GitHub has no release $tag." >&2; exit 1; }
  version="${tag#v}"
  bash tools/test.sh
  bash pack.sh "$version" "dist/$version"
  gh release upload "$tag" "dist/$version/release"/*
  exit 0
fi
[[ "$(git branch --show-current)" == main ]] || { echo "Releases come from main." >&2; exit 1; }
git fetch --quiet --tags --force origin
git merge-base --is-ancestor origin/main HEAD || { echo "origin/main has commits that are not here. Pull first." >&2; exit 1; }
# Versions are 0.2.N, the first of them 0.2.0; builds to try are 0.0.N.
last="$(git tag --list 'v0.2.*' --sort=-v:refname | head -n 1)"
if [[ -z "$last" ]]; then version="0.2.0"; else version="0.2.$(( ${last##*.} + 1 ))"; fi
bash tools/test.sh
bash pack.sh "$version" "dist/$version"

git tag "v$version"
git push --quiet origin main "v$version"
# The installed copies read "latest", so the release appears only once every file is there.
notes=(--generate-notes)
[[ -z "$last" ]] || notes+=(--notes-start-tag "$last")
gh release create "v$version" "dist/$version/release"/* --draft --verify-tag --title "Relay $version" "${notes[@]}"
bash tools/mac.sh release "v$version"
gh release edit "v$version" --draft=false --latest
