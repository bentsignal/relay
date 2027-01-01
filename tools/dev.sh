#!/usr/bin/env bash
# Publishes a build to try of the branch that is checked out: bash tools/dev.sh
#
# Relay lists it under Settings, Builds, by the title of the branch's pull request, in place of the one
# before. On `main` it is the build of everything that is shipped and not released. All of them are files of
# one prerelease on GitHub called `dev`, with the list, `dev.json`; copies that look for updates never see it.
# Builds of pull requests that are no longer open are taken off the list. On Windows it publishes Windows'
# build, then has GitHub's Mac build and publish the Mac's, on the list `dev.osx.json` (tools/mac.sh), and
# waits for it. On a Mac it publishes only the Mac's, as the Mac did before.
#
# Needs gh, python, and what pack.sh needs.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

[[ -z "$(git status --porcelain)" ]] || { echo "Commit everything first." >&2; exit 1; }
branch="$(git branch --show-current)"
git fetch --quiet origin
[[ "$(git rev-parse HEAD)" == "$(git rev-parse --verify --quiet "origin/$branch")" ]] || { echo "Push $branch first, so that the build is of what is on GitHub." >&2; exit 1; }
if [[ "$branch" == main ]]; then pr=0; else
  pr="$(gh pr list --head "$branch" --state open --json number --jq '.[0].number // empty')"
  [[ -n "$pr" ]] || { echo "$branch has no open pull request. Its title is the name the build gets." >&2; exit 1; }
fi

bash tools/test.sh
# Windows can have a python3 that only points at the Store, so take the first that runs.
py=""
for c in python3 python; do if "$c" -c "" 2>/dev/null; then py="$c"; break; fi; done
[[ -n "$py" ]] || { echo "Needs python." >&2; exit 1; }
if [[ "$(uname)" == Darwin ]]; then list=dev.osx.json; os=-osx; else list=dev.json; os=; fi
export RELAY_DEV_LIST="$list"

# One at a time: other worktrees publish too, and all of them change the same list.
lock="$(git rev-parse --path-format=absolute --git-common-dir)/relay-dev.lock"
[[ -z "$(find "$lock" -maxdepth 0 -mmin +30 2>/dev/null)" ]] || rmdir "$lock"
until mkdir "$lock" 2>/dev/null; do echo "Another build is being published. Waiting."; sleep 5; done
trap 'rmdir "$lock"' EXIT

work="dist/dev"
rm -rf -- "$work"
mkdir -p "$work"
gh release view dev >/dev/null 2>&1 || gh release create dev --prerelease --latest=false --target main --title "Builds to try" \
  --notes "Not releases. Relay offers these under Settings, Builds, to those who turn on builds that are not released yet."
assets="$(gh release view dev --json assets --jq '.assets[].name' | tr -d '\r')"
for name in dev.json dev.osx.json; do
  if grep -qx "$name" <<<"$assets"; then
    gh release download dev --pattern "$name" --dir "$work"
  fi
done
gh pr list --state open --limit 200 --json number,title > "$work/open.json"

version="$("$py" tools/dev.py begin "$work" "$pr")"
bash pack.sh "$version" "$work/build" "$work/this.json"
package="$work/build/release/Relay-$version$os-full.nupkg"
"$py" tools/dev.py list "$work" "$pr" "$version" "$package"

# The build first, then the list that names it, and only then away with what neither list names.
gh release upload dev "$package"
gh release upload dev "$work/$list" --clobber
other=dev.json; [[ "$list" != dev.json ]] || other=dev.osx.json
gh release download dev --pattern "$other" --dir "$work" --clobber 2>/dev/null || true
gh release view dev --json assets --jq '.assets[].name' | tr -d '\r' | { grep nupkg || true; } | while read -r name; do
  # grep reads the lists itself: piped from cat, an early match can kill cat, and with pipefail the
  # build would be taken for unlisted and deleted.
  grep -qF "\"$name\"" "$work"/dev*.json || gh release delete-asset dev "$name" --yes
done
"$py" tools/dev.py say "$work"
[[ "$(uname)" == Darwin ]] || bash tools/mac.sh dev "$(git rev-parse HEAD)" "$pr"
