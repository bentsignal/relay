---
name: relay-release
description: Release Relay to everyone who has it installed. Use when the owner asks for a release, to put it out, or to publish an update.
---

# Releasing Relay

There is one track: every installed copy offers the newest GitHub release as an update. The owner asks for
each release; shipped changes wait on `main` until then. Builds for the owner to try are not releases: those are
`bash tools/dev.sh`, as [relay-change](../relay-change/SKILL.md) says.

1. Be on `main`, the same as `origin/main`, with nothing uncommitted. If there are changes that are not yours,
   ask whose they are; do not commit or stash them.
2. See what goes out: `git log --oneline $(git describe --tags --abbrev=0 --match 'v0.2.*')..HEAD`.
3. `bash tools/release.sh`. It tags the next `v0.2.N` (the first is `v0.2.0`), pushes the tag, makes a draft
   release, has GitHub's Windows and Mac runners test, build, sign, pack and add their files at once
   (`tools/ci.sh`; `.github/workflows/windows.yml` and `mac.yml`), and publishes when both are in. It takes
   about half an hour, and nothing heavy runs here.
   - Signing is the runners', from the repository's secrets. Never print, copy or commit anything it uses.
   - `bash tools/release.sh --try` packs and signs `main` on both without publishing, to try a change to
     packing or signing; `bash tools/release.sh --pack 0.2.9` only packs here, into `dist/0.2.9`.
   - If a run fails, the release stays a draft and the command says how to go on: fix the cause, then
     `bash tools/ci.sh SYSTEM release vVERSION` and `gh release edit vVERSION --draft=false --latest`, or delete
     the draft and its tag and start again.
4. Try the update as users get it, unless Relay is installed for real on this computer: install the version
   before (`gh release download vOLD --pattern Relay-Setup.exe`, then `Relay-Setup.exe --silent`), then
   `relayctl updates check` and `relayctl updates apply`, and see that `%LOCALAPPDATA%\Relay\current\sq.version`
   names the new one. GitHub takes up to half a minute to call it the latest.
5. Clean up: `%LOCALAPPDATA%\Relay\Update.exe --silent uninstall`, and the settings the test made
   (`%APPDATA%\Relay`).
6. Tell the owner the version number, so that they can see they have it (Settings, Updates), and what is new in
   it, in their words. No installer and no link to one: their Relay offers the update.

Every release has the same three files: `Relay-Setup.exe`, for people who get Relay for the first time,
`Relay-0.2.N-full.nupkg` and `releases.win.json`, for those who have it (and the Mac's three beside them). The site,
relay.bentsignal.com (`site/`), links to `Relay-Setup.exe` and `Relay-Setup.pkg` in the latest release by those
names, so they are never called anything else, and there is never one of a build to try. The site deploys from
`main` by itself when `site/` changes.
