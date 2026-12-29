---
name: relay-change
description: How any idea for Relay becomes something the owner can try and then ship - branch, pull request, a build they pick inside Relay, feedback, "ship it". Use at the start of every feature, fix or tweak, when there is feedback on one, and when the owner says ship it, merge it or looks good.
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

One idea, one branch, one pull request. Branch from an up-to-date `origin/main`; in a worktree when the main
checkout has other work in it. Nothing is committed to `main` itself. An idea that needs another one that is
not shipped yet branches from that one, and its pull request says so with its base.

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

1. Commit, push, and open the pull request. **Its title is the name in the list of builds**: what is different,
   in a few plain words, about 40 letters at most. "Quieter meters", not "Refactor meter.blood".
2. `bash tools/dev.sh`. It tests, builds, signs and publishes this branch as a build to try, in a few minutes.
   It takes the place of the branch's build before, and nobody else is offered it.
3. Tell the owner, in a few lines: "Pick **<the title>** under Builds", what to try, and anything that is not
   finished. Not what you did.

Feedback goes on the same branch and pull request: change it, push, `bash tools/dev.sh` again. Relay then shows
"New build" to them.

Builds to try keep their data in `%APPDATA%\Relay Dev` and share it with each other. So a build must cope with what
another one saved: new fields with defaults, no new meaning for old ones. If a build cannot start or cannot get
to the list, the owner is stuck on it until they run `Relay-Setup.exe` again: start it once here before
publishing changes to starting up, updating, the link between the window and the engine, or the page of builds.

## Shipping

"Ship it", "looks good" or "merge it" means: bring the branch up to date with `origin/main`, check and test
again, and squash-merge the pull request with its branch deleted. Then, on an up-to-date `main`,
`bash tools/dev.sh`: that takes the merged build off the list and makes `main` the build of everything shipped.
Point pull requests that were based on this one at `main`, and remove the worktree.

**Shipping is not releasing**: nobody else gets the change until a release, so do not start one, and say that it
goes out with the next.
