# Voice AI and Action Scheduling: Discussion Plan

Date: 2026-10-26 (Tokyo time). Source: The user hopes to interact with the duck using natural speech, and asks Doubao and Jev whether they are suitable for selecting actions; at the same time, the user hopes to not block the rhythm of the music when the physical handle is only connected.

Status: The architecture recommendation has been checked with candidate services, and the cloud service has not been selected or connected yet. This article is not a deployment or real machine acceptance record.

10-27 Supplement: The user confirmed that "it has not been activated yet, please make the configuration entrance first". The basics of web page model configuration and text trial chat have been installed in duck-0de6. For details, see[Portal verification and delivery status](superpowers/verification/2026-10-27-ai-provider-settings.md). Hardware voice, real-time voice and AI action calls have not yet been connected, and the following overall architecture continues to be a follow-up plan.

## Suggestion

First connect the existing sit down, stand up, head and mouth movements, native calls, saved playback and music rhythm to the common action entrance, and then connect to a speech understanding service. The AI ​​selects an action or performance style, and the local executor checks the current state, waits for completion, and handles takeover. Balance, gait, joint limits and beat-to-beat rhythm continue to be handled by local programs.

Reserve R3. Click to start monitoring, click again to close, and different switch prompts. The user wants to respond with a duck call, so free vocal synthesis is not required in the first stage.

## Three Comparable Options

| Plan | Scope of application | Requires completion and restrictions |
| --- | --- | --- |
| Existing local identification and clear password | Supported short passwords such as sit down and stand up; basic functions can be retained independently of the cloud | There is currently a constrained grammar, which is not a complete natural language recognition; the lost information cannot be directly handed over to the subsequent model for recovery. |
| Complete Speech Recognition + Jev Decision | Select intention from prescribed actions, identify negation, select call or style | Additional speech recognition is required; Chinese, background music, negative and uncertain input must be tested. Complex sequential actions should be combined by clear workflows, and it cannot be assumed that a single classification can generate any reliable plan. |
| Doubao real-time voice + tool call | Continuous natural interaction requiring context while selecting registered actions | It is the first complete voice service candidate; to verify the delay, music interference, interruption, cost and call output policy under the current network. Interface capability does not mean that the duck has been accepted. |

It is recommended to only connect one understanding engine for the first round of comparison, and do not superimpose Beanbag, Jev and the third model at the same time. The interface retains replacement capabilities. If the goal in the first round is continuous natural interaction, priority will be given to evaluating Beanbao; if the goal converges to a small number of action intentions and duck calls, speech recognition + Jev can be evaluated.

## Jev’s verification results

The user description "JEV or something" may correspond to TypeSafe's Jev, and the name is still speculation. The official documentation describes that it receives status with predefined questions and returns structured decisions. Choice selects from options and provides probability and confidence; it is positioned well for action routing. Having a correct structural format does not mean that the judgment of intent is always correct.

In this solution, Jev is behind speech recognition. There is no basis for assuming that it can replace the entire set of enunciation, phrasing, speech recognition, dialogue and motor execution.

Official basis (accessed on 2026-10-26):

- [TypeSafe Introduction](https://docs.typesafe.ai/introduction)
- [Introducing System One Models & Jev](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- [Doubao real-time voice and tool invocation](https://docs.volcengine.com/docs/real_time_communication/Accessend-to-endreal-timespeechlargemodel?lang=en)

## Local action entry and control rights

Recommended flow: Microphone → Speech recognition/understanding → Constrained action selection → Local scheduling → Existing motion policy and sound.

- The action entry only accepts registered actions and ranged parameters. For example, "sit down", "stand up", "start/stop rhythm", "play a saved replay" and "play a certain sound"; any robot RPC, program execution or joint angle generation is not allowed.
- Multi-step instructions are executed step by step. Wait for readback confirmation before entering the next step. Timeout, abort or status invalidation will end the current process and old actions cannot be continued.
- Emergency stop always takes precedence; explicit handle operation takes precedence over autonomous actions. Only Bluetooth connected should be judged separately from the actual input. It is necessary to coordinate the writing of the current padd and the web page, and you cannot just delete the web page connection protection.
- The music rhythm is a continuous local activity; the web page is responsible for switching and display. Whether to allow leaving the web page to continue needs to be designed separately from the existing out-of-focus stop rules for recording/playback, and cannot be released globally.
- The tempo is continuously estimated locally by the microphone; the AI ​​can slowly select upbeat, bassy, ​​or swinging expressions. Temporarily refrain from shouting when responding to questions to prevent speaker feedback from being interpreted as new instructions.
- Unknown or low-confidence instructions do not trigger actions. After the network is disconnected, unexecuted cloud actions are canceled and local emergency stop and manual control are retained.

## The investigation boundary where the current music does not shake

This problem has not yet been fixed or passed real machine acceptance, and cannot be counted as being solved by connecting to AI.

The read-only record of the existing device shows: the physical handles are disconnected; the audio service is monitoring and the music mode is turned on, but there is no sustained and stable BPM during sampling. The period_size of ALSA at 48 kHz is 6000 frames, which is about 125 ms; the current program reads 20 ms of data each time, and uses the reading time as the observation time. The status timestamp shows a batch arrival of about 125 ms. The same audio needs to be compared under uniform and batch delivery to confirm the impact on beat recognition. The actual playback content during sampling was not synchronously annotated, and this factor cannot be directly identified as the only root cause.

Another known limitation is that the web music rhythm follows the foreground and heartbeat requirements of the action session and may stop when leaving the page; it is also the current rule that the physical handle is blocked if it is only connected. The above rules are different from the user's desire to continue listening to music and manually take over at any time, and need to be designed as clear control rights.

Numerical Evidence: Workspace `artifacts/audio-interaction-20261025/music-clock.json`, `music-live.json`, `gate-history.json`. These files are not original recordings and are not considered acceptable for music classification accuracy or action effects.

## Subsequent acceptance sequence

1. Fix the real microphone beat and timeline, and verify whether the head and body follow the beat respectively.
2. Verify the takeover rules for idle connections and active operations of the handle to avoid contention from multiple sources.
3. Open the common action entrance and select a speech understanding engine.
4. Use Chinese to change statements, negation, background music, network timeout and multi-step sit-stand verification; read back the judgment execution results with actual actions.

This plan is filed in the function ledger F26; the general action directory is still filed in F20, and the music effects and questions are filed in F24 and F25 respectively to avoid repeated counting.
