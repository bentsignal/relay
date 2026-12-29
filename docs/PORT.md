# Porting Relay to Blood

Relay was rewritten from Rust in [Blood](https://blood-lang.org) 0.0.23. On Windows the Blood version
does everything the Rust one did: the mixer, virtual devices, devices on the network, video, the Relay
Camera, updates and the tray. On macOS the engine, the window, the menu bar item, the network and the
virtual devices run on the same shared packages (see *macOS* below). The Rust code is gone
from this branch; `main` still has it (`git show main:crates/...`) as the reference for the macOS port.

## Toolchain

- Blood 0.0.23 and its LLVM on `PATH`.
- The Blood language skill: `skills/blood/SKILL.md` in the Blood repository, and its `references/`. The
  compiler and every library are there too (`std/`, `pkg/`). `blood guide <topic>` and
  `blood map --sig 'std.*name*'` answer most questions.
- Iterate with `blood test <package>`; finish with `blood check <package> --all-errors`.
- Several agents work in this checkout at once. Give each its own store:
  `blood --db .blood/db-<package> test <package>`.

## Prior art

- Vial: a Windows app in Blood by the same owner. Win32, COM, WASAPI (`win/audio.blood`),
  D3D11 and desktop capture, Media Foundation encoding, the tray, a `pkg/ui` window, Velopack updates
  and signing. Relay's `win` package started as a copy of Vial's. Vial is on Blood 0.0.19, so its
  syntax can be a little older.
- spectrum-blood: a larger Blood app (macOS and Windows), ported from Rust the same way.

## Layout

One folder per package at the top of the repository (`workspace.blood` lists them):

| Package | Replaces | What it is |
| --- | --- | --- |
| `dsp` | `relay-dsp` | EQ, dynamics, meters, gain smoothing, resampler. Pure, tested. |
| `mixer` | `relay-mixer` | Graph, clock bridges, pipes between threads. Pure, tested. |
| `proto` | `relay-proto` | Engine and window messages, and their framing. |
| `ipc` | `relay-ipc` | The loopback link between the window and the engine. |
| `usbip` | `relay-usbip` | The USB Audio 2.0 device served over USB/IP. |
| `net` | `relay-net` | Discovery, identity, pairing, the encrypted transport, audio and video streams. |
| `codec` | `opus`, `nnnoiseless` | Opus and noise suppression. |
| `video` | `relay-video` | Screen and camera capture, encoding, decoding, the video window, Relay Camera. |
| `win` | `windows` crate code everywhere | Win32, COM, WASAPI, Media Foundation, the shell. |
| `mac` | `coreaudio`, `objc2` code | Core Audio devices and streams, the menu bar item, processes, locks. |
| `hal` | `relay-hal-plugin` | `RelayAudio.driver`, the AudioServerPlugIn, built with `--emit cdylib`. |
| `hal/check` (`halcheck`) | `examples/load_bundle.rs` | Loads a built driver through CFPlugIn and checks it. |
| `engine` | `relay-engine`, `relay-update` | `relay-engine.exe`: audio, network, video, the tray. |
| `app` | `relay-app` | `Relay.exe`: the window (`pkg/ui`). |

Packages that aren't Windows-only (`dsp`, `mixer`, `proto`, `usbip`, `net`, `codec`) never depend
on `win`; what they need from the system comes through `std.sys` or an argument.

## Decisions

- **Two programs, as before.** The engine runs from login and owns all audio, network and video, so
  closing the window never cuts sound. It also owns the tray icon: a click opens the window, the
  menu offers Open and Quit. The window's X closes the window only; Relay stays in the tray. Starting
  `Relay.exe` starts the engine when it isn't running, and a second `Relay.exe` brings the first
  window forward. This is how Vial behaves.
- **Engine and window talk over loopback TCP.** The engine listens on `127.0.0.1`, port 0, and writes
  the port and a random token to `engine.json` in the data folder; the window's first message carries
  the token. Each message is a 4-byte little-endian length and its JSON (`@derive(std.Json)`).
- **The network transport is Noise over one UDP socket.** `Noise_XX_25519_ChaChaPoly_SHA256`, built
  on `std.crypto` (X25519, ChaCha20-Poly1305, SHA-256, HKDF). A device's identity is its static X25519
  key; its ID is the start of the hex SHA-256 of that key. Pairing pins the other side's key. One
  socket listens and dials, so a device that dialed out can be answered through a firewall. On it:
  a reliable, ordered control channel; audio as unreliable datagrams; video frames split across
  datagrams, with a keyframe asked for when one is lost. Not compatible with the Rust version.
  Blood's crypto is unaudited; that is accepted for a LAN tool before 1.0.
- **Opus and noise suppression are C libraries**, built from pinned, hash-checked sources into static
  libraries with the LLVM above, and called through Blood's FFI. Everything else is Blood.
- **Updates and installs use Velopack**, as Vial does: `Relay-Setup.exe`. Relay's channels `stable` and
  `dev` are Velopack channels `win` and `win-dev`. Each channel's feed (`releases.<channel>.json`) sits
  on the fixed GitHub release `channels`; each package is a file of the release `v<version>`. Versions
  are three numbers for both channels. Changing channel installs the newest build of the new channel,
  even when it is older. `bash pack.sh VERSION FOLDER [CHANNEL]` makes a signed release.
- **The engine starts with Windows** through the `Run` key, set when Velopack installs or updates Relay
  and removed when it uninstalls.
- **Signing**: every program and the installer are signed with the owner's Azure Artifact Signing
  certificate by the script `git config relay.sign` names.
- **Settings start fresh.** The engine reads `config.json` when it can and starts from defaults when
  it can't, keeping the old file as `config.json.bak`.
- Blood files stay under 1,000 lines. Comments are plain and short, saying what isn't obvious, like the
  Rust code's.

## macOS

- **Seams, not forks.** The engine and the window call `win` as before. `win.Os` now also holds
  `mac.Api`, and the `win` functions the shared code calls (devices, streams, paths, processes) begin
  with `if std.os.target() is .MacOs { return mac_...() }`, which Blood prunes on Windows; the
  adapters are in `win/mac.blood`. So every `provide { win.Api, win.Call, ... }` in a `main` or a test
  also provides `mac.Api`. Mac-only engine and window code is in `engine/mac.blood` and `app/mac.blood`,
  entered from `main`. Windows `@c_fn` callbacks carry `@target(os: "windows")`, since a `@c_fn` is
  always built.
- **C only where Blood can't go**, kept small: `mac/native/audio.c` is the IOProc on Core Audio's
  realtime thread with a ring and a semaphore, and the device listeners; `mac/native/shell.m` is the
  menu bar item, AppKit's event loop, `NSWorkspace` and the microphone permission. The driver is all
  Blood.
- **The driver** keeps the Rust design: two devices on one host-clock timeline, *Relay* (visible) and
  *Relay Engine* (hidden), looped by sample-time rings with a seqlock per frame. Relay is listed only
  while the engine does IO on Relay Engine, so when the engine stops, macOS falls back to the
  hardware. Blood has no globals, so the driver allocates its state once and finds it from the
  pointer the server hands back on every call; counters use libSystem's `OSAtomic*`, single words are
  written whole behind `std.sync.fence`. The engine runs a duplex stream on Relay Engine
  (`mac_virt_task`).
- **One engine per user** is a `flock` on `<ipc name>.lock` in the data folder; a second window brings
  the first forward through another lock that holds the window's process ID.
- The menu bar item replaces the tray; the window's process is the Dock app.

## Things Blood does differently

- A task blocked in a C call (a Windows wait) keeps one of the task pool's slots, of which there are as
  many as processors, and the count is read only as a program starts. The engine starts itself again
  with `BLOOD_THREADS` raised, since every audio stream and the mixer wait inside Windows.
- `std.sys.Env` can't be used inside `fork`: read the environment first and pass the values in.
- Linear values can't be moved into `fork`; they go through a `std.sync.Channel`.
- On Windows, `Net.recv_upto` blocks even on a nonblocking socket, so reads first ask `Net.readable`
  how much is waiting. Links send a ping every second and give up after 5 s of silence.
- A broken file in any package stops every build in the workspace; agents build in their own worktree.
- `--emit cdylib` exports `@export` functions and every `@c_fn`, so code that only tests the driver
  lives in its own package. Calls from threads Blood didn't start just work.
- There are no atomic operations on raw memory, only `std.sync.Atomic<T>` inside Blood values; see
  the driver above.
