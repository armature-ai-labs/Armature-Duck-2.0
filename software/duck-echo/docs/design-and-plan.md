# Duck Microphone Echo Service (Initial Design)

Standalone Python 3 service installed at `/opt/duck-echo` via SSH without modifying or restarting `robotd` or `padd`, and without sending motion commands when running in pure echo mode.

## Interaction & Scope

- Push-to-talk (R3 / `BTN_THUMBR=318`) or single-click toggle captures microphone audio up to 10 s and skips ultra-short taps.
- Optional echo mode shifts playback sample rate to 1.25x (`ECHO_PITCH=1.0` for original pitch), interrupting previous playback on a new trigger and discarding active buffers on disconnect/stop.
- CLI utilities include `probe` (level metering), `record --seconds 4` (timed loopback), and `devices` (evdev inspection). Audio remains strictly in RAM.

## Audio & Input Pipeline

- ALSA capture runs `arecord -t raw -f S16_LE -c 2 -r 48000`, selecting the Mic3R right channel (`ECHO_CHANNEL=1`) initialized by `aic3104` HAT setup and duplicating to stereo on `aplay`.
- Reads controller evdev events passively without `EVIOCGRAB` so `padd` retains exclusive control; establishes button baseline on startup/resume and cancels capture on `SYN_DROPPED` buffer overflow or disconnect.

## Verification Highlights

- Unit and integration tests cover PCM channel extraction, RMS/dBFS math, R3 state machine transitions, evdev hotplug, ALSA capture/playback subprocesses, `Device busy` recovery, mixer backup/restore, and rollback on failed upgrades.
- Hardware verification confirmed `aic3104` `Mic3R` capture (~ -28.5 dBFS RMS), active `duck-echo.service`, `Nintendo Switch Pro Controller` event monitoring, and zero disturbance to `robotd` / `padd` PIDs at 50 Hz.
