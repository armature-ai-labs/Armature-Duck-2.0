# Studio Chat and the Desktop App

Armature Studio has a chat panel on the right side of every page. You can ask it about the duck, or ask it to do things in Studio for you: open a page, read servo health, scan the bus, explain an error. It uses an AI model (Claude by default) with a key that is stored on the duck.

The **desktop app** is the recommended way to use it. It opens Studio in a single window, so the chat agent always acts in that window and never in a stray browser tab. A normal browser tab still works if you can't install the app.

## 1. Install the desktop app

Download the latest build from the repo's **Releases** page (look for "Armature Studio desktop"):

| Your computer | File to download |
|---|---|
| Mac with Apple chip (M1 and later) | `Armature Studio_..._aarch64.dmg` |
| Older Intel Mac | `Armature Studio_..._x64.dmg` |
| Windows | `.msi` or `-setup.exe` |
| Linux | `.AppImage` or `.deb` |

- **Mac:** open the `.dmg` and drag the app to Applications. From desktop-v0.1.1 on, the Mac builds are signed with Armature's Developer ID and notarised by Apple, so they open like any other app. (desktop-v0.1.0 was not: right-click it and choose **Open** the first time.)
- **Windows:** not code-signed yet. If SmartScreen appears, choose **More info**, then **Run anyway**.

If there's no release yet, a maintainer can make one from GitHub: **Actions → Desktop app release → Run workflow**. To build the app on your own machine instead, see "Building it yourself" below.

## 2. Connect to a duck

1. Power on the duck and wait about a minute.
2. Put your computer on the same Wi-Fi as the duck, or join the duck's hotspot.
3. Open **Armature Studio**. It searches for the duck automatically.
4. If it doesn't find the duck, type its address and press **Connect**:
   - On the same Wi-Fi: `duck-c4ef.local`. Each duck has its own name, so ask whoever set it up.
   - On the duck's hotspot: `10.42.0.1`
5. Sign in with the Studio password.

The app remembers the last duck. To connect to a different one, use **Switch Robot** (Cmd or Ctrl + Shift + K).

No app? Open `http://duck-c4ef.local:8000` in Chrome. Everything works the same, but keep **only one** Studio tab open, or the agent may act in the wrong one.

## 3. Add an AI key (once per duck)

1. In Studio, open **Settings → AI**.
2. Choose **Anthropic (Claude)**.
3. Paste an API key from console.anthropic.com. OpenAI, Gemini, OpenRouter and Doubao also work.
4. Press **Save**, then **Test**, then **Set Active**.

The key is stored on the duck, not on your computer. Everyone who uses that duck shares the key and its usage cost. Never paste the key into chat or commit it to the repo.

Without a key, the chat still answers simple questions with built-in rules, and it tells you so.

## 4. Use the chat

The panel opens on the right. Collapse it with the arrow, and reopen it with the **Chat** tab. When a conversation is empty, it shows a Getting started checklist with example questions.

**Control modes** (the selector at the top of the panel):

| Mode | What the agent may do |
|---|---|
| Watch only | Reads pages, logs and servo health. Never clicks or changes anything. |
| Ask before each action (default) | Shows each click or command and waits for your **Approve step**. |
| Auto for safe steps | Clicks safe things itself (tabs, refresh, reading). Anything risky still waits. |

These always need your **Approve**, in every mode: robot moves, stand/tuck/sit/walk, servo writes, zeroing and calibration, torque changes, ID changes, flashing, hand-back to robotd, reboots, and uploads.

While the agent works, an orange outline and a "Claude" label show what it is about to click. Press **Esc** or **Stop** to halt it immediately.

**Good first questions:**
- "Check every servo and tell me if anything looks wrong."
- "What is this page for, and what should I do here?"
- "Read the recent logs and explain any errors in plain words."
- "Walk me through calibrating the left knee."

**Calibrating the IMU for policy training?** Studio's IMU page has a guided four-step setup with photo checks by Claude: see [IMU Setup](imu-setup.md).

## 5. Safety notes

- Keep the duck on its stand, or held, before approving any move.
- Check the battery before long sessions. Below about 7.0 V, servos can time out and calibration gets unreliable.
- If anything moves unexpectedly, press **Stop** in chat and use Studio's relax/torque-off control.
- The agent can be wrong. Read each Approve card before you press it.

## 6. Troubleshooting

| Problem | Fix |
|---|---|
| App says "No duck found" | Same network? Try `10.42.0.1` on the hotspot, or check the duck's address with whoever set it up. |
| Chat chip says "No AI key" | Do step 3 on that duck. |
| "Connection to the robot lost" | Wi-Fi dropped or Studio restarted. Wait a few seconds and resend. |
| Agent says the window isn't connected | Reload Studio from the app menu (Cmd or Ctrl + R). Close any extra Studio browser tabs. |
| Mac says the app is damaged or can't be opened | Download desktop-v0.1.1 or later (signed and notarised). With desktop-v0.1.0, right-click and choose Open, or run `xattr -dr com.apple.quarantine "/Applications/Armature Studio.app"` |

## Building it yourself

You need Node 20+ and Rust (rustup). On Linux, also install `libwebkit2gtk-4.1-dev librsvg2-dev patchelf`.

```bash
cd software/desktop
npm install --include=dev
npm run build
```

The installers end up in `software/desktop/src-tauri/target/release/bundle/`.

## Releasing (maintainers)

Push a tag `desktop-vX.Y.Z` whose version matches `software/desktop/src-tauri/tauri.conf.json`, or run **Actions → Desktop app release → Run workflow**. The workflow:

- builds the Mac app for Apple silicon and Intel;
- signs every binary with the Developer ID (hardened runtime, secure timestamp);
- notarises and staples the `.app` and the `.dmg`;
- checks the result with `spctl` and `stapler validate`, and fails unless Apple answered "Accepted";
- builds Windows and Linux with tauri-action.

It needs seven repository secrets. Set them yourself, from a Mac with the certificate in its keychain; each script asks for its secrets with hidden input:

```bash
scripts/set-apple-secrets.sh "$HOME/Downloads/Armature Lab/.geas-signing"   # APPLE_CERTIFICATE, _PASSWORD, APPLE_SIGNING_IDENTITY, APPLE_TEAM_ID
scripts/set-apple-api-key.sh ~/Downloads/AuthKey_<KEYID>.p8                  # APPLE_API_KEY_P8, APPLE_API_KEY_ID, APPLE_API_ISSUER
```

The notary key is an App Store Connect Team Key with Developer access. Studio has its own key, separate from Geas, so either can be revoked on its own.

## Deploying the chat to a duck

Ducks need Studio from `main` (with the chat sidebar). From a computer on the duck's network:

```bash
python3 tools/deploy_to_duck.py --host duck-c4ef.local
```

If the last step reports a sudo problem, finish the switch-over by hand. It asks for the duck's sudo password:

```bash
ssh -t radxa@duck-c4ef.local "sudo rsync -a --delete /home/radxa/studio-dev/ /opt/microduck/software/current/studio/ && sudo chown -R radxa:radxa /opt/microduck/software/current/studio && sudo systemctl restart microduck-studio"
```
