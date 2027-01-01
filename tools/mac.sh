#!/usr/bin/env bash
# Has GitHub's Mac build, sign and publish Relay for macOS (.github/workflows/mac.yml), and waits for it:
#
#   bash tools/mac.sh dev COMMIT [PR]    the build to try of COMMIT, pushed (PR 0, the default, is main)
#   bash tools/mac.sh release vVERSION   the Mac's files of that release, a draft or published
#   bash tools/mac.sh try COMMIT         only packs, kept with the run for three days
#
# tools/dev.sh and tools/release.sh run it after the Windows side. Ends as the run does. Needs gh.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
what="${1:?dev, release or try?}"
ref="${2:?which commit or tag?}"
pr="${3:-0}"

# The run is found by a name of its own.
id="$(date +%s)-$RANDOM"
gh workflow run mac.yml --ref "${RELAY_MAC_WORKFLOW_REF:-main}" -f what="$what" -f ref="$ref" -f pr="$pr" -f id="$id" >/dev/null
run=""
for _ in $(seq 60); do
  run="$(gh run list --workflow mac.yml --event workflow_dispatch --limit 30 --json databaseId,displayTitle \
    --jq ".[] | select(.displayTitle | endswith(\" $id\")) | .databaseId" | tr -d '\r')"
  [[ -z "$run" ]] || break
  sleep 2
done
[[ -n "$run" ]] || { echo "The Mac's run didn't start." >&2; exit 1; }
echo "The Mac: $(gh run view "$run" --json url --jq .url | tr -d '\r')"
wait_run() {
  # gh run watch can give up on a network error; the run's own conclusion is what counts.
  until [[ "$(gh run view "$run" --json status --jq .status | tr -d '\r')" == completed ]]; do
    gh run watch "$run" --interval 30 >/dev/null 2>&1 || sleep 30
  done
}
wait_run
# GitHub's Macs are sometimes all busy, and a job no runner took within 15 minutes is cancelled unstarted.
for _ in 1 2; do
  [[ "$(gh run view "$run" --json jobs --jq '[.jobs[].steps | length] | add // 0' | tr -d '\r')" == 0 ]] || break
  echo "No Mac was free. Again."
  gh run rerun "$run" >/dev/null
  sleep 5
  wait_run
done
[[ "$(gh run view "$run" --json conclusion --jq .conclusion | tr -d '\r')" == success ]] || {
  gh run view "$run" --log-failed 2>/dev/null | tail -n 40 >&2 || true
  echo "The Mac's run failed." >&2
  exit 1
}
echo "The Mac is done."
