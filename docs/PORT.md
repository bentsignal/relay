# Porting Relay to Blood

Relay is being rewritten from Rust in [Blood](https://blood-lang.org) 0.0.23, Windows first. The Rust
code under `apps/`, `crates/` and `tools/` is the reference until each part is replaced; it is deleted
when the Blood version does everything it did. macOS comes second, on the same shared packages.

## Toolchain

- Blood 0.0.23 in `S:\dev\tools\blood-0.0.23\bin`, its LLVM in `S:\dev\tools\blood-llvm\bin`. In Git Bash:
  `export PATH="/s/dev/tools/blood-0.0.23/bin:/s/dev/tools/blood-llvm/bin:$PATH"`.
- The Blood language skill: `S:\dev\blood\skills\blood\SKILL.md` and its `references/`. The compiler
  and every library are in `S:\dev\blood` (`std/`, `pkg/`). `blood guide <topic>` and
  `blood map --sig 'std.*name*'` answer most questions.
- Iterate with `blood test <package>`; finish with `blood check <package> --all-errors`.
- Several agents work in this checkout at once. Give each its own store:
  `blood --db .blood/db-<package> test <package>`.

## Prior art on this machine

- `S:\dev\vial`: a Windows app in Blood by the same owner. Win32, COM, WASAPI (`win/audio.blood`),
  D3D11 and desktop capture, Media Foundation encoding, the tray, a `pkg/ui` window, Velopack updates
  and signing. Relay's `win` package started as a copy of Vial's. Vial is on Blood 0.0.19, so its
  syntax can be a little older.
- `S:\dev\spectrum-blood`: a larger Blood app (macOS and Windows), ported from Rust the same way.

## Layout

One folder per package at the top of the repository (`workspace.blood` lists them):

| Package | Replaces | What it is |
| --- | --- | --- |
| `dsp` | `relay-dsp` | EQ, dynamics, meters, gain smoothing, resampler. Pure, tested. |
| `mixer` | `relay-mixer` | Graph, clock bridges, pipes between threads. Pure, tested. |
| `proto` | `relay-proto`, `relay-ipc` | Engine and window messages, and their framing. |
| `usbip` | `relay-usbip` | The USB Audio 2.0 device served over USB/IP. |
| `net` | `relay-net` | Discovery, identity, pairing, the encrypted transport, audio and video streams. |
| `codec` | `opus`, `nnnoiseless` | Opus and noise suppression. |
| `win` | `windows` crate code everywhere | Win32, COM, WASAPI, Media Foundation, the shell. |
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
- **Updates and installs use Velopack**, as Vial does: `Relay-Setup.exe`, channels `stable` and `dev`.
- **Signing**: every program and the installer are signed with the owner's Azure Artifact Signing
  certificate by the script `git config relay.sign` names (on this machine,
  `S:/dev/N-LOG/scripts/sign-files.ps1`).
- **Settings start fresh.** The engine reads `config.json` when it can and starts from defaults when
  it can't, keeping the old file as `config.json.bak`.
- Blood files stay under 1,000 lines. Comments are plain and short, saying what isn't obvious, like the
  Rust code's.
