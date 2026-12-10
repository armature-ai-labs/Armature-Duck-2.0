#!/bin/bash
# Build a ready-to-boot Armbian SD card image for Radxa Zero 3W (V1.12, AIC8800 Wi-Fi) with auto Wi-Fi and SSH.
#   sudo bash build-armbian-card.sh <Armbian_26.2.1_Radxa-zero3_trixie_vendor_6.1.115_minimal.img.xz> [card.conf]
# Steps performed (each learned the hard way):
#   1. Replace bootloader: in prior V1.12 board testing, Armbian's bundled mainline U-Boot failed to boot;
#      swap in idbloader.img + u-boot.itb from Radxa's u-boot-rk2410 package (sectors 64 / 16384)
#   2. Radxa U-Boot uses extlinux: write /boot/extlinux/extlinux.conf enabling uart2-m0 (servo UART /dev/ttyS2)
#      and dwc3-peripheral (OTG port becomes USB serial when plugged into PC); kernel console on tty1, off the servo UART
#   3. First-login presets: username/password, locale, timezone; initial login is base image root / 1234,
#      and the Armbian wizard creates the regular user only after completion. wpa_supplicant handles Wi-Fi auth,
#      systemd-networkd handles IPv4 DHCP on wlan0
#   4. USB serial console: g_serial + serial-getty@ttyGS0 exposes a rescue COM port when plugged into a PC
#   5. Remove login console from servo UART: mask serial-getty@ttyS2 / ttyFIQ0
set -euo pipefail
export LC_ALL=C.UTF-8
XZ="${1:?Usage: sudo bash $0 <Armbian_xxx.img.xz> [card.conf]}"
HERE="$(cd "$(dirname "$0")" && pwd)"
CONF="${2:-$HERE/card.conf}"
[ "$(id -u)" = 0 ] || { echo "Root required: sudo bash $0 ..."; exit 1; }
[ -f "$XZ" ] || { echo "File not found: $XZ"; exit 1; }
[ -f "$CONF" ] || { echo "Config not found: $CONF"; exit 1; }
# shellcheck disable=SC1090
. <(tr -d '\r' < "$CONF")
# Blank WIFI_SSID = public image mode: omit Wi-Fi credentials while keeping wlan0 DHCP config
PUBLIC=0
if [ -z "${WIFI_SSID:-}" ]; then
  PUBLIC=1
  echo "Public image mode: omitting Wi-Fi credentials; connect via USB serial (COM port) after boot to configure Wi-Fi"
elif [ "${WIFI_SSID}" = "YOUR_WIFI_SSID" ]; then
  echo "Edit Wi-Fi SSID and password in card.conf first, or leave WIFI_SSID blank for public image mode"; exit 1
fi

UBOOT_DEB_URL=https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/u-boot-rk2410_2017.09-64-39cd993_arm64.deb
UBOOT_DEB_SHA=fb319203ab7d568aac77505504c05698385aea8a0e8f895c226c6bc557a1bce7
OUT="${XZ%.img.xz}-duck-card.img"
WORK=$(mktemp -d /root/mkcard.XXXX); trap 'umount -q "$WORK/m" 2>/dev/null; rm -rf "$WORK"' EXIT

echo "[1/6] Radxa bootloader"
DEB="$HERE/$(basename "$UBOOT_DEB_URL")"
[ -f "$DEB" ] || curl -fL --retry 3 -o "$DEB" "$UBOOT_DEB_URL"
echo "$UBOOT_DEB_SHA  $DEB" | sha256sum -c - >/dev/null || { echo "u-boot package checksum failed"; exit 1; }
mkdir -p "$WORK/deb"; dpkg-deb -x "$DEB" "$WORK/deb"
UB="$WORK/deb/usr/lib/u-boot/radxa-zero3"; ls "$UB/idbloader.img" "$UB/u-boot.itb" >/dev/null

echo "[2/6] Decompressing Armbian (on local filesystem; loop mount fails under /mnt)"
xz -dkc "$XZ" > "$WORK/card.img"

echo "[3/6] Writing bootloader (idbloader @64, u-boot.itb @16384)"
dd if="$UB/idbloader.img" of="$WORK/card.img" bs=512 seek=64 conv=notrunc status=none
dd if="$UB/u-boot.itb"   of="$WORK/card.img" bs=512 seek=16384 conv=notrunc status=none

