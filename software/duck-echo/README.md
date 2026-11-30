# Duck local voice and listening to music

The new version defaults to clicking the right joystick button of the controller **R3** Turn on monitoring and make a short "ga" sound; let go and speak, click again to turn it off and make a low "goo" sound. The web switch uses the same prompt, and only beeps once during actual switching; Select, disconnect, and service exit are automatically canceled and kept quiet. Default `ECHO_REPLY_MODE=duck`: Execute a clear sit-stand command when voice control is enabled, and the music mode answers clear music questions; ordinary or unrecognized words remain quiet, human voices are not read, and free chat is not provided. Closing will cancel the pending recognition and stop recording/replaying, and then play the closing prompt.

The prompt sound uses the WAV duration of the installed sound effect library, plus 100 milliseconds of startup margin and 350 milliseconds of tail sound, during which the sound collection is paused; after the prompt sound ends, pause for a while before speaking. Monitoring and listening to music are still turned off by default every time the service is started.

Recording playback remains separate `record` Command, no new button is bound yet. When you clearly need the old repeat behavior, you can set `ECHO_REPLY_MODE=echo` or pass `--reply-mode echo`; At this time, the default pitch and speaking speed are increased to 1.25 times. Set to 1.0 to restore the original voice.

This round of voice and web music panels have been uploaded to the computer via SSH, and the phrasing issues have been restored through real-person retesting. The acoustics and body movement effects of externally played music still need to be accepted by real people, and software testing does not replace these two items. See details [This round of verification](../../docs/superpowers/verification/2026-10-25-audio-interaction.md). The historical acceptance of the first version below corresponds to the hold-and-talk version.

This is an independent service, installed through SSH, using the sitting and standing action interface of the main program, without reburning or restarting robotd/padd. Read-only listening to the physical controller, does not monopolize the input device. The sound is only stored in the memory, and the conversation recording file is not saved.

**Historical acceptance of the first version: 2026-10-25 Deployed to duck-0de6 (192.168.0.102) via SSH and set to auto-start at boot. Real microphone collection, pitch-shifted playback, physical handle R3 press and release to run through. 45 software tests passed; the user then explicitly confirmed that the real-person voice "successfully stood up and sat down."**

The actual controller is Nintendo Switch Pro Controller, and the input device is /dev/input/event4. The robotd PID 1090, padd PID 1128 and startup time have not changed before and after installation, and the control loop remains at 50 Hz. The service has been set to enabled, but the whole machine has not been restarted for this purpose; after the paired controller is turned on and connected, the repeat service will be automatically detected.

Applicable hardware: 64-bit Linux, TLV320AIC3104 HAT, existing normal speaker playback channel, physical controller that supports BTN_THUMBR. Captured is the Mic3R (right channel) used by the project initialization script. R3 does not support web simulation controllers.

## Listen to music and ask clear questions (already on the machine, the external playback and action effects are yet to be accepted)

The web page can control monitoring and listening to music separately; opening the microphone for listening to music will also turn on the microphone, and closing monitoring will also turn off the music mode. R3 and the web page read the same actual listening state. You can still start listening from the web page when the physical handle is closed; real handle disconnection, Select, input overflow and service exit will cancel the current input.

Music mode reuses this microphone stream to estimate rhythm and rough feeling based on short-term energy attack and envelope repetition evidence. Brisk, soothing, and swinging are just rhythm feedback and do not represent accurate music style or emotion recognition. Music will not be sent to normal repetition or sit-stand password recognition. When asking clear questions such as "How do you feel?" "Do you like this kind of song?", a separate local stream recognizer reuses the existing Vosk Model and calls the native chirp, coo, and greet sound effects according to the recent reliable rhythm; if there is no reliable rhythm, use inquire. Complete questions have word-by-word confidence of at least 0.8; stable complete partials hold 0.5 seconds to answer while music continues, with at least 4 seconds between responses. Suppresses self-reflection during prompts and tail sounds.

