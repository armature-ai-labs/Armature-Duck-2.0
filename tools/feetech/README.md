# Feetech servo debugging software

Configure ID, change parameters, pull the slider and watch the servo rotate. Copies of Windows debugging software and old drivers are retained here, and official drivers, serial port assistants and the latest information are also provided.

| File | What to do | version | Size |
|---|---|---|---|
| [FD1.9.8.5(250729).7z](FD1.9.8.5%28250729%29.7z) | **FD debugging software**. Equipped with ID, open overcurrent and overvoltage protection, pull slider to measure servo | 1.9.8.5 (2025-07-29), Chinese and English can be switched | 167 KB |
| [CH340_URT.rar](CH340_URT.rar) | **Old version CH340 driver copy**. Applicable to the corresponding adapter chip; please see the official entrance below for the CH343 driver of URT-2 | — | 224 KB |

## Installation method

```
1  Insertion URT-2 → Appears in ”Port” in Device Manager USB-Enhanced-SERIAL CH343 (COMx), Write down the number
   If it does not appear, first check the adapter chip model, and then select the corresponding driver from the official entrance below.
2  Unzip FD1.9.8.5(250729).7z → Run directly without installation
3  FD Choose that one COM Mouth → Baud rate 1000000 → Click ”Open”’→ Click ”Search”’
```

Once the servo is found, the problem is solved.**How to fly wires, how to supply power, configure ID, which parameters to change, ID comparison table** —— All in [Debugging record · Servo configuration](../../DEBUG-LOG.md#servo-configuration--step-by-step-after-receiving-the-goods), step by step.

## Driver and serial port assistant

| Official entrance | Purpose |
|---|---|
| [CH343SER.ZIP](https://gitee.com/ftservo/fddebug/blob/master/CH343SER.ZIP) | URT-2 and other CH343 adapter boards; no additional installation is required when the system has automatically recognized it. |
| [CH341SER.ZIP](https://gitee.com/ftservo/fddebug/blob/master/CH341SER.ZIP) | Adapter board corresponding to CH340 / CH341 chip |
| [UartAssist.zip](https://gitee.com/ftservo/fddebug/blob/master/UartAssist.zip) | Universal serial port sending and receiving assistant, sending and receiving text or hexadecimal data according to the device protocol |

Checking the official repository on 2026-10-25, FD 1.9.8.5 is still listed as a stable version. Subsequent versions will be[Feetech official repository](https://gitee.com/ftservo/fddebug)subject; see protocol, memory table and SDK[Feetech data index](../../docs/feetech-reference/README.md).

## Source and Verification

From Feetech official Gitee repository [gitee.com/ftservo/fddebug](https://gitee.com/ftservo/fddebug) The master branch is copied as is (2026-09-11),**MIT License**(`LICENSE` same directory).

```
sha256
FD1.9.8.5(250729).7z   33b92ac03ff048238bb6455a96aec98e97f6c87a97903ac197406f6d937c7734
CH340_URT.rar          546aaf96a54647f7a3ddd7e21389d64be2d198926c6058d8b19ee90e9eea4e17
```

If you suspect that the file is damaged, `sha256sum` Check these two lines at once.

**Why put it in the repository**: Sometimes you have to log in to download Gitee, and sometimes you need to change the directory structure. People who have cloned it should not look for it again. MIT permits distribution as is.
**To update**: Go to the repository above to get the new version, change the file, change the version number and hash here, and change [NOTICE](../../NOTICE.md) version in.

## Web debugging station

FD can only run on Windows. Install it on the board or want to see the 3D model move along with it, use [`../servo-web/`](../servo-web/): `python server.py --port COM5`, you can drag it when the browser is opened, and you can export all registers 0–90 with one click.
