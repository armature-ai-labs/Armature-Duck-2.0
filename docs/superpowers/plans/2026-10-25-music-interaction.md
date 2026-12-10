# Music Interaction Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development, with specification and code quality reviews before deployment.

**Goal:** When music is played, the duck will move slightly to the beat. After hearing a clear question, it will quack according to the music.

**Architecture:** Following the single-channel PCM of continuous_audio, MusicFeel extracts beats; specialized local streaming problem identification and ordinary sit-stand identification are mutually exclusive to process audio. The private Unix socket provides bounded state and switches, and Studio reuses web action session priorities and heartbeats to emit head/body intents.

**Tech Stack:** Standard library, existing Vosk Model, AF_UNIX, Studio Python/JavaScript.

Subsequent correction by the user: actually enable monitoring of short calls once, and the default duck response in daily mode will not be repeated as it is. Recording replay is reserved as an explicit echo/record independent function, and individual button presses are not performed in this round. This correction takes precedence over the earlier transitional design of "Continue Reading in Common Discourse".

### 1. Perception and problem identification

- [ ] `music_feel.py`/tests: 20ms RMS attack, 8 seconds/64 point cap, BPM/beat freshness, light/low/swing/uncertain, clear question whitelist. Speed ​​is not the same as accurate style. Analog 75/125BPM, Swing, Constant Noise, Silence, Variable Speed, and Wrong Channel must be covered separately.
- [ ] `music_interaction.py`/tests: Reuse Vosk Model, separate bounded streaming question queue; allow stable and complete responses to questions when the background music is not muted, partial word confidence is at least 0.8, complete whitelist is stable for 0.5 seconds, and 4 seconds to prevent duplication. The music mode does not treat the entire song as a normal repeat or a sit-stand command. Each response suppresses its own audio via ContinuousAudio, using the most recent and reliable cadence before the question. Clear the queue or reset the recognition status by losing frames, and arbitrary transcoding cannot be retained.

### 2. Local control service

- [ ] `audio_control.py`/tests: `/run/duck-echo/control.sock`, 0600, bounded JSON single request, the methods are only status and set; it can only switch the monitoring and music modes on and off, and cannot accept any robot commands. Status only switches, rhythms and glitches, no PCM or dialogue text. Start off by default. R3 uses the same real active state as web page modification, close/Select/Disconnect and cancel. Web Music can turn on the microphone when the physical controller is closed.
- [ ] Integrate the daemon to keep the main thread able to handle the handleless state and reconnection; the socket exits and ends; the unit uses RuntimeDirectory and installs the manifest including all modules. Test switch competition, input too large, invalid fields, old problems will not be called after closing.

### 3. Web and Rhythm

- [ ] The Studio local client takes the status in the background, and the snapshot does not block the event loop; the certified pad.op provides monitoring and music entrance.
- [ ] MotionStudio adds music session/beat sampling, and continues to use motion preparation, heartbeat, loss of contact, physical handle takeover and sit-stand barrier; it only sends small head/body intentions, and does not automatically apply force or start strategies. When the artificial controller is connected, the rhythm of the web page is paused and the reason is displayed; after the user turns off the physical controller, he can start listening to music on the web page. Wait if there is no reliable beat; stop output and clear latch when sound/status expires.
- [ ] The existing controller page displays the "voice/listening to music" switch, monitoring status, BPM and rough music feeling next to the recording panel; stopping, page leaving, and emergency stop still follow the existing process.

### 4. Verification and Release

- [ ] Python unit + Linux fake ALSA/fake robot IPC, frontend and browser checks; switching between verification modes and feedback suppression.
- [ ] Freeze component packages, file hashes, and backup device original files, and only restart necessary services when stopped; check that the robotd/padd process remains unchanged, and record the load temperature and remaining human acceptance.
- [ ] General ledger F16/17 is updated, adding music rhythm/music question and answer numbers, clarifying the boundaries of software verification and real music reverberation acceptance.