Continuous acquisition request 20 millisecond period, 80 millisecond buffer; the beat time is advanced by samples to avoid rhythm distortion caused by batch delivery of drivers. Repeatability estimates only retain a limited numerical envelope, calculated up to five times per second, and state reads are multiplexed from the cache. Smooth music often requires several seconds of repeating evidence; no beat is generated when there is no clear repeat, the sound stops, or the acquisition expires. The stable reading is only a period estimate of the volume envelope, and there may still be ambiguities between strong and weak beats, double speeds, and mixed rhythms; when different evidence conflicts, the stronger support will be given priority, and the unique music beat point cannot be guaranteed.

Only toggle mode provides private `/run/duck-echo/control.sock`(directory 0700, socket 0600). One UTF-8 JSON line per connection, up to 8192 bytes, only supported `{"method":"status"}` or `{"method":"set","listening":true,"music":true}`;Boolean value must be JSON true/false. Returns monitoring, music, rhythm, and short glitch messages. No recording, transcription, or arbitrary bot commands are provided. The service is turned off by default upon restart. hold retains the old hold-to-talk behavior, without the web music control socket.

Music Q&A requires a local recognition model to be installed. A music recognition failure will be displayed in the status if the model is not ready; separate recording playback and explicit echo modes can still be used. The fake ALSA/UNIX socket test of the software does not mean that the real external music, reverberation and question identification have passed the acceptance.

## Chinese password mode

Local voice control mode: Execute corresponding actions when you say "sit down", "sit down", "stand up", "stand up" and other clear short commands; ordinary speech will not be played back by default. "Don't sit down", multiple actions mixed in one sentence, and low-confidence recognition will not trigger actions. Pressing Select, disconnecting the handle, or input overflow will cancel the unexecuted old password and turn off continuous monitoring.

14 synthetic test speeches have been passed on the duck CPU, covering forward passwords, negations, references, mixed actions and ordinary speech. The recognition time is about 0.26–0.51 seconds, and the peak memory is about 144 MB. Use small word lists with unknown sounds and negative forms to avoid the 6–7 second delay in full dictation. The user then tested with the R3 using an actual microphone and confirmed that both standing up and sitting down were successful.

Neither SSH nor the web page was reachable after acceptance. Subsequently, the connection was restored through the Bluetooth distribution network, the duck was fixed to TP-LINK_5G_6494 (5240 MHz), and the automatic connection of other saved networks and Wi-Fi power saving were turned off. The web page has been visited successfully for 20 consecutive times. The Bluetooth records of about 160 seconds of voice off and about 180 seconds of voice on were not broken, and the maximum interval between controller data was less than 49 milliseconds. During the turn on, real-person rereading, sitting down and standing up were completed, and two action accepted=true logs were obtained. The user confirmed that the readback and joystick were normal; when the light flashed another time, the action was also normal, and there was no corresponding broken link in the record. The logs did indeed go offline before, but the cause has not yet been determined. A short-term retest cannot prove that the long-term intermittent problem has completely disappeared. See docs/network-20261025.md and local artifacts/duck-network-20261025/final-verification.json for details.

Using Vosk small-cn-0.22, the model and dependencies are placed in /opt/duck-echo, and the voice is not uploaded. The complete recording is not written to the file. The log only records the password type, confidence level and action receipt, not the ordinary conversation text. Each time, the current sitting and standing status will be read first, and repeated "sit down" will not stand up in reverse; the main program will not bypass the gesture request when it rejects it. Recovery after sitting and unloading still follows existing firmware requirements.

Click mode processes a sentence after a pause in speaking, up to 10 seconds; the recognition result will not be executed for more than 6 seconds. The recording will be suppressed during self-repetition and action prompts, and the monitoring will continue after the end of the sound. Ordinary automatic phrasing is suitable for quiet environments. Music mode should be turned on when music is continuously played.

When you need to restore the old version of press and talk, `/etc/default/duck-echo` Medium setting `ECHO_TRIGGER_MODE=hold`, and then just restart `duck-echo` Service. The hold mode is still releasing the R3 post-processing; cancel this sentence when the voice control is recorded for 10 seconds.

