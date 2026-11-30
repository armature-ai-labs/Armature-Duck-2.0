# Duck Microphone Review (2026-10-25)

Users are authorized to choose to interact, deploy and verify via SSH without re-burning. Implemented as a standalone Python 3 service, installation location `/opt/duck-echo`, do not modify or restart robotd, padd, do not send motion instructions.

## Interaction and Scope

Press and hold the right joystick button R3 (Linux BTN_THUMBR=318) to record and release to repeat; the maximum time is 10 seconds. If you press it too short, it will not play. By default, the collected right channel is increased to 1.25 times the playback sampling rate, resulting in a slight pitch change. Acoustic mode is configurable to 1.0. Press and hold New Round to interrupt the previous round. Discard the clip being recorded when the handle is disconnected or the service is stopped.

Also available `probe`(limited recording and level reporting),`record --seconds 4`(scheduled recording and replaying),`devices`(read available handles) command. Sound remains in memory, conversation files are not saved, and cloud access is not performed.

Candidate solution: Press and hold to record, which is easy to control and avoid recording the speaker itself; press once to start and press again to end, it is easy to forget to turn it off; automatic speech detection requires additional noise gate and echo processing. This time we use the first option.

## Audio and Input

ALSA use `arecord -t raw -f S16_LE -c 2 -r 48000` Sample, up to 10 seconds of data collected by the read thread; Mic3R is the right channel selected by the HAT initialization script. Playback takes the right channel and copies it to two channels, and uses aplay to play it. Abnormalities in the collection process, busy sound card or muted recording must be recorded clearly and the audio is not claimed to be successful. Original PCM and playback subprocesses have explicit length limits and exit deadlines.

The entity handle is read-only through evdev, EVIOCGRAB is not executed, and padd is not occupied. If the button is already pressed during startup, it must be released before the next press can be accepted. Repeated key presses do not start again; input buffer overflow or unplugging cancels recording. Regularly detect hot swapping when there is no handle.

## Installation and Acceptance Plan

- [x] Write PCM channel, level, state machine and evdev event tests first; confirm failure due to lack of implementation.
- [x] Implement PCM processing, limited recording/playback, R3 state machine, hot-swap monitoring and command line.
- [x] Provide systemd unit, microphone channel preparation, installation/uninstallation script; uninstallation restores pre-installation collection settings.
- [x] Run all unit tests and command line help locally, check Python syntax and script wrapping.
- [x] After SSH connection, first check the hostname, sound card, service, and controller device, and record the original status.
- [x] Upload the independent directory, execute the microphone probe, and check the non-zero level; execute limited recording and playback before starting the R3 service.
- [x] Check the new service log and review the process and running status of robotd/padd. Real speaking and button listening must be accepted on actual hardware, and offline testing cannot be substituted.

## Initial connection troubleshooting

2026-10-25 Initial scan did not find TCP 22, Microduck hotspot not seen in Wi-Fi list. After the user confirmed the boot, duck-0de6 was rediscovered at 192.168.0.102. After checking the historical host key, use the current login information provided by the user to connect; the login password is not written to the project file.

## Offline verification and review

- Ubuntu 22.04 / Python 3.10: 25 tests passed, including simulated recording and playback driven by real sub-processes, time limit, disconnection, sound card busy, two microphone control naming, backup life cycle, upgrade failure recovery.
- `systemd-analyze verify` Run as temporary service file with 0644 permissions, exit code 0.
- Project `microduck/deploy/audio/aic3104-i2c3.dts` Explicitly select the general aic3x compatible, and the control name is Mic3R; the AIC3104 dedicated branch of the codec driver uses Mic2R. Recognize the actual control list during installation without relying on guesswork.
- The "reinstallation error uses the first backup" and "acquisition settings are not restored after installation failure" discovered during the review have been reproduced with failed tests and then repaired and verified.
- The above is offline verification; see below for subsequent real machine acceptance.

## Real machine acceptance

- Device duck-0de6, aarch64, aic3104 sound card, Mic3R control exists.
- The microphone probe was successful, and subsequent limited recording resulted in approximately 2.876 seconds of effective audio, RMS 1233.255, -28.5 dBFS; the exit code of the pitch-shifted playback process was 0.
- `/opt/duck-echo` Installed, duck-echo.service active/running, enabled, running user radxa, automatic service restart did not occur.
- The originally paired Pro Controller reconnected successfully, the service recognized Nintendo Switch Pro Controller /dev/input/event4, R3 event number 318.
- The log continuously records multiple real R3 recordings and playbacks, the clips are about 0.75–2.125 seconds, and all playbacks are completed. The user explicitly replies "yes" to confirm hearing the duck repeat.
- The robotd PID 1090, padd PID 1128 and startup time remain unchanged before and after installation; the health status is healthy, the control loop is 50 Hz, bus ok, and imu ready.
- Start-up enable has been set, but the entire machine has not been restarted for verification. Keep the default 1.25x pitch/speech rate and 10 second recording cap.
- The evidence is located in hardware-preflight.json, hardware-install.json, and hardware-service.json of artifacts/duck-echo-20261025 in the workspace; none of them contain login password or conversation audio.
