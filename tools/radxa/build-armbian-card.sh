#!/bin/bash
# Give Radxa Zero 3W(V1.12, AIC8800 WiFi)Make a picture that can be turned on directly and connected automatically. WiFi, ssh Able to enter Armbian card.
#   sudo bash build-armbian-card.sh <Armbian_26.2.1_Radxa-zero3_trixie_vendor_6.1.115_minimal.img.xz> [card.conf]
# Everything you do (everything you do has been through pitfalls)):
#   1. Change the boot program: the previous machine V1.12 Testing Armbian The main line that comes with it U-Boot Unable to complete system startup,
#      Change to Raisa u-boot-rk2410 In the bag idbloader.img + u-boot.itb(sector 64 / 16384)
#   2. Radxa U-Boot Go extlinux: Write /boot/extlinux/extlinux.conf, hang uart2-m0(Servo serial port /dev/ttyS2)
#      and dwc3-peripheral(OTG The port plugged into the computer is the serial port) two overlay, Kernel console puts tty1, Does not occupy the servo serial port
#   3. Default after first login: username and password, locale, Time zone; use bottom package first root / 1234 Login,
#      Complete Armbian Create a normal user after the wizard.wpa_supplicant Responsible WiFi Certification,
#      systemd-networkd of wlan0 Responsible for configuration DHCP Get IPv4 Address
#   4. USB Serial console: g_serial + serial-getty@ttyGS0, When the board is plugged into the computer, there is one more COM Mouth, for life-saving purposes
#   5. Remove the login console from the servo serial port: mask serial-getty@ttyS2 / ttyFIQ0
set -euo pipefail
export LC_ALL=C.UTF-8
XZ="${1:?Usage: sudo bash $0 <Armbian_xxx.img.xz> [card.conf]}"
HERE="$(cd "$(dirname "$0")" && pwd)"
CONF="${2:-$HERE/card.conf}"
[ "$(id -u)" = 0 ] || { echo "Yes root: sudo bash $0 ..."; exit 1; }
[ -f "$XZ" ] || { echo "Not found $XZ"; exit 1; }
[ -f "$CONF" ] || { echo "Not found $CONF"; exit 1; }
# shellcheck disable=SC1090
. <(tr -d '\r' < "$CONF")
# WIFI_SSID Leave blank = Public mirror mode: do not write WiFi Authentication information, reserved wlan0 of DHCP Configuration
PUBLIC=0
if [ -z "${WIFI_SSID:-}" ]; then
  PUBLIC=1
  echo "Public mirror mode: do not write WiFi Authentication information, used after booting USB Serial port(COM port) go in and connect to the Internet"
elif [ "${WIFI_SSID}" = "Change it to yours WiFi name" ]; then
  echo "First card.conf Inside WiFi Change the name and password, or leave the entire line blank to make a public image"; exit 1
fi

UBOOT_DEB_URL=https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/u-boot-rk2410_2017.09-64-39cd993_arm64.deb
UBOOT_DEB_SHA=fb319203ab7d568aac77505504c05698385aea8a0e8f895c226c6bc557a1bce7
OUT="${XZ%.img.xz}-Duck Card.img"
WORK=$(mktemp -d /root/mkcard.XXXX); trap 'umount -q "$WORK/m" 2>/dev/null; rm -rf "$WORK"' EXIT

echo "[1/6] Ryza Bootloader"
DEB="$HERE/$(basename "$UBOOT_DEB_URL")"
[ -f "$DEB" ] || curl -fL --retry 3 -o "$DEB" "$UBOOT_DEB_URL"
echo "$UBOOT_DEB_SHA  $DEB" | sha256sum -c - >/dev/null || { echo "u-boot Packet verification failed"; exit 1; }
mkdir -p "$WORK/deb"; dpkg-deb -x "$DEB" "$WORK/deb"
UB="$WORK/deb/usr/lib/u-boot/radxa-zero3"; ls "$UB/idbloader.img" "$UB/u-boot.itb" >/dev/null

echo "[2/6] Unzip Armbian(Put the local disk, /mnt Down loop Unable to hang)"
xz -dkc "$XZ" > "$WORK/card.img"

echo "[3/6] Write boot program(idbloader @64, u-boot.itb @16384)"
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
echo "      Root partition starting sector $START, UUID $UUID"
mkdir -p "$WORK/m"; mount -o loop,offset=$((START*512)) "$WORK/card.img" "$WORK/m"; R="$WORK/m"
KVER=$(ls "$R/lib/modules" | head -1)

echo "[4/6] extlinux(Radxa U-Boot Accept this, don’t recognize it boot.scr)"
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
# armbianEnv Also change it simultaneously, official setup-board.sh Look at it; what actually works is the above extlinux
sed -i 's/^overlay_prefix=.*/overlay_prefix=rk3568/; s/^console=.*/console=display/' "$R/boot/armbianEnv.txt"
grep -q '^overlays=' "$R/boot/armbianEnv.txt" && sed -i 's/^overlays=.*/overlays=uart2-m0 dwc3-peripheral/' "$R/boot/armbianEnv.txt" || echo 'overlays=uart2-m0 dwc3-peripheral' >> "$R/boot/armbianEnv.txt"

