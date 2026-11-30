# Radxa ZERO 3W: Burning and first use

This page applies to **Radxa ZERO 3W**. The motherboard silk screen is **Cubie A7Z** When, use [A7Z programming and network configuration instructions](../../radxa-cubie-a7z/image/README.md). See the download portals for both motherboards.[Download the image according to the motherboard](../../README.md#download-the-image-for-your-board).

> [20261027 Mirror](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261027)It has been made public and set to Latest, and the construction, decompression and read-only and issuance attachment verification have been completed; the physical acceptance of this version of the new card is still to be completed. It is pre-installed with web software upgrade and local R3 "sit/stand"; use it after completing the original calibration/stand process, see[Software Updates and Voice](../../docs/software-update-and-voice-guide-20261027.md). Existing cards can retain their own data through component upgrades in the future, so there is no need to re-flash for each web page function.

After doing this, the duck will be able to stand and walk. Use a browser throughout the entire process, no SSH or typing commands.

> **The image is free and is only for personal study and non-commercial reproduction.** The walking and action models inside are the author's personal, non-commercial license:
> Do not pre-install or distribute with HAT, complete machines, kits and other products. Do not sell burned cards, nor can they be used for paid services.
> The licenses for each part can be found in the image. `/usr/share/doc/microduck/`, there are the same three txts on the release page.

## 1. Preparation

- One installed**Fit HD-1910 version**Duck: 15 servo IDs are configured and HAT is inserted. Do not use this image for original XL330 ducks.
  - Our actual test is Radxa Zero 3W (without eMMC) + 32 GB microSD card, and the HAT is the C1 version.
- Trunk IMU, choose one of two:
  - **IMU module**(BNO085 or LSM6DSV16X) Four wires are directly connected to the motherboard: J5 of the HAT, or pin 27/28 of the 40-pin.
    D1 Edition HAT I put one in my head LSM6DSV16X(Address 0x6A), The torso module should be set to **0x6B**.
    LSM6DSV16X The module is recommended to be installed like this: module x Shaft down, z The axis faces the front of the duck (this is how duck No. 2 is installed). Dress like this, IMU You can skip that step directly.
  - Or the IMU board (ID 200) on the servo bus: when the module cannot be recognized, the main program will go to the bus to find it.
    20261023c Start automatic recognition FT6, This warehouse imu_to_dxl of Feetech firmware(0.2.0 onwards), and use 124/12 SFLP Layout DXL 2.0 firmware.
    Not all firmware from all manufacturers are compatible: other register formats, ID Or the baud rate needs to be adapted; IMU The page will display the actual recognition results.
    Replacement IMU Or re-calibrate the direction after installation. The old Feetech The direction confirmation cannot be used directly for DXL2 Shangli.
  - **The IMU must be connected before powering on for the first time.**: The duck will recognize it by itself when it is turned on for the first time.
- A microSD card, 8 GB or more, 32 GB recommended; a card reader.
- A computer (for card burning) and a mobile phone (for network distribution).

## 2. Download, check, and burn the card

1. Download `microduck-replica-Date.img.xz` with the same name `.sha256`(GitHub Releases or network disk).
2. Check that the file is not corrupted (you can skip it, but check this first if something strange happens):
   - Windows: Open PowerShell in the download directory and run `Get-FileHash microduck-replica-Date.img.xz`, follow `.sha256` Check the string in the file (regardless of capitalization);
   - Mac / Linux: `shasum -a 256 -c microduck-replica-Date.img.xz.sha256`.
3. use [balenaEtcher](https://etcher.balena.io/) Burn card: Select image file (`.img.xz` No need to decompress) → Select SD card → Flash.
   You can also use the official Raspberry Pi Imager: Select "Use Custom Image" at the bottom of "Operating System".
4. After burning Windows, you may get the message "Requires formatting", click**Cancel**, do not format.

## 3. First boot

1. Insert the SD card into the motherboard and power on the duck (the servo power supply is also connected).
2. Wait **About 3 minutes**. There are three things you need to do when you turn on your computer for the first time: expand the remaining space on the SD card; give the duck a name (`duck-` Add 4 digits, e.g. `duck-c51b`); Recognize the IMU module. It will be faster to start up later.
3. When Duck cannot connect to any WiFi (this must be the case for the first time it is turned on), it will open a hotspot by itself:
   - Name:`Microduck-` Add the same 4 digits, e.g. `Microduck-c51b`;
   - Password:`microduck`.

## 4. Connect your mobile phone to your home WiFi

1. Found in the mobile phone WiFi list `Microduck-xxxx`, enter password `microduck` Connected.
   When the mobile phone prompts "This network cannot access the Internet", select**Keep connected**.
2. Mobile browser opens **http://10.42.0.1:8000/** , see Microduck Studio.
   If it cannot be opened, first remove the phone’s**Mobile data turned off**Try again (some Android phones will bypass WiFi without network).
3. The top is the "Connect to WiFi" card: click on your home WiFi, fill in the password, click "Connect", read the words in the confirmation box, and then click "Disconnect to connect to "your home WiFi"".
   You need to fill in the password every time you connect, the same is true for "saved" networks.
4. The duck will turn off the hotspot to connect to your home WiFi,**The phone will disconnect, this is normal**.
5. Connect your mobile phone (or computer) to your home WiFi and open it according to the device (xxxx is the 4 digits in the hotspot name):
   - **Windows computer**: **http://duck-xxxx:8000/**（%E4%B8%8D%E5%B8%A6 `.local`, can also be opened with an agent such as Clash);
   - **iPhone, Mac**: **http://duck-xxxx.local:8000/**；
   - **Cannot be opened on Android phone or above**: Go to the router’s management page and search in the device list `duck-xxxx`, open with its IP, e.g. `http://192.168.1.23:8000/`。
   - After opening, the "More" page will have all the current addresses of this duck, and you can add a bookmark.
6. The password is filled in incorrectly, or the duck is not connected: the hotspot will come back on its own (usually immediately, the slowest is about 2 minutes). Connect again `Microduck-xxxx`, the card will write in red why it failed to connect last time, change it and try again.

I don’t want to use WiFi at home: I always use Studio connected to the duck’s hotspot, and all functions can be used.

**Security reminder**: Everyone knows the hotspot password. Studio does not have a login password by default, so**People nearby can control the duck by connecting to the hotspot**.
Before presenting outside, go to the "More" page of Studio to set a login password.

**Outdoor usage without WiFi**(Speak on mobile phone + handle) See you [Studio's offline instructions](../studio/deploy/OFFLINE.md):
Mobile phone connection `Microduck-xxxx` open after `https://10.42.0.1:8000/m`，%E6%8C%89%E6%8F%90%E7%A4%BA%E8%A3%85%E9%B8%AD%E5%AD%90%E7%9A%84%E8%AF%81%E4%B9%A6，%E5%B0%B1%E8%83%BD%E7%94%A8%E6%9D%BF%E8%BD%BD Vosk Recognize ”phone talking”; physical handle Bluetooth direct connection, no need WiFi.

## 5. Follow the “Getting Started Checklist”

There is a "Getting Started Checklist" on the overview page, start from top to bottom. There are three buttons for each step: "Do" to take you to the corresponding page; click "Completed" if you have done it before (for example, the servo zero position has been calibrated long ago); click "Skip" if you don't want to do it yet. If the main program says that this step has not been completed yet, it will remind you of the consequences when you click "Complete" or "Skip". Once confirmed, it will count.

1. **Servo zero position**: Go to the servo page, put the duck in the zero position (legs straight, head straight, mouth closed), and click "One-click calibration".
2. **IMU direction**: Go to the IMU page for rough correction: hold the duck up with both hands, straighten it, don't move, and then lower your head forward according to the page prompts.
   After the page has calculated the direction, it is handed over to the main program for verification again: straighten it, and then **Lower your head forward 15~30° within 20 seconds**.
   The main program has been verified and the direction is recorded.
   - **A more accurate approach: calibrate while standing**. Click "Stand Enable" on the IMU page, and the 15 servos will all turn to the standing position and lock within 3 seconds (it can also stand in calibration mode,
     Just don’t worry about balance, just hold on). After standing still, do the ”Standing Calibration” (still, front, back, left, right). After doing the ”Disablement” or the ”Unloading” from the top, hold on to the duck..
     Calculated direction No. 3 Write the steps into the main program together. Even if you don’t do rough school, you can still do it standing up..
   - **Have done it before, or want to skip it first**: Click "Complete" or "Skip", the third step will be to write the IMU direction according to the default installation method:
     Bus IMU Use the official installation method for small boards; BNO085 use fork Default installation method; LSM6DSV16X Recommended installation method using replica (module x Shaft down, z Shaft facing forward).
     If you pretend to be different, you will fall to one side when you stand up: do the standing calibration as above and write the main program again..
3. **Write into the main program**: Write the results of the above two steps into the main program at once. let duck before writing**Sitting or soft**(To enable standing posture, click "Disable" first), and the servo power must be turned on.
   After writing the main program, it will restart (about 20 seconds, one minute if slow), and switch from calibration mode to motion mode.**Hold the duck**.
   If the main program does not recognize this calibration, it will automatically change back to the original one, and the reason will be written on the page.
   From now on, you can stand and walk immediately after turning on the computer, even without opening a web page.
4. **With handle**: Go to the controller page and click the wizard to configure the Bluetooth controller. You can also use the handle on the web page first.
   A handle like the Thor G50 Pro that can cut platforms, with the dial on the back **X-file (Xbox)**: 20261021b Switch to X mode and connect immediately; S mode (Switch Pro) pairing can be successful, but the main program cannot receive the buttons, and the controller will shut down after a while (the reason is still under investigation).
5. **Test emergency stop**: **short press**Select the handle once to confirm that the duck can release its force immediately. (Press and hold Select for 2 seconds to sit down, unload,**Shut down**, don’t hold it down when testing emergency stop. )
6. **Stand up and take a few steps**: Click "Stand Up", then click "Start Walking", and push the joystick.

If you want the duck to soften immediately at any time: click the red "Relief" in the upper right corner of the page, or press the space bar.

## 6. How to press the handle

Press the Xbox controller position and say:

| Button | What to do |
|---|---|
| Start | Press for the first time to stand up, press again to start walking/stopping |
| Left Joystick / Right Joystick | Go / Turn |
| Select short press | Release force immediately (emergency stop) |
| Select hold for 2 seconds | Sit down, unload, shut down |
| Under the cross key | sit down / stand up |
| Cross key right | Restart all servos |
| A (the one below) | Lower your head to pick up something |
| X (the one on the left) | forward roll |
| LB / RB | Left foot kick / right foot kick |
| Y / B | Head Pattern/Body Posture |
| Trigger | Open your mouth |
| Press and hold the D-pad for 3 seconds | Switch between walking and roller skating (passive roller skating assembly must be installed, don’t press it for ordinary ducks) |

Leave space around the duck when first trying the roll and kick. Which model corresponds to each action, see the image `/usr/share/doc/microduck/model-notes.txt`.

## 7. Something went wrong

- **Can’t see `Microduck-xxxx` Hotspot**:
  - When the duck is connected to your home WiFi, do not turn on the hotspot and use it directly. `http://duck-xxxx.local:8000/` Or open the IP in the router;
  - Wait an extra 2 minutes when turning on the phone for the first time; before that, cut off the power and turn it on again.
- **The page cannot be opened**: Confirm that the phone is connected to Duck’s hotspot (or in the same WiFi as Duck), and there is `:8000`;Turn off mobile data on your Android phone and try again.
- **The computer has an agent such as Clash turned on.**: `.local` The address will be picked up by the agent and cannot be opened (502 reported). Windows uses `http://duck-xxxx:8000/` or IP;
  If the TUN mode still cannot be opened, set the LAN (192.168.0.0/16, 10.0.0.0/8) to direct connection in the proxy software, or add it to the bypass list. `*.local`.
- **The IMU step says "Which IMU has not yet been reported by the main program?"**: Most likely the module was not recognized when the computer was turned on for the first time. Check the wiring and address (the trunk module on the D1 version HAT needs 0x6B),
  Then run with SSH `sudo microduck-firstboot --detect-imu-only --force`, and then restart the duck.
- **Help**: On the "More" page of Studio (you can also go to the "Log" page on a computer), click "Export Diagnostic Package", send the file to the group, and tell me which step it is stuck on.
  The diagnostic package contains the serial number and LAN IP of the duck. If you mind, send it privately.

## 8. Advanced (can be used even if not required)

- **SSH remote login**(If something goes wrong, log in and fix it yourself without reburning the card): "SSH Remote Login" on the "More" page of Studio.
  First set the web page login password above, and then**Set your own SSH password**(at least 8 digits, cannot be `microduck`), click "Open SSH password login".
  The login command will be written on the card, such as `ssh radxa@duck-xxxx`：Open PowerShell on Windows or Terminal on Mac to run it and enter the password you just set.
  This password is also a duck `sudo` Password to use. If you no longer need it, click "Turn off SSH password login" to return to key recognition only.
  When leaving the factory, SSH only recognizes keys but not passwords. In the image**Take no one's keys**, and there is no default password for remote login.
- **Local login**(connected to monitor and keyboard): User name `radxa`, default password `microduck`, root cannot log in. Use after logging in `passwd` Change it.
- **Register SSH key**(No password required, more secure): "Method 2" of the same "SSH remote login" card.
  Windows running in PowerShell if you don’t have the key yet `ssh-keygen -t ed25519`, press Enter all the way;
  Run again `type $env:USERPROFILE\.ssh\id_ed25519.pub`(Mac: `cat ~/.ssh/id_ed25519.pub`), paste the entire line typed out, and click "Register this key".
  **Post only `.pub` That**, the other is the private key, don’t give it to anyone. Registered keys are listed on the card and can be deleted.
- **Studio login password**: Set on the "More" page. Can also be run on duck with radxa `python3 -I /home/radxa/studio-dev/run.py set-password`, **Don’t add sudo**(If Studio is added, the password file cannot be read).
  When no password has been set, anyone who opens Studio can set the first password, so set it yourself before going out for a presentation.
- **Forgot login password**: SSH login duck, delete the password file `/var/lib/microduck-studio/password.json` or `/home/radxa/studio-dev/state/password.json`(which one is being deleted), run again `sudo systemctl restart microduck-studio`, it will return to the state without password.
- **Answered the camera**: The image uses the test screen by default, and no error will be reported if the camera is not connected. Whoever took the camera, put it `/etc/robot/robotd.toml` inside `[media]` segmental `source = "test"` Change to `source = "camera"`, run again `sudo systemctl restart mediad`.
- **Two default behaviors to know**:Battery voltage is low**Will not shut down automatically**, only warns on the page, stop charging when you see the warning, and don’t discharge the battery;
  After the duck falls**Will not automatically unload force**, press Select or click "Unload" before lifting up.
- **HTTPS Certificate/Mobile Microphone**: Generate a local CA when starting the computer for the first time (`/etc/microduck/tls/`), Studio automatically starts using HTTPS.
  The old duck can be used `sudo microduck-firstboot --tls-only` Migration; how to install the certificate on the mobile phone and how to use it when there is no WiFi, see [Studio's offline instructions](../studio/deploy/OFFLINE.md).
- **What is included in the image and the license?**: on the duck `/usr/share/doc/microduck/` Directory, or [Image build instructions](README.md#whats-in-the-mirror).
