# Relay

Free, open source audio and video routing for Windows and macOS. A modern replacement for VoiceMeeter that also sends audio and video between your devices on the same network.

- **Virtual devices.** Apps play to *Relay* and record from Relay's mic (*Line (Relay)* on Windows, so Windows doesn't apply voice processing to it). Relay mixes everything behind them.
- **Mixer.** Inputs (mics, apps, devices, other computers) feed outputs (speakers, headphones, Relay Mic, other computers), each with EQ, gate, compressor, limiter and noise suppression.
- **Your devices, connected.** Other computers running Relay show up on their own. Click Connect, allow it once on the other device, and they reconnect by themselves from then on. Connection health is always visible.
- **Video.** Send a screen or camera to another device. It opens in a low-latency viewer, and on Windows it's also a webcam (*Relay Camera*) for OBS, Discord and others.
- **Updates.** Relay updates itself. Pick *Stable* or *Dev* in Settings; a bad update rolls back automatically.

## Install

Download the latest build from [Releases](https://github.com/bentsignal/relay/releases/latest).

**Windows 10 and 11:** run `Relay-Setup.exe`. Relay installs for your user, adds itself to the Start menu and starts with Windows. It lives in the tray: click the icon to open the window, and closing the window leaves Relay running. The first time, it asks once for administrator rights to install its audio driver and firewall rule.

**macOS 14.2+ (Apple Silicon):** the macOS build is still the earlier Rust version while it is ported. Unzip `relay-macos-arm64.zip` and move *Relay* to Applications. The first time, open it from *System Settings → Privacy & Security → Open Anyway*. Relay asks once for your password to install its audio device.

Pick *Stable* or *Dev* updates in Settings.

## How it works

Relay is written in [Blood](https://blood-lang.org). Each folder is a package (`workspace.blood` lists them):

| Package | What it does |
| --- | --- |
| `engine` | `relay-engine.exe`. Starts at login, sits in the tray and owns all audio, network and video work, so closing the window never cuts your sound. |
| `app` | `Relay.exe`, the window. A remote control for the engine over a local connection. |
| `mixer` | Realtime mixer. Every device or stream joins through a clock bridge that converts sample rate and corrects drift, steering a resampler to keep latency low without glitches. |
| `dsp` | EQ, dynamics, metering and the resampler. |
| `usbip` | Windows virtual audio. A USB Audio 2.0 device served from user mode over USB/IP and plugged into the Microsoft-signed [usbip-win2](https://github.com/vadimgrn/usbip-win2) controller. No custom kernel driver. |
| `net` | Discovery (mDNS and a beacon), encrypted connections (Noise over UDP) with pairing, Opus audio, video frames, link health. |
| `codec` | Opus and RNNoise noise suppression. |
| `video` | Screen, window and camera capture, hardware H.264 encode and decode, the viewer, the Relay Camera. |
| `win` | Windows: audio devices, COM, Media Foundation, the shell. |
| `proto`, `ipc` | What the window and the engine say to each other, and how. |

The Rust code under `apps/` and `crates/` is the macOS version until it is ported, and the reference for that port.

## Build (Windows)

Needs Blood 0.0.23 and its LLVM on `PATH` ([docs/PORT.md](docs/PORT.md)).

```sh
bash build.sh                  # out/relay/Relay.exe and relay-engine.exe
blood test engine              # or any package
bash pack.sh 0.2.0 ../release  # signed installer, package and update feed
```

`pack.sh` also needs `vpk`, Python with `binary-refinery`, the Relay Camera DLL (`scripts/windows/build-camera.ps1`) and a signing script (`git config relay.sign PATH`).

For testing, `RELAY_DATA_DIR`, `RELAY_IPC_NAME`, `RELAY_NET_PORT` and `RELAY_NO_VIRTUAL` let two engines run side by side on one computer, and `RELAY_PEER_HINT` gives addresses to dial when discovery can't see a device.

## License

MIT. See [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for included components.
