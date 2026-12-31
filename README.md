<p align="center">
  <img src="site/public/og.jpg" alt="Relay: free audio and video routing for Windows and Mac" width="100%">
</p>

<br>

<p align="center">
  <a href="https://relay.bentsignal.com">
    <img src="assets/download.svg" alt="Download" height="54">
  </a>
</p>

<br>

<p align="center">
  Free, open source audio and video routing for Windows and macOS: a modern replacement for VoiceMeeter that also sends sound and video between your computers.
</p>

<br>

- **Virtual devices.** Apps play to *Relay* and record from Relay's mic (*Line (Relay)* on Windows, so Windows doesn't apply voice processing to it). Relay mixes everything behind them.
- **Mixer.** Inputs (your microphones, the sound of your computer or of one app, other computers) are sent to outputs grouped by who hears them: *You hear* (speakers and headphones, tagged A1, A2…), *Apps hear* (Relay Mic, what Discord or OBS use as their microphone: B1…) and other computers (N1…). Each has EQ, gate, compressor, limiter and noise suppression, with presets, a graph to drag and every value typeable.
- **Help with levels.** *Set up my mic* listens to the room and your voice, then sets the gain, noise suppression, gate, compressor and EQ, and plays you back to ask how it sounds. *Why is it quiet or loud?* shows every volume on the way to an output, from an app's own volume in Windows to the speakers', and fixes what is set badly.
- **Your devices, connected.** Other computers running Relay show up under *Other computers*. Click Connect, allow it once on the other device, and they reconnect by themselves from then on.
- **Video.** Send a screen or camera to another device. It opens in a low-latency viewer, and on Windows it's also a webcam (*Relay Camera*) for OBS, Discord and others.
- **Updates.** Relay updates itself from the latest release here. To try changes before they are released, turn on *Offer builds that are not released yet* in Settings and pick one under *Builds*; a build to try keeps its settings apart from yours. With other computers connected, *Update all* brings every one of them to the same Relay in one click.
- **A command line.** `relayctl` changes everything the window can, from a terminal or a script ([docs/CLI.md](docs/CLI.md)).

## Install

Download the latest build from [relay.bentsignal.com](https://relay.bentsignal.com) or [Releases](https://github.com/bentsignal/relay/releases/latest).

**Windows 10 and 11:** run `Relay-Setup.exe`. Relay installs for your user, adds itself to the Start menu and starts with Windows. It lives in the tray: click the icon to open the window, and closing the window leaves Relay running. The first time, it asks once for administrator rights to install its audio driver and firewall rule.

**macOS 15 and later, Apple silicon:** run `Relay-Setup.pkg` from a release that has one, or build `Relay.app` yourself (below). Relay lives in the menu bar. The first time, macOS asks whether Relay may use the microphone and the local network; allow both. Sending a screen or a camera asks for Screen Recording or Camera access the first time. *Install* in the window installs the audio driver that makes the Relay devices, which needs an administrator's password once.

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
| `mac` | macOS: Core Audio devices and streams, the menu bar, processes, screen and camera capture, the viewer window. |
| `hal` | macOS virtual audio: `RelayAudio.driver`, an AudioServerPlugIn written in Blood. Its *Relay* device is listed only while the engine runs. |
| `proto`, `ipc` | What the window and the engine say to each other, and how. |

## Build (Windows)

Needs Blood 0.0.23 and its LLVM on `PATH` ([AGENTS.md](AGENTS.md)).

```sh
bash build.sh                  # out/relay/Relay.exe, relay-engine.exe and relayctl.exe
bash tools/test.sh             # checks and tests every package
bash pack.sh 0.2.0 ../release  # signed installer, package and update feed
```

`pack.sh` also needs `vpk`, Python with `binary-refinery`, the Relay Camera DLL (`scripts/windows/build-camera.ps1`) and a signing script (`git config relay.sign PATH`).

## Build (macOS)

Needs Blood 0.0.23 and Xcode's command line tools, on macOS 15 or later with Apple silicon.

```sh
bash codec/native/build-macos.sh          # Opus and RNNoise, once
bash scripts/mac/build-app.sh             # out/mac/Relay.app, with the engine, relayctl and the driver inside
bash scripts/mac/build-driver.sh          # just the driver: out/mac/RelayAudio.driver
bash scripts/mac/install-driver.sh        # installs it by hand (sudo) and restarts Core Audio
blood build halcheck.main -o out/mac/hal-check && out/mac/hal-check out/mac/RelayAudio.driver
```

`hal-check` loads the built driver as Core Audio would and moves sound through it, without installing it. `RELAY_SIGN="Developer ID Application: ..."` signs with that identity; without it everything is signed ad hoc, which runs on the Mac that built it.

For testing, `RELAY_DATA_DIR`, `RELAY_IPC_NAME`, `RELAY_NET_PORT` and `RELAY_NO_VIRTUAL` let two engines run side by side on one computer, and `RELAY_PEER_HINT` gives addresses to dial when discovery can't see a device.

## License

MIT. See [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for included components.
