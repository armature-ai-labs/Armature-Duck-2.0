# Continuous voice and music interaction

The user has confirmed: R3 clicks to turn on the voice, and clicks again to turn it off; the sound comes from a nearby mobile phone or speaker; when listening to music, it responds with small head and body movements, and when asked "How do you feel?" and "Do you like this kind of song?" it makes different sounds according to the feeling of the music. Inherited onboard microphone, local recognition, existing web pages and SSH software updates.

## First Delivery: R3 Continuous Voice

After turning on, a bounded microphone stream is shared, and the pause is automatically divided into sentences. Each sentence can be up to 10 seconds; closing, Select, controller loss, input frame loss, and service exit all cancel unexecuted recognition and playback. Key duplication is ignored, R3 already held down when starting must be released first. Keep the sit/stand command. According to the user's subsequent explicit request, R3 or the web page will make a short call when it is actually opened. The default daily mode will no longer play the user's original words; the identified actions and music problems will be responded to using the duck's native call. Recording replay is an independent function. Explicit echo configuration and CLI record are retained, and individual keystrokes are left to be decided later. When playing your own voice, pause the sound collection processing and leave a trailing interval to prevent self-repetition. Use click mode by default, leaving explicit hold configuration for fallback. No audio storage, no cloud service.

The first delivery has been confirmed by repeating the actual clauses. The subsequent daily mode uses sit-stand commands, native calls and music questions and answers for acceptance. It will no longer be executed after clicking again. You can't make the click toggle still have to be held down or automatically turn off every 10 seconds. If the microphone fails, you must exit this round of monitoring and cannot repeat the busy loop.

The user then explicitly requests to close and there are different prompts: when explicit R3 or the webpage is switched from opening to closing, low coo is used once, and chirp is used to open; the monitoring continues after the clause is finished, and the closing prompt is not played. Select, disconnection, input frame loss, failure and service exit are automatically canceled without calling. Closing the prompt will continue to use the bounded dispatch thread. Reopening/exiting will cancel the old prompt that has not been broadcast and will not create a new thread for each click.

## Second Delivery: Music Perception and Response

The same microphone stream produces beats and rough lilts, lows, loose swings, and indeterminate states; does not recognize tempo as an accurate jazz style. Inquiry sentences and action commands are processed separately. Only confirmed questions are used to trigger calls, and the own audio is suppressed during the call. Use a questioning tone when you are unsure. The interrogation needs to be tested while the music continues to play, and cannot be replaced by just a silent unit test.

## Third Delivery: Actions and Web Pages

Small head and body intentions are issued through Studio's existing control arbitration, and only run when the policy takes over, the state is fresh, and the posture is stable. Manual operation of the handle, web control, recording and playback, agility, sit-stand and loss of contact priority; no active effort, no policy activation, no model change. Stop the groove after muting, data expiration or closing. The web page shows monitoring, tempo, musical feel and pause reasons. The current board does not have a heat sink, so you need to record the load and temperature before enabling resident analysis.

## Release

Gradually deliver testable versions, retain pre-installation files and configurations, and write tests and versions into the software function ledger. Only restart the services required for this task; do not restart the motion core. The acceptance of real actions is left to the user.
