#!/usr/bin/env bash
# Publishes a build to try of the branch that is checked out: bash tools/dev.sh
#
# Relay lists it under Settings, Builds, by the title of the branch's pull request, in place of the one
# before. On `main` it is the build of everything that is shipped and not released. All of them are files of
# one prerelease on GitHub called `dev`, with the lists `dev.json` (Windows) and `dev.osx.json` (the Mac);
# copies that look for updates never see it. Builds of pull requests that are no longer open are taken off.
# GitHub builds, signs and publishes both systems' builds at once (tools/ci.sh, .github/workflows), with the
# same version and commit, and this waits for them. It runs on any computer with gh, git and python.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

[[ -z "$(git status --porcelain)" ]] || { echo "Commit everything first." >&2; exit 1; }
branch="$(git branch --show-current)"
git fetch --quiet origin
commit="$(git rev-parse HEAD)"
# What is on GitHub's main is main's build, whichever branch a worktree has it on.
if [[ "$branch" == main || "$commit" == "$(git rev-parse origin/main)" ]]; then
  [[ "$commit" == "$(git rev-parse origin/main)" ]] || { echo "Push main first, so that the build is of what is on GitHub." >&2; exit 1; }
  pr=0
else
  [[ "$commit" == "$(git rev-parse --verify --quiet "origin/$branch")" ]] || { echo "Push $branch first, so that the build is of what is on GitHub." >&2; exit 1; }
  pr="$(gh pr list --head "$branch" --state open --json number --jq '.[0].number // empty' | tr -d '\r')"
  [[ -n "$pr" ]] || { echo "$branch has no open pull request. Its title is the name the build gets." >&2; exit 1; }
fi
# Windows can have a python3 that only points at the Store, so take the first that runs.
py=""
for c in python3 python; do if "$c" -c "" 2>/dev/null; then py="$c"; break; fi; done
[[ -n "$py" ]] || { echo "Needs python." >&2; exit 1; }
repo="$(gh repo view --json nameWithOwner --jq .nameWithOwner | tr -d '\r')"

# One at a time, from every computer: all of them change the same lists. The lock is a ref on GitHub,
# refs/locks/dev, made only if it isn't there; one older than two hours was left by a publish that died.
tree="$(gh api "repos/$repo/git/commits/$commit" --jq .tree.sha | tr -d '\r')"
mine="$(gh api "repos/$repo/git/commits" -f message="Publishing a build to try" -f tree="$tree" \
  -f "author[name]=Relay" -f "author[email]=relay@users.noreply.github.com" --jq .sha | tr -d '\r')"
unlock() {
  [[ "$(gh api "repos/$repo/git/ref/locks/dev" --jq .object.sha 2>/dev/null | tr -d '\r')" != "$mine" ]] ||
    gh api -X DELETE "repos/$repo/git/refs/locks/dev" >/dev/null
}
until gh api "repos/$repo/git/refs" -f ref=refs/locks/dev -f sha="$mine" >/dev/null 2>&1; do
  held="$(gh api "repos/$repo/git/ref/locks/dev" --jq .object.sha 2>/dev/null | tr -d '\r')" || { sleep 5; continue; }
  since="$(gh api "repos/$repo/git/commits/$held" --jq .author.date | tr -d '\r')"
  if "$py" -c 'import sys, datetime as d; sys.exit(d.datetime.now(d.timezone.utc) - d.datetime.fromisoformat(sys.argv[1].replace("Z", "+00:00")) < d.timedelta(hours=2))' "$since"; then
    echo "A publish that died over two hours ago left its lock. Taking it."
    gh api -X DELETE "repos/$repo/git/refs/locks/dev" >/dev/null || true
    continue
  fi
  echo "Another build is being published. Waiting."
  sleep 30
done
work="$(mktemp -d)"
trap 'unlock; rm -rf -- "$work"' EXIT

gh release view dev >/dev/null 2>&1 || gh release create dev --prerelease --latest=false --target main --title "Builds to try" \
  --notes "Not releases. Relay offers these under Settings, Builds, to those who turn on builds that are not released yet."
assets="$(gh release view dev --json assets --jq '.assets[].name' | tr -d '\r')"
for name in dev.json dev.osx.json; do
  if grep -qx "$name" <<<"$assets"; then gh release download dev --pattern "$name" --dir "$work"; fi
done
gh pr list --state open --limit 200 --json number,title > "$work/open.json"
# One version for both systems' builds, after the higher of the two lists.
version="$("$py" tools/dev.py begin "$work" "$pr" | tr -d '\r')"
echo "Publishing $version of $commit."

bash tools/ci.sh windows dev "$commit" "$pr" "$version" & windows=$!
bash tools/ci.sh mac dev "$commit" "$pr" "$version" & mac=$!
failed=0
wait "$windows" || failed=1
wait "$mac" || failed=1
(( ! failed )) || { echo "Not everything was published: see the runs above. Each system's publish is tools/ci.sh SYSTEM dev $commit $pr $version." >&2; exit 1; }
gh release download dev --pattern dev.json --dir "$work" --clobber
"$py" tools/dev.py say "$work"