echo "[5/6] Default after first login + WiFi"
# Just write here Armbian First login wizard input, do not modify /etc/shadow, Nor pre-created duck.
# Verified designation 26.2.1 Bottom bag: first time root / 1234; Use the following password only after the wizard is finished.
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
# Official base bag carrying pre-generated SSH Host key. Each card must be generated independently when started for the first time and cannot be shared..
# Background package machine-id Empty, enabled sshd-keygen.service Execute at first start ssh-keygen -A.
[ ! -s "$R/etc/machine-id" ] || { echo "The bottom bag already exists machine-id; Please use the uninitiated official base package"; exit 1; }
[ -L "$R/etc/systemd/system/ssh.service.wants/sshd-keygen.service" ] || { echo "Bottom bag missing SSH First key generation service"; exit 1; }
rm -f "$R/etc/ssh/ssh_host_"*
# Default 10-dhcp-all-interfaces.yaml Only matches wired network cards, not included wlan0.
# The public version is also preset DHCP, User then fills in WiFi Get the address with authentication information.
mkdir -p "$R/etc/systemd/network"
cat > "$R/etc/systemd/network/25-wlan0.network" <<'NETWORK'
[Match]
Name=wlan0

[Network]
DHCP=ipv4
NETWORK
chmod 644 "$R/etc/systemd/network/25-wlan0.network"
if [ "$PUBLIC" = 1 ]; then
cat > "$R/root/connect first WiFi.txt" <<'NOTE'
Nothing written on this card WiFi Certification information (public image). The board does not have a network port. You can configure it yourself after logging in.:

For first time login root / 1234.Complete Armbian Wizard (appears shell Option optional bash),
The wizard creates and replaces ordinary users according to default root Password; the default is duck / duck1234, root / duck1234.
if card.conf If the username or password has been changed, your default will prevail. Change the default password first, and then configure WiFi.

Passed USB Serial port or local terminal configuration; replace WiFi Will disconnect wireless SSH.country Please fill in the actual location.
The following follows the previous V1.12 + AIC8800 debugged WPA2 Configure and use the preset DHCP; 2026-09-28 The local repair image has been tested and connected to the Internet, and other boards/Network still needs to be verified.

sudo mkdir -p /etc/wpa_supplicant
sudo tee /etc/wpa_supplicant/wpa_supplicant-wlan0.conf >/dev/null <<'CONF'
ctrl_interface=DIR=/run/wpa_supplicant GROUP=netdev
update_config=1
country=CN

network={
    ssid="your WiFi name"
    psk="your WiFi Password"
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
ip -4 a show wlan0       # DHCP Preset by 25-wlan0.network Provide

Waiting for an appointment 30 Check after seconds: sudo wpa_cli -i wlan0 status, ip -4 a show wlan0, ip -4 route.
Should wpa_state=COMPLETED, IPv4 Address and default route.
This configuration requires the router to allow WPA2-PSK / AES, Not applicable only allowed WPA3 or forced PMF network of.

The base image is not installed NetworkManager/nmtui, Just configure according to the above command.

Before burning the card, I want to WiFi Write in: use the one in the warehouse tools/radxa/build-armbian-card.sh,
card.conf Fill in WiFi Name and password, generate a card with network by yourself.
NOTE
chmod 644 "$R/root/connect first WiFi.txt"
else
# WiFi use wpa_supplicant(V1.12 + AIC8800 The set that can be connected in actual testing; netplan The writing method of has not been verified on this board.).
# Use the previously debugged WPA2-PSK/CCMP Configuration; not applicable WPA3-only or forced PMF network of.
# DHCP Written from above /etc/systemd/network/25-wlan0.network Provide.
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

echo "[6/6] USB The serial port console is on and the login console on the servo serial port is off."
echo g_serial > "$R/etc/modules-load.d/duck-usb-serial.conf"
ln -sf /lib/systemd/system/serial-getty@.service "$R/etc/systemd/system/getty.target.wants/serial-getty@ttyGS0.service"
ln -sf /dev/null "$R/etc/systemd/system/serial-getty@ttyS2.service"
ln -sf /dev/null "$R/etc/systemd/system/serial-getty@ttyFIQ0.service"
rm -f "$R/etc/systemd/system/getty.target.wants/serial-getty@ttyFIQ0.service"
sync; umount "$R"
cp "$WORK/card.img" "$OUT"
echo; echo "OK, use Rufus / Armbian Imager Burn this:  $OUT"
if [ "$PUBLIC" = 1 ]; then
  echo "Public image: not written WiFi.USB_OTG Use the data cable after connecting it to the computer COM Mouth(115200 8N1), first time root / 1234 Log in and complete Armbian Wizard, press again /root/connect first WiFi.txt Connected to the Internet."
else
  echo "Please pass for the first time USB_OTG Serial port(115200 8N1)use root / 1234 Log in and complete Armbian Wizard."
fi
echo "Users will not be available until the wizard is completed ${USER_NAME:-duck}; root and ordinary users changed to card.conf Default password in . Please change the default password immediately before using it again ssh ${USER_NAME:-duck}@IP."
