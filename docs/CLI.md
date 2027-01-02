# relayctl

`relayctl.exe` changes the running Relay from a terminal or a script, as the window does. It is installed
beside `Relay.exe`, and Relay puts that folder on the user's `PATH` the first time it starts after being
installed (a terminal opened afterwards finds it). `relayctl help` says all of this too, and is written to be
enough for an agent on its own.

It talks to `relay-engine.exe` over the same local link as the window, so the engine must be running:
`relayctl start` starts it in the background. It takes the same `RELAY_DATA_DIR` and `RELAY_IPC_NAME` as the
engine, and a dev build's `relayctl` finds a dev build's engine.

## Words

- **Inputs** (also called strips) are what Relay listens to: a microphone, what apps play to Relay's virtual
  speakers, one program, everything an output device plays (loopback), or another computer.
- **Outputs** (also called buses) are where Relay plays: speakers or headphones, Relay's virtual microphone
  (which apps such as Discord record from), or another computer.
- **Routes** connect them: an input is heard on every output it is routed to.
- Each input and output has a gain (-60 to +12 dB), a mute, and effects: noise suppression (inputs only), a
  gate, an EQ, a compressor, pitch, distortion and reverb before the gain, and a limiter after it. A **preset**
  sets the EQ, pitch, distortion and reverb at once.

An input or output is named by its id (`3` or `#3`) or its name, in any case, or part of its name when only one
has it. Devices, programs and computers on the network are found the same way. A name that matches nothing,
or more than one, fails with the list of what there is.

## Results

After a change, relayctl waits for the engine's next state and checks that the change is in it. It prints
what happened, and any notice the engine shows (`Relay: ...`), and exits with:

| Code | Meaning |
| --- | --- |
| 0 | It worked. |
| 1 | It failed: the engine refused it or said why it couldn't, or didn't confirm it within a few seconds. |
| 2 | The command was wrong: an unknown verb, input, device or field, or a value out of range. |
| 3 | Relay isn't running. |

Messages go to standard error when something fails; everything else, JSON included, to standard output.

## Reading

```sh
relayctl status                  # a summary of everything
relayctl state                   # the engine's whole state, as JSON (proto.EngineState)
relayctl inputs [--json]
relayctl outputs [--json]
relayctl devices [--json]        # sound devices and programs that inputs and outputs can use
relayctl meters [--seconds N]    # levels for N seconds (1), as JSON
relayctl version
```

`meters` prints, for each input and output, the highest `peak_dbfs` and `rms_dbfs` per channel over those
seconds (-120 is silence), how many dB the dynamics took off at most (`reduction_db`), whether it is
muted, and `gaps`: how often its sound skipped since it started.

**Did the sound glitch?** `status` counts the gaps of every input and output on its first line, beside the
mixer's late blocks, and each connected computer's line has the gaps in the sound it sends here (packets
lost or too late). A gap is a device that skipped (Windows or macOS said so), sound that ran out or
overflowed between a device and the mixer, or a network packet that never came in time. Each count starts
again when its input or output does (one as a device starts is usual); compare two readings to see
whether anything glitched in between.

## Inputs and outputs

```sh
relayctl input add <source> [--name NAME]
relayctl input remove <input>
relayctl input rename <input> <name>
relayctl input gain <input> <dB>
relayctl input mute <input> [on|off]
relayctl input unmute <input>
relayctl input source <input> <source>
relayctl input channels <input> [<channels>]

relayctl output add <sink> [--name NAME]
relayctl output remove|rename|gain|mute|unmute <output> [...]
relayctl output sink <output> <sink>

relayctl route <input> <output> [on|off]     # also: relayctl input route ...
```

Sources:

| Source | What the input hears |
| --- | --- |
| `device:<name>` (also `mic:`, `input:`) | A microphone or other capture device. |
| `loopback:<output device>` | Everything that output device plays. |
| `app:<program>` | One program, such as `app:Spotify.exe`. A program that isn't playing yet is named by its file. |
| `virtual`, `virtual:N` | What apps play to Relay's virtual speakers (`N` picks another of them). |
| `network:<computer>[:<stream>]` | A stream from another computer running Relay. |
| `none` | Nothing. |

`input channels` picks which of a capture device's channels an input records, for an audio interface that
shows many as one device: a pair (`9-10`), one channel heard on both sides (`9`), `default` (the first two), or
what the device calls them (`"S/PDIF 1-2"`; on a Mac `relayctl devices` lists the names). Without a value it
shows the choices. A new source starts again from the first two.

Sinks: `device:<output device>` (also `output:`, `speakers:`), `virtual-mic` or `virtual-mic:N` (Relay's
microphone), `network:<computer>`, or `none`. Either can also be the JSON of a `proto.Source` or `proto.Sink`.

## Effects

The same for inputs and outputs:

