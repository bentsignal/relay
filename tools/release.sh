#!/usr/bin/env bash
# Publishes a release of Relay. There is one track: every installed copy offers the newest release here as
# an update. Builds to try are published by tools/dev.sh.
#
#   bash tools/release.sh                  the next version, published on GitHub
#   bash tools/release.sh --try            packs and signs main on both systems, publishing nothing
#   bash tools/release.sh --pack VERSION   only packs here, into dist/VERSION (pack.sh)
#
# It tags main, makes a draft release, and has GitHub build, test, sign and add each system's files at once
# (tools/ci.sh, .github/workflows); the release is published only when both are in it. It runs on any
# computer with gh and git.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [[ "${1:-}" == --pack ]]; then
  version="${2:?which version?}"
  exec bash pack.sh "$version" "dist/$version"
fi

both() {
  bash tools/ci.sh windows "$@" & local windows=$!
  bash tools/ci.sh mac "$@" & local mac=$!
  local failed=0
  wait "$windows" || failed=1
  wait "$mac" || failed=1
  return "$failed"
}

git fetch --quiet --tags --force origin
if [[ "${1:-}" == --try ]]; then
  both try "$(git rev-parse origin/main)" || { echo "Packing failed: see the runs above." >&2; exit 1; }
  echo "Both packed and signed. What they made stays with each run for three days."
  exit 0
fi

[[ -z "$(git status --porcelain)" ]] || { echo "Commit everything first." >&2; exit 1; }
[[ "$(git branch --show-current)" == main ]] || { echo "Releases come from main." >&2; exit 1; }
[[ "$(git rev-parse HEAD)" == "$(git rev-parse origin/main)" ]] || { echo "Push or pull first: a release is of what is on GitHub's main." >&2; exit 1; }

# Versions are 0.2.N, the first of them 0.2.0; builds to try are 0.0.N.
last="$(git tag --list 'v0.2.*' --sort=-v:refname | head -n 1)"
if [[ -z "$last" ]]; then version="0.2.0"; else version="0.2.$(( ${last##*.} + 1 ))"; fi
git tag "v$version"
git push --quiet origin "v$version"
# The installed copies read "latest", so the release appears only once every file is there.
notes=(--generate-notes)
[[ -z "$last" ]] || notes+=(--notes-start-tag "$last")
gh release create "v$version" --draft --verify-tag --title "Relay $version" "${notes[@]}"
both release "v$version" || {
  echo "v$version stays a draft: see the runs above. Fix the cause, and either add what is missing with" >&2
  echo "tools/ci.sh SYSTEM release v$version, or start again: gh release delete v$version --cleanup-tag --yes; git tag -d v$version" >&2
  exit 1
}
gh release edit "v$version" --draft=false --latest
echo "Relay $version is out."