START=$(python3 - "$WORK/card.img" <<'PY'
import struct,sys
f=open(sys.argv[1],'rb'); f.seek(512); h=f.read(512)
elba=struct.unpack('<Q',h[72:80])[0]; esz=struct.unpack('<I',h[84:88])[0]
f.seek(elba*512); e=f.read(esz); print(struct.unpack('<Q',e[32:40])[0])
PY
)
UUID=$(python3 - "$WORK/card.img" "$START" <<'PY'
import sys,uuid
f=open(sys.argv[1],'rb'); f.seek(int(sys.argv[2])*512+1024); sb=f.read(1024); print(uuid.UUID(bytes=sb[104:120]))
PY
)
echo "      Root partition start sector $START, UUID $UUID"
mkdir -p "$WORK/m"; mount -o loop,offset=$((START*512)) "$WORK/card.img" "$WORK/m"; R="$WORK/m"
KVER=$(ls "$R/lib/modules" | head -1)

echo "[4/6] extlinux (Radxa U-Boot reads extlinux, not boot.scr)"
mkdir -p "$R/boot/extlinux"
cat > "$R/boot/extlinux/extlinux.conf" <<CONF
default armbian
timeout 3
menu title Armbian (Radxa U-Boot)

label armbian
  linux /boot/vmlinuz-$KVER
  initrd /boot/initrd.img-$KVER
  fdt /boot/dtb/rockchip/rk3566-radxa-zero3.dtb
  fdtoverlays /boot/dtb/rockchip/overlay/rk3568-uart2-m0.dtbo /boot/dtb/rockchip/overlay/rk3568-dwc3-peripheral.dtbo
  append root=UUID=$UUID rootwait rw console=tty1 consoleblank=0 cma=256M
CONF
# Also update armbianEnv.txt for reference (official setup-board.sh reads it); extlinux above is what actually boots
sed -i 's/^overlay_prefix=.*/overlay_prefix=rk3568/; s/^console=.*/console=display/' "$R/boot/armbianEnv.txt"
grep -q '^overlays=' "$R/boot/armbianEnv.txt" && sed -i 's/^overlays=.*/overlays=uart2-m0 dwc3-peripheral/' "$R/boot/armbianEnv.txt" || echo 'overlays=uart2-m0 dwc3-peripheral' >> "$R/boot/armbianEnv.txt"

echo "[5/6] First-login presets + Wi-Fi"
# Only writes Armbian first-login wizard inputs; does not edit /etc/shadow or precreate duck.
# Verified on specified 26.2.1 base image: initial login is root / 1234; presets apply after wizard completion.
cat > "$R/root/.not_logged_in_yet" <<PRESET
PRESET_NET_CHANGE_DEFAULTS=0
PRESET_CONNECT_WIRELESS=n
PRESET_ROOT_PASSWORD='${ROOT_PASSWORD:-duck1234}'
PRESET_USER_NAME='${USER_NAME:-duck}'
PRESET_USER_PASSWORD='${USER_PASSWORD:-duck1234}'
PRESET_DEFAULT_REALNAME='Duck'
PRESET_LOCALE='en_US.UTF-8'
PRESET_TIMEZONE='Asia/Shanghai'
PRESET
chmod 600 "$R/root/.not_logged_in_yet"
# Official base image ships pregenerated SSH host keys. Each card must generate unique keys on first boot.
# Base image has empty machine-id and sshd-keygen.service enabled to run ssh-keygen -A on first boot.
[ ! -s "$R/etc/machine-id" ] || { echo "Base image already has non-empty machine-id; use an unbooted official base image"; exit 1; }
[ -L "$R/etc/systemd/system/ssh.service.wants/sshd-keygen.service" ] || { echo "Base image missing sshd-keygen.service first-boot symlink"; exit 1; }
rm -f "$R/etc/ssh/ssh_host_"*
# Default 10-dhcp-all-interfaces.yaml matches wired NICs only, not wlan0.
# Preconfigure DHCP in public mode too so users only need to add Wi-Fi credentials later.
mkdir -p "$R/etc/systemd/network"
cat > "$R/etc/systemd/network/25-wlan0.network" <<'NETWORK'
[Match]
Name=wlan0

[Network]
DHCP=ipv4
NETWORK
chmod 644 "$R/etc/systemd/network/25-wlan0.network"
if [ "$PUBLIC" = 1 ]; then
cat > "$R/root/CONNECT_WIFI_FIRST.txt" <<'NOTE'
This card has no Wi-Fi credentials configured (public image). The board has no Ethernet port; configure Wi-Fi after login:

Initial login is root / 1234. Complete the Armbian wizard (choose bash if prompted for a shell),
which creates the regular user and updates the root password per presets (defaults: duck / duck1234, root / duck1234).
If you customized card.conf, use your own presets. Change the default passwords first, then configure Wi-Fi.

Configure over USB serial or local terminal; changing Wi-Fi disconnects active Wi-Fi SSH sessions. Set country to your location.
This follows the WPA2 config verified on V1.12 + AIC8800 and uses the preinstalled DHCP config (verified on a local fixed image on 2026-09-28; other boards/networks still require verification).

