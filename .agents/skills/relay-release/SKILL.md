---
name: relay-release
description: Release Relay to everyone who has it installed. Use when the owner asks for a release, to put it out, or to publish an update.
---

# Releasing Relay

There is one track: every installed copy offers the newest GitHub release as an update. The owner asks for
each release; shipped changes wait on `main` until then. Builds for the owner to try are not releases: those are
`bash tools/dev.sh`, as [relay-change](../relay-change/SKILL.md) says.

1. Be in the main checkout, on `main`, up to date with `origin/main`, with nothing uncommitted. If there are
   changes that are not yours, ask whose they are; do not commit or stash them.
2. See what goes out: `git log --oneline $(git describe --tags --abbrev=0 --match 'v0.2.*')..HEAD`.
3. `bash tools/release.sh`. It tests, builds, signs, packs with Velopack, tags the next `v0.2.N` (the first is
   `v0.2.0`), pushes and publishes. It takes a few minutes and ends with the release's address.
   - The files are signed by the script that `git config relay.sign` names. That works only on the owner's
     build computer. Never print, copy or commit anything it uses.
   - `bash tools/release.sh --pack 0.2.9` only packs, into `dist/0.2.9`.
   - If it stops half way, look at `git tag` and `gh release list` before running it again: a tag without a
     release has to go first, and so does `dist/VERSION`.
4. Try the update as users get it, unless Relay is installed for real on this computer: install the version
   before from `dist/OLD/release/Relay-Setup.exe --silent`, then `relayctl updates check` and
   `relayctl updates apply`, and see that `%LOCALAPPDATA%\Relay\current\sq.version` names the new one. GitHub
   takes up to half a minute to call it the latest.
5. Clean up: `%LOCALAPPDATA%\Relay\Update.exe --silent uninstall`, and the settings the test made
   (`%APPDATA%\Relay`).
6. If the owner has a Mac that packs (`vpk`, and `git config relay.macSign` for other Macs to open it), they
   or an agent there run `git checkout vVERSION && bash tools/release.sh`: it adds `Relay-Setup.pkg`,
   `Relay-0.2.N-osx-full.nupkg` and `releases.osx.json` to the same release. Until then Macs find no update.
7. Tell the owner the version number, so that they can see they have it (Settings, Updates), and what is new in
   it, in their words. No installer and no link to one: their Relay offers the update.

Every release has the same three files: `Relay-Setup.exe`, for people who get Relay for the first time,
`Relay-0.2.N-full.nupkg` and `releases.win.json`, for those who have it (and the Mac's three beside them). The site,
relay.bentsignal.com (`site/`), links to `Relay-Setup.exe` and `Relay-Setup.pkg` in the latest release by those
names, so they are never called anything else, and there is never one of a build to try. The site deploys from
`main` by itself when `site/` changes.
