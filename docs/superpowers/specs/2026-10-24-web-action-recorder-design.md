# Web page action recording and playback: first version design

Date: 2026-10-24. Latest status (2026-10-25): It has been implemented and deployed to the current duck original control website according to user authorization; the software check and deployment readback passed, and the real machine action effects are waiting for users to try.

2026-10-25 Review: Web page recording and playback has not yet been implemented. The sound route below describes the status when writing the manuscript; the subsequent independent R3 repeat and sit-to-stand voice services have been verified in the current duck, see[Voice service](../../../software/duck-echo/README.md). This time, the user proposed binding new functions, model actions and saved replays to the handle, which is an expansion direction beyond the original first version and has been imported.[Software Functions and Upgraded General Ledger](../../software-features-and-upgrades.md), the first version implementation scope is not implicitly expanded here.

2026-10-25 Subsequent implementation: The above "not yet implemented" is the historical status of the inventory earlier that day, which has been implemented and deployed by c18783c. For full scope, testing and backups see[This round of acceptance](../verification/2026-10-25-web-motion-studio.md). The first version accepts joysticks, head/body/mouth, and known calls, and can record dynamically generated targets; the model skill cannot reliably confirm the end, so it is explicitly rejected at the time of recording, and does not claim to have achieved the skill waiting/cancellation envisioned below. Controller or voice binding for saved playback has not yet been implemented; video recording is still not available, and precise spatial routing is not guaranteed.

## The range that the user has determined

- Start recording by clicking on the web page, using existing web page remote control and virtual joystick operation, without relying on physical controller button mapping.
- Including forward, backward, and turning, record the speed, direction and duration corresponding to the web page operation, and then play it back according to time.
- You can stop recording, save it with a name, and then select the record to repeat.
- Sound recording, sound triggering actions, and sound imitation are subsequent independent stages and will not be implemented together this time.

## Solution selection

It is recommended to record the web control instructions that have been checked by existing permissions and status and are actually allowed to be sent, plus the relative time. Playback is also checked the same way and retains the way the main program takes care of balance and joint control.

Another solution is to collect all joint angles and then directly reproduce the joint trajectories. It is suitable for independent research on hand-held teaching in the future, but it needs to deal with standing balance, ground contact and joint force, and cannot be used as an alternative implementation for this web page command recording.

This function repeats the control instructions and rhythm, and does not guarantee the same steps, footing positions or spatial routes. Starting attitude, ground, and slip all change the actual motion; the words "Return" or "Exact Trajectory Replay" are not used.

## Web page usage process

Add an "action recording" area to the existing remote control card, close to the stand, walk, and sit buttons, without adding a new physical handle binding.

1. The user follows the original process to let the duck stand firm. The record button itself does not trigger standing, powering up, or starting to walk.
2. Click "Start Recording" to display the red recording status, recorded duration and "Pause Recording/End Recording".
3. Operate existing web joysticks, head/body modes, mouth opening, shouting, and supported actions. Calibration, setting modification, and model replacement in the interface are not action records.
4. When you click "Pause Recording", the continuous motion will stop and return to the center. The waiting time of the pause will not be entered into the film; after continuing, the operation will start again, and the joystick pressed before the pause will not be continued.
5. Click "End Recording" to stop continuous motion, enter a name, and save. If there is no valid action, explain the reason and do not generate an empty record.
6. Select one from the record list, view the name, duration and required model/function, choose to play 1, 3 or 5 times, the default is 1 time.
7. Explicitly click "Start Playback". Displays the progress, current step, remaining times and "pause playback/stop playback", and the top emergency stop is still available.

Records can be renamed and deleted. The first version does not do editing, splicing, speed doubling, importing files or infinite looping.

## Recording content and starting conditions

- Record the web page control events and monotonic clock time accepted by the server, do not capture the browser keyboard original events, and do not treat all JSON-RPC as replayable content.
- Continuous channels record constrained speed/angular velocity, head, body, mouth intent and stop boundaries. Explicitly save mode changes, independent of the joystick mode of the page before playback.
- Actions and skills record known action identifiers and life cycles; calls record known sound identifiers. No arbitrary method names, file paths, or procedures may be written into the record.
- Standing up, starting to walk, and sitting down are state preparations completed manually by the user before recording. The first version does not treat these switches as playback steps. When changing these preparation states, unloading force, entering calibration or changing models during operation, the current recording/playback will be ended and the reason will be displayed.
- If the content requires a walking policy, the duck must be in a "ready to walk" state before recording and playback. Check the real-time status, current model and speed limit, instead of checking the old status in the recorded file.
- When the physical controller is connected, the existing web remote control mutual exclusion rules will be used; if the web joystick is unavailable, the web recording cannot be started, and the reason will be explained.
- Save necessary model/configuration fingerprints. If the relevant models or control configurations do not match, playback will be refused and a re-recording will be prompted to prevent the same logo from becoming another action.