sudo mkdir -p /etc/wpa_supplicant
sudo tee /etc/wpa_supplicant/wpa_supplicant-wlan0.conf >/dev/null <<'CONF'
ctrl_interface=DIR=/run/wpa_supplicant GROUP=netdev
update_config=1
country=CN

network={
    ssid="YOUR_WIFI_SSID"
    psk="YOUR_WIFI_PASSWORD"
    key_mgmt=WPA-PSK
    pairwise=CCMP
    ieee80211w=0
    scan_ssid=1
    priority=10
}
CONF
sudo chmod 600 /etc/wpa_supplicant/wpa_supplicant-wlan0.conf
sudo systemctl enable --now systemd-networkd
sudo systemctl enable wpa_supplicant@wlan0
sudo systemctl restart wpa_supplicant@wlan0
sudo networkctl reload
sudo networkctl reconfigure wlan0
ip -4 a show wlan0       # DHCP provided by preinstalled 25-wlan0.network

Wait ~30 s, then check: sudo wpa_cli -i wlan0 status, ip -4 a show wlan0, ip -4 route.
Expect wpa_state=COMPLETED, an IPv4 address, and a default route.
Requires router support for WPA2-PSK / AES; incompatible with WPA3-only or mandatory-PMF networks.

Base image does not include NetworkManager / nmtui; use the commands above.

To bake Wi-Fi into the card before flashing, use tools/radxa/build-armbian-card.sh
and fill in SSID and password in card.conf.
NOTE
chmod 644 "$R/root/CONNECT_WIFI_FIRST.txt"
else
# Use wpa_supplicant (verified on V1.12 + AIC8800; netplan syntax has not been verified on this board).
# Uses WPA2-PSK/CCMP config; incompatible with WPA3-only or mandatory-PMF networks.
# DHCP is provided by /etc/systemd/network/25-wlan0.network written above.
mkdir -p "$R/etc/wpa_supplicant"
cat > "$R/etc/wpa_supplicant/wpa_supplicant-wlan0.conf" <<CONF
ctrl_interface=DIR=/run/wpa_supplicant GROUP=netdev
update_config=1
country=CN

network={
    ssid="$WIFI_SSID"
    psk="$WIFI_PASSWORD"
    key_mgmt=WPA-PSK
    pairwise=CCMP
    ieee80211w=0
    scan_ssid=1
    priority=10
}
CONF
chmod 600 "$R/etc/wpa_supplicant/wpa_supplicant-wlan0.conf"
ln -sf /lib/systemd/system/wpa_supplicant@.service "$R/etc/systemd/system/multi-user.target.wants/wpa_supplicant@wlan0.service"
fi
if [ -n "${HTTP_PROXY:-}" ]; then
  printf 'http_proxy=%s\nhttps_proxy=%s\nHTTP_PROXY=%s\nHTTPS_PROXY=%s\nno_proxy=localhost,127.0.0.1,192.168.0.0/16\nNO_PROXY=localhost,127.0.0.1,192.168.0.0/16\n' "$HTTP_PROXY" "$HTTP_PROXY" "$HTTP_PROXY" "$HTTP_PROXY" >> "$R/etc/environment"
fi

echo "[6/6] Enable USB serial console, disable login console on servo UART"
echo g_serial > "$R/etc/modules-load.d/duck-usb-serial.conf"
ln -sf /lib/systemd/system/serial-getty@.service "$R/etc/systemd/system/getty.target.wants/serial-getty@ttyGS0.service"
ln -sf /dev/null "$R/etc/systemd/system/serial-getty@ttyS2.service"
ln -sf /dev/null "$R/etc/systemd/system/serial-getty@ttyFIQ0.service"
rm -f "$R/etc/systemd/system/getty.target.wants/serial-getty@ttyFIQ0.service"
sync; umount "$R"
cp "$WORK/card.img" "$OUT"
echo; echo "Done. Flash this with Rufus / Armbian Imager: $OUT"
if [ "$PUBLIC" = 1 ]; then
  echo "Public image: no Wi-Fi configured. Connect USB_OTG to PC, open COM port (115200 8N1), log in as root / 1234, complete Armbian wizard, then follow /root/CONNECT_WIFI_FIRST.txt."
else
  echo "For first login, connect via USB_OTG serial (115200 8N1) using root / 1234 and complete the Armbian wizard."
fi
echo "User ${USER_NAME:-duck} is created only after wizard completion; root and regular user passwords become your card.conf presets. Change default passwords immediately, then use ssh ${USER_NAME:-duck}@IP."
