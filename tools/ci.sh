#!/usr/bin/env bash
# Has GitHub build, sign and publish Relay for one system (.github/workflows/windows.yml or mac.yml), and
# waits for it:
#
#   bash tools/ci.sh SYSTEM dev COMMIT [PR] [VERSION]   the build to try of COMMIT, pushed (PR 0, the default, is main)
#   bash tools/ci.sh SYSTEM release vVERSION            that system's files of the release, a draft or published
#   bash tools/ci.sh SYSTEM try COMMIT                  only packs and signs, kept with the run for three days
#
# SYSTEM is windows or mac. tools/dev.sh and tools/release.sh run it for both at once. Ends as the run does.
# Needs gh.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
system="${1:?windows or mac?}"
what="${2:?dev, release or try?}"
ref="${3:?which commit or tag?}"
pr="${4:-0}"
version="${5:-}"
case "$system" in
  windows) name="Windows" ;;
  mac) name="The Mac" ;;
  *) echo "windows or mac, not $system." >&2; exit 1 ;;
esac
workflow="$system.yml"
inputs=(-f what="$what" -f ref="$ref" -f pr="$pr")
[[ -z "$version" ]] || inputs+=(-f version="$version")

# The run is found by a name of its own.
id="$(date +%s)-$RANDOM"
gh workflow run "$workflow" --ref "${RELAY_CI_WORKFLOW_REF:-main}" "${inputs[@]}" -f id="$id" >/dev/null
run=""
for _ in $(seq 60); do
  run="$(gh run list --workflow "$workflow" --event workflow_dispatch --limit 30 --json databaseId,displayTitle \
    --jq ".[] | select(.displayTitle | endswith(\" $id\")) | .databaseId" | tr -d '\r')"
  [[ -z "$run" ]] || break
  sleep 2
done
[[ -n "$run" ]] || { echo "$name: the run didn't start." >&2; exit 1; }
echo "$name: $(gh run view "$run" --json url --jq .url | tr -d '\r')"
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
  echo "$name: no runner was free. Again."
  gh run rerun "$run" >/dev/null
  sleep 5
  wait_run
done
[[ "$(gh run view "$run" --json conclusion --jq .conclusion | tr -d '\r')" == success ]] || {
  gh run view "$run" --log-failed 2>/dev/null | tail -n 40 >&2 || true
  echo "$name: the run failed." >&2
  exit 1
}
echo "$name is done."
