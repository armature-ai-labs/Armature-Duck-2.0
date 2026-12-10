# Duck Local Voice Control & Music Mode

Pressing the controller right-stick button **R3** once toggles listening on (plays a short `chirp` tone); press again to stop listening (plays a low `coo` tone). The web toggle uses the same cues on actual state transitions, while Select, controller disconnect, and service exit cancel quietly. By default `ECHO_REPLY_MODE=duck`: when voice control is enabled, explicit sit/stand voice commands trigger posture actions, and music mode answers explicit music questions. Normal speech or unrecognized utterances stay quiet rather than echoing or running open-ended chat. Disabling listening cancels pending recognition, stops capture/playback, and plays the close cue.

Cue suppression uses the installed sound WAV duration plus 100 ms lead-in and 350 ms tail margin while pausing capture; pause briefly after the cue finishes before speaking. Listening and music mode always start disabled on service boot.

Timed recording playback remains available via the standalone `record` CLI command (no button binding). If legacy echo playback is desired, set `ECHO_REPLY_MODE=echo` or pass `--reply-mode echo` (default pitch/speed scale is 1.25x, or set `1.0` for natural voice).

Audio capture, English Vosk ASR (`vosk-model-small-en-us-0.15`), and the web music panel run as a standalone `/opt/duck-echo` service over SSH without flashing or restarting `robotd` or `padd`. Audio buffers stay strictly in memory with no disk recording.

Supported hardware: 64-bit Linux, TLV320AIC3104 HAT, working speaker output, and a physical controller supporting `BTN_THUMBR`. Capture uses Mic3R (right channel) configured by the board audio init script. Simulated web gamepad R3 clicks are not supported.

## Music Mode & Questions

The web UI controls Listening and Music independently; enabling Music automatically enables microphone listening, and turning off Listening disables Music mode as well. R3 and the web toggle share the same live listening state.

Music mode reuses the single microphone stream to estimate tempo and rough rhythmic feel from short-time energy onsets and envelope periodicity (`brisk`, `calm`, `grooving`). These are tempo hints rather than genre or mood classification. Music audio is not forwarded to echo or sit/stand command recognition. Asking explicit music questions such as `"how does it sound"` or `"do you like this song"` uses a separate streaming Vosk recognizer that triggers native `chirp`, `coo`, or `greet` sounds (or `inquire` when tempo confidence is low) at most once every 4 seconds when word confidence >= 0.8.

Continuous capture requests 20 ms periods with an 80 ms buffer; beat timestamps advance by sample count to stay accurate across batched ALSA reads.

When `ECHO_TRIGGER_MODE=toggle`, `duck-echo` exposes a private UNIX socket `/run/duck-echo/control.sock` (dir `0700`, socket `0600`) accepting newline-delimited UTF-8 JSON up to 8192 bytes: `{"method":"status"}` or `{"method":"set","listening":true,"music":true}` (strict JSON booleans). It reports listening, music, tempo, and concise fault strings without exposing raw audio, transcripts, or arbitrary robot commands.

## English Voice Command Mode

Local command mode recognizes explicit sit/stand phrases such as `"sit"`, `"sit down"`, `"stand"`, `"stand up"`, `"get up"`. Negations (`"don't sit down"`), multi-action phrases (`"sit down and stand up"`), and low-confidence detections are ignored. Pressing Select, controller disconnect, or input overflow cancels pending commands and disables continuous listening.

Uses local `vosk-model-small-en-us-0.15` installed in `/opt/duck-echo/models` with a constrained grammar plus `[unk]` and negation phrases so inference finishes quickly on CPU without cloud upload. Logs record only command category, confidence, and action result—never full conversation text. Every action first reads current posture state (`robot.policies` and `robot.busStatus`) so repeating `"sit"` while already sitting is idempotent and never bypasses safety gates.

Single-click toggle mode endpoints utterances automatically after a speech pause (max 10 s; results stale beyond 6 s are discarded). To revert to legacy push-to-talk hold behavior, set `ECHO_TRIGGER_MODE=hold` in `/etc/default/duck-echo` and restart `duck-echo`.

```bash
# Install service files, then install local ASR model & offline wheels if provided:
sudo python3 /home/radxa/duck-echo/install.py
sudo python3 /opt/duck-echo/install_speech.py --mode actions \
  --archive /home/radxa/duck-echo/vosk-model-small-en-us-0.15.zip \
  --wheels /home/radxa/duck-echo/arm64-wheels

# Shadow mode (log recognized intents without executing actions):
sudo python3 /opt/duck-echo/install_speech.py --mode shadow

# Disable voice commands:
sudo python3 /opt/duck-echo/install_speech.py --mode off
```

References: [Vosk Models](https://alphacephei.com/vosk/models), [Vosk ARM64 Install](https://alphacephei.com/vosk/install).

## SSH Deployment & Diagnostics

Upload this directory to `/home/radxa/duck-echo` on the Radxa and run:

```bash
cd /home/radxa/duck-echo
arecord -l
python3 duck_echo.py devices
sudo python3 install.py prepare-mic
python3 duck_echo.py probe --seconds 3
python3 duck_echo.py record --seconds 4
sudo python3 install.py
journalctl -u duck-echo -n 30 --no-pager
```

`probe` captures 3 seconds of audio and reports `peak`, `rms`, and `dbfs` (exits `2` on silence, short read, or capture failure). `record` captures 4 seconds and plays it back (`playback_ok: true` on exit 0). The service runs as user `radxa` in `audio`, `input`, and `robot` groups using system Python 3, `alsa-utils`, and `systemd`.

## Audio & Device Settings

```bash
sudo nano /etc/default/duck-echo
# ECHO_PITCH=1.0 for natural voice, 1.25 for pitched-up duck echo.
# ECHO_CHANNEL=1 for Mic3R (right channel); set to 0 only if hardware uses left channel.
sudo systemctl restart duck-echo
```

## Troubleshooting & Uninstall

- When `padd` provides `/run/padd/mapping-state.json`, `duck-echo` follows `padd`'s active evdev node and custom R3/Select bindings instead of hardcoding `BTN_THUMBR` (318). Calibration pause cancels active listening/playback and resets button baselines.
- No audio captured: check `arecord -l`, `probe` levels, and Mic3R wiring.
- `Device busy` on playback: wait for native cues to finish; `duck-echo` reports the error cleanly without modifying `robotd` or global ALSA config.

```bash
sudo systemctl stop duck-echo
sudo python3 /opt/duck-echo/install.py uninstall
```

Uninstalling stops the service and restores the pre-install ALSA capture mixer settings while leaving `/opt/duck-echo` and `/var/lib/duck-echo` backups intact.

## Offline Verification

```bash
python3 -m unittest discover -v
python3 duck_echo.py --help
```
