# 2026-10-12: disassembly of kissqy’s “One-click System Image R1” and modification of V1.12 bootable card on it

**one sentence**: The whole card image released by kissqy on 10-12 is very carefully done, and the privacy of the account, key, and WiFi are all taken care of. But it is based on his set of hardware: Armbian original boot, HAT + audio + camera + NPU, and IMU are small boards on the bus. Our V1.12 board will most likely not be able to turn on, and the program for the IMU module will not be recognized either. The boot layer can be modified directly on his image, and the script has been written and verified offline; for IMU module support, we have to wait until he discloses the V164 source code before our patch can be transplanted there.

This document is written for humans to read and also for AI to read: the conclusions are written down with the basis, and how to check is also written down, so others can follow it and review it.

---

## 1. How to check

- Download from his release page `microduck-zero3w-0.15.1-R1.img.xz`(767 MB).sha256 `75da978b…a7bce5`, consistent with what he announced.
- Unpacked in WSL (3.16 GB),**Read only**Mount the root partition and go through it from the beginning: boot area, startup configuration, pre-installed services and programs, calibration, account number, and then scan the token and private key according to characteristics. None of the programs in the image are running. They can only read text and view file attributes, and only use binary `strings` Look.
- Copy the installation script and update instructions of V164 and compare them file by file with the release package of v146.

## 2. What’s in the mirror

| Project | Content |
|---|---|
| System | Armbian 26.2.1 trixie, vendor kernel 6.1.115, single ext4 partition (starting from sector 32768, about 3 GB, automatically expanded upon first boot) |
| Boot | **Armbian mainline U-Boot 2025.10 + memory initialization firmware v1.21**, go `boot.scr` + `armbianEnv.txt` |
| Device tree | `rk3566-radxa-zero3.dtb`(AIC8800 Wi-Fi version) |
| overlay | `uart2-m0`(servo serial port),`i2c3-pihat`(HAT’s J5, 40-pin 3/5 pin),`aic3104-i2c3`(HAT audio chip),`radxa-zero3-rpi-camera-v2`(camera),`npu-enable` |
| Official Program | 0.15.1, he compiled it from the source code himself (`0.15.1-dev.local…g1fa8438`) |
| his firmware | build `1fa8438-feetech-ft6-control.40`, central control version 1.0.163 (his README is written as V164), compiled on 10-11 |
| Model | Walking, sitting and standing, picking up things, rolling forward, kicking the ball left and right; there are also pulley actions |
| Start automatically at boot | robotd, padd, mediad (camera), tofd (ranging), btd, configd, gamesir-xboxd (entity controller bridge), aic3104-init, hotspot distribution network portal |
| First boot | Hotspot `Microduck-kissqy` / `12345678`, web page `http://10.42.0.1:8088` Configure home WiFi, set a login password, and then generate an SSH key and open SSH |
| Official automatic upgrade | `auto_apply = "off"`, the official POST is disabled |

## 3. Well done (imitate)

- **No privacy left**: There is no GitHub token, private key, his WiFi password, or command history; the log is cleared.
- **Account is locked by default**：Both root and radxa have no passwords and must be set by yourself when configuring the network for the first time.
- **SSH host key is different for each card**: Not in the image, it is generated only after the first boot; the machine-id is also cleared.
- **Automatic upgrade is turned off**: lest the official update replaces his base. We did the same thing when we installed the first one in the early morning of October 12.

## 4. Incompatibility with our hardware