```bash
# Update the running file first, and then prepare to identify dependencies and models locally. Offline installation available ARM64/cp313 wheels.
sudo python3 /home/radxa/duck-echo/install.py
sudo python3 /opt/duck-echo/install_speech.py --mode actions \
  --archive /home/radxa/duck-echo/vosk-model-small-cn-0.22.zip \
  --wheels /home/radxa/duck-echo/arm64-wheels

# Observe identification, do not perform actions yet:
sudo python3 /opt/duck-echo/install_speech.py --mode shadow

# Turn off password recognition (set separately when repeating is required) ECHO_REPLY_MODE=echo):
sudo python3 /opt/duck-echo/install_speech.py --mode off
```

Source:[Vosk official model](https://alphacephei.com/vosk/models), [ARM64 installation support](https://alphacephei.com/vosk/install).

## SSH on the computer

Upload this folder to Duck's `/home/radxa/duck-echo`. Execute on duck:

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

`probe` Speak next to the microphone within 3 seconds, and the output includes peak, rms, and dbfs; the exit code is 2 when muted/too short/failed to collect.`record` Command to record within 4 seconds and then play; the output will only be output after the playback process exits successfully. `playback_ok: true`. The success of the process still requires ears to confirm the actual sound quality and speaker loudness.

Installation requires sudo; service runs as user radxa and added to the audio/input/robot add-on group. Depends on system Python 3, alsa-utils and systemd, no need to download Python packages.

## Original Sound and Equipment Setup

```bash
sudo nano /etc/default/duck-echo
# ECHO_PITCH=1.0 For the original sound, 1.25 For a higher and faster sound.
# ECHO_CHANNEL=1 for Mic3R Right channel; only change to when the hardware is indeed connected to the left channel 0.
sudo systemctl restart duck-echo
```

Only restart the repeat service. If the sound card name is different, modify ECHO_CAPTURE/ECHO_PLAYBACK; the microphone settings of this installation script are specifically for aic3104. Other sound cards must confirm the acquisition channel according to their hardware.

## Diagnosis and withdrawal

- When the new version of padd exists, the service reads `/run/padd/mapping-state.json`, selects the actual evdev node for padd, even if the handle does not have Linux default BTN_THUMBR (318) support. Customized R3/Select is processed according to the original button or cap axis binding; 318 will not fall back when R3 is omitted in the custom configuration. Older installations only inherit the first default R3 supported handle when this state file was never provided.
- Calibration pause will cancel existing monitoring, recognition, pending actions and playback. During the period, the keystrokes will only update the baseline; changes in configuration, device, process or pause status will re-establish the keystroke baseline. R3 has been pressed during startup or recovery and needs to be released before pressing. After a new version of the status has been read, the status disappears/is corrupted/the process exits and is conservatively deactivated until the valid status is restored.
- No sound recorded: Check `arecord -l`, probe levels, and Mic3R soldering/lines; native hardware has not been verified and muting is not attributed to software or soldering.
- Playback prompt Device busy: Release the original sound trigger and try again. Native sound effects and playback may compete for the hardware playback channel; this version will report an error and will not stop robotd or tamper with the global ALSA playback configuration.
- Change the tone and change the speaking speed at the same time; this version supports the recognition of short passwords for sitting and standing after pressing the button, and does not include continuous wake-up, free conversation and voice changing to maintain the speaking speed.

```bash
sudo systemctl stop duck-echo
sudo python3 /opt/duck-echo/install.py uninstall
```

Uninstalling will turn off the review service and restore the microphone collection settings before installation. Programs and backups remain in /opt/duck-echo and /var/lib/duck-echo; the speaker volume is not modified by this installation script. When the installation or upgrade fails, an attempt will be made to restore the modified files, collection settings, and previous reread service status; if recovery fails, an error will be clearly output.

## Offline verification

```bash
python3 -m unittest discover -v
python3 duck_echo.py --help
```

The Linux integration test uses a temporary fake arecord/aplay/amixer program to run the real sub-process, covering recording and playback, time limit, disconnection, sound card busy, and microphone setting recovery; it does not mean that the sound of the real machine has been accepted.
