# Feetech Servo Debugging Software

Configure IDs, adjust parameters, and drag sliders to test servos. This directory preserves the Windows debugging software and a legacy driver copy, alongside links to official drivers, a serial helper, and the latest documentation.

| File | Purpose | Version | Size |
|---|---|---|---|
| [FD1.9.8.5(250729).7z](FD1.9.8.5%28250729%29.7z) | **FD debugging software**. Set IDs, enable overcurrent/overvoltage protection, test servos with sliders | 1.9.8.5 (2025-07-29), switchable CN/EN UI | 167 KB |
| [CH340_URT.rar](CH340_URT.rar) | **Legacy CH340 driver archive**. For matching USB-to-serial chips; see official link below for URT-2 CH343 drivers | -- | 224 KB |

## Setup

```
1  Plug in URT-2 -> "USB-Enhanced-SERIAL CH343 (COMx)" appears under Ports in Device Manager; note the COM port number
   If it does not appear, check the adapter chip model first and pick the matching driver from the official links below
2  Extract FD1.9.8.5(250729).7z -> run directly, no installation required
3  In FD, select that COM port -> Baud rate 1000000 -> click "Open" -> click "Search"
```

Once servos are found, communication is working. For **wiring, power supply, ID assignment, parameter changes, and the ID mapping table**, follow [Debug Log - Servo Setup](../../%E8%B0%83%E8%AF%95%E8%AE%B0%E5%BD%95.md#%E8%88%B5%E6%9C%BA%E9%85%8D%E7%BD%AE--%E6%8B%BF%E5%88%B0%E8%B4%A7%E4%B8%80%E6%AD%A5%E4%B8%80%E6%AD%A5%E5%81%9A) step by step.

## Drivers and Serial Helper

| Official Link | Purpose |
|---|---|
| [CH343SER.ZIP](https://gitee.com/ftservo/fddebug/blob/master/CH343SER.ZIP) | CH343 adapters such as URT-2; no separate install needed if the OS already recognizes it |
| [CH341SER.ZIP](https://gitee.com/ftservo/fddebug/blob/master/CH341SER.ZIP) | Adapters using CH340 / CH341 chips |
| [UartAssist.zip](https://gitee.com/ftservo/fddebug/blob/master/UartAssist.zip) | General-purpose serial terminal for sending/receiving text or hex frames per device protocol |

Verified against the official repo on 2026-10-25: FD 1.9.8.5 remains listed as the stable release. Check the [official Feetech repository](https://gitee.com/ftservo/fddebug) for newer versions; see the [Feetech Reference Index](../../docs/%E9%A3%9E%E7%89%B9%E8%B5%84%E6%96%99/README.md) for protocols, register maps, and SDKs.

## Source and Verification

Copied verbatim from the `master` branch of Feetech's official Gitee repository [gitee.com/ftservo/fddebug](https://gitee.com/ftservo/fddebug) (2026-09-11), under the **MIT License** (`LICENSE` in this directory).

```
sha256
FD1.9.8.5(250729).7z   33b92ac03ff048238bb6455a96aec98e97f6c87a97903ac197406f6d937c7734
CH340_URT.rar          546aaf96a54647f7a3ddd7e21389d64be2d198926c6058d8b19ee90e9eea4e17
```

If you suspect file corruption, run `sha256sum` and compare against these two hashes.

**Why this is vendored in the repo**: Gitee sometimes requires login to download or changes directory layouts; people who clone this repository shouldn't have to hunt for it. MIT allows verbatim redistribution.
**To update**: grab the newer version from the repo above, replace the archive, and update the version/hashes here as well as the version in [NOTICE](../../NOTICE.md).

## Web Servo Console

FD only runs on Windows. Once mounted on the board or when you want to watch the 3D model move with live feedback, use [`../servo-web/`](../servo-web/): run `python server.py --port COM5`, open in a browser to drag sliders, and export all registers 0-90 in one click.
