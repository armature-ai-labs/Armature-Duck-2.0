# Feetech servo information and SDK

[Return to tool navigation](../../tools/README.md) · [Feetech official electronic manual](http://doc.feetech.cn/#/prodinfodownload?srcType=FTServo-emanual-ab4947a479784a71a8cb7928)

## Current information on the official website

2026-10-25 Check the official index and text interface of Feetech Document Station. The update time of the table below comes from the official website `lastModifiedDate`, not equivalent to the release date of the document cover.

| Information | Official website marked version | Official website last updated time (UTC+8) |
|---|---|---|
| [SCS communication protocol](http://doc.feetech.cn/#/f?q=2506ba160b93) | 1.0 | 2026-10-08 |
| [STS memory table](http://doc.feetech.cn/#/f?q=2506abfb1cb0) | 1.1 | 2026-10-08 |
| [SMS memory table](http://doc.feetech.cn/#/f?q=2602a06ca658) | 1.1 | 2026-10-08 |
| [FD debugging software and serial port tools](https://gitee.com/ftservo/fddebug) | Released according to the official repository | [Download and description of this repository](../../tools/feetech/README.md) |
| [HD-1910-C001 Specification](../../tools/FeeTech_HD1910M_Servo/HD-1910-C001-serial-specification-20260907.pdf) | File annotation 2026-09-07 | This repository already has model specifications |

## Offline copy (2026-09-17 snapshot)

The following is a copy of the electronic manual saved on 2026-09-17 for easy retrieval and comparison.[Feetech Adaptation Architecture](../../software/feetech-adaptation-architecture.md).**The official website has been subsequently modified, and the offline copy retains the original date; the current content is subject to the official website.**

| File | version | Official website update date | Purpose |
|---|---|---|---|
| [`SCS-communication-protocol-v1.0-2026-06-09.md`](SCS-communication-protocol-v1.0-2026-06-09.md) | v1.0 | 2026-06-09 | Packet format, command list.**This version has restart command 0x08, parameter backup 0x09, status reset 0x0A**, not available in the 2019 version |
| [`magnetic-encoder-STS-register-manual-v1.1-2026-08-27.md`](magnetic-encoder-STS-register-manual-v1.1-2026-08-27.md) | v1.1 | 2026-08-27 | STS series memory table to which HD-1910 belongs: EEPROM / SRAM partition, factory value, lock flag semantics, status bit definition |
| [`magnetic-encoder-SMS-register-manual-v1.1-2026-08-27.md`](magnetic-encoder-SMS-register-manual-v1.1-2026-08-27.md) | v1.1 | 2026-08-27 | Same as above, SMS (RS485) version. The difference from STS: 7 is the response return delay (STS is reserved), 33 is the operating mode range 0~2, 40 the torque switch has no damping value 2, 83 is Hts, phase BIT5 has different meanings |
| `magnetic-encoder-SMS-STS-HTS-hex-command-generator-250508.xlsx` | 250508 | 2025-05-08 | Official Excel, fill in the parameters to automatically generate a hexadecimal command frame, and send it directly to the serial port assistant; there are ready-made examples of unlocking/changing ID/clearing laps/median calibration |

Customized differences of HD-1910-C001 (factory mode 4, torque, reduction ratio) see [HD-1910 pre-training data list](../HD-1910-pretraining-data-checklist.md), see the table above for model specifications.

## Official SDK

| Development environment | Official source code |
|---|---|
| Python | [FTServo_Python](https://gitee.com/ftservo/FTServo_Python) |
| Linux / C++ | [FTServo_Linux](https://gitee.com/ftservo/FTServo_Linux) |
| Arduino | [FTServo_Arduino](https://gitee.com/ftservo/FTServo_Arduino) |
| STM32 HAL | [FTServo_stm32HAL](https://gitee.com/ftservo/FTServo_stm32HAL) |

## Version verification method

How to pull it (interface of the documentation station, for next update):

```text
Index  http://longbos.com:9009/workflow/yf-specification/getBysrcType/FTServo-emanual-ab4947a479784a71a8cb7928
Text  http://longbos.com:9009/workflow/yf-specification/getQr/<q>     q Get the index text #/f?q=… value of
       STS Memory table 2506abfb1cb0 · SMS Memory table 2602a06ca658 · SCS Agreement 2506ba160b93
Back JSON, data.mdcontent Yes Markdown Text, data.lastModifiedDate It’s update time
```
