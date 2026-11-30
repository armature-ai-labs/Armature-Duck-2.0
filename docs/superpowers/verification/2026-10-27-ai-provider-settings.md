# AI access configuration entrance: verification and delivery status

Date: 2026-10-27 (Tokyo time, work spans from 10-26). The user confirmed that "it has not been activated yet, please make the configuration entrance first".

**Status: Installed to duck-0de6 via SSH, HTTP, running files and user data checks passed after deployment.** The code, simulation interface, browser process and device isolation single test passed. After the user confirms "stopped", the readback still shows that the policy is on, standing, and all joint speeds are 0; make a replacement that is consistent with the web page.`robot.stop → robot.enable {on:false,toggle:false}`, receive accepted and confirm policy_enabled=false, and then update the web service. There is no automatic re-enabling or replacement of models.

## Freezing code and capabilities

- Implementation`907a4a2f2abc0e013044954b829a7e2eb257e9a4`;Long reply context correction`7536e0e48d1a0e92ced15f97417b0247a02a827d`;Request cancellation/slow response deadline correction`991bb50278c185f13248c03519b8e21c4eb0b800`. The final run file freezes at 991bb50.
- There is an entrance to the voice panel in "AI Dialogue" at the top of the settings page. Up to 10 connections, Beanbao Ark text model and custom compatible interface, name/Base URL/Model ID/Key or clear local key-free, save draft, current selection, edit and delete, real short connection test, text multi-round trial chat and clear.
- Save and choose not to access the provider. If the configuration is not complete, you cannot select/test/chat. Only the address, model and authentication saved by the user are used; ordinary Chat Completions and Doubao-specific real-time voice protocol are described separately, without pretending that the hardware voice is connected.
- Private single file atomic write, POSIX0600; Key is not returned as a secret field, does not enter browser persistent storage, logs or diagnostic packages, and is cleared after input and save. Address/provider changes do not use the old key. Web page login password, session, Origin and CSRF protection have been set up; all AI responses are no-store.
- The AI module has no robot port dependencies, does not execute actions, RPCs, or code in replies; does not modify existing audio services, R3, music, motion models, or networks.

## Check run

| Range | Result |
| --- | --- |
| New function storage/client/real HTTP | 23 items passed in the first round; including atomic access, damage preservation, Key/URL change, draft, login/CSRF, diagnostic desensitization, local simulation request, current limit/timeout, etc. |
| Relevant wide coverage returns | 161 items passed, 120.400 seconds, occurred before the last long reply and deadline correction; Windows has default audio AF_UNIX thread and resource warning retention, and is not claimed to be clean Linux acceptance. |
| Node | 29 related inspections passed; 5 long reply and component life cycle orientation passed. |
| Independent specification review | 24 Python items and 5 Node items passed, with no omissions or out-of-scope implementations. |
| Independent quality review | 16 client/HTTP passed, 2.899 seconds; only important network issue was fixed and approved 991bb50. |
| The final real local Edge | Passed in 5.595 seconds, no console error; 320/390/1440 layout, draft and two sets of connections, save/choose not to send external requests, reload to retain the current connection, Key does not echo, short test, continue after multiple rounds/long replies, 401/echo Key desensitization, clearing and deletion all passed, the fake robot has no AI action output. |
| Isolated single test on duck | Using frozen staging module and temporary test directory, 21 items passed, 1.283 seconds; including Linux0600 and slow response/cancellation of recovery. The running web page was not replaced, the actual user configuration was not written, and the public AI service was not accessed. |

The browser uses a local mock provider to actually receive HTTP requests and can differentiate between saving/selecting and actual testing/chatting. The simulation key only exists in a temporary state for testing, not user credentials, and is not included in the image or deployment run file.

## Review findings and corrections

1. Global replacement of short Key after early JSON serialization will change the field name/identity. Change to structured processing of display strings, protect schema/identity fields, and separate desensitized model output; yes`key='model'`Return.
2. The upper limit of model output is 4000 words, while the old verification of historical messages is only 2000 words. A long reply will cause the next round to fail. Change to user 2000, assistant 4000, total 12000, crop according to the complete old round, and do not truncate the content of the previous round; the real browser can still continue after verifying the 2501-word reply.
3. Old client only in`getresponse()`Check the total time after returning. Slowly sending the status line/response header can occupy two work slots for a long time; async wait timeout cannot terminate the thread. The timeout of 0.05 seconds is reproduced independently and is actually 0.812 seconds. It is subsequently busy after two cancellations. Changed to canceling control on each request, retaining the real connection socket, watchdog interrupting connected I/O and finally recycling; review the 0.05 second limit and exit in 0.062 seconds, and restore after canceling twice, the third time in 0.015 seconds.

Limitation: The system DNS resolution of the Python standard library cannot be interrupted directly; if the resolution/connection is returned after expiration, it will be closed and no credentials/requests will be sent. No claim is made that all operating system DNS meet absolute deadlines. Configuration requests do not block the web page event loop, and the concurrency of abnormal requests is limited.

## Installed package

- Source 991bb50, 8 running files, staging:`/home/radxa/.web-ai-settings-20261026-86ab26ebd5`.
- Only replace 8 Studio running files and restart microduck-studio, PID11672→27725; the PIDs and startup times of robotd1097, padd1135, and duck-echo6325 remain unchanged, and all services are active and voice services are enabled.
- The installation script reconfirms the actual policy_enabled=false before stopping web services, backups and atomic updates. Backup directory`/home/radxa/.microduck-backups/web-ai-settings-20261026-86ab26ebd5`, permission 0700, including the original running file, manifest and user data; the script has a failure rollback.
- Independent check exit_code=0 after deployment: HTTP 200 for home page, healthz and all related resources, web page resources and disk hash are consistent, 8 list hashes are consistent; AI configuration request not logged in 401; original 12 user data file hashes remain unchanged. The configuration process after login has been verified by a real local Edge+ simulation provider. On-site login is not bypassed, and no test key is written to the device or test connection is made.
- Evidence:`deployment/apply_frozen_remote.result.json`, `deployment/device-verification.json`, `deployment/stop_before_update_remote.result.json`. There is no reburning the image, enabling OTA or changing Wi-Fi in this round.
- There is no real API Key of the user, Doubao or other real cloud accounts have not been verified; the microphone/speaker, end-to-end voice and AI action calls have not yet been connected.

Description:[Configuration Usage Guide](../../AI-conversation-configuration-20261027.md). The evidence is in the root workspace`artifacts/ai-provider-settings-20261026/`; The software general ledger belongs to F26, and the physical problem of music tracking still fails the acceptance according to the original record.
