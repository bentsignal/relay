# Engineering notes

Things that aren't obvious from the code.

## Windows virtual audio

- Relay's devices are USB Audio 2.0 devices served by the engine over USB/IP on `127.0.0.1:3250` and plugged into the Microsoft-signed usbip-win2 controller (installed once by `scripts/windows/install-driver.ps1`). When the engine exits or crashes, they disappear and Windows falls back to the hardware.
- **One device per virtual speaker or microphone** (up to four of each): a speaker-only device (PID `0x0002`) or a microphone-only one (PID `0x0003`), each on its own bus ID (`1-1`..`1-4` speakers, `1-5`..`1-8` microphones), plugged and unplugged one at a time while the others keep playing.
- **Names.** Windows calls an endpoint "<terminal type> (<USB product string>)": "Speakers (Relay Speakers)". It keeps the product string it first saw for a device instance (VID, PID, serial) and ignores a new one, so the serial is derived from the name: a renamed device is a new device to Windows, and an old name brings back the device it was, with its settings. Windows numbers a device whose name another device instance ever had, even one long unplugged ("Speakers (2- Relay Speakers)"); the engine keeps names unique across kinds and never uses "Relay", the old device's name. Removing the stale instance needs an administrator.
- **Voice processing.** Windows 11 attaches *Voice Clarity* (noise suppression) to microphones that have no effects of their own. It erases steady sounds, so music routed into Relay's mic was silenced within a second. The microphones therefore enumerate as **line inputs** (USB terminal type `0x0603`), which Windows leaves alone. Disabling enhancements (`PKEY_AudioEndpoint_Disable_SysFx`) did not remove it; RAW-mode capture showed the signal was intact. The engine then gives the endpoint a microphone's description and icon through `IPolicyConfig::SetPropertyValue` (no administrator needed), as renaming it in Sound settings does, so Windows and apps show "Microphone (Relay Mic)". Windows keeps that across replugs.
- **Stale reattach loops.** If an engine is killed, usbip-win2 keeps retrying the import in the background. Each retry that reaches a newer engine is rejected, but it also resets the device Windows is streaming to (the stream stops every few seconds). The engine runs `usbip attach --stop-all` before attaching. The per-device `--stop` form returns "The parameter is incorrect".
- **Timing.** Windows keeps only two 10 ms capture URBs in flight and sends the next as one completes, so a completion sent late is a gap in what apps record. Three things caused about four gaps a second, idle or not: the URB scheduler slept with `Sleep`, which Windows 11 lets run 15 ms late in a process with no visible window (it ignores `timeBeginPeriod` there); a microphone's pipe filled to half a second while nothing recorded, after which its clock bridge dropped a 5 ms block every 250 ms and ran 0.4% off pitch; and the microphone held only one read ahead. The engine now opts out of that throttling (`SetProcessInformation`, `engine/pacer.blood`), the USB/IP threads use MMCSS "Pro Audio", high-resolution timers and `TCP_NODELAY` (`usbip.Realtime`), an unrecorded microphone's sound is dropped, it holds two reads ahead, and virtual speakers' bridges start with a 10 ms margin. Tone through a virtual speaker, a bus and a virtual microphone, recorded 7.5 s at a time on an idle PC: about 4.3 gaps a second before, 3 gaps in 38 s after.
- **Under load.** Measured with two copies of the engine streaming to each other on one PC, a loopback input
  and a device output, while 16 to 32 busy threads at normal or above-normal priority, 4.5 GB of memory churn
  and disk churn ran for 60 s: 15 to 17 gaps a minute in the sound from the network before, none in three runs
  after. The network's threads weren't realtime; now every thread that moves sound is in MMCSS "Pro Audio",
  the process is in the high class, chores run in background mode and video at the lowest of the class.
  Playing a WAV copied the whole clip every 5 ms (14 ms a block for 75 s), so the mixer fell behind by
  itself: about 100 gaps a second while it played. Gaps are counted per input and output (`relayctl meters`)
  and in total (`relayctl status`).
- The engine sets Relay's endpoints to full volume with effects off. Relay's faders control the level.
- New USB audio devices become the Windows default when they appear. The first-run layout is chosen before the virtual devices attach, so it picks the real hardware, and when a newly plugged Relay device takes the default the engine gives it back: to Relay's first speaker and mic when "Use Relay as the Windows sound device" is on, else to what it was.

## macOS virtual audio