```sh
relayctl input effects Mic                       # the effects as JSON
relayctl input effects Mic set eq.2.gain_db=3 eq.2.freq=2500 compressor.ratio=4
relayctl input effects Mic enable reverb         # or disable; eq, denoise, gate, compressor, limiter,
                                                 # pitch, distortion, reverb, eq.N
relayctl input effects Mic reset eq              # or any of those, or all
relayctl input effects Mic load fx.json          # all of them from a file
relayctl input effects Mic preset                # the presets, and the EQ presets
relayctl input effects Mic preset Cave           # puts a preset on (see Presets)
relayctl input effects Mic save-preset My voice  # saves its EQ, pitch, distortion and reverb as a preset
relayctl input effects Mic eq-preset Warmer      # sets only the EQ; Flat turns its bands back
```

The names to `set` are paths in the JSON. EQ bands are numbered from 0. A band has `enabled`, `kind` (`Peak`,
`LowShelf`, `HighShelf`, `LowPass`, `HighPass`, `Notch`), `freq` (Hz), `q` and `gain_db`. The EQ is used only
when `eq_enabled` is on; every other part has its own `enabled`. Units may be left off: `eq.2.gain` is
`eq.2.gain_db`, `gate.threshold` is `gate.threshold_db`. `on`/`off` work for true and false.

- gate: `threshold_db`, `range_db`, `attack_ms`, `hold_ms`, `release_ms`
- compressor: `threshold_db`, `ratio`, `knee_db`, `attack_ms`, `release_ms`, `makeup_db`
- limiter: `ceiling_db`, `release_ms`
- `denoise`: on or off
- pitch: `semitones`, `cents`, `accuracy` (`Low`, `Medium`, `High`: smoother, but the voice comes out later:
  about 10, 18 and 30 ms)
- distortion: `drive_db`, `shape` (0 rounds the sound off, 1 cuts it flat), `bias` (0 to 1: one side harder,
  buzzier), `tone_hz`, `dry_db`, `wet_db`
- reverb: `dry_db`, `reverb_db` (the tail), `early_db` (the first echoes), `decay_s`, `predelay_ms`,
  `low_cut_hz`, `high_cut_hz`

Levels of -60 dB and under are silent. A file for `load` has the same shape. Fields it leaves out take their
defaults. After every change relayctl prints the effects as they now are.

## Presets

A preset is a named set of the EQ, pitch, distortion and reverb, to put on any input or output: the
microphone, Computer sound, an output. Noise suppression, the gate, the compressor and the limiter stay as they
are, so a preset never undoes what "Set up my mic" set. Relay has its own (Clean voice, Deep voice, Chipmunk,
Monster, Radio, Small room, Hall, Cave), and saving adds yours.

```sh
relayctl preset                                  # the presets, and what is on which (--json for JSON)
relayctl preset apply input Mic Cave             # puts one on an input or output
relayctl preset apply output Speakers Hall
relayctl preset save input Mic My voice          # saves the input's as yours; one of that name is replaced
relayctl preset rename My voice --to Radio host  # yours only
relayctl preset delete Radio host                # what was on it keeps its effects
```

`relayctl inputs` and the window show the preset an input or output is on, with "(edited)" once its effects
were changed after.

## Setting up a microphone

The window's "Set up my mic", one step at a time. Name the input the microphone comes in on.

```sh
relayctl mic Mic setup                   # all of it: the room, a normal and a loud voice, then apply
relayctl mic Mic start                   # or step by step
relayctl mic Mic listen room             # stay quiet (4 s); normal and loud: talk (5 s); --seconds N
relayctl mic Mic apply                   # sets Windows' level, the gain, gate, noise suppression,
                                         # compressor, limiter and a gentle EQ from the takes
relayctl mic Mic record                  # records 5 s (--seconds N) and plays it back on an output
relayctl mic Mic answer quiet            # or good, or loud: quiet and loud move the gain and play again
relayctl mic Mic replay                  # plays the recording again
relayctl mic Mic undo                    # puts back everything it changed
relayctl mic Mic end                     # closes it, keeping what it set
relayctl mic Mic [--json]                # what it heard and what it changed
```

Each step waits until the engine is done with it, then prints what the setup heard and changed.

## Why is it quiet or loud?

The window's level check: every volume a sound passes on its way to an output, from the app's own volume in
Windows to the device's, and what is set badly.

```sh
relayctl levels Speakers [--json]        # checks, and lists every stage with what is off
relayctl levels Speakers fix             # sets what is off, keeping the loudness the same
relayctl levels Speakers test            # plays a test sound there
relayctl levels Speakers answer loud     # or quiet: moves the device's Windows volume, plays again
relayctl levels Speakers undo            # puts back what fix and the answers changed
relayctl levels Speakers end
relayctl volume Speakers 40              # Windows' volume for a sound device, 0 to 100
relayctl play Speakers voice.wav         # plays a WAV file on an output
```

