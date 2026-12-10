# Rufus · Windows card burning tool

[Return to tool navigation](../README.md) · [Burning and first use](../../software/image/flashing-and-first-use.md)

Used to write the duck image to the microSD card. The official original version is available here **Rufus 4.15 Portable Edition, Windows x64**, no installation required.

**[Download rufus-4.15p.exe](rufus-4.15p.exe)** · [Official release page](https://github.com/pbatard/rufus/releases/tag/v4.15) · [Other platforms and new versions](https://rufus.ie/zh/)

## Card burning steps

1. Download duck `.img.xz` To mirror, insert the microSD card into the card reader and connect it to the computer.
2. Open Rufus and check the capacity and drive letter of the SD card in "Devices".**Writing will clear the selected card's data.**
3. Click "Select" to select the image file. If the file filter does not show `.img.xz`, switch to all files.
4. After checking the target card, click "Start", wait for the status to return to "Ready", and then safely eject the card reader.
5. Click "Cancel" when Windows prompts you to format the Linux partition. Insert the card back into the duck and continue[First boot and network configuration](../../software/image/flashing-and-first-use.md#3-first-boot).

## Source and Verification

Check the official release on 2026-10-25. The EXE has the same SHA256 as the GitHub release asset, the Windows digital signature is valid, and the signer is Akeo Consulting; the download file is unmodified.

| File | Purpose |
|---|---|
| [rufus-4.15p.exe](rufus-4.15p.exe) | Windows x64 Portable Edition |
| [rufus-4.15-source.zip](rufus-4.15-source.zip) | The official source code of the same version, retaining the build files and licenses of each component |
| [LICENSE.txt](LICENSE.txt) | Rufus' GPL-3.0-or-later license |
| [SHA256SUMS.txt](SHA256SUMS.txt) · [SOURCE.json](SOURCE.json) | Check value, download source and version record |

Running in PowerShell `Get-FileHash .\rufus-4.15p.exe -Algorithm SHA256`, and `SHA256SUMS.txt` Check the file by comparing it.

Rufus Written by Pete Batard / Akeo Consulting, source code and updates by [pbatard/rufus](https://github.com/pbatard/rufus) Maintenance.
