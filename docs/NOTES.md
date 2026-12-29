# Engineering notes

Things that aren't obvious from the code.

## Windows virtual audio

- Relay's devices are a USB Audio 2.0 device served by the engine over USB/IP on `127.0.0.1:3250` and plugged into the Microsoft-signed usbip-win2 controller (installed once by `scripts/windows/install-driver.ps1`). When the engine exits or crashes, the device disappears and Windows falls back to the hardware.
- **Voice processing.** Windows 11 attaches *Voice Clarity* (noise suppression) to microphones that have no effects of their own. It erases steady sounds, so music routed into Relay's mic was silenced within a second. The capture side therefore enumerates as a **line input** (USB terminal type `0x0603`, "Line (Relay)"), which Windows leaves alone. Disabling enhancements (`PKEY_AudioEndpoint_Disable_SysFx`) did not remove it; RAW-mode capture showed the signal was intact.
- **Stale reattach loops.** If an engine is killed, usbip-win2 keeps retrying the import in the background. Each retry that reaches a newer engine is rejected, but it also resets the device Windows is streaming to (the stream stops every few seconds). The engine runs `usbip attach --stop-all` before attaching. The per-device `--stop` form returns "The parameter is incorrect".
- The engine sets Relay's endpoints to full volume with effects off. Relay's faders control the level.
- New USB audio devices become the Windows default when they appear. The first-run layout is chosen before the virtual devices attach, so it picks the real hardware.

## Network

- Windows often puts the LAN in the **Public** firewall profile. The firewall rule covers every profile; pairing still needs an explicit Allow.
- Without the rule, inbound traffic is blocked. Paired devices remember their last addresses and both ends keep dialing, which gets through firewalls that admit replies to outbound traffic. First discovery still needs the rule (the engine shows "Windows Firewall is blocking Relay" with a Fix button).
- One UDP socket listens and dials, so the source address of an incoming connection is also where that device listens.
- Blood's `bind` on Windows asks for exclusive use of the port, which a shared port (the beacon's 47801, mDNS's 5353 that Windows' own responder holds) refuses. The engine binds the discovery sockets itself with `SO_REUSEADDR` (`engine/sockets.blood`).

## Measured (this dev PC, release builds)

- App → Speakers (Relay) → engine → Line (Relay) → app: 48–71 ms round trip, 58 ms median, including both test app buffers.
- Each network hop (Opus 5 ms frames, jitter buffer, drift bridge) adds about 12–13 ms on loopback.
- Screen capture: 2560×1440 → 1080p60 H.264 on the NVIDIA encoder at 60 fps, decoded and shown in the viewer at 60 fps.
- Idle engine: ~33 MB RAM; mixer thread ~3% of one core with 4 inputs and 4 outputs.
- Real LAN, Windows PC (wired) ↔ MacBook Air, 2026-11-08: paired via discovery + Connect/Allow; the Mac reconnected on its own after its engine restarted. Audio tone held a steady level on the Mac. Video PC→Mac 1080p60 and Mac→PC 1668×1080 at ~56 fps, both decoded in the viewers; 0% loss, <1 ms jitter, ~1 ms RTT.

## Updates

- Velopack's `Update.exe` sits one folder above the programs (`%LOCALAPPDATA%\Relay`); without it Relay says it wasn't installed and only checks. `current\sq.version` names the installed version.
- A repository with no release yet answers the feed with HTTP 404, which reads as up to date; so does an empty or missing `dev.json`.
- WinHTTP's own failures (12002, 12007, 12029, 12030) mean the computer couldn't reach GitHub, and the message says so; HTTP answers name their status.

## Environment switches (development)

- `RELAY_DATA_DIR`, `RELAY_IPC_NAME`, `RELAY_NET_PORT`, `RELAY_NO_VIRTUAL`: a copy of Relay of your own, beside the installed one and other agents'. Two of them pair and send sound and video to each other on one computer.
- `RELAY_PEER_HINT`: addresses to dial when discovery can't see a device.
- `RELAY_USBIP_DIR`: where the usbip-win2 client is, when not beside the programs. `RELAY_MIC_TERMINAL`: the USB terminal type of Relay's microphone, in hex.
- `RELAY_THEME=light|dark`: the window's look, whatever Windows says.
- `RELAY_DEMO_STATE`, `RELAY_DEMO_VIEW`, `RELAY_DEMO_LOG`: the window without an engine, drawing a saved state (`app/demo`).

## CI

- A dev build whose workflow file differs from `main`'s current one can't publish: GitHub won't let the workflow token create a tag on that commit ("HTTP 403: Resource not accessible by integration"). This only happens when `.github/workflows` changed while the build was running; the next build publishes normally.
- Pending runs on `main` replace each other, so a burst of pushes produces one build of the latest commit.
