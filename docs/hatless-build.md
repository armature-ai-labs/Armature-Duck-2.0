# No HAT · Replace with ¥70 module flying cable

**Translated reference**

> The official HAT is a 4-layer board, double-sided mounting, and 110 components - the sample patch costs thousands of pieces at a time.**Many people think it’s not worthwhile**.
> This is the alternative: a buck module + a half-duplex adapter board, and the remaining flying wires.**The only missing function is onboard audio and shutdown detection signal.**

See first [Getting Started with Hardware](hardware-getting-started.md) Know what HAT does originally, and then look at this to know how not to use it.

[![No HAT wiring diagram](../assets/hw/hatless-wiring.png)](hatless-wiring.html)

> **The source file of the figure is [`hatless-wiring.html`](hatless-wiring.html)** ——Inline SVG, open in the browser after downloading, can zoom, select words, and print A3.
> Change the module or pin position directly to change it. The PNG above is just a preview in GitHub.

**target**: The main control draws power from the battery, communicates with the servo bus via the adapter board, and ToF is connected to I²C —— **Do not open HAT board**, a ¥70 module can replace thousands of yuan worth of proofing.

> ⚠️ **This chapter is a plan and has not been completed yet.** The wiring part comes from the specification book and official schematic diagram, and the software part comes from the official `setup-board.sh` Source code.
> If any step is wrong when doing it, correct it here. After finishing, clear out the section "Things that have not been done yet and need to be verified".

## What to buy

Taobao link will be invalid.**The search term and the number to be viewed do not match**. Search each line by "Search term" and click "See before buying" to select. Find the right one and paste the link to [Electronic control purchase list](electronics-shopping-list.md) inside.

| Stuff | Search term | See before you buy | Appointment price |
|---|---|---|---|
| **Buck module** | ‘UBEC 5V 3A 2S’ | **Input lower limit ≤ 6 V**(Many products marked 2–6S actually start from 7 V, and 2S will drop out of the regulated voltage when it is almost out of power) · Output ≥ 2 A continuous · Synchronous voltage reduction,**Don’t buy LM2596** | ¥10–15 |
| **Half-duplex adapter board** | "Serial Bus Servo Driver Board ST SC" | Either TTL version or USB version will work.**Logic supply range includes 3.3 V**(Some only draw 5 V, so they cannot be connected to the main control) · The servo side power supply can exceed 8.4 V.**If you already have FE-URT-2, it is the USB version, so don’t buy it yet.**(see step 4) | ¥22 |
| 2×20 pin header | "Raspberry Pi Colorful Pin Header 2x20" | 2.54 mm · Vertical · Colorful pins | ¥1 |
| High endurance microSD ×2 | "SanDisk High Durability 64G" or "Haikang PLUS 64G" | **JD.com self-operated** · Standard High Endurance / Monitoring only · **No** Ordinary card like Ultra / EVO | ¥90×2 |
| Card reader | "USB3.0 card reader TF" | USB 3.0 | ¥15 |
| Silicone wire | "18AWG silicone wire red and black" | 18 or 20 AWG · Silicone skin (soft, temperature resistant) · Red and black 1 m each | ¥10 |
| Fuse holder + tube | "5x20 fuse holder with wire" + "5A fuse 5x20" | Spare welding of seat belt wire · Fast melting 5 A | ¥5 |
| Power switch | "Ship switch KCD1" | Rated ≥ 6 A · Single pole single throw is enough | ¥3 |
| PH2.0 3P terminal wire ×5 | "PH2.0 3P terminal cable single head" | 2.0 mm pitch · 3 pins · One end with wire (the other end is bare wire) | ¥5 |
| Dupont Line | "Dupont wire female to female 20cm" | Female to Female · 20 cm · 40 in a row | ¥5 |
| 470 µF Electrolytic | "470uF 16V electrolytic capacitor" | 16 V or above · 105 ℃ | ¥1 |
| *(optional) USB sound card* | "USB sound card driver-free 3.5mm" | **Drive-free**(Linux recognizes UAC standard) · With microphone port | ¥15 |
| *(optional) small speaker* | "3W 4 ohm small speaker" | 4 Ω 3 W · The 3.5 mm port of the sound card needs to be connected to a power amplifier, or you can directly buy a USB small speaker with a power amplifier. | ¥5 |

If you don’t use HAT, you will lose:**Shutdown detection signal**(LM5050-1 IO_06), onboard BMI088 (not used by the official software),**Onboard audio** ——Audio can be replenished using a USB sound card, see step 8.
No shutdown signal + microSD = Hard power failure damages the card.**Shut down the software first and then cut off the power**.