## Programs' volumes

The programs playing on what Computer sound records (Relay's virtual speakers, or an output it loops back),
with their own volume as Windows' volume mixer shows it. The window shows them under "N apps" on a Computer
sound input. macOS has no volume per program, so there Relay's driver keeps one for each app on Relay's own
speakers, and the list holds those.

```sh
relayctl apps [--json]                   # each program, its volume, whether it plays, and on which output
relayctl apps volume Spotify 40          # 0 to 100; also unmutes it. Spotify.exe works too
relayctl apps mute Spotify               # or: relayctl apps unmute Spotify, relayctl apps mute Spotify off
```

## Other computers and video

```sh
relayctl network                         # this device and the others, with ids and their streams
relayctl network on|off                  # find devices on this network, or stop
relayctl network name <name>             # what others call this device
relayctl network connect <device>        # asks; the other side must accept
relayctl network accept|reject|forget <device>
relayctl network share <device> [on|off] # this computer's sound there, and its sound here; off stops both
relayctl network fix-firewall            # asks Windows to let Relay through (someone must allow it)

relayctl video                           # screens, windows and cameras; what is sent and received
relayctl video send <source> <device> [--audio] [--size S] [--fps N] [--mbps N|auto]
relayctl video stop <id>
relayctl video quality <source> [1080p|1440p|4k|full] [--fps N] [--mbps N|auto]
relayctl video watch <device> <stream>   # opens the viewer of a stream
relayctl video camera <device> <stream> on|off   # whether it is the Relay Camera
```

`network share` sends what this computer plays (apps on Relay's speakers, programs, recorded outputs) to that
computer and plays what it sends on the output this computer's sound is heard on. Doing it on both computers
lets headphones on either one hear both. Sound that came from a computer is never sent back to it. `off` (or
`network unshare`) stops sending and mutes what that computer sends.

`video quality` says what a screen, window or camera is sent at, or changes it: the size it fits in (`full` is
the source's own size, up to what H.264 takes, about 4096×2304), the frame rate, and the bitrate in Mb/s
(`auto` picks one from the size and frame rate: about 20 Mb/s for 1080p at 60 fps, 80 for 4K). It is kept for
that source, a window opened later takes the last window's, and a video of it that is running changes at once.
The same options on `video send` set it first. New settings the computer can't encode are undone, with a notice.

Sending a screen needs the two computers connected. The newest stream that is opened becomes the Relay Camera
by itself; `video camera` changes that.

## Updates and Relay itself

```sh
relayctl updates                        # the version, and what updating is doing
relayctl updates check                  # looks for a release, and downloads it
relayctl updates apply                  # restarts Relay with the downloaded release
relayctl updates offer on|off           # offer builds that are not released yet
relayctl updates builds                 # the released Relay and the builds to try
relayctl updates switch released|main|#N   # installs that build in place of this one, and restarts
relayctl updates all                    # this computer and every connected one to the same Relay, and restarts
relayctl virtual                        # Relay's audio devices
relayctl virtual install                # Windows asks for permission on this computer's screen
relayctl virtual default on|off         # whether Windows uses Relay's devices by default
relayctl login [on|off]                 # whether Relay starts when you sign in to the computer
relayctl start                          # starts Relay in the background
relayctl quit                           # stops it
```

Only a copy installed with `Relay-Setup.exe` (`Relay-Setup.pkg` on a Mac) can update itself or change builds.

`updates all` is the window's Update all. It brings every connected, paired computer to what this one runs, at its
newest: the newest release any of them knows of, or the newest build of the build to try this one runs, the
same commit on each (Windows and the Mac number their builds apart). Each downloads its own system's package
and checks it as usual; the others restart first, this one last, and it prints how each one goes. A computer
taken onto a build to try turns on "Offer builds that are not released yet" too, so it can find its way back.
Only a paired computer can ask; a Relay from before Update all is listed as one that can't be updated from
here, and needs updating there once. `relayctl updates` lists the connected computers and where each stands,
and `relayctl network` what each runs.
`login off` on Windows is the same as turning Relay off in Startup apps, and lasts through updates. On a Mac it is
Relay under Login Items in System Settings.

## Anything else

```sh
relayctl send '"CheckForUpdates"'
relayctl send '{"SetStripGain":{"id":1,"gain_db":-6}}'
```

`send` takes any command the window can send, as the JSON of `proto.Command` (`proto/proto.blood`): a
command without fields is a JSON string, one with fields an object with one key.

## Example

Make the microphone quieter, cleaner and heard on Relay's microphone:

```sh
relayctl input gain Mic -4
relayctl input effects Mic enable denoise
relayctl input effects Mic set gate.enabled=on gate.threshold_db=-50 compressor.enabled=on
relayctl route Mic "Relay Mic" on
relayctl meters --seconds 3
```
