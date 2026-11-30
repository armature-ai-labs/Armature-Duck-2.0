#!/bin/bash
# in kissqy ”One-click system mirroring” R1’Modify one V1.12 A card that can be powered on even with a board.
#   sudo bash kissqy-r1-v112.sh <microduck-zero3w-0.15.1-R1.img.xz> [--no-camera] [--no-tof] [--overlay i2c4-m0 ...]
#
# Why change: R1 Used Armbian The main line that comes with it U-Boot 2025.10 + Memory initialization firmware v1.21,
# Our V1.12 Board(AIC8800 Wi-Fi)If you can’t get up with this set of guidance, you need to use Raisa’s guidance (see README Hetai pit records).
#
# Only change these few things, the rest (his firmware, model, first hotspot network configuration, account lock, SSH Key initialization generation) remain as is:
#   1. sector 64 / 16384 Writing about Raisa u-boot-rk2410 of idbloader.img / u-boot.itb(version and sha256 Follow build-armbian-card.sh Same)
#   2. Write /boot/extlinux/extlinux.conf: Radxa U-Boot Only recognize it, don’t recognize it boot.scr.overlay, fdt, Kernel parameters
#      All mirror their own armbianEnv.txt Moved here, so his HAT Audio, camera, NPU Still in effect
#   3. optional --overlay NAME: Add more overlay, For example i2c4-m0(40 Needle 27/28 feet I²C4, IMU The module flying line is connected here)
#   4. optional --no-camera / --no-tof: Start automatically without turning on the computer mediad / tofd.Not connected to the camera, ToF They keep crashing and restarting,
#      mediad Scan again every time you restart GStreamer Plug-in can occupy one core and burn the motherboard to low frequency.
#
# Note: After switching to Raisa boot, change armbianEnv.txt No longer effective, will be added later overlay Want to change extlinux.conf.
# This script only changes the boot and startup configuration, and cannot allow other programs to recognize it. IMU Module(R1 Only recognize the ones on the bus IMU Small board ID 200).
set -euo pipefail
export LC_ALL=C.UTF-8

R1_SHA=75da978b5d56acd9e4146256431732381de84523bb683e4ab7ac9f0580a7bce5   # kissqy Check value published on publishing page
UBOOT_DEB_URL=https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/u-boot-rk2410_2017.09-64-39cd993_arm64.deb
UBOOT_DEB_SHA=fb319203ab7d568aac77505504c05698385aea8a0e8f895c226c6bc557a1bce7

XZ="${1:?Usage: sudo bash $0 <microduck-zero3w-0.15.1-R1.img.xz> [--no-camera] [--no-tof] [--overlay NAME ...]}"
shift
NO_CAMERA=0; NO_TOF=0; EXTRA=()
while [ $# -gt 0 ]; do
  case "$1" in
    --no-camera) NO_CAMERA=1 ;;
    --no-tof) NO_TOF=1 ;;
    --overlay) EXTRA+=("${2:?--overlay It should be followed by the name, for example i2c4-m0}"); shift ;;
    *) echo "Unknown parameter: $1"; exit 1 ;;
  esac
  shift
done
HERE="$(cd "$(dirname "$0")" && pwd)"
[ "$(id -u)" = 0 ] || { echo "Yes root: sudo bash $0 ..."; exit 1; }
[ -f "$XZ" ] || { echo "Not found $XZ"; exit 1; }

echo "[1/7] Check R1 Original package check value"
GOT=$(sha256sum "$XZ" | cut -d' ' -f1)
[ "$GOT" = "$R1_SHA" ] || { echo "Incorrect check value: $GOT(should be $R1_SHA).Check other versions before modifying the script.."; exit 1; }

OUT="${XZ%.img.xz}-V112.img"
WORK=$(mktemp -d /root/r1v112.XXXX); trap 'umount -q "$WORK/m" 2>/dev/null; rm -rf "$WORK"' EXIT

echo "[2/7] Ryza Bootloader"
DEB="$HERE/$(basename "$UBOOT_DEB_URL")"
[ -f "$DEB" ] || curl -fL --retry 3 -o "$DEB" "$UBOOT_DEB_URL"
echo "$UBOOT_DEB_SHA  $DEB" | sha256sum -c - >/dev/null || { echo "u-boot Packet verification failed"; exit 1; }
mkdir -p "$WORK/deb"; dpkg-deb -x "$DEB" "$WORK/deb"
UB="$WORK/deb/usr/lib/u-boot/radxa-zero3"; ls "$UB/idbloader.img" "$UB/u-boot.itb" >/dev/null

