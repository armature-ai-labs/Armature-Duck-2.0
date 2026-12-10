# AI dialogue access configuration

The first version is used to save the model connection first, and then test and text chat after activating the service.**The duck's microphone, speaker, real-time voice or AI action call has not been connected.** Selecting the current connection does not change existing R3, local sit-stand passwords or music functions.

2026-10-27 installed to duck-0de6;[Deployment and verification records](superpowers/verification/2026-10-27-ai-provider-settings.md). If you don’t have a real account or key, you can save the draft first.

## Start from the web page

Open `http://duck-0de6:8000/#/settings`，%E7%99%BB%E5%BD%95%E5%90%8E%E5%9C%A8%E9%9D%A0%E5%89%8D%E7%9A%84“AI Dialogue” card operation. The original ”Voice and Music Interaction” panel also has a setting entrance.

1. Click "New Connection" and fill in the name.
2. Select the provider and fill in the basic address and Model ID. If you don’t have an account, you can fill in the name first and save the draft.
3. After activating the service, fill in the API Key on the web page and save it. The key does not need to be sent to the chat.
4. The complete configuration can be "set as current"; clicking "Test Connection" will send a short real model request.
5. Send a message in "Text Chat" to see if the model answers normally. Text replies do not drive bots.

Save up to 10 sets of connections. Saving, editing and selection will not automatically access the cloud; when necessary fields are missing, they are clearly displayed to be completed and cannot be tested or trial chatted. The current selection will be retained when the web service is restarted.

## Two types of providers

| Select | Basic address and model |
| --- | --- |
| Bean bag·Ark text model | Prefilled`https://ark.cn-beijing.volces.com/api/v3`；Model ID or inference access point ID, API Key Fill in from own Ark console. Not a bean bag phone App Login information. |
| Other OpenAI compatible interfaces | Fill in the HTTP(S) base address, model name and Key provided by the service; program append`/chat/completions`. Only explicit local services are available over HTTP and "no API key required". |

Doubao Real-time Voice 3.0 uses another set of WebSocket interfaces and event protocols, and the real-time voice address or audio service Key cannot be used as an ordinary text interface. This version does not pretend to support it; voice adaptation will be done separately in the future.

The request is made by the web backend on Duck. When using the cloud model, the duck itself needs to be able to access the Internet; the mobile phone or computer access control web page must also be able to connect to the duck. Whether the model can be called depends on the user's own account permissions, Model ID and the actual response of the interface.

## How to save keys and conversations

- Key is stored locally and privately`ai-connections.json`, Linux permission 0600, no additional encryption. Reading the configuration only returns whether it has been saved, not the complete key; it does not enter the browser localStorage, logs or diagnostic packages.
- When editing the same provider and address, leaving the Key input blank will retain the saved Key; changing the provider or address will not secretly use the old Key. You can check to clear it, or explicitly select the local Key-free service.
- The input box is cleared after saving. The new base image does not contain anyone's Key; software upgrades retain local user configurations, and private permissions should be maintained when backing up private configurations.
- The text context is only retained in the current page memory; it will be cleared when switching, modifying connections, or leaving the settings page, and the chat history file will not be written. The input can be up to 2,000 words, the model can reply up to 4,000 words, and the recent context is retained in full rounds, with a total maximum of 12,000 words.

## Common feedback

| Tip | Next step |
| --- | --- |
| To be completed | Fill in the Model ID, address or Key, and then save. |
| API Key is invalid or has not been activated yet | Verify that the Key belongs to the current provider and the corresponding service has been activated. |
| Access denied by provider | Check the account permissions of the selected model. |
| Model or interface path does not exist | Check the Model ID and basic URL to avoid repeated filling in`/chat/completions`. |
| Current limit or insufficient balance | Go to your provider console to check the quota and call limits. |
| Request timeout or connection interrupted | Check duck network, service address and provider status and try again. |
| Connection changed | The configuration was modified during the request, and the old result will not be regarded as the success of the new configuration; re-read and test again. |

"Test successful" only means that the request was answered normally, and does not mean that continuous connection, hardware voice or all models have been accepted. Currently, there is no real user key. Development checks use local simulation providers. The real cloud effect needs to be verified after activation.

## Reference and follow-up

This version draws on Xiaozhi's structure of configuring recognition, dialogue and synthesis into modules to implement lightweight access management in the existing Studio, without installing a complete set of Xiaozhi servers in RK3566. In the future, it will be independently adapted to receive microphone sound, complete recognition/real-time voice, speaker output and restricted action entrance.

- [Xiaozhi server configuration source code](https://github.com/xinnan-tech/xiaozhi-esp32-server/blob/main/main/xiaozhi-server/config.yaml)
- [Beanbao Ark official calling example](https://docs.volcengine.com/docs/ark/context-management?lang=en)
- [Doubao real-time voice 3.0 official interface](https://docs.volcengine.com/docs/DoubaoVoice/endtoend-realtime-voice-full-duplex-version?lang=en)

The function belongs to the software general ledger F26; the music tracking and body model issues remain the original records, and the AI configuration entry is not regarded as they have been fixed.