## Pause, Stop and Execution Boundaries

- Stop walking when playback is paused, clear ongoing head/body/mouth control, and no longer issue subsequent steps; the timeline stops at the current position. Continue to be explicitly clicked by the user and recheck the status.
- Triggered kicking, rolling and other skills cannot be sent by stopping and it is assumed that they have stopped physically. You need to check whether the running end supports cancellation; if not, the normal pause will take effect at the end of the current skill, and the interface will display "Waiting for the end of the current skill". Always use the original unloading channel for emergency stops.
- "Stop Playback" cancels the remaining steps and subsequent loops and stops continuous control. Emergency stop or normal stop cannot be packaged to continue execution in the background.
- There is only one recording or playback session at the same time. Disable conflicting normal controls during playback; manual takeover terminates playback before accepting new controls.
- Recording/playback will be terminated by page cutting, rolling out of the control area, tab hiding, window out of focus, connection loss, change of control, abnormal status or emergency stop. Restoring the connection will not automatically renew the broadcast.
- The server executes the timeline and requires the current web page to send a valid survival signal every 100 milliseconds. If there is no signal for more than 500 milliseconds, it must be stopped. The server cannot bypass the existing deadman by continuing the speed indefinitely.
- Do not bypass existing low voltage, servo failure, IMU status or model readiness checks for playback.
- At the end of each round, stop continuous movement, exit the body lock and close your mouth; the next round will start after re-checking the status. Will not automatically re-engage.

## Data and module boundaries

- Recording, file verification, and timeline execution use separate modules; interact through PadOps' authorized control portal and do not add full implementation to already large web pages or heaps in pad_drive.py.
- The saved file uses a versioned data structure: identification, name, creation time, validity period, starting requirements, configuration fingerprint and whitelist event list.
- Save to the state directory of Studio and do not modify the default action of the image. Files use atomic replacement and limit the number, duration, name, file size, number of events, and parameter range.
- The upper limit of the first version: 60 seconds for a single line, up to 20 lines, and repeated up to 5 times. Names cannot exceed 32 characters, individual files cannot exceed 1 MiB, 6,000 events; non-finite numbers, reverse time, and unknown events are rejected. When the duration or event limit is reached, it will automatically end as a draft to be saved; failure to save will not show success.
- Do not record camera video or microphone audio. Features and camera preview can be used simultaneously but manage resources independently.
- Data is saved on the board; the web page is not a robot task scheduler that runs independently in the background. Unsaved drafts are not guaranteed to be retained after the service is restarted, and the interface clearly displays "Not Saved".

## Verification and Delivery

Purely logical tests covering chronological order, pause removal waiting, continuous channel rebuilding, end-of-loop re-centering, file corruption/out-of-bounds parameter rejection, configuration mismatch, and concurrent session mutual exclusion.

Use fake robotd to check the actual emitted intent and order, and verify that disconnects, late events, takeovers, emergency stops, backgrounds, and refreshes do not resume. Successful playback cannot be determined based solely on the color change of the button.

The browser checks the recording, saving, naming, playback, pause, stop, limited loop and deletion processes of the desktop and 320/390px narrow screen, and the recording bar does not affect the original remote control and camera layout.

Complete local simulation and regression first. The real duck acceptance is carried out separately, starting from short-term, low-speed clips to record the real behavior of movement deviation and cancellation of skills; local pass does not mean board end verification is completed. Does not automatically re-image or deploy.

## Follow-up voice interaction route

The existing project has sound card initialization, onboard microphone input routing and call playback basics; Studio does not yet have user recording, voice learning or voice triggered action functions, and real microphone collection has not yet been verified in this task.

First do manual recording and audition, confirm the onboard microphone and speaker links; then do "parroting": record a sentence, play the original sound or change the voice, and match the mouth movements. Then we studied the binding of specified passwords or sounds to saved actions, added unknown sound rejection, trigger interval and speaker echo suppression, and measured false triggers in the servo noise.

"Repeat the words you just heard" and "Clone the sound to generate new words" are different functions, and the former demonstration cannot be claimed as the latter. Sound recognition only generates action requests and must continue to go through the same set of ready and stop checks; hearing the sound does not directly bypass the control and start walking.

Sound stage technical reference:[ALSA official recording and playback test](https://wiki.alsa-project.org/wiki/SoundcardTesting), [TensorFlow official keyword identification example](https://www.tensorflow.org/tutorials/audio/simple_audio). These only support feasibility studies and do not prove that collection or identification of current ducks has been completed.
