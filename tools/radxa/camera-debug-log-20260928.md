# Radxa Zero 3W / Camera 8M219: Successfully produced pictures after adjusting the cable arrangement

2026-09-28, the IMX219 chip ID has been read under the official Bookworm KDE B1 and completed **40 frames, 1920×1080 short-term acquisition**. After the user checked and adjusted the front and back of the cable, the original recognition failure disappeared.

## Look here first for wiring

<p align="center"><img src="../../assets/hw/radxa-camera-cable-reference-20260928.png" alt="Camera wiring reference: the lens faces the observer, and the back of the motherboard is visible Radxa and UKCA Logo, wiring U Shape" width="420"></p>

*The picture is provided by the project maintainer to remind the orientation of both ends of the cable; it is not an on-site photo of this test, nor is it a collection screen. The location of the connector may vary between camera modules.*

The left side of the picture is the lens surface, and the right side is the back of the motherboard.**Check at both ends whether the exposed metal contacts are opposite to the metal springs in the socket**Don't just look at the text, color or copper traces under the coating. The overall posture in the photo is for comparison only and cannot replace contact inspection.

- ZERO 3W / 3E with Radxa Camera 8M219, the official specifications are **22 pin, 0.5 mm → 15 pin, 1.0 mm, same-plane contact arrangement**. "Same side" means that the exposed contact areas at both ends are on the same side when laid naturally.
- **First shut down normally, then cut off all power supplies such as HAT and USB, and then operate the lock and cable.** System shutdown does not mean that the interface has been powered off.
- Insert it straight to the end, confirm that there is no lateral misalignment, and lock it according to the actual structure of the connector. Do not turn the power on to test the direction.
- The official ZERO 3 general tutorial uses the Pi Camera V1.3 / OV5647 example, and the lens orientation of the example cannot be directly applied to the 8M219.

## The system and configuration used this time

| Project | This actual measurement |
|---|---|
| Motherboard | Radxa Zero 3W, device tree compatibility included `radxa,zero3w-aic8800ds2` |
| Camera | **Radxa Camera 8M219(IMX219)**;Just because the chip is the same does not mean that the real thing is Raspberry Pi Camera V2 |
| System | Official Bookworm KDE B1 / Debian 12 |
| Kernel | `6.1.84-10-rk2410-nocsf` |
| camera overlay | `/boot/dtbo/radxa-zero3-radxa-camera-8m.dtbo` |
| Image processing services | `rkaiq_3A.service`, active when collecting |
| Successful output | `/dev/video0`(rkisp_mainpath), 1920×1080 JPEG |

Burning bottom package comes from [Radxa official rsdk-b1](https://github.com/radxa-build/radxa-zero3/releases/tag/rsdk-b1). The native test card only presets Wi-Fi and enables SSH in the official first boot configuration; the bytes outside the configuration partition are the same as the original version.**The camera overlay is enabled through official tools after startup.**, not the original card which is enabled by default.

This official test card is not equivalent to the Armbian finished card in this catalog. The account number, kernel and startup configuration are different; the robot runtime is not installed on the official card in this round. The official card also cannot apply the Armbian card's promise of "COM automatically appearing when plugged into a computer".

## Evidence from identification failure to success

Before adjusting the wiring, both the original Armbian and the official B1 appeared:

```text
imx219 2-0010: Reading register 100 from 10 failed
imx219 2-0010: Error -5 setting default controls
imx219: probe of 2-0010 failed with error -5
```

Although there are `/dev/media0` and `/dev/video0..9`, but there is no IMX219 sensor entity,`2-0010` No driver is bound; fixed-point reading of chip ID also returns ENXIO.

After adjusting the cable arrangement and powering on again, I read under the official system:

```text
imx219 2-0010: Model ID 0x0219, Lot ID 0x512035, Chip ID 0x0732
rkisp-vir0: Async subdev notifier completed
```

`2-0010` Bound `imx219`, media topology appears `m00_b_imx219 2-0010`(`/dev/v4l-subdev3`), the sensor → DPHY → ISP link is enabled, and then the actual acquisition is successful.

## Official retest order under B1

This set of commands is used in this version and **8M219**, do not directly apply it to other cameras or Armbian configuration files. First save the existing startup configuration, and then use the official tool to enable the corresponding overlay:

```bash
sudo rsetup enable_overlays radxa-zero3-radxa-camera-8m.dtbo
sudo reboot
```

After reconnecting to SSH, confirm layer by layer:

```bash
uname -r
sudo dmesg | grep -Ei 'imx219|rkisp|csi2-dphy'
readlink -f /sys/bus/i2c/devices/2-0010/driver
media-ctl -d /dev/media0 -p
systemctl is-active rkaiq_3A
```

A limited number of frames can be captured after confirming that no other program is occupying the camera; it needs to be provided by the system. `gst-launch-1.0`, V4L2, video conversion and JPEG encoding plug-ins:

```bash
timeout 25s gst-launch-1.0 -e \
  v4l2src device=/dev/video0 io-mode=4 num-buffers=40 ! \
  video/x-raw,format=NV12,width=1920,height=1080 ! \
  videoconvert ! jpegenc ! \
  multifilesink location=/tmp/microduck-camera-check.jpg
```

This command writes to the same file repeatedly and retains it after completion.**Last frame**, 40 photos are not saved. This time the output is normal EOS, exit code 0, and ends in about 4.05 seconds; the JPEG has been downloaded, decoded and actually viewed, and the indoor scene can be seen. Plug-in scanner has prompted `GstRtpSrc/GstRtpSink` Repeated registration warning, but this time the collection was successful, it cannot be summarized as "all logs have zero errors".

## Which step has been verified?

- **Verified**: Under the current official configuration, it can identify the camera, establish a media link, complete a 40-frame short test and obtain real images.
- **Not verified**: Stable 30 fps, long time acquisition, image quality tuning, robot video service, and original Armbian results with correct wiring. The sensor defaulted to 3280×2464 at that time, about 21 fps; the output JPEG was 1920×1080, which does not mean that the sensor has been switched to 1080p30.
- **Wiring conclusion**: The fault disappears after adjusting the direction/contact; re-plugging and whether to change the power supply are not completely isolated, and it cannot be proved that reverse plugging is the only factor.
- **Power supply boundary**: The user initially uses 7.4V → HAT → motherboard; whether to implement independent USB power supply for the motherboard is not confirmed later. The success of this camera is not accepted as a HAT load or full functionality.

Prioritize Wi-Fi/SSH when HAT is powered. V1.12 motherboard 40-pin 5V with `5V IN / USB_OTG` The VBUS is on the same network, and the ordinary USB data cable may introduce a second 5V; do not superimpose power supply. The USB 3.0 port is the Host. Connecting to the computer for debugging cannot be solved by changing to this port. See details[USB port and power supply instructions](image-usage.md#3-first-boot).

## Information

- [Radxa Camera 8M219 official description and cable specifications](https://docs.radxa.com/accessories/camera/camera-8m-219)
- [ZERO 3 official camera connection and usage instructions](https://docs.radxa.com/zero/zero3/accessories/camera)
- [Official introduction and interface description of the motherboard](https://docs.radxa.com/en/zero/zero3)
- [Debugging records of this project](../../DEBUG-LOG.md) · [Trampling on pit records](../../TROUBLESHOOTING.md#motherboardhatcamera)