## Step 1 · The main control is on, don’t answer anything

> ⚠️ **The Zero 3W purchased after 2024-11 is the V1.12 version (WiFi module AIC8800). It cannot be burned directly with the Armbian official image.**:
> The light flashes twice, the system can never be entered, and cannot be found in the LAN. The reason is that Armbian equips this board with mainline U-Boot (the memory initialization firmware is v1.21 of 2024-01)
> If you can’t afford a new board, just replace it with Raisa’s own boot program. The official system of Ryza can work, but Armbian can’t, that’s it.
> It took us two days and nine attempts to locate the card. See you.[Trampling on pit records](../TROUBLESHOOTING.md). The following stuck script has already dealt with this step together with other pitfalls.

**Mirror**: Armbian **26.2.1 · Debian 13 (trixie) · minimal · vendor kernel 6.1.115**, the version specified by Pollen official documentation.
There are only 26.8.1 and 26.2.1 left in the domestic mirror site (376 MB):

```
https://fi.mirror.armbian.de/archive/radxa-zero3/archive/Armbian_26.2.1_Radxa-zero3_trixie_vendor_6.1.115_minimal.img.xz
```

Don’t choose `current_6.18`(mainline kernel, not recognized by the official runtime), do not choose the desktop version.

**1a · Make a card**(Integrate WiFi, password, bootloader, and serial port into the image. After burning, plug them in and you can ssh)

Repository [`tools/radxa/`](../tools/radxa/) Copy the three files to any local directory. You must have WSL2 on your computer (if not, run the administrator PowerShell `wsl --install`, restart once):

