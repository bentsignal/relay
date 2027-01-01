---
name: relay-change
description: How any idea for Relay becomes something the owner can try - straight onto main, and the build main they pick inside Relay; a pull request only for an either/or. Use at the start of every feature, fix or tweak, when there is feedback on one, and when the owner says ship it, merge it or looks good.
---

# Changing Relay

Read `AGENTS.md` first.

The owner brings ideas and tries results. Everything between is yours, without being asked: a branch, a pull
request, and a build of it that they pick by name in the Relay on **their own computer**. This computer is only
for agents. Never hand over a path, an `.exe`, an installer or a link to one, or a command to run: they have
Relay, and everything reaches them inside it. Something to try is a name under **Builds** (Settings, Updates,
Pick a build); something released is a version number, which their Relay offers as an update. If neither works
for a change, fix that; do not make another way in.

## Starting

While Relay is shipped to nobody (the owner says when that changes), changes go straight onto `main`: pull,
make the change in small working commits, push. Several agents at once each work in their own worktree on a
branch of their own and the lead merges them into `main` quickly; nothing waits as a pull request. A pull request
and its own build only for an either/or the owner should compare side by side, or when they ask for one.

## Making it

1. Fix the cause. For anything slow or uneven, measure before and after.
2. `blood check --all-errors`, and the tests of the packages you touched. Test new logic where it can be tested
   without a window or a device: `dsp`, `mixer`, `proto`, `net`, and the pure parts of `engine` and `app`.
3. Build it and use it, here, as your own copy (`AGENTS.md`, Building and trying it out). Take a screenshot of
   every page that changed and look at it. `relayctl` sets things up and reads levels (`relayctl meters`)
   without clicking.
4. After any change to sound, route something through and check that it arrives at the level it should, with
   `relayctl meters`, and that `relayctl status` shows no late blocks.
5. Keep each file's line endings, and update `README.md`, `AGENTS.md` and `docs/CLI.md` where they are no longer
   true.

## Handing it over

1. On an up-to-date `main` with everything merged and pushed: `bash tools/dev.sh`. It has GitHub's Windows and
   Mac runners test, build, sign and publish `main` at once as the build **main** to try, in place of the one
   before, and waits for them (about 20 minutes; nothing heavy runs here). If one system's fails, fix it, and
   the command it prints (`bash tools/ci.sh SYSTEM dev COMMIT 0 VERSION`) publishes that one alone.
2. Tell the owner, in a few lines: "Pick **main** under Builds" (or that Relay shows "New build"), what to try,
   and anything that is not finished. Not what you did.

For a pull request the owner asked for, its title is its name in the list of builds (a few plain words), and
`bash tools/dev.sh` on its branch publishes it; feedback goes on the same branch.

Builds to try keep their data in `%APPDATA%\Relay Dev` and share it with each other. So a build must cope with what
another one saved: new fields with defaults, no new meaning for old ones. If a build cannot start or cannot get
to the list, the owner is stuck on it until they run `Relay-Setup.exe` again: start it once here before
publishing changes to starting up, updating, the link between the window and the engine, or the page of builds.

## Shipping

A pull request the owner likes ("ship it", "merge it"): bring it up to date with `origin/main`, test again, merge
it, delete its branch, and `bash tools/dev.sh` on `main`.

**Shipping is not releasing**: nobody else gets the change until a release, so do not start one unless asked.
