#!/bin/bash
# Patch kissqy's "One-Click System Image R1" so Radxa Zero 3W V1.12 boards can boot.
#   sudo bash kissqy-r1-v112.sh <microduck-zero3w-0.15.1-R1.img.xz> [--no-camera] [--no-tof] [--overlay i2c4-m0 ...]
#
# Why: R1 ships with Armbian's mainline U-Boot 2025.10 + DRAM init firmware v1.21,
# which fails to boot on our V1.12 boards (AIC8800 Wi-Fi) unless replaced with Radxa's bootloader (see README & pitfalls log).
#
# Only modifies the items below; everything else (firmware, policy model, initial hotspot provisioning, account lock, first-boot SSH keygen) is kept intact:
#   1. Write Radxa u-boot-rk2410 idbloader.img / u-boot.itb at sectors 64 / 16384 (same version and sha256 as build-armbian-card.sh)
#   2. Write /boot/extlinux/extlinux.conf: Radxa U-Boot reads extlinux instead of boot.scr. Copies overlays, fdt,
#      and kernel args from the image's own armbianEnv.txt so HAT audio, camera, and NPU keep working
#   3. Optional --overlay NAME: append extra overlays, e.g. i2c4-m0 (I2C4 on 40-pin pins 27/28 for wired IMU modules)
#   4. Optional --no-camera / --no-tof: disable mediad / tofd auto-start. Without a camera or ToF sensor they crash-loop;
#      each mediad restart rescans GStreamer plugins, saturating a core and thermal-throttling the board
#
# Note: after switching to Radxa's bootloader, editing armbianEnv.txt no longer takes effect; future overlay changes must edit extlinux.conf.
# This script only updates bootloader and boot services; it does not add support for external IMU modules (R1 expects bus IMU ID 200).
set -euo pipefail
export LC_ALL=C.UTF-8

R1_SHA=75da978b5d56acd9e4146256431732381de84523bb683e4ab7ac9f0580a7bce5   # checksum published on kissqy release page
UBOOT_DEB_URL=https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/u-boot-rk2410_2017.09-64-39cd993_arm64.deb
UBOOT_DEB_SHA=fb319203ab7d568aac77505504c05698385aea8a0e8f895c226c6bc557a1bce7

XZ="${1:?Usage: sudo bash $0 <microduck-zero3w-0.15.1-R1.img.xz> [--no-camera] [--no-tof] [--overlay NAME ...]}"
shift
NO_CAMERA=0; NO_TOF=0; EXTRA=()
while [ $# -gt 0 ]; do
  case "$1" in
    --no-camera) NO_CAMERA=1 ;;
    --no-tof) NO_TOF=1 ;;
    --overlay) EXTRA+=("${2:?--overlay requires a name, e.g. i2c4-m0}"); shift ;;
    *) echo "Unknown argument: $1"; exit 1 ;;
  esac
  shift
done
HERE="$(cd "$(dirname "$0")" && pwd)"
[ "$(id -u)" = 0 ] || { echo "Root required: sudo bash $0 ..."; exit 1; }
[ -f "$XZ" ] || { echo "File not found: $XZ"; exit 1; }

echo "[1/7] Verifying R1 source checksum"
GOT=$(sha256sum "$XZ" | cut -d' ' -f1)
[ "$GOT" = "$R1_SHA" ] || { echo "Checksum mismatch: $GOT (expected $R1_SHA). Verify before adapting script for other releases."; exit 1; }

OUT="${XZ%.img.xz}-V112.img"
WORK=$(mktemp -d /root/r1v112.XXXX); trap 'umount -q "$WORK/m" 2>/dev/null; rm -rf "$WORK"' EXIT

echo "[2/7] Radxa bootloader"
DEB="$HERE/$(basename "$UBOOT_DEB_URL")"
[ -f "$DEB" ] || curl -fL --retry 3 -o "$DEB" "$UBOOT_DEB_URL"
echo "$UBOOT_DEB_SHA  $DEB" | sha256sum -c - >/dev/null || { echo "u-boot package checksum failed"; exit 1; }
mkdir -p "$WORK/deb"; dpkg-deb -x "$DEB" "$WORK/deb"
UB="$WORK/deb/usr/lib/u-boot/radxa-zero3"; ls "$UB/idbloader.img" "$UB/u-boot.itb" >/dev/null