| Question | Who is affected? | Basis |
|---|---|---|
| **V1.12 board may not boot** | Our first batch of V1.12 (AIC8800); group friends said that the device tree of this batch of V1.12J will need to be changed in 2026-09 | Boot is Armbian mainline U-Boot 2025.10 + DDR v1.21. The first one was stuck on this combination in September, and I switched to Risa to guide it (see[Trampling on pit records · Software](../TROUBLESHOOTING.md#software)). If his board can be opened, it means his batch is fine. |
| **Only recognize bus IMU small board** | People using BNO085 / LSM6DSV16X modules | The firmware only reads the code of ID 200, identity requirement `06 00 00 00 F2`(His FT6 firmware), no I²C IMU; the startup configuration does not enable I2C4 (pin 27/28) |
| **The calibration of other prototypes is pre-installed, and the IMU is marked "Confirmed"** | everyone | `hd1910-calibration.toml` The zero position is that of his duck (2281, 2176...), the direction is all −1,`imu_mount_verified = true`. Fortunately `motion_enabled = false`, will not move as soon as the power is turned on. |
| **Camera and ranging services are enabled by default** | People who don’t have cameras or ToF installed | When there is no device, mediad and tofd will keep crashing and restarting, and the motherboard will be so hot that it will reduce the frequency. See[Computer log §4](HD1910-20261012-kissqy-full-hardware-test.md) |
| **Default full HAT configuration** | People who don’t fight HAT | The audio chip and I2C3 overlay are both on; not using HAT will not affect booting, but these functions cannot be used. |
| **robotd does not have I²C device permissions** | Add IMU module support to his image in the future | The systemd configuration of robotd only allows the servo serial port and sound card, but not `char-i2c` |

## 5. What changes are made in V164 compared to v146 (relevant to us)

Update instructions copied from the image (R150~R157-Fix6):

- **The web handle has been changed.**(R157): Web page input is changed to be sent directly to robotd through a resident SSH connection.**No more virtual Xbox controllers and no webpad service**. 10-12 In the early morning of 10-12, we had "no response when pressing Start" because it was stuck on the webpad path (it had no time to start when downclocking). The new version should not have this problem.
- **Start process**(R150, R153, R157): First confirm that all 15 servos are unloaded, and then wait for the IMU to be ready; retry the initialization up to 5 times, and exit without failure once; reject HOME and policy when not ready.
- **Model import removed**(R154): Central control can no longer import models. In the future, if you want to join the action community, you should ask him for the reason, or go through the official method. `robotctl policy load`.
- In the installation script, files related to our IMU patch:`calibration-config.py` No change,`rebuild-config.py` 13 lines changed,`runtime.py` Changed line 189,`voice-setup.py` 23 lines changed;`uart-service.py`, `webpad.py` deleted. The packaging part of the patch can be transplanted, but the robotd part has to wait for the source code.

**The source code in his repository is still v146**, he stated in the README that "the source code of the old version of the repository has not yet been upgraded simultaneously."

## 6. Modify on his mirror image: divided into three layers

### 6.1 Boot layer: Already done

Script [`tools/radxa/kissqy-r1-v112.sh`](../tools/radxa/kissqy-r1-v112.sh), running in WSL:

```bash
sudo bash kissqy-r1-v112.sh microduck-zero3w-0.15.1-R1.img.xz [--no-camera] [--no-tof] [--overlay i2c4-m0]
```

It only changes these few things, leaving the rest as it is (its firmware, model, first network configuration, account lock, and first boot generation of SSH keys are all unchanged):

1. Sector 64, 16384 written to Raisa `u-boot-rk2410 2017.09-64` guidance (follow us[Make card script](../tools/radxa/README.md)The same package is used, sha256 is locked);
2. New `/boot/extlinux/extlinux.conf`. Raisa guide only recognizes this file and does not recognize it. `boot.scr`. Overlay, device tree, and kernel parameters are all changed from the mirror's own `armbianEnv.txt` Move here, his HAT audio, camera, and NPU will still take effect;
3. `--overlay NAME`：Additional overlay, for example `i2c4-m0`(used when the IMU module is connected to 40-pin 27/28 pins);
4. `--no-camera`, `--no-tof`: When the camera or ToF is not installed, mediad and tofd are not allowed to start automatically at boot;
5. in `/etc/microduck-v112-image.txt` Indicate how this card was modified.

**Offline verification results**(Press `--no-tof --overlay i2c4-m0` Made one,`microduck-zero3w-0.15.1-R1-V112.img`, sha256 `652dd54e…4c5bcc`):

- The boot area is consistent with the official Renesas package byte by byte, and the memory initialization firmware v1.25;
- Sectors 0~63 (partition table) are not moved, and the image size remains unchanged;
- Comparing the root partition and the original file one by one, there are only more `extlinux.conf` and documentation, changed `armbianEnv.txt`, without the self-starting link of tofd, no other byte has changed;
- The kernel, initrd, device tree and 6 overlay files referenced in extlinux are all there.

**Not on board yet**: To burn it with an empty card, try booting and hotspot configuration on the first one. Don't touch the first card now.

### 6.2 Hardware differences: Press the switch to select

| Your situation | What to add |
|---|---|
| No camera installed | `--no-camera` |
| ToF is not installed | `--no-tof` |
| IMU module flying lead connected to 40-pin 27/28 pin | `--overlay i2c4-m0` |
| IMU module plugs into J5 of HAT | No need to add, his image has already enabled I2C3; don’t conflict with the onboard chip address, see §9.2 |
| The IMU module is plugged into the modified J6 | `--overlay i2c4-m0`, same as fly line 27/28 pin, see §9.3 |

### 6.3 Firmware layer: waiting for V164 source code

In order for his program to recognize the IMU module, the I²C IMU support in our branch must be supported (`hd1910-trunk-imu-i2c`) transplanted to V164, and then added to robotd `DeviceAllow=char-i2c rw`. He can't do it until he makes the source code public. You can first ask him when he will synchronize the source code and whether he is willing to merge it directly into his image.

## 7. Look at his mirror before swiping it

1. **Which version of the board is it?** The silk screen on the back is V1.12, and it is for AIC8800 Wi-Fi. First use the 6.1 script to change the boot; the 2026-09 batch of V1.12J may have to change the device tree (see the pitfall record).
2. **What kind of IMU is it?** His bus board (after flashing his FT6 firmware) can be used directly; the BNO085 and LSM6DSV16X modules cannot be used now and have to wait for patches.
3. **Are cameras and ToF installed?** Turn off the corresponding service if it is not installed, otherwise the motherboard will be so hot that it will slow down.
4. **Change the calibration after brushing**, touch HOME again: change the zero position and direction to your own, and re-confirm the IMU installation direction. In the image, the IMU of his prototype is also marked "Confirmed", so don't start the exercise directly.
5. Connecting to hotspot when booting for the first time `Microduck-kissqy`, password `12345678`.

## 8. Next step

1. Use an empty card to burn the modified image, and try booting, hotspot network configuration, and SSH on the first computer.
2. Ask kissqy: When will the V164 source code be synchronized? Why was the model import removed? Are you willing to incorporate IMU module support, V1.12 guidance and "turn off the service if there is no camera".
3. After the source code comes out, transplant the IMU patch to V164, and then make a card with "his image + IMU module".

## 9. Connect IMU module to HAT: C1 (old version, we have this one) and D1 (latest official version) comparison

When using an IMU module (BNO085, LSM6DSV16X) and not wanting to fly the 40-pin wire from the motherboard, you can plug into the ready-made port on the HAT. Data sources for the following two versions:

- **C1**: The production files we use for board making `Official HAT-production/`. Gerber contains the network name of each pad (X2 attribute `TO.P` / `TO.N`), and then compare it with the BOM.
- **D1**:Official KiCad Project `hardware-official/elec_RPI_Robot_HAT`(Submit `4478fdf`) `kicad_pcb`.

They are all derived from production documents and schematic diagrams.**Haven’t taken it on the plane yet**.

### 9.1 Four 4-pin ports, the two versions have the same definition

J5～J8 are all JST-SH 1.0 mm 4-pin (BM04B-SRSS-TB), foot sequence:**1 GND, 2 3V3, 3 SDA, 4 SCL**. This is the same as Qwiic / STEMMA QT. Modules with Qwiic ports can be plugged in directly using standard cables.

| Interface | Connected to the 40-pin motherboard | Is it hardware I²C? | Description |
|---|---|---|---|
| J5 | 3 / 5(IO_02 / IO_03) | Yes, I2C3 for Zero 3W | To enable official `i2c3-pihat` overlay, at the cost of USB-C no longer negotiating PD; kissqy mirror R1 is already on. On-board 10k pull-up R12/R13 |
| J6 | Default 7 / 29; can be changed to 27 / 28 | changed to I2C4 | See 9.3 |
| J7 | 24 / 21 | No (SPI pin) | With 10k pull-up, can only be used `i2c-gpio` Analog I²C, not recommended |
| J8 | 19 / 23 | No (SPI pin) | Same as J7 |

### 9.2 J5 What is already hanging on this line: the two versions are different

I²C is a bus, and several can be connected without conflicting addresses. Therefore, before connecting, you must first check which chips are already on the board and occupy which addresses:

| Chip | C1 (the one we have) | D1 (the latest official version) |
|---|---|---|
| Audio aic3104 (U2) | 0x18 | 0x18 |
| Onboard IMU | BMI088 (U11): Accelerometer SDO1 is connected to 3V3 via R14 (0Ω) → **0x19**;Gyro SDO2 is grounded via R15 (0Ω) → **0x68** | LSM6DSV16X (U12): SDO/SA0 is connected to ground via R30 (0Ω, attached) → **0x6A** |
| ToF (Official original intention, we did not accept it) | 0x29 | 0x29 |

Address of external module:

- **BNO085**(0x4A / 0x4B): There is no conflict between the two versions.
- **LSM6DSV16X**(0x6A / 0x6B): Both can be used on C1;**0x6B must be used on D1**, 0x6A is occupied by the onboard one. SA0 on the module must be connected to high level, and it must be explicitly written in robotd. `i2c_address = 0x6B`.

### 9.3 J6 changed to I2C4: No need to change a single word in the software

The two versions of J6 are connected in the same way:

- pin 3: warp **R18 (0Ω, default sticker)**Connect 40 pins to 7 pins, **R17 (0Ω, not attached by default)**Connect to pin 27;
- pin 4: warp **R19 (0Ω, default sticker)**Connect to pin 29, via **R16 (0Ω, not attached by default)**Connect to pin 28;
- 10k pull-up R20/R21 are present.

The BOM of C1 says R16/R17 `DNP-0R`(not attached), R18/R19 `0R`.**Remove R18 and R19, and put 0Ω (or short circuit) on R16 and R17**, J6 receives 27/28, which is I2C4, which is `/dev/i2c-4`, the same line as the first and current BNO085 flying line. The default configuration of our robotd is this, you can just plug it in and use it. It is said on the Internet that "short-circuiting a few devices can be used as I²C", which should be referring to this port.

### 9.4 Why can’t the onboard IMU be used directly?

C1’s BMI088 and D1’s LSM6DSV16X are all soldered on the HAT, which is officially regarded as the “head IMU” (`robotd.toml` of `[head_imu]` The comment refers to BMI088 on the head module; the submission of 0.16.1 reading beta board LSM6DSV16X is also called head IMU). According to this comment, and the user said that he needs to make holes in the head shell for heat dissipation,**It is inferred that the HAT and the motherboard are installed in the head**. The head will turn relative to the body, but the policy is to**Torso**posture, so the one onboard cannot be used as a torso IMU.

The external module should be fixed on the torso, and the wire should go from the HAT in the head through the neck. Use a soft wire, with enough length to allow for joint rotation, and stress relief at both ends. The first BNO085 that now comes off the 40-pin fly line also went the same way.

### How to configure 9.5 software

When inserting J5,`/etc/robot/feetech-ft5/robotd.toml`:

```toml
[trunk_imu]
source = "bno08x"            # LSM6DSV16X Write "lsm6dsv16x", and must write i2c_address
i2c_device = "/dev/i2c-3"    # The actual number shall prevail
i2c_address = 0x4B
```

- Use first `i2cdetect -y 3` Confirm that you can see the address of the module (0x4A/0x4B or 0x6A/0x6B) and the address of the onboard chip, and then start robotd.
- The first card now**i2c3 overlay is not enabled**, to be in `/boot/extlinux/extlinux.conf` of `fdtoverlays` Add that line `rk3568-i2c3-pihat.dtbo`. This board is guided by Raisa.**Change `armbianEnv.txt` Not effective**. In addition, this dtbo is official `setup-board.sh` Made up, the first one has not run through it, you need to confirm it first `/boot/dtb/rockchip/overlay/` This file is available.
- You don’t need to touch these when changing to J6: still `/dev/i2c-4`.

### 9.6 Which port to choose?

- **Our priority is to modify J6**: The software does not move, J5 is reserved for future ToF.
- **If you don’t want to use the soldering iron, just plug in J5**: Change the overlay, accept USB-C without negotiating PD, and avoid the address by 9.2.
- The first time you pick up, always go first `i2cdetect` Let’s talk after seeing the address.