1. Notepad opens `card.conf`, change WiFi name and password. Username and password default `duck` / `duck1234`. If you want to install official software in China,`HTTP_PROXY=` Fill in the address of the proxy on your computer (for example, if Clash turns on "Allow LAN", fill in `http://%E7%94%B5%E8%84%91IP:7890`）。
2. Right click `1-flash-card.ps1` → "Run using PowerShell", select the downloaded `.img.xz`. It decompresses, changes boot, writes configuration in WSL, and produces one in a minute `xxx-Duck Card.img`(2.2 GB).
3. Solder the pin header first: solder the two diagonal pins first, turn it over to see if they are straight, and then solder the remaining 38 pins.

**1b · Burn card**(Rufus portable version, 2 MB, no need to install)

1. [rufus.ie](https://rufus.ie/zh/) Down `rufus-x.xxp.exe`. Plug the card reader into the computer,**Only insert this USB flash drive device**, double-click Rufus. Asked if you want to check for updates online, click**No**:

   <img src="../assets/flash/flashing-1-Rufus-update-prompt-select-no.png" width="420">

2. "Device" will automatically select the card reader. Click "**Select**", select the one generated above `xxx-Duck Card.img`:

   <img src="../assets/flash/flashing-2-device-selected-choose-image.png" width="380">

3. ‘**Start**", click "The data on the card will be cleared" pops up, click OK, and write for about 2 minutes:

   <img src="../assets/flash/flashing-3-writing.png" width="380">

4. When the status bar returns to "Ready", it's over. Turn off Rufus and remove the card.**Windows will ask "Do you want to format the disk" several times? Click Cancel.**, it does not recognize the Linux partition, normal.

   <img src="../assets/flash/flashing-4-complete-ready.png" width="380">

**1c · Boot, find IP, ssh**

Plug the card into Radxa, plug in a 5V charging head (Apple’s 20W type will do, don’t use Huawei’s fast charging head) **`5V IN / USB_OTG` Mouth**(Silk screen on the back of the board, near the TF card slot).
Wait 2 to 3 minutes for it to connect to WiFi on its own. Look at the lights:**Double flash for a few seconds → Double flash for two minutes → Steady on** Just got up; the double flashing keeps happening, but it just doesn’t get up.
The router background calls `radxa-zero3` Get the IP of the device, Windows comes with ssh:

```
ssh duck@That IP        # The password is card.conf The one inside
```

**An extra life: This USB cable is also a serial port.** Hold the board `5V IN` Plug the port into the computer USB port (the computer supplies power to it), and there will be an additional "USB Serial Device (COMx)" in the device manager.
When opening the serial terminal 115200, the login prompt is displayed. The root password is `card.conf`. If the WiFi cannot be connected or ssh cannot be accessed, check in here.

Once it is lit, you can ssh and then go down.**The problem of not lighting up should not be confused with the problem of wiring.**

## Step 2 · Let `/dev/ttyS2` appear

The card making script has been opened: it crashed in extlinux `uart2-m0` overlay, the kernel console is placed on tty1,`serial-getty@ttyS2` and `ttyFIQ0` All masks are off. Ssh in and confirm:

```bash
ls -l /dev/ttyS2            # Yes
sudo fuser -v /dev/ttyS2    # No one occupies it
cat /proc/cmdline           # Not inside console=ttyS2 / ttyFIQ0
```

Official `setup-board.sh` Will change it `/boot/armbianEnv.txt` of `overlay_prefix` / `overlays` / `console`, does not take effect on this card (Risa U-Boot uses extlinux and does not read boot.scr),
But it can pass its own inspection items and run smoothly.**`apt upgrade` If the kernel package is upgraded, the file name in extlinux.conf must be changed accordingly.**, read before upgrading `/boot/extlinux/extlinux.conf`.

Similarly, overlay will be added in the future (such as camera `rk3568-radxa-zero3-rpi-camera-v2.dtbo`, `setup-board.sh` will mirror it to this name), go to extlinux.conf `fdtoverlays` Add the path at the end of the line and restart. When the camera is not connected `mediad` Will always restart.`robotctl health` Other items are not affected and are normal.

## Step 3 · Power supply, measure once for each section

```
NP-F550 ──► switch ──► Fuse 5A ──┬──► Buck module ──► 5 V ──► Radxa pin 2(or 4)
                                 │        │
                                 │        └── Input parallel 470 µF
                                 │
                                 └──► Servo bus VDD(Original pressure, 18 AWG)
Common ground: negative electrode of battery · Buck output ground · Radxa pin 6 · Servo bus GND
```

```
1  Connect the switch and fuse. Measurement: When the switch is closed, both ends of the fuse should be connected.
2  Connect the buck module, don’t connect it yet Radxa, Quantity output: 5.0 V ±0.2, Polar pair
3  ⚠️ Confirm the polarity before inserting Radxa —— pin 2/4 It is unprotected and connected to the anti-burn board.
4  Radxa Unplug USB-C, Damn pin 2 of 5 V light up, ssh Able to enter
5  Then connect the servo bus VDD
```

## Step 4 · Connect the servo bus to the main control

```
Radxa 40 Needle                     Adapter board MCU side
pin 1   3.3 V    ──────────►   VCC       ⚠️ Only 3.3 V, Accept 5 V its TX Will destroy the main control RX
pin 8   UART2_TX ──────────►   RX        ← Cross
pin 10  UART2_RX ◄──────────   TX        ← Cross
pin 6   GND      ──────────►   GND

Adapter plate servo side
DATA  ──► Servo bus S
V     ◄── Servo bus VDD(Battery original pressure, No. 3 step by step)
G     ──► Common Ground
```

**USB version adapter board**：No need to connect pin 1/8/10, plug into Radxa’s USB port, the serial port becomes `/dev/ttyUSB0` or `/dev/ttyACM0`,
After `robotd.toml` inside `port` Change to that. It saves trouble, but the uart2-m0 overlay in step 2 is no longer needed (agetty is still mask, harmless).

> 💡 **Feetech FE-URT-2 debugging board is a USB version adapter board** —— After assigning the ID, move it directly to the robot: USB-C is plugged into the Radxa host port, TTL port S is connected to the bus, and G is connected to the bus ground.
> **The original voltage of the battery is directly supplied to the servo bus and does not enter the V1 terminal of URT-2.** —— V1 may be connected to USB 5 V directly, and 7.4 V will be fed back into Radxa.
> The dial code on the board is the signal level (3.3 / 5 V), dial 5 V. You don’t need to buy the adapter board yet.
> Prior Radxa recognizes or not CH343:`dmesg | tail` See if there is any `ttyACM0`; If not, the WCH official website has Linux driver source code.
> It is the only debugging board. Once installed, you cannot configure the servo on the computer—— **15 IDs, all matched and then moved**.

**How to branch the bus** ——The head, left leg, and right leg are divided into three parts on the torso. A half-duplex single-wire bus is**Parallel connection**It is not a chain, it can be used in both star and tree shapes. The daisy chain is just for convenient wiring:

```
Adapter board TTL ──┬──► Head and neck   30 → 31 → 32 → 33 → 34
             ├──► Left leg   20 → 21 → 22 → 23 → 24
             └──► Right leg   10 → 11 → 12 → 13 → 14
             (imu_to_dxl 200 Hang any way in the torso)
```

How to divide: URT-2 comes with two TTL ports, each with one outlet, and the third channel is divided from the servo; or buy the "Servo Bus Breakout Board 3P" with one in and four out (¥5); or weld three wires together.
**V and G walk individually to three branches using 18 AWG**,S just go. ⚠️ **Don’t take all three currents `imu_to_dxl` Board** ——Although its four seats are connected in parallel, the direct copper of the 2-layer board is not designed for a few amps and will burn. It hangs all the way to the end or in the middle.

## Step 5 · One servo verifies communication

Hang only**one**Equipped with the servo with ID (for example, left knee 23), on the main control:

```bash
# Official runtime bus benchmark tool (section 7 (available only after installation), or use first Python Fast ping:
pip install feetech-servo-sdk    # or scservo_sdk
# 1 Mbps, ping ID 23 —— It’s OK once you reply.
```

Unable to check in order:`ls /dev/ttyS2` Is there → `fuser` Is anyone occupied → Is TX/RX crossed → Is VCC on the adapter board 3.3 V → S line contact.

## Step 6 · ToF

```
VL53L8CX          Radxa 40 Needle
SDA      ◄──►    pin 3
SCL      ◄──►    pin 5
3V3      ◄───    pin 17     (pin 1 Provided with adapter board, use separately)
GND      ────►   pin 6
```

Pin 3/5 has on-board pull-up, no need to add it.

⚠️ **I²C also needs an overlay.** Officially `i2c3` Re-mux to M0 (which is pin 3/5) at the cost of losing USB-C PD negotiation.
The official overlay is in `deploy/audio/i2c3-pihat.dts`, written for HAT,**Whether it can be used directly without HAT needs to be verified.**.

## Step 7 · Run the official runtime

```bash
curl -fsSL https://raw.githubusercontent.com/pollen-robotics/microduck/main/scripts/provision.sh -o /tmp/provision.sh
sudo sh /tmp/provision.sh
# = setup-board.sh → migrate-network.sh → Restart → install.sh, Fully automatic
robotctl health
```

`robotd.toml` in `/etc/robot/`, serial port default `/dev/ttyS2`, the USB version adapter board is changed to `/dev/ttyUSB0`.

## Step 8 · Want Sound (optional)

Without HAT, there is no codec, and the official calls, head touch recognition, ToF electronic keyboard, and multi-duck chorus cannot be used—— **But the robot’s walking is not affected**, the original official comment says "The board without codec walks exactly the same, but makes no sound."

If you want to come back, insert it **USB sound card**(the kind without driver, Linux recognizes it directly):

```bash
aplay -l                          # see USB Audio The name of that card, e.g. card 1: Device
sudo nano /etc/robot/robotd.toml
```

```toml
[audio]
enabled = true
device = "plughw:CARD=Device"     # Replace with aplay -l The name you see, the official default is plughw:aic3104
```

```bash
sudo systemctl restart robotd
```

The speaker is connected to the 3.5 mm port of the sound card (the small speaker requires a power amplifier, it is easiest to buy a small USB speaker with a power amplifier directly), and the microphone is connected to the mic port of the sound card.

⚠️ **Not verified**：Official `sounds` and `pet_detect` It is written according to the sampling rate and channel number of aic3104, and the USB sound card may not match it. After running through it, I changed this.

## Never done, need to verify

| item | Question | How to check |
|---|---|---|
| Third Party Adapter Board @ 1 Mbps | The official HAT direction circuit is `1G08+1G125+1G126`, is the ¥22 board direction switching fast enough? | Step 5 passed,`bench_dynamixel_bus` Error count is 0 |
| `i2c3-pihat.dts` Can it be used without HAT? | That overlay is written for HAT | Step 6 `i2cdetect -y 3` See 0x29 |
| Can the voltage reduction module withstand the voltage drop when starting the servo? | 15 batteries will fall if moved at the same time | The main control does not restart when walking; if not, increase the input capacitance. |
| Armbian specific image | The official said 26.2.x, but did not say minimal or desktop | As long as you can ssh in the first step |
| Can USB sound card replace aic3104? | The official audio code is written according to the sampling rate of the codec | Step 8 `robotctl health` No error is reported in the audio line, but there is a beep when booting. |

See the wiring diagram at the beginning of the article, the source files are in the same directory `hatless-wiring.html`.

