# Working on Relay

Free, open source audio and video routing for Windows (macOS next), in [Blood](https://blood-lang.org): a mixer
behind virtual devices, effects on every input and output, and sound and video between computers on the same
network. A modern replacement for VoiceMeeter, light and quiet: two small programs and no Electron.

The owner comes with ideas and tries what comes of them on another computer; this one is only for agents. While
Relay is still taking shape and shipped to nobody, work goes straight onto `main` in small, tested commits, and
`bash tools/dev.sh` on `main` has GitHub publish the one build the owner tries, **main**, inside Relay. A branch and pull
request only for an either/or the owner should compare, or when they ask. Do all of that without being asked, and
never tell them to run a file from here.

**Windows and macOS have the same features, always.** Every change lands on both in the same piece of work: built,
tested and published as **main** on each (`tools/dev.sh` has GitHub's Windows and Mac runners do both at once).
Something that can't work the same way on one of them gets that system's nearest equivalent, not a gap; if there is
none, say so to the owner rather than leave it out quietly.

- Making a change: [.agents/skills/relay-change](.agents/skills/relay-change/SKILL.md)
- Releasing: [.agents/skills/relay-release](.agents/skills/relay-release/SKILL.md). Only when the owner asks.
- Driving the running Relay from a terminal: `relayctl help`, [docs/CLI.md](docs/CLI.md).

This repository is public. Keep names, machine paths and keys out of it.

## What must stay true

- Sound never glitches. Nothing slow runs on the mixer thread: what it needs comes through the pipes and clock
  bridges in `mixer`. Every thread that moves sound is realtime (`mixer.Pacer.promote`, `win.sound_thread`:
  MMCSS "Pro Audio", a Mac's time-constraint policy), the engine's class is high, and chores and video give
  that back (`engine/pacer.blood`). `relayctl status` counts gaps in the sound; after a device starts, they don't grow.
- Closing the window never cuts the sound: the engine owns all audio, network and video, and the window is a
  remote control for it.
- Settings from older versions keep loading: new fields have defaults, old ones keep their meaning, and a field
  that goes away is read once more and moved to its new place (`channel` became `offer_builds`). A file that
  can't be read is kept beside as `config.json.bak`.
- A build to try never writes to the released Relay's data (`%APPDATA%\Relay`). It reads its settings once, to
  start from a copy.
- What the window can do, `relayctl` can do. A new `proto.Command` gets a verb, a line in `relayctl help` and in
  `docs/CLI.md`; `relayctl send` reaches any command meanwhile.
- The window, the engine and `relayctl` of one build speak the same `proto`. Add to it at the end and with
  defaults; raise `IPC_VERSION` when an older window could no longer understand the engine.
- Blood files stay under 1,000 lines. Comments are plain and short, and say what isn't obvious.

| Package | What it is |
| --- | --- |
| `dsp` | EQ, dynamics, meters, gain smoothing, resampler. Pure, tested. |
| `mixer` | The graph, clock bridges, pipes between threads. Pure, tested. |
| `proto` | What the window and the engine say to each other, and its framing. |
| `ipc` | The loopback link between them, and where Relay keeps its data (`ipc.data_dir`, builds to try). |
| `usbip` | Relay's virtual audio: a USB Audio 2.0 device served from user mode over USB/IP. |
| `net` | Discovery, identity, pairing, the encrypted transport, audio and video streams. |
| `codec` | Opus and noise suppression (C libraries, built by `bash codec/native/build.sh`). |
| `video` | Screen, window and camera capture, encoding, decoding, the viewer, the Relay Camera. |
| `videodemo` | `videodemo.exe capture\|camera\|loopback`: the video package on its own. |
| `win` | Win32, COM, WASAPI, Media Foundation, WinHTTP, the shell. |
| `mac` | Core Audio, AppKit, ScreenCaptureKit, VideoToolbox: the macOS side of what `win` does. |
| `hal` | `RelayAudio.driver`, the macOS virtual devices: an AudioServerPlugIn built with `--emit cdylib`. |
| `hal/check` | `halcheck`: loads a built driver through CFPlugIn, as macOS does, and checks it. |
| `engine` | `relay-engine.exe`: audio, network, video, updates, the tray. |
| `app` | `Relay.exe`: the window (`pkg/ui`). Its look is `theme.blood`. |
| `cli` | `relayctl.exe`: the command line ([docs/CLI.md](docs/CLI.md)). |

Packages that aren't Windows-only (`dsp`, `mixer`, `proto`, `usbip`, `net`, `codec`) never depend on `win`;
what they need from the system comes through `std.sys` or an argument.

## How the window should look

The mixer page is the model: controls first, few words. Show only what someone needs to do the thing in front of
them; explanations go in tooltips, or appear at the moment they help (an empty state, a first run, an error), not
as standing paragraphs. One clear thing to look at first on each page, then quieter detail. A control's label is
one or two words; a sentence on screen needs a reason to be there.

## How it fits together

- **Two programs.** The engine runs from login and sits in the tray: a click opens the window, the menu offers
  Open and Quit. The window's X closes the window only. Starting `Relay.exe` starts the engine when it isn't
  running, and a second `Relay.exe` brings the first window forward.
- **The window and the engine talk over loopback TCP.** The engine listens on `127.0.0.1`, port 0, and writes the
  port and a random token to `engine.json` in the data folder; the first message carries the token. Each message
  is a 4-byte little-endian length and its JSON. `relayctl` uses the same link.
- **The network transport is Noise over one UDP socket** (`Noise_XX_25519_ChaChaPoly_SHA256` on `std.crypto`). A
  device's identity is its static X25519 key, its id the start of the hex SHA-256 of it, and pairing pins the
  other side's key. One socket listens and dials, so a device that dialed out is answered through a firewall.
  On it: a reliable control channel, audio as datagrams, video frames split across datagrams with a keyframe
  asked for when one is lost. Blood's crypto is unaudited; that is accepted for a LAN tool before 1.0.
- **Opus and noise suppression are C libraries**, built from pinned, hash-checked sources with the LLVM below and
  called through Blood's FFI. Everything else is Blood.
- **Installs and updates use Velopack**, as Vial does (Vial is the owner's other Blood app, a clip recorder;
  Relay's `win` package started as a copy of its). `Relay-Setup.exe` installs for the user. The engine checks
  the latest GitHub release's `releases.win.json` every half hour, downloads, checks the hash, and offers
  "Restart to update" (`engine/updates.blood`, `engine/updating.blood`).
- **The engine starts with Windows** through the `Run` key, set when Velopack installs or updates Relay and
  removed when it uninstalls. The first start after an install also puts the install folder on the user's
  `PATH`, once, for `relayctl`.
- **Publishing** is GitHub's: `.github/workflows/windows.yml` and `mac.yml` test, build, sign, pack and publish,
  each on its system's runner, started and waited for by `tools/dev.sh` and `tools/release.sh` through
  `tools/ci.sh` from any computer with `gh`, so nothing needs this one. `bash tools/release.sh --try` packs and
  signs on both without publishing; `pack.sh` still packs on one computer by hand.
- **Signing**: Windows' programs, scripts and installer are signed with Azure Artifact Signing
  (`scripts/windows/sign.ps1`, through SignTool), the Mac's with the Developer ID and notarized, all from the
  repository's secrets (`RELAY_AZURE_*`, `RELAY_SIGNING_*`, `RELAY_MAC_*`, `RELAY_NOTARY_*`). `pack.sh` runs the
  script `git config relay.sign` names. The logs and the repository are public: never print, copy or commit
  anything signing uses, nor an account, an ID or a name it carries.

## Builds to try

With "Offer builds that are not released yet" on (Settings, Updates), Settings gets "Pick a build", and the page
Builds: the released Relay, one build for each open pull request under its title, and `main`. Picking one swaps
it in with Velopack's `Update.exe`, older or newer, and restarts Relay. `bash tools/dev.sh` publishes the branch
that is checked out: the files are in one GitHub prerelease, `dev`, with the lists `dev.json` and `dev.osx.json`;
copies that look for updates never see it, as it is never the latest release. Both systems' builds of a commit
get one version, and one publish runs at a time, from whatever computer, behind the ref `refs/locks/dev`.

A build to try has `dev.json` beside its programs (`ipc.dev_build`). Because of it, the engine, the window and
`relayctl` all keep their data in `%APPDATA%\Relay Dev` (`ipc.dev_env`), which starts with a copy of the released
Relay's settings and is forgotten when the released Relay switches to a build again. Builds to try share that
folder with each other, so one must cope with what another saved.

**Update all** (Settings, Updates; `relayctl updates all`) brings every connected, paired computer to what this
one runs, at its newest: the newest release, or the newest build of its build to try. Connected Relays tell each
other what they run (`proto.Runs`) as `Ctrl.App` messages, which the network passes on only from a paired
device; builds to try are matched by the commit `tools/dev.py` records, as Windows and the Mac number theirs
apart. Each downloads its own system's package; the others restart first, this one last. A computer taken onto
a build to try turns "Offer builds that are not released yet" on as well (`engine/sync.blood`,
`engine/syncing.blood`).

## Building and trying it out

- Blood 0.0.23 and its LLVM on `PATH`. The Blood skill (`skills/blood/SKILL.md` in the Blood repository and its
  `references/`), `blood guide <topic>` and `blood map --sig 'std.*name*'` answer most questions.
- `bash build.sh` builds `out/relay/Relay.exe`, `relay-engine.exe` and `relayctl.exe`.
- `bash tools/test.sh` checks everything (`blood check --all-errors`) and tests every package. While working,
  test one package with its own store: `blood --db .blood/db-<package> test <package>`. Several agents work at
  once; build in your own worktree, as a broken file in any package stops every build in the workspace.
- Run your own copy beside an installed Relay and other agents' copies with `RELAY_DATA_DIR` (a folder of your
  own), `RELAY_IPC_NAME` (a name of your own), `RELAY_NET_PORT` (a free UDP port) and `RELAY_NO_VIRTUAL=1` (no
  virtual devices). `relayctl` takes the same, and `relayctl start` and `relayctl quit` start and stop that copy.
  `RELAY_PEER_HINT` gives addresses to dial when discovery can't see a device, and `RELAY_NO_DISCOVERY=1` turns
  discovery off, so copies reach each other only where they are remembered. Stop only what you started.
- A file `dev.json` with `{}` in `out/relay` makes what you build there a build to try, with its data in
  `%APPDATA%\Relay Dev`. Take it away afterwards.
- The film that shows what Relay does is code in `tools/film`, made by `bash tools/film/make.sh OUT.mp4` with
  [Bloodshot](https://github.com/anomalyco/bloodshot), which brings a newer Blood of its own. The camera and the
  captions are in `main.blood`, what is in front of it in `scenes.blood`, the screen that
  flies over in pixels in `pixels.blood`, the screens in `assets.py`. Its sound is
  real recordings (`media`, sources in `sounds.py`), and every waveform and meter is drawn from them, so timing
  that changes in one changes in the other. Use `--build`, then `--stills` on the program to try it.
  Show the owner a preview first (`--layout-size --fps 30`, `BLOODSHOT_SPP=10`, 3 minutes; other sizes misplace the captions); the whole quality
  takes most of an hour and is for a film they have approved.
- Screenshots: `powershell -File tools/screenshot.ps1 -ProcId <pid> -Out shot.png` takes one of a window even
  behind others. Look at every page you changed.
- `bash pack.sh VERSION FOLDER` packs and signs; GitHub's runners run it. On Windows it needs the codec
  libraries, the Relay Camera (`scripts/windows/build-camera.ps1`), vpk, binary-refinery and a signer.

## Things Blood does differently

- A task blocked in a C call (a Windows wait) keeps one of the task pool's slots, of which there are as many as
  processors, counted as the program starts. The engine starts itself again with `BLOOD_THREADS` raised, since
  every audio stream and the mixer wait inside Windows.
- `std.sys.Env` can't be used inside `fork`: read the environment first and pass the values in.
- Linear values can't be moved into `fork`; they go through a `std.sync.Channel`.
- On Windows, `Net.recv_upto` blocks even on a nonblocking socket, so reads first ask `Net.readable` how much is
  waiting. Links send a ping every second and give up after 5 s of silence.
- Only a program's entry `main` may provide `std.Unsafe`, so a library has no `main`s (hence `videodemo`).
- A C function with variadic arguments (`open` with a mode) doesn't get them from Blood on Apple silicon; such
  calls go through a small C wrapper (`relay_open_private`).

- `--emit cdylib` exports `@export` functions and every `@c_fn`, so code that only tests the driver lives in its
  own package (`halcheck`). Calls from threads Blood didn't start just work.
- There are no atomic operations on raw memory, only `std.sync.Atomic<T>` inside Blood values; the driver uses
  libSystem's `OSAtomic*` and writes single words whole behind `std.sync.fence`.

## macOS

The engine, the window, the menu bar item, the network, the virtual devices and video run on the same shared
packages. The Rust version, the reference for the port, is in history (`git show 9de7184:crates/...`).

- **Seams, not forks.** The engine and the window call `win` as before. `win.Os` also holds `mac.Api`, and the
  `win` functions the shared code calls (devices, streams, paths, processes) begin with
  `if std.os.target() is .MacOs { return mac_...() }`, which Blood prunes on Windows; the adapters are in
  `win/mac.blood`, and video's in `video/mac.blood` and `video/mac_codec.blood`. So every
  `provide { win.Api, win.Call, ... }` in a `main` or a test also provides `mac.Api`. Mac-only engine and window
  code is in `engine/mac.blood` and `app/mac.blood`, entered from `main`. Windows `@c_fn` callbacks carry
  `@target(os: "windows")`, since a `@c_fn` is always built. Blood prunes only what sits right under
  `if std.os.target() is ...`: a Mac call behind a variable that is merely false on Windows still breaks the
  Windows build, which `tools/test.sh` doesn't catch; `bash build.sh` on Windows does.
- **C only where Blood can't go**, kept small: `mac/native/audio.c` is the IOProc on Core Audio's realtime thread
  with a ring and a semaphore, and the device listeners; `mac/native/shell.m` the menu bar item, AppKit's event
  loop, `NSWorkspace` and the microphone permission; `mac/native/video.m` the ScreenCaptureKit and camera
  delegates that keep the newest picture, and the viewer window (`AVSampleBufferDisplayLayer`, which also
  decodes). VideoToolbox encoding and everything around it is Blood.
- **The driver** has a hidden *Relay Engine* device with 8 channels each way and up to four speakers and four
  microphones, one stereo device each, all on one host-clock timeline and looped by sample-time rings with a
  seqlock per frame: speaker k reaches Relay Engine's input channels 2k and 2k+1, and the same output channels
  feed microphone k. The engine names them through Relay Engine's custom property `rnam` (a line per slot, as
  `VirtShared.wanted` has them); a device is listed only while it has a name and the engine does IO, so when
  the engine stops, macOS falls back to the hardware. Their UIDs (`relay.device.speaker.N`, `relay.device.mic.N`)
  follow the slot, so a renamed device stays the default. Blood has no globals, so the driver allocates its state
  once and finds it from the pointer the server hands back on every call (`mac_virt_task` is the engine's side).
  macOS has no volume per app, so the driver keeps one for its speakers (`hal/apps.blood`, property `rapp`).
- **Recording what the Mac plays** (an output device's sound, one app's) is a Core Audio process tap in a
  private aggregate device of its own (`mac/native/tap.m`), which the IOProc records like any device.
- **One engine per user** is a `flock` on `<ipc name>.lock` in the data folder; a second window brings the first
  forward through another lock that holds the window's process ID.
- **The engine is Relay.app's own program** (`CFBundleExecutable` is `relay-engine`; the window, `Relay`, is the
  helper beside it). macOS's Local Network setting covers an app's own program (it caches that program's build
  UUID) and whatever answers to it, and the engine outlives the window, so the engine had to be that program.
  Opening Relay.app (the Finder, the installer, an update) starts the engine, which opens the window as before.
- The menu bar item replaces the tray. Relay is never in the Dock: the bundle is `LSUIElement` and the window
  turns itself into an accessory app. The engine stops in good order on a Quit AppleEvent, and keeps AppKit from
  terminating it for having no windows. Its Open (and opening Relay.app from the Finder, which reaches the
  engine as a reopen) has LaunchServices start a new instance as `relay-engine --window`, which `exec`s the
  window, or brings the one that holds the window lock forward and has it show itself (`.Show`). A program
  inside the bundle starts the engine apart (`mac.open_path`: its own session, and responsible for itself),
  so it is judged as Relay even after what started it ends; a loose one stays with its terminal.
- **Starting at login** is the launch agent `Contents/Library/LaunchAgents/io.github.bentsignal.relay.login.plist`,
  which the engine registers through `SMAppService` (Login Items lists it as Relay), and turns on once after an
  install. It runs `relay-engine --login`, which starts the engine apart and ends, so turning it off leaves Relay
  running.
- **Updates** work as on Windows, from Velopack's `osx` channel: `releases.osx.json` in the latest release,
  `dev.osx.json` for builds to try, the packages in `~/Library/Caches/Relay/packages`, and Velopack's `UpdateMac`
  in `Contents/MacOS` swapping the bundle (`mac/http.blood` fetches through `NSURLSession`). The window is
  signed with the app's identifier too, so everything is the one Relay there.
- **Publishing** is GitHub's, as Windows' is: `.github/workflows/mac.yml`, on a macOS runner, tests, builds,
  signs with the Developer ID identities, notarizes, packs and publishes, beside `windows.yml`; a release is
  published only when both systems' files are in it. `bash tools/ci.sh mac try COMMIT` only packs, to try a
  change to packing. The logs are public: keep identities, the team and keys out of them.
- **Packing on a Mac** still works: `pack.sh` hands over to `scripts/mac/pack.sh` there, which signs with what
  `git config relay.macSign` names (a Developer ID Application identity in the keychain; `relay.macInstallerSign`,
  and `relay.notaryProfile` or `relay.notaryKey` beside it), and otherwise ad hoc, which runs only on that Mac
  and is a new app to macOS's permissions each build.
- **Building**: `bash scripts/mac/build-app.sh` makes `out/mac/Relay.app` (window, engine, driver, signed ad hoc,
  or with the identity `RELAY_SIGN` names); `bash scripts/mac/build-driver.sh` only the driver, and
  `bash scripts/mac/install-driver.sh` installs it, which needs an administrator's password.
- **Permissions** (Microphone, Camera, Screen Recording, System Audio Recording, Local Network) are asked for by
  the app bundle. Core Audio waits, without returning, on a device with inputs until the microphone prompt is
  answered, and on a tap until the system audio one is, so inside the bundle the engine asks first and reports
  "waiting for permission" instead. A program run outside a bundle is
  judged as the terminal that started it: when testing, give the engine a config whose devices have no inputs.
  Without Local Network, sends to the LAN fail (`EHOSTUNREACH`) and only loopback works, so two copies on one Mac
  find each other with `RELAY_PEER_HINT=127.0.0.1:<port>`. Engineering notes are in [docs/NOTES.md](docs/NOTES.md).
- **The Mac is the owner's own computer, and they may be at it.** A test copy never plays to its speakers or
  headphones: give it outputs that go nowhere audible (a network output, or no device), and never `relayctl
  play` to a real device there. A copy's sound skips the Mac's volume and mute keys.
