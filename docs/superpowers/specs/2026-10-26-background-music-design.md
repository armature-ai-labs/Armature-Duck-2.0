# The music rhythm continues to run in the background of the web page

The user explicitly requests that "the background also continues to work." The existing implementation puts music rhythm into the foreground remote control session, and blur, roll out of the area, and actions will end if the heartbeat is missing for 500ms; therefore, after the user switches to chat, music collection continues but the actions stop. This round, the independent music rhythm will be handed over to the Studio server for continuous scheduling.

## Solution selection

Server-side management is used to manage existing independent music sessions: the background web page does not need to send high-frequency action heartbeats. Continuing to rely on the browser timer will be subject to background speed limit; independently adding a resident motion process will cause competition for control, so neither is used. Use existing ordered send lock, model identity, stopping and neutral cleanup mechanisms.

## Behavior and Boundaries

- Independent only`idle_motion + idle_kind=music`Can continue after the web page is out of focus, hidden, or rolled out of the remote control area; the rules for normal animation, recording (including recording music), playback, joystick and button remain unchanged. To start, you still need to log in, be in the remote control area, stand firm and have the policy ready, the physical controller is disconnected, and the status is fresh.
- When the original web page's WebSocket is truly disconnected, the music rhythm is explicitly stopped/R3 turns off monitoring or music mode, the physical handle is connected, another web page takes over/manual action starts, emergency stop/unloading, policy/model changes, or key status failure, end the session and clean it up once. Restoring a source or connection does not automatically revive old sessions. Continuing after closing the page is not currently supported.
- The server must independently maintain fresh robot feedback and physical handle status, and cannot skip the original freshness/torque/attitude check. Wait when the beat of the music source is unknown; do not synthesize fake beats and do not change the motion model.
- The background of the same page can still be taken over by other pages; the background music cannot regain the transferred control. Cleaning and output use existing ordered locks, and queued old music frames must not be sent after stopping.
- The front end does not actively send stop due to blur/activity inactivation in the background music session, nor does it continue to pretend to send high-frequency heartbeats; it is still interrupted when disconnected. The return page displays the current session/beat status and provides a stop entry. The description copy clearly states that background continues and disconnects stop.
- Switching within the same WebSocket`/pad`with`/logs`Waiting for routing to also retain confirmed independent music sessions. Unconfirmed page destruction, real disconnection, and expired replies are isolated using session tokens.
- 30-second application heartbeat timeout for general web pages. Independent music owner passes local`studio.ws_protocol`The provided native WebSocket Ping/Pong confirms that the connection is alive: randomly matches the payload and waits for up to 5 seconds. If it fails, the session will be closed and ended. No editing of vendored dependencies, no faking of application heartbeats or observer activity.

## Verification

First use the failed test to cover the continuation of the background after more than 500ms and 10 seconds of no one watching, the normal session in the front desk is still stopped, the disconnection/takeover/handle/invalidation/audio source is turned off and will not be revived. The protocol test covers correct/wrong/missing Pong and parent protocol event processing; local real Edge filters JavaScript application heartbeats and maintains native Pong. There is still output after cutting the log page for more than 30 seconds. It can be stopped after returning. It will not be revived after the real disconnection. The real machine only observes small head music movements under the conditions of stable policy operation. Do not regard interface accepted or fake robot output as physical action acceptance. The current model is not trained to follow the body posture and still marks the body restrictions faithfully.

## Range

This round only changes the music session life cycle, and does not change the DSP algorithm, control amplitude, model, network, servo parameters or audio recording and playback. Stop conditions and data state validation take precedence over background persistence.
