# Radxa Zero 3W / Camera 8M219: Successful Capture After Ribbon Adjustment

On 2026-09-28, under official Bookworm KDE B1, the IMX219 chip ID was read successfully and a **40-frame, 1920x1080 short capture** completed. After the user inspected and reversed/reseated the ribbon cable orientation, the previous detection failure disappeared.

## Check Wiring First

<p align="center"><img src="../../assets/hw/radxa-camera-cable-reference-20260928.png" alt="Camera wiring reference: lens facing viewer, Radxa and UKCA markings visible on back of main board, ribbon forming a U shape" width="420"></p>

*Photo provided by project maintainer as a reminder of ribbon orientation at both ends; not a live photo of this test setup and not a captured frame. Connector placement may vary on other camera modules.*

Left side shows the lens face; right side shows the back of the main board. **Inspect both ends to confirm the exposed metal contacts face the socket's metal spring pins** -- do not rely solely on printed text side, ribbon color, or copper traces visible under the laminate. Use the overall posture in the photo only as a reference, not as a substitute for checking contacts.

- ZERO 3W / 3E with Radxa Camera 8M219 specifies a **22-pin 0.5 mm -> 15-pin 1.0 mm same-side contact FFC cable**. "Same-side" means when laid flat, the exposed metal contacts at both ends are on the same face.
- **Shut down cleanly and disconnect all power (HAT, USB, etc.) before touching latches or ribbons.** OS shutdown does not mean the CSI connector is unpowered.
- Insert straight and fully seated with no lateral skew, and lock the connector according to its latch design. Never flip or reseat the ribbon while powered.
- Radxa's generic ZERO 3 tutorial shows a Pi Camera V1.3 / OV5647 example; do not blindly copy its lens orientation onto the 8M219.

## OS and Configuration Used in This Test

| Item | Measured Setup |
|---|---|
| Board | Radxa Zero 3W, device tree compatible includes `radxa,zero3w-aic8800ds2` |
| Camera | **Radxa Camera 8M219 (IMX219)**; same sensor chip does not make it physically identical to Raspberry Pi Camera V2 |
| OS | Official Bookworm KDE B1 / Debian 12 |
| Kernel | `6.1.84-10-rk2410-nocsf` |
| Camera overlay | `/boot/dtbo/radxa-zero3-radxa-camera-8m.dtbo` |
| ISP 3A service | `rkaiq_3A.service`, active during capture |
| Output | `/dev/video0` (`rkisp_mainpath`), 1920x1080 JPEG |

Base image flashed from [Radxa official rsdk-b1](https://github.com/radxa-build/radxa-zero3/releases/tag/rsdk-b1). The test card only preconfigured Wi-Fi and SSH via official first-boot settings; bytes outside the config partition matched upstream. **The camera overlay was enabled afterwards via the official tool**, not enabled by default on the stock card.

This official test card differs from the Armbian card built in this directory in accounts, kernel, and boot configuration; robot runtime was not installed on the official card in this round. The "automatic USB COM port when plugged into PC" behavior of the Armbian card also does not apply to the official card.

## Evidence from Detection Failure to Capture Success

Before adjusting the ribbon cable, both stock Armbian and official B1 logged:

```text
imx219 2-0010: Reading register 100 from 10 failed
imx219 2-0010: Error -5 setting default controls
imx219: probe of 2-0010 failed with error -5
```

At that point `/dev/media0` and `/dev/video0..9` existed, but no IMX219 sensor entity appeared, `2-0010` had no bound driver, and direct chip ID reads returned ENXIO.

After reseating/orienting the ribbon and powering back on, official B1 reported:

```text
imx219 2-0010: Model ID 0x0219, Lot ID 0x512035, Chip ID 0x0732
rkisp-vir0: Async subdev notifier completed
```

`2-0010` bound to `imx219`, media topology showed `m00_b_imx219 2-0010` (`/dev/v4l-subdev3`), the sensor -> DPHY -> ISP pipeline came up, and image capture succeeded.

## Retest Commands Under Official B1

These commands are for this OS version and **8M219** -- do not apply directly to other cameras or Armbian config files. Back up your boot config first, then enable the overlay with the official tool:

```bash
sudo rsetup enable_overlays radxa-zero3-radxa-camera-8m.dtbo
sudo reboot
```

After SSH reconnects, verify layer by layer:

```bash
uname -r
sudo dmesg | grep -Ei 'imx219|rkisp|csi2-dphy'
readlink -f /sys/bus/i2c/devices/2-0010/driver
media-ctl -d /dev/media0 -p
systemctl is-active rkaiq_3A
```

Confirm no other process holds the camera, then run a bounded capture (requires `gst-launch-1.0`, V4L2, video convert, and JPEG encoder plugins):

```bash
timeout 25s gst-launch-1.0 -e \
  v4l2src device=/dev/video0 io-mode=4 num-buffers=40 ! \
  video/x-raw,format=NV12,width=1920,height=1080 ! \
  videoconvert ! jpegenc ! \
  multifilesink location=/tmp/microduck-camera-check.jpg
```

This overwrites the same path on each buffer, leaving only the **final frame** rather than 40 separate images. This run exited cleanly with EOS and code 0 in ~4.05 s; the JPEG was downloaded, decoded, and visually inspected showing an indoor scene. The plugin scanner emitted duplicate-registration warnings for `GstRtpSrc/GstRtpSink`, yet capture succeeded -- so do not summarize it as "zero warnings in all logs".

## Verification Status

- **Verified**: Under the official config above, the camera is detected, the media pipeline links, and a 40-frame short capture produces a real image.
- **Unverified**: Sustained 30 fps, long-duration capture, image quality tuning, robot video service, and retesting stock Armbian with corrected wiring. The sensor defaulted to 3280x2464 at ~21 fps; outputting 1920x1080 JPEG does not mean the sensor switched to 1080p30.
- **Wiring conclusion**: Fault disappeared after adjusting orientation/contact; reseating and any power-supply changes were not completely isolated, so inverted insertion alone is not proven as the sole factor.
- **Power boundary**: User initially powered 7.4 V -> HAT -> main board; whether standalone USB power was used later is unconfirmed. Camera success here is not acceptance of HAT load capacity or full HAT functionality.

Prefer Wi-Fi / SSH when powered by the HAT. On V1.12, the 40-pin 5V rail shares the same net as `5V IN / USB_OTG` VBUS, so a standard USB data cable can inject a second 5V supply -- never stack supplies. The USB 3.0 port is Host-only and cannot be used for PC USB-serial debugging. See [USB port and power notes](IMAGE_USAGE.md#3-first-boot).

## References

- [Radxa Camera 8M219 official docs and cable spec](https://docs.radxa.com/accessories/camera/camera-8m-219)
- [ZERO 3 official camera connection guide](https://docs.radxa.com/zero/zero3/accessories/camera)
- [Board official overview and interfaces](https://docs.radxa.com/en/zero/zero3)
- [Project Debug Log](../../%E8%B0%83%E8%AF%95%E8%AE%B0%E5%BD%95.md) | [Pitfalls Log](../../%E8%B8%A9%E5%9D%91%E8%AE%B0%E5%BD%95.md#%E4%B8%BB%E6%9D%BF--hat--%E6%91%84%E5%83%8F%E5%A4%B4)