echo "[3/7] Decompressing image (on local filesystem; loop mount fails under /mnt)"
xz -dkc "$XZ" > "$WORK/card.img"

START=$(python3 - "$WORK/card.img" <<'PY'
import struct,sys
f=open(sys.argv[1],'rb'); f.seek(512); h=f.read(512)
elba=struct.unpack('<Q',h[72:80])[0]; esz=struct.unpack('<I',h[84:88])[0]
f.seek(elba*512); e=f.read(esz); print(struct.unpack('<Q',e[32:40])[0])
PY
)
# Bootloader occupies sectors 64..32767; root partition must start at sector 32768 or later
[ "$START" -ge 32768 ] || { echo "Root partition starts at sector $START, too small for Radxa bootloader; aborting"; exit 1; }

echo "[4/7] Writing bootloader (idbloader @64, u-boot.itb @16384)"
dd if="$UB/idbloader.img" of="$WORK/card.img" bs=512 seek=64 conv=notrunc status=none
dd if="$UB/u-boot.itb"   of="$WORK/card.img" bs=512 seek=16384 conv=notrunc status=none

UUID=$(python3 - "$WORK/card.img" "$START" <<'PY'
import sys,uuid
f=open(sys.argv[1],'rb'); f.seek(int(sys.argv[2])*512+1024); sb=f.read(1024); print(uuid.UUID(bytes=sb[104:120]))
PY
)
echo "      Root partition start sector $START, UUID $UUID"
mkdir -p "$WORK/m"; mount -o loop,offset=$((START*512)) "$WORK/card.img" "$WORK/m"; R="$WORK/m"
KVER=$(ls "$R/lib/modules" | head -1)
ENV="$R/boot/armbianEnv.txt"
val(){ sed -n "s/^$1=//p" "$ENV" | tr -d '\r' | tail -1; }
PREFIX=$(val overlay_prefix); FDT=$(val fdtfile); ARGS=$(val extraargs)
read -r -a OVERLAYS <<< "$(val overlays)"
for o in "${EXTRA[@]}"; do [[ " ${OVERLAYS[*]} " == *" $o "* ]] || OVERLAYS+=("$o"); done

echo "[5/7] extlinux (Radxa U-Boot reads extlinux, not boot.scr)"
FILES=()
for o in "${OVERLAYS[@]}"; do
  f="/boot/dtb/rockchip/overlay/${PREFIX}-${o}.dtbo"
  [ -f "$R$f" ] || { echo "Missing overlay file in image: $f; aborting"; exit 1; }
  FILES+=("$f")
done
[ -f "$R/boot/vmlinuz-$KVER" ] && [ -f "$R/boot/initrd.img-$KVER" ] && [ -f "$R/boot/dtb/$FDT" ] \
  || { echo "Missing kernel, initrd, or $FDT; aborting"; exit 1; }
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
# Sync overlay list to armbianEnv.txt for any tools inspecting it; extlinux is what actually takes effect
sed -i "s/^overlays=.*/overlays=${OVERLAYS[*]}/" "$ENV"

echo "[6/7] Services"
off(){ rm -f "$R/etc/systemd/system/multi-user.target.wants/$1.service"; echo "      Disabled auto-start for $1 (re-enable later with: sudo systemctl enable --now $1)"; }
[ "$NO_CAMERA" = 1 ] && off mediad
[ "$NO_TOF" = 1 ] && off tofd
cat > "$R/etc/microduck-v112-image.txt" <<NOTE
Generated by microduck-replica tools/radxa/kissqy-r1-v112.sh from kissqy Public Image R1 ($(date -u +%F)).
Source sha256: $R1_SHA
Changes: Radxa u-boot-rk2410 2017.09-64 bootloader; /boot/extlinux/extlinux.conf; overlays=${OVERLAYS[*]}; no-camera=$NO_CAMERA no-tof=$NO_TOF
After switching bootloader, edit extlinux.conf for overlay changes; armbianEnv.txt no longer takes effect.
NOTE

echo "[7/7] Finalizing"
umount "$WORK/m"
mv "$WORK/card.img" "$OUT"
echo "Done: $OUT"
sha256sum "$OUT"