- `RelayAudio.driver` goes in `/Library/Audio/Plug-Ins/HAL`, and Core Audio's server loads it when it
  starts (`launchctl kickstart -k system/com.apple.audio.coreaudiod`), which needs an administrator.
  The window's Install button does both behind one password prompt (`osascript ... with administrator
  privileges`), which says what it is for. `build-driver.sh` stamps the driver's `Info.plist` with a hash
  of its sources (`RelayDriverStamp`), as two builds of one driver differ byte for byte; when the
  installed driver has this build's stamp and runs, Install and Try again only look again, without a
  password.
- Relay Engine has inputs, so opening it waits on the microphone permission. An ad hoc signed update is a
  new app to macOS, which asks again; meanwhile the devices are *Starting*, not failed, so nothing invites a
  reinstall.
- Every device runs at 48 kHz float on a shared timeline; the zero timestamp period is 16384 frames. The engine keeps 768 frames queued toward Relay's microphones, and moves the same number to each, as many as the emptiest bus has, so none is padded with silence.
- macOS shows a virtual device by the name the engine gives it, with no "Speakers (...)" around it, and remembers defaults by UID, which follows the slot: renaming keeps it the default, and a new device in a removed one's slot inherits that.

## macOS permissions

- **Microphone.** Core Audio checks it when an IOProc is made on any device that records, even when
  only playing to it (an audio interface such as a Scarlett), and blocks until the user answers the
  prompt. Inside Relay.app the engine asks first through AVFoundation, without waiting, and shows
  "Waiting for permission to use the microphone" meanwhile. A program run from a terminal has the
  terminal's permission.
- **Local network.** Without it, sends to the LAN fail with `EHOSTUNREACH` (loopback still works),
  while receiving works, so other devices are seen but can't see this Mac. The engine notices on its
  beacons and the window says where to turn it on. Unsigned programs started from a terminal are
  refused too, so two engines on one Mac talk over `RELAY_PEER_HINT=127.0.0.1:PORT`.
- On macOS 27 the switch is a rule per signing identifier (`/Library/Preferences/com.apple.networkextension.plist`,
  `DenyMulticast`), and the one named Relay is for
  `io.github.bentsignal.relay`, so the engine is signed with that identifier too. Before, vpk's deep signing
  renamed it `relay-engine-<hash>` on every build, which no rule matched: the engine reached a paired PC but
  its beacons were refused, and the window said Local Network was off while the switch was on.
- The rule is found through the UUID of the app's own program (`CFBundleExecutable`), which nehelper caches
  (`/Library/Preferences/com.apple.networkextension.uuidcache.plist`) when the app is installed. Another
  program in the bundle is judged by its responsible process, and once that ends, by its own UUID, which isn't
  cached. With the window as the app's program, an engine it started lost Local Network the moment the window
  closed (an update relaunch did exactly that): sends kept working, but most datagrams from the LAN never
  reached its socket, and links to a PC dropped with "packet loss". So the engine is the app's program, and
  programs in the bundle start it with responsibility disclaimed (`relay_spawn_apart`).
- Only the beacon to Relay's group is the test (a broadcast or a VPN's /24 can be unreachable for other
  reasons), and only while the Mac has a LAN address.
- Signed with a Developer ID identity (`git config relay.macSign`), the designated requirement is the
  identifier and the team, the same from build to build, so permissions stay granted across updates. Ad hoc,
  it is the code's hash, and each build is a new app to macOS.

## macOS recording what it plays

- "Everything on a device" and "One app" are Core Audio process taps (macOS 14.2): a tap of everything one output device plays, or a stereo mixdown of an app's processes (helpers included, as Windows takes a program's process tree), in a private aggregate device with only the tap in it, so it has no outputs and can't play. `relay_io_open` records it like a device.
- macOS asks once whether Relay may record the computer's sound (Screen & System Audio Recording). Until it is answered, starting the aggregate device blocks, so the engine checks with TCC's `TCCAccessPreflight` first and asks with `TCCAccessRequest` (inside Relay.app only), showing "Waiting for permission" meanwhile. These are private, as in Apple's own tap samples; without them the check is skipped.

## macOS app volumes

- macOS has no volume per app, so Relay's driver keeps one for its own speakers: Core Audio's server tells it each client and its process (`AddDeviceClient`), and asks it to work on each client's sound before mixing (`ProcessOutput`), where it applies the app's volume (`hal/apps.blood`). The engine reads and sets them through Relay Engine's custom property `rapp`, and counts a helper (a browser's tab, Safari's sound) as the app responsible for it.
- The driver forgets an app's volume when its last client goes; the engine remembers what was set and sets it again when the app comes back.
- A driver from before this has no `rapp`: the window then offers to update it, which installs it again (an administrator's password, and the Mac's sound stops for a moment).

## macOS updates

- Velopack 1.2 packs a `.app` for the `osx` channel: `Relay-V-osx-full.nupkg`, `releases.osx.json` and `Relay-osx-Setup.pkg` (renamed `Relay-Setup.pkg`). It adds `UpdateMac` and `sq.version` (a link into `Resources`) to `Contents/MacOS` and so signs the bundle again; `--signAppIdentity -` keeps an ad hoc seal, with Relay's entitlements under the hardened runtime. `--signDisableDeep` has it sign only `UpdateMac` and the bundle, keeping the identifiers `build-app.sh` gave.
- The nupkg stores links as `NAME.__symlink` files, and unzipping it loses the execute bits; `UpdateMac` restores both. `scripts/mac/pack.sh` checks the seal on its own unzipped copy.
- `UpdateMac --silent apply --waitPid PID --package FILE` swaps the bundle in place for any version, older too (tried 0.2.0 → 0.2.1 → 0.2.0); the bundle stays sealed. NSURLError codes -1009, -1001, -1003, -1004 and -1005 read as offline.

## macOS video

- Screens come from ScreenCaptureKit, cameras from AVFoundation. Each keeps only the newest picture; the capture task takes it, and sends the last one again after 500 ms of stillness or when the viewer asks for a keyframe. Asleep displays are still listed (`CGGetOnlineDisplayList`), mirrors aren't.
- **Screen Recording** is checked with `CGPreflightScreenCaptureAccess` before a capture starts. Without it, the stream fails at once with a message saying where to allow it. macOS asks only once; after that only System Settings changes it, and Relay must start again to see the change.
- Encoding is VideoToolbox H.264, hardware first, real time, no frame reordering, in Annex B like the Windows encoder so either side can show the other's video. The viewer gives the frames to `AVSampleBufferDisplayLayer` marked to show at once, and asks for a keyframe when the layer fails.
- Two engines on this Mac, the test pattern at 640x360: about 37 fps shown, 9 ms from capture to the viewer.

## Network

- Windows often puts the LAN in the **Public** firewall profile. The firewall rule covers every profile; pairing still needs an explicit Allow.
- Without the rule, inbound traffic is blocked. Paired devices remember their last addresses and both ends keep dialing, which gets through firewalls that admit replies to outbound traffic. First discovery still needs the rule (the engine shows "Windows Firewall is blocking Relay" with a Fix button).
- One UDP socket listens and dials, so the source address of an incoming connection is also where that device listens.
- A device with two addresses (a Mac on Wi-Fi and a cable) may send from one and receive well only at the other: a Mac's Wi-Fi, idle while the cable carries its traffic, got what was sent to it seconds late in bursts, and links dropped every 10 s. So a session sends to the address its pings come back from, and only follows where datagrams come from until the first pong; while pings go unanswered it pings every address the device may be at (`net/paths.blood`). The one that answers goes first in the saved addresses. The engine log has a line for each link event (`network:`).
- **Sharing sound** (`ShareSound`) routes this computer's own sound (Relay's speakers, programs, recorded outputs) to the bus for that computer and plays what it sends where this computer's sound is heard. A bus to a computer with nothing routed to it sends silence: that is why "Send sound" in 0.2.1 was silent. A route that would send a computer's sound back to it, directly or through a recorded output it plays on, is refused.
- Audio packet numbers start at 0 again when the sending engine restarts, on a new session; the receiver keeps its strip, so it takes a packet far behind as a fresh start (`netaudio.lost_before`). Before, the subtraction overflowed and stopped the receiving engine.
- Blood's `bind` on Windows asks for exclusive use of the port, which a shared port (the beacon's 47801, mDNS's 5353 that Windows' own responder holds) refuses. The engine binds the discovery sockets itself with `SO_REUSEADDR` (`engine/sockets.blood`).

## Sound shaping

- A strip runs noise suppression, the gate, the EQ and the compressor on the sound as it comes in, then its gain, then the limiter, so the limiter's ceiling is what leaves it whatever the fader says. A bus does the same without noise suppression.
- The mic setup and the level check run in the engine (`engine/tune.blood`, `engine/levelcheck.blood`); the window and `relayctl` only send their steps. Listening reads the microphone on its own clock bridge, never the mixer thread. Playback is a strip of its own in the mixer's slot 63, kept for the engine's own sounds.
- The setup moves Windows' level for the microphone only when a loud voice was cut off or a normal one is very quiet, then aims a normal voice at -20 dBFS (`dsp.SPEECH_TARGET_DB`) with Relay's gain up to +12 dB and, past that, the compressor's makeup. The gate opens between the room and the voice; noise suppression goes on when the room would be heard behind the voice after the gain.
- The level check moves loudness from Relay's gains and an app's volume to the device's Windows volume, so every stage before it passes full level and the device is the one place to turn it down. Undo puts back each value it changed, Windows volumes included.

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
- `RELAY_PEER_HINT`: addresses to dial when discovery can't see a device. `RELAY_NO_DISCOVERY=1`: no beacon and no mDNS, so devices are reached only at the addresses they are remembered or hinted at.
- `RELAY_USBIP_DIR`: where the usbip-win2 client is, when not beside the programs. `RELAY_MIC_TERMINAL`: the USB terminal type of Relay's microphone, in hex.
- `RELAY_THEME=light|dark`: the window's look, whatever Windows says.
- `RELAY_DEMO_STATE`, `RELAY_DEMO_VIEW`, `RELAY_DEMO_LOG`: the window without an engine, drawing a saved state (`app/demo`). `RELAY_DEMO_SIZE=1720x1000` opens it that large, and `Relay.exe --headless-render out.png --frames 90` draws it off screen at 2x (the views of `RELAY_DEMO_VIEW` don't open there): the pictures of the mixer for the website.

## CI

- A dev build whose workflow file differs from `main`'s current one can't publish: GitHub won't let the workflow token create a tag on that commit ("HTTP 403: Resource not accessible by integration"). This only happens when `.github/workflows` changed while the build was running; the next build publishes normally.
- Pending runs on `main` replace each other, so a burst of pushes produces one build of the latest commit.