echo "[3/7] Unzip the image (put it on the local disk, /mnt Down loop Unable to hang)"
xz -dkc "$XZ" > "$WORK/card.img"

START=$(python3 - "$WORK/card.img" <<'PY'
import struct,sys
f=open(sys.argv[1],'rb'); f.seek(512); h=f.read(512)
elba=struct.unpack('<Q',h[72:80])[0]; esz=struct.unpack('<I',h[84:88])[0]
f.seek(elba*512); e=f.read(esz); print(struct.unpack('<Q',e[32:40])[0])
PY
)
# The boot program should be placed in the sector 64..32767 In, the partition must start from 32768 or later
[ "$START" -ge 32768 ] || { echo "Root partition slave sector $START Start, can’t let go of Raisa’s guidance, stop"; exit 1; }

echo "[4/7] Write boot program(idbloader @64, u-boot.itb @16384)"
dd if="$UB/idbloader.img" of="$WORK/card.img" bs=512 seek=64 conv=notrunc status=none
dd if="$UB/u-boot.itb"   of="$WORK/card.img" bs=512 seek=16384 conv=notrunc status=none

UUID=$(python3 - "$WORK/card.img" "$START" <<'PY'
import sys,uuid
f=open(sys.argv[1],'rb'); f.seek(int(sys.argv[2])*512+1024); sb=f.read(1024); print(uuid.UUID(bytes=sb[104:120]))
PY
)
echo "      Root partition starting sector $START, UUID $UUID"
mkdir -p "$WORK/m"; mount -o loop,offset=$((START*512)) "$WORK/card.img" "$WORK/m"; R="$WORK/m"
KVER=$(ls "$R/lib/modules" | head -1)
ENV="$R/boot/armbianEnv.txt"
val(){ sed -n "s/^$1=//p" "$ENV" | tr -d '\r' | tail -1; }
PREFIX=$(val overlay_prefix); FDT=$(val fdtfile); ARGS=$(val extraargs)
read -r -a OVERLAYS <<< "$(val overlays)"
for o in "${EXTRA[@]}"; do [[ " ${OVERLAYS[*]} " == *" $o "* ]] || OVERLAYS+=("$o"); done

echo "[5/7] extlinux(Radxa U-Boot Accept this, don’t recognize it boot.scr)"
FILES=()
for o in "${OVERLAYS[@]}"; do
  f="/boot/dtb/rockchip/overlay/${PREFIX}-${o}.dtbo"
  [ -f "$R$f" ] || { echo "Not in the image overlay File $f, Stop"; exit 1; }
  FILES+=("$f")
done
[ -f "$R/boot/vmlinuz-$KVER" ] && [ -f "$R/boot/initrd.img-$KVER" ] && [ -f "$R/boot/dtb/$FDT" ] \
  || { echo "Kernel, initrd or $FDT Missing, Stopped"; exit 1; }
mkdir -p "$R/boot/extlinux"
cat > "$R/boot/extlinux/extlinux.conf" <<CONF
default armbian
timeout 3
menu title kissqy R1 (Radxa U-Boot)

label armbian
  linux /boot/vmlinuz-$KVER
  initrd /boot/initrd.img-$KVER
  fdt /boot/dtb/$FDT
  fdtoverlays ${FILES[*]}
  append root=UUID=$UUID rootwait rw console=tty1 consoleblank=0 ${ARGS}
CONF
# armbianEnv Sync only overlay List, leave it to scripts that will be read later; what actually takes effect is extlinux
sed -i "s/^overlays=.*/overlays=${OVERLAYS[*]}/" "$ENV"

echo "[6/7] Service"
off(){ rm -f "$R/etc/systemd/system/multi-user.target.wants/$1.service"; echo "      $1 No longer starts automatically at boot (will be connected later): sudo systemctl enable --now $1)"; }
[ "$NO_CAMERA" = 1 ] && off mediad
[ "$NO_TOF" = 1 ] && off tofd
cat > "$R/etc/microduck-v112-image.txt" <<NOTE
This card is from microduck-replica tools/radxa/kissqy-r1-v112.sh from kissqy Public Image R1 Change out($(date -u +%F)).
original package sha256: $R1_SHA
Change: Raisa u-boot-rk2410 2017.09-64 Boot; /boot/extlinux/extlinux.conf; overlays=${OVERLAYS[*]}; no-camera=$NO_CAMERA no-tof=$NO_TOF
Change after changing boot overlay Want to change extlinux.conf, armbianEnv.txt No longer valid.
NOTE

echo "[7/7] Closing"
umount "$WORK/m"
mv "$WORK/card.img" "$OUT"
echo "Done: $OUT"
sha256sum "$OUT"
