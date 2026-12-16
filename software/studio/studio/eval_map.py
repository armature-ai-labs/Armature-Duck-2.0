"""Pstack-inspired Eval Map, deterministic error classifier, and AI/Agent report builder."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Optional

from .log import redact

EVAL_PIPELINES = [
    {
        "id": "flash",
        "title": "1. Host Flash & ARMATURE Provisioning",
        "route": "/flash",
        "stages": [
            {"id": "detect_disk", "label": "Detect External Disk", "probe": "diskutil / lsblk + ioreg", "verification": "Removable disk enumerated with non-internal guard"},
            {"id": "verify_sha256", "label": "Verify Image SHA-256", "probe": ".sha256 sidecar", "verification": "SHA-256 matches release digest"},
            {"id": "decompress", "label": "Decompress .img.xz", "probe": "lzma stream", "verification": "Raw image size <= card capacity"},
            {"id": "unmount", "label": "Unmount Partitions", "probe": "diskutil unmountDisk force", "verification": "Target slices detached cleanly"},
            {"id": "raw_write", "label": "Write Raw Disk Image", "probe": "dd -> /dev/rdiskN", "verification": "Zero write errors (TCC/EPERM free)"},
            {"id": "mount_armature", "label": "Mount ARMATURE FAT16 (p2)", "probe": "diskutil mount diskNs2", "verification": "/Volumes/ARMATURE mounted"},
            {"id": "write_provision", "label": "Inject & Verify Provisioning", "probe": "armature-provision.json", "verification": "JSON readback version == 1"},
            {"id": "eject", "label": "Safe Eject", "probe": "diskutil eject", "verification": "Media flushed and safe to remove"},
        ],
    },
    {
        "id": "boot",
        "title": "2. Radxa Boot & Firstboot",
        "route": "/eval",
        "stages": [
            {"id": "uboot_extlinux", "label": "U-Boot & Quiet Kernel", "probe": "/boot/extlinux/extlinux.conf", "verification": "quiet loglevel=3 present"},
            {"id": "rootfs_mount", "label": "Rootfs ext4 Expand", "probe": "armbian-resize-filesystem", "verification": "p1 mounted rw"},
            {"id": "ttyfiq0_mask", "label": "Mask ttyFIQ0 Serial Getty", "probe": "serial-getty@ttyFIQ0.service", "verification": "Symlinked to /dev/null (no 90s stall)"},
            {"id": "armature_firstboot", "label": "ARMATURE Firstboot Hook", "probe": "microduck-firstboot", "verification": "armature-status.json written with 0 failures"},
            {"id": "studio_launch", "label": "Start Studio (:8000)", "probe": "microduck-studio.service", "verification": "Studio HTTP/WS listening on 0.0.0.0:8000"},
        ],
    },
    {
        "id": "network",
        "title": "3. Wi-Fi, Hotspot & SSH",
        "route": "/settings",
        "stages": [
            {"id": "wlan0_link", "label": "Wi-Fi / Hotspot Fallback", "probe": "/run/microduck/net.json", "verification": "Connected to LAN Wi-Fi or Microduck-XXXX AP"},
            {"id": "mdns_duck_local", "label": "mDNS Discovery", "probe": "avahi / systemd-resolved", "verification": "duck-XXXX.local resolves"},
            {"id": "sshd_config", "label": "SSH Daemon Policy", "probe": "10-microduck.conf", "verification": "PasswordAuthentication or key auth permitted"},
            {"id": "authorized_keys", "label": "Authorized Public Keys", "probe": "/home/radxa/.ssh/authorized_keys", "verification": "Host key installed when provisioned"},
        ],
    },
    {
        "id": "robotd",
        "title": "4. Core Controller (robotd)",
        "route": "/",
        "stages": [
            {"id": "socket_connect", "label": "Connect /run/robotd.sock", "probe": "robotd.hello", "verification": "Unix socket reachable"},
            {"id": "hello_handshake", "label": "Controller Handshake", "probe": "robotd.hello.ok", "verification": "Controller version & board reported"},
            {"id": "policies_ready", "label": "Standing/Walking Policies", "probe": "robotd.policies", "verification": "Active policy loaded"},
            {"id": "health_loop", "label": "50Hz Telemetry Health", "probe": "robotd.health", "verification": "Fresh frames with no E-Stop lock"},
        ],
    },
    {
        "id": "servos",
        "title": "5. 15-DOF Feetech Servo Bus",
        "route": "/servos",
        "stages": [
            {"id": "bus_port", "label": "Serial Bus (ttyCH343USB0 / ttyS2)", "probe": "busStatus", "verification": "1000000 baud bus responsive"},
            {"id": "15_servos_online", "label": "All 15 Servos Responding", "probe": "servos.online", "verification": "15/15 IDs replying"},
            {"id": "calib_offset", "label": "Zero/Fold Calibration", "probe": "calibration", "verification": "Offsets saved"},
            {"id": "handback_clean", "label": "Safe Torque Handback", "probe": "servo.state", "verification": "No orphan holding state"},
        ],
    },
    {
        "id": "imu",
        "title": "6. Bus IMU (IMU_TO_DXL)",
        "route": "/imu",
        "stages": [
            {"id": "bus_id_200", "label": "Slave ID 200 Detected", "probe": "imu.status", "verification": "ID 200 responding on bus"},
            {"id": "quaternion_valid", "label": "Valid Quaternion Stream", "probe": "imu.quaternion", "verification": "Non-zero unit quaternion"},
            {"id": "stream_rate", "label": "Live Sample Rate", "probe": "imu.hz", "verification": "Not frozen or stale"},
            {"id": "mount_verified", "label": "Mounting Orientation Verified", "probe": "imu_calib", "verification": "Roll/pitch axes aligned"},
        ],
    },
    {
        "id": "sensors",
        "title": "7. Camera & ToF LiDAR",
        "route": "/camera",
        "stages": [
            {"id": "mediad_signaling", "label": "Camera Service (mediad)", "probe": "/api/camera", "verification": "Signaling port 8443 active"},
            {"id": "video_track", "label": "Live Video Track", "probe": "WebRTC SDP", "verification": "Frames decoded"},
            {"id": "tofd_ranging", "label": "ToF Sensor (tofd)", "probe": "/api/tof", "verification": "Fresh distance grid"},
        ],
    },
    {
        "id": "voice_ops",
        "title": "8. Voice, Gamepad & Updater",
        "route": "/actions",
        "stages": [
            {"id": "duck_echo_en", "label": "English Voice ASR (duck-echo)", "probe": "vosk-model-small-en-us-0.15", "verification": "English Vosk model loaded"},
            {"id": "padd_input", "label": "Gamepad Daemon (padd)", "probe": "robotd.pad", "verification": "Controller socket active"},
            {"id": "updater_engine", "label": "Updater Engine", "probe": "microduck-updater", "verification": "Idle or clean update"},
        ],
    },
]


ERROR_CATALOG = [
    {
        "code": "MACOS_TCC_EPERM_RAW_DISK",
        "pattern": re.compile(r"dd:\s*/dev/r?disk\d+:.*Operation not permitted", re.I),
        "pipeline": "flash",
        "stage": "raw_write",
        "severity": "error",
        "what_went_wrong": "macOS blocked raw block-device writing to /dev/rdiskN with EPERM (Operation not permitted).",
        "why_it_happened": (
            "When Studio launches an admin prompt via osascript (SecurityAgent), macOS TCC does not pass "
            "Removable Volumes / Full Disk Access permissions to the spawned root shell, so /bin/dd cannot open /dev/rdiskN."
        ),
        "user_doubts": [
            "Your microSD card is NOT broken and the downloaded image passed SHA-256 verification.",
            "Typing your TouchID/admin password in the osascript popup still gets blocked by macOS SecurityAgent TCC isolation.",
        ],
        "recovery_steps": [
            "Click 'Open in Terminal & Flash' below so Terminal.app runs `sudo dd` natively with macOS Removable Volumes permission.",
            "Approve any macOS 'Terminal would like to access files on a removable volume' prompt and enter your Mac login password for sudo.",
            "Alternatively, grant Full Disk Access to your IDE/Terminal in System Settings -> Privacy & Security -> Full Disk Access.",
        ],
        "actions": [
            {"id": "flash.terminal_handoff", "label": "Open in Terminal & Flash", "kind": "primary"},
            {"id": "eval.copy_report", "label": "Copy AI Error Report", "kind": "secondary"},
        ],
    },
    {
        "code": "MACOS_DEBUGFS_EACCES",
        "pattern": re.compile(r"debugfs:.*Permission denied while trying to open /dev/disk", re.I),
        "pipeline": "flash",
        "stage": "detect_disk",
        "severity": "warn",
        "what_went_wrong": "Unprivileged debugfs could not read the Linux ext4 partition (/dev/diskNs1).",
        "why_it_happened": "macOS sets raw /dev/diskNsM devices to mode 0640 owned by root:operator; normal user accounts cannot read ext4 directly.",
        "user_doubts": [
            "This only affects read-only ext4 inspection; it does not prevent flashing via Terminal handoff.",
        ],
        "recovery_steps": [
            "Click 'Inspect Selected Card (Read-Only Diagnostics)' again and approve the single macOS TouchID/admin prompt.",
            "Or run `sudo python3 repo/tools/flash_armature.py --inspect diskN` in Terminal.",
        ],
        "actions": [
            {"id": "flash.inspect", "label": "Retry Card Inspection (Admin Prompt)", "kind": "secondary"},
        ],
    },
    {
        "code": "EJECTED_READER_NO_MEDIA",
        "pattern": re.compile(r"ejected_or_no_media|no microSD media mounted", re.I),
        "pipeline": "flash",
        "stage": "detect_disk",
        "severity": "warn",
        "what_went_wrong": "USB card reader hardware is connected, but macOS sees zero mounted media (/dev/diskN absent).",
        "why_it_happened": "Either the microSD card was previously ejected in Finder/diskutil (SCSI unload) or the card is not seated cleanly.",
        "user_doubts": [
            "Replugging the USB adapter or reseating the microSD card re-triggers macOS media enumeration.",
        ],
        "recovery_steps": [
            "Unplug and replug the USB microSD reader (or reseat the card).",
            "If macOS shows 'The disk you attached was not readable', click 'Ignore' (not Eject!), then click Refresh Devices.",
        ],
        "actions": [
            {"id": "flash.refresh", "label": "Refresh Devices", "kind": "primary"},
        ],
    },
    {
        "code": "ARMATURE_MOUNT_MISSING",
        "pattern": re.compile(r"ARMATURE partition did not mount", re.I),
        "pipeline": "flash",
        "stage": "mount_armature",
        "severity": "error",
        "what_went_wrong": "The raw image finished writing, but the FAT16 ARMATURE provisioning partition (s2) did not mount.",
        "why_it_happened": "Either an older image without Partition 2 (ARMATURE) was flashed, or macOS did not finish re-enumerating GPT partitions yet.",
        "user_doubts": [
            "Only `microduck-armature-v2.0.img.xz` includes the cross-platform ARMATURE FAT16 partition at LBA 22528..30719.",
        ],
        "recovery_steps": [
            "Confirm you selected `microduck-armature-v2.0.img.xz` in the Firmware Image selector.",
            "Run `diskutil list external` and `diskutil mount diskNs2` to mount ARMATURE manually if GPT registration was slow.",
        ],
        "actions": [
            {"id": "flash.refresh", "label": "Refresh Devices", "kind": "secondary"},
        ],
    },
    {
        "code": "SHA256_MISMATCH",
        "pattern": re.compile(r"SHA-256 mismatch", re.I),
        "pipeline": "flash",
        "stage": "verify_sha256",
        "severity": "error",
        "what_went_wrong": "Firmware image checksum does not match its .sha256 sidecar.",
        "why_it_happened": "The .img.xz file is corrupted, truncated, or paired with an outdated .sha256 file.",
        "user_doubts": ["Flashing a corrupt image can leave the Radxa unbootable, so Studio aborts before touching your SD card."],
        "recovery_steps": [
            "Rebuild or re-download `microduck-armature-v2.0.img.xz` and verify `shasum -a 256`.",
        ],
        "actions": [],
    },
    {
        "code": "TTYFIQ0_BOOT_STALL",
        "pattern": re.compile(r"serial-getty@ttyFIQ0|dev-ttyFIQ0\.device", re.I),
        "pipeline": "boot",
        "stage": "ttyfiq0_mask",
        "severity": "error",
        "what_went_wrong": "systemd is waiting 90 seconds for /dev/ttyFIQ0 during boot.",
        "why_it_happened": "Stock Armbian images enable serial-getty@ttyFIQ0.service even when FIQ debugger UART is disabled.",
        "user_doubts": ["The board still boots after the 90s timeout, but login and Studio startup are delayed."],
        "recovery_steps": [
            "Flash `microduck-armature-v2.0.img.xz` (which masks serial-getty@ttyFIQ0.service -> /dev/null).",
        ],
        "actions": [{"id": "open_route:/flash", "label": "Open Flasher", "kind": "primary"}],
    },
    {
        "code": "SSH_LOCKOUT_NO_KEYS",
        "pattern": re.compile(r"SSH locked out|PasswordAuthentication disabled with 0 authorized_keys", re.I),
        "pipeline": "network",
        "stage": "sshd_config",
        "severity": "error",
        "what_went_wrong": "SSH password login is disabled and no SSH public keys exist in /home/radxa/.ssh/authorized_keys.",
        "why_it_happened": "Stock upstream 10-microduck.conf sets PasswordAuthentication no before any host key is injected.",
        "user_doubts": ["With neither a key nor password auth enabled, `ssh radxa@duck-XXXX.local` will always reject connections."],
        "recovery_steps": [
            "Re-flash with `microduck-armature-v2.0.img.xz` and keep 'Keep SSH Password Auth Unlocked' or an SSH key selected.",
        ],
        "actions": [{"id": "open_route:/flash", "label": "Open Flasher", "kind": "primary"}],
    },
    {
        "code": "ROBOTD_SOCKET_MISSING",
        "pattern": re.compile(r"/run/robotd\.sock missing|cannot reach robotd|controller daemon not running", re.I),
        "pipeline": "robotd",
        "stage": "socket_connect",
        "severity": "error",
        "what_went_wrong": "Studio cannot reach the controller daemon at /run/robotd.sock.",
        "why_it_happened": "Either robotd is stopped/crashed on the Radxa, or Studio is running on a host computer without --robotd tcp:...",
        "user_doubts": ["Motion, Servo Calibration, and IMU pages require robotd (unless using --bench or --flasher host mode)."],
        "recovery_steps": [
            "On the Radxa, run `sudo systemctl status robotd` and `sudo journalctl -u robotd -n 50 --no-pager`.",
            "If tuning on a workstation, run Studio with `--flasher` or `--bench`.",
        ],
        "actions": [{"id": "robot.ping", "label": "Re-probe robotd", "kind": "secondary"}],
    },
    {
        "code": "VOLTAGE_BROWNOUT_SAG",
        "pattern": re.compile(r"below brownout threshold|Bus Voltage Sag|Voltage\s+[0-5]\.\d\s*V", re.I),
        "pipeline": "servos",
        "stage": "bus_port",
        "severity": "error",
        "what_went_wrong": "Servo bus voltage sagged below 6.5 V (brownout / undervoltage alarm).",
        "why_it_happened": "Driving all 15 servos simultaneously pulled more peak current than a depleted 2S LiPo or thin hub power lead could sustain.",
        "user_doubts": ["Individual servos are fine; they trip overload/undervoltage alarms when bus voltage dips below ~6.0 V."],
        "recovery_steps": [
            "Recharge or swap the 2S 7.4 V LiPo pack (target >= 7.8 V idle) and verify thick power leads to the servo hub.",
            "Use Brownout-Safe Soft Stand in #/servos instead of abrupt full-speed moves.",
        ],
        "actions": [{"id": "open_route:/servos", "label": "Open Servos", "kind": "primary"}],
    },
    {
        "code": "CDC_ACM_HIJACKED_CH343",
        "pattern": re.compile(r"cdc_acm.*ttyACM|ttyACM0.*ch343|CDC_ACM_HIJACKED", re.I),
        "pipeline": "servos",
        "stage": "bus_port",
        "severity": "warn",
        "what_went_wrong": "Built-in Linux cdc_acm driver grabbed the WCH USB Bus Adapter (/dev/ttyACM0) instead of usb_ch343.",
        "why_it_happened": "The Rockchip kernel includes cdc_acm built-in, which claims 1a86:55d3 before ch343 unless udev rebind rules are installed.",
        "user_doubts": ["Your USB Bus Adapter hardware is working; only the kernel driver binding needs switching."],
        "recovery_steps": [
            "Install v2.1 image / run Atomic Live Sync so 98-ch343-rebind.rules auto-binds /dev/ttyCH343USB0 on plug and boot.",
        ],
        "actions": [{"id": "robot.tweak_handoff", "label": "Sync Studio & Udev Fixes", "kind": "primary"}],
    },
    {
        "code": "HAT_UART_ECHO_ONLY",
        "pattern": re.compile(r"0/15 responded.*ttyS2|no reply: \[20, 21, 22", re.I),
        "pipeline": "servos",
        "stage": "bus_port",
        "severity": "warn",
        "what_went_wrong": "Pi HAT /dev/ttyS2 received 0 servo replies.",
        "why_it_happened": "Either the 7.4 V servo rail on HAT J13/J14 is unpowered, or servos are connected via the USB Bus Adapter (/dev/ttyCH343USB0).",
        "user_doubts": ["Switch the Port dropdown in #/servos to /dev/ttyCH343USB0 if using the USB Bus Adapter."],
        "recovery_steps": [
            "Open #/servos and switch Port to /dev/ttyCH343USB0, or verify 7.4 V power on Pi HAT J13/J14.",
        ],
        "actions": [{"id": "open_route:/servos", "label": "Open Servos & Switch Port", "kind": "primary"}],
    },
    {
        "code": "DUCK_ECHO_UNAVAILABLE",
        "pattern": re.compile(r"Unable to reach voice service; check duck-echo", re.I),
        "pipeline": "voice_ops",
        "stage": "duck_echo_en",
        "severity": "warn",
        "what_went_wrong": "Local voice daemon (duck-echo) control socket is inactive.",
        "why_it_happened": "duck-echo is disabled, starting up, or paused during commissioning.",
        "user_doubts": ["Servo tuning, calibration, and walking still work normally without duck-echo."],
        "recovery_steps": ["Enable Voice & Music in Overview or check `systemctl status duck-echo` on the robot."],
        "actions": [{"id": "open_route:/", "label": "Open Overview", "kind": "secondary"}],
    },
    {
        "code": "PHONE_TLS_CERT_UNUSABLE",
        "pattern": re.compile(r"HTTPS certificate unusable|Phone HTTPS certificate setup failed|phone-tls", re.I),
        "pipeline": "network",
        "stage": "mdns_duck_local",
        "severity": "warn",
        "what_went_wrong": "Studio fell back to HTTP-only mode because /etc/microduck/tls/ has an empty or invalid HTTPS certificate.",
        "why_it_happened": "Base OS images can carry 0-byte placeholder TLS files; mobile mic requires a valid local CA/leaf certificate.",
        "user_doubts": [
            "Desktop Studio, SSH, Wi-Fi, and robot control all work normally over HTTP (:8000); only phone microphone streaming requires HTTPS.",
        ],
        "recovery_steps": [
            "Run `sudo rm -f /etc/microduck/tls/*.{crt,key} && sudo /usr/local/sbin/microduck-helper phone-tls && sudo systemctl restart microduck-studio` on the Radxa.",
        ],
        "actions": [
            {"id": "robot.tweak_handoff", "label": "Deploy Studio & Fix HTTPS (Terminal)", "kind": "primary"},
            {"id": "robot.fix_tls", "label": "Fix HTTPS Cert (On Robot)", "kind": "secondary"},
            {"id": "flash.rebuild", "label": "Rebuild Image from Repo", "kind": "secondary"},
        ],
    },
    {
        "code": "ROBOTD_API_OR_BUILD_NOTICE",
        "pattern": re.compile(r"robotd build .* not been verified|robotd API version is \d+", re.I),
        "pipeline": "robotd",
        "stage": "hello_handshake",
        "severity": "warn",
        "what_went_wrong": "robotd controller bundle build/API version differs slightly from Studio's pinned baseline.",
        "why_it_happened": "Controller payload (.48 / API 43) is newer than Studio's baseline check (42).",
        "user_doubts": ["Read-only telemetry, E-Stop, and Studio controls continue to work normally."],
        "recovery_steps": ["No immediate action required unless a specific motion/bus command reports an RPC error."],
        "actions": [],
    },
    {
        "code": "IMU_FROZEN_OR_MISSING",
        "pattern": re.compile(r"IMU\s+(frozen|missing)|orientation is frozen", re.I),
        "pipeline": "imu",
        "stage": "stream_rate",
        "severity": "warn",
        "what_went_wrong": "Bus IMU (ID 200) is missing or returning frozen frames.",
        "why_it_happened": "Check TTL bus wiring to the IMU board, 5V power, or run IMU calibration.",
        "user_doubts": ["A frozen quaternion prevents safe walking policy activation."],
        "recovery_steps": ["Open the IMU page (#/imu) to inspect live bus frames and reset/calibrate."],
        "actions": [{"id": "open_route:/imu", "label": "Open IMU Page", "kind": "secondary"}],
    },
    {
        "code": "KERNEL_CONSOLE_FLOOD",
        "pattern": re.compile(r"Kernel console flood|missing quiet loglevel=3", re.I),
        "pipeline": "boot",
        "stage": "armature_firstboot",
        "severity": "warn",
        "what_went_wrong": "Kernel console flood (missing quiet loglevel=3) on tty1.",
        "why_it_happened": "/boot/extlinux/extlinux.conf lacks 'quiet loglevel=3', allowing RGA/BT debug prints to flood tty1.",
        "user_doubts": ["This is a cosmetic console noise warning on legacy images and is already fixed in microduck-armature-v2.0.img.xz."],
        "recovery_steps": ["Flash microduck-armature-v2.0.img.xz in #/flash to apply quiet loglevel=3 and 90-armature-quiet-console.conf."],
        "actions": [{"id": "open_route:/flash", "label": "Open Flasher", "kind": "secondary"}],
    },
    {
        "code": "MISSING_ARMATURE_PARTITION",
        "pattern": re.compile(r"Missing cross-platform ARMATURE \(FAT16\)", re.I),
        "pipeline": "flash",
        "stage": "armature_partition",
        "severity": "warn",
        "what_went_wrong": "Card lacks the 4 MiB ARMATURE (FAT16) provisioning partition.",
        "why_it_happened": "Legacy or stock Armbian cards only contain Linux ext4 partitions, so macOS/Windows cannot inject Wi-Fi or SSH keys natively.",
        "user_doubts": ["Flashing microduck-armature-v2.0.img.xz creates the ARMATURE FAT16 partition automatically."],
        "recovery_steps": ["Flash microduck-armature-v2.0.img.xz in #/flash."],
        "actions": [{"id": "open_route:/flash", "label": "Open Flasher", "kind": "secondary"}],
    },
    {
        "code": "NO_WIFI_PROFILE_SAVED",
        "pattern": re.compile(r"No NetworkManager Wi-Fi profiles saved on card", re.I),
        "pipeline": "network",
        "stage": "nm_profile",
        "severity": "warn",
        "what_went_wrong": "No NetworkManager Wi-Fi profiles saved on the inspected card.",
        "why_it_happened": "The board will fall back to Microduck-XXXX AP hotspot (10.42.0.1) unless Wi-Fi is provisioned.",
        "user_doubts": ["If you already flashed with Wi-Fi credentials, click Refresh Devices or Rescan Eval Map."],
        "recovery_steps": ["Enter your Wi-Fi SSID and passphrase in #/flash before flashing."],
        "actions": [{"id": "open_route:/flash", "label": "Open Flasher", "kind": "secondary"}],
    },
    {
        "code": "VOSK_MODEL_MISSING",
        "pattern": re.compile(r"VoskAPI:Model\(\).*does not contain model files|vosk-model-small-", re.I),
        "pipeline": "voice_ops",
        "stage": "duck_echo",
        "severity": "warn",
        "what_went_wrong": "Vosk speech recognition model directory is missing or mismatched.",
        "why_it_happened": "Studio or duck-echo pointed to a Vosk model path not present under /opt/microduck/resources/models/.",
        "user_doubts": ["Studio 2.0 uses vosk-model-small-en-us-0.15 for both duck-echo and mobile mic ASR."],
        "recovery_steps": ["Deploy updated Studio via #/flash (Deploy Studio & Fix HTTPS on Robot) or rebuild the image."],
        "actions": [{"id": "robot.tweak_handoff", "label": "Deploy Studio to Robot", "kind": "primary"}],
    },
    {
        "code": "SYSTEMD_BUS_PORT_DRIFT",
        "pattern": re.compile(r"SYSTEMD_BUS_PORT_DRIFT|systemd ExecStart forces --port|systemd DeviceAllow", re.I),
        "pipeline": "servos",
        "stage": "bus_port",
        "severity": "error",
        "what_went_wrong": "robotd systemd unit overrides robotd.toml [bus].port with a mismatched --port or DeviceAllow.",
        "why_it_happened": (
            "robotd.service.d drop-ins (such as zzzz-r17-0151.conf or zzzz-zz-microduck-commissioning.conf) pass --port on ExecStart, "
            "which takes precedence over [bus].port in /etc/robot/feetech-ft5/robotd.toml."
        ),
        "user_doubts": [
            "USB Bus Adapters use /dev/ttyCH343USB0 while the Pi HAT UART uses /dev/ttyS2.",
        ],
        "recovery_steps": [
            "Click 'Sync Systemd Bus Port' below to align --port and DeviceAllow with robotd.toml passwordlessly via microduck-helper.",
        ],
        "actions": [
            {"id": "eval.fix_sync_bus_port", "label": "Sync Systemd Bus Port", "kind": "primary"},
            {"id": "eval.copy_report", "label": "Copy AI Error Report", "kind": "secondary"},
        ],
    },
    {
        "code": "STALE_IMU_LOCK",
        "pattern": re.compile(r"STALE_IMU_LOCK|IMU session mode drop-in modified externally|Stale IMU recalibration lock", re.I),
        "pipeline": "imu",
        "stage": "mount_verified",
        "severity": "error",
        "what_went_wrong": "Stale or externally modified IMU recalibration lock blocks #/servos bus takeover and Cancel & Restore.",
        "why_it_happened": (
            "zzzzzz-studio-imu-recalibrate.conf checksum drifted or orphaned against /var/lib/microduck-helper/imu-recalibrate/manifest.json."
        ),
        "user_doubts": [
            "Clearing the stale lock preserves your configured [bus].imu_profile (e.g. qinmo) in robotd.toml.",
        ],
        "recovery_steps": [
            "Click 'Clear Stale IMU Lock' below to remove the stale override and restart robotd passwordlessly.",
        ],
        "actions": [
            {"id": "eval.fix_clear_imu_lock", "label": "Clear Stale IMU Lock", "kind": "primary"},
            {"id": "open_route:/imu", "label": "Open IMU Page", "kind": "secondary"},
        ],
    },
    {
        "code": "ROBOTD_STUCK_WAITING",
        "pattern": re.compile(r"ROBOTD_STUCK_WAITING|Feetech Sync Read timeout|Waiting for servo bus response", re.I),
        "pipeline": "robotd",
        "stage": "health_loop",
        "severity": "warn",
        "what_went_wrong": "robotd is stuck waiting for the servo/IMU bus after startup or handback.",
        "why_it_happened": (
            "Either robotd polled the bus before 7.4V servo power settled or after handback, or another client held /dev/tty*."
        ),
        "user_doubts": [
            "Once 7.4V servo power and USB Bus Adapter are connected, restarting robotd re-runs bus initialization in <1s.",
        ],
        "recovery_steps": [
            "Confirm 7.4V servo power and USB Bus Adapter cable, then click 'Restart robotd (Passwordless)'.",
        ],
        "actions": [
            {"id": "eval.fix_restart_robotd", "label": "Restart robotd (Passwordless)", "kind": "primary"},
            {"id": "open_route:/servos", "label": "Open Servo Calibration", "kind": "secondary"},
        ],
    },
    {
        "code": "FEETECH_SERVO_STATUS_FAULT",
        "pattern": re.compile(r"Feetech ID\s+\d+.*status error 0x[0-9a-f]+|FEETECH_SERVO_STATUS_FAULT", re.I),
        "pipeline": "servos",
        "stage": "calib_offset",
        "severity": "error",
        "what_went_wrong": "A Feetech HD-1910 servo reported a hardware status error bit (0x01 Voltage, 0x02 Angle Limit, 0x04 Overheat, 0x08 Range/Overload).",
        "why_it_happened": (
            "Commonly triggered during commissioning when a joint (e.g. ID 30 Neck Pitch) is still uncalibrated around 2048 and hits a mechanical limit."
        ),
        "user_doubts": [
            "Check that no cable is pinched and run Zero Pose (2048) calibration on #/servos before Enable Stance.",
        ],
        "recovery_steps": [
            "Open #/servos, inspect the joint's raw angle & temperature, verify free motion, and run Zero Pose Calibration.",
        ],
        "actions": [
            {"id": "open_route:/servos", "label": "Open Servo Calibration", "kind": "primary"},
        ],
    },
    {
        "code": "IMU_PROFILE_REGISTER_MISMATCH",
        "pattern": re.compile(r"unsupported Qinmo IMU status/reserved byte|IMU_PROFILE_REGISTER_MISMATCH", re.I),
        "pipeline": "imu",
        "stage": "quaternion_valid",
        "severity": "error",
        "what_went_wrong": "Selected Bus IMU Profile ('qinmo') does not match the IMU 200 board's register layout.",
        "why_it_happened": (
            "robotd is querying Qinmo registers (24..43), whereas imu_to_dxl v0.2.0 ('MD' 0x4D44) streams gyro/accel/SFLP "
            "data at Feetech Legacy registers (56..87)."
        ),
        "user_doubts": [
            "Your IMU 200 hardware is responding cleanly; only the configured IMU profile ('qinmo' vs 'legacy') disagrees.",
        ],
        "recovery_steps": [
            "Open #/imu and switch Bus IMU Profile to Auto-detect (Standard Boards) / legacy, then Save Profile & Reconnect.",
        ],
        "actions": [
            {"id": "open_route:/imu", "label": "Open IMU Page", "kind": "primary"},
        ],
    },
    {
        "code": "SERVO_STALL_OR_JAM",
        "pattern": re.compile(r"SERVO_STALL_OR_JAM|MECHANICAL_BIND_OR_STALL|Safety Stall Guard tripped|stalled during bounded", re.I),
        "pipeline": "servos",
        "stage": "calib_offset",
        "severity": "error",
        "what_went_wrong": "A servo stalled or hit a mechanical bind with high load/current; live Stall Guard triggered Auto-Relax.",
        "why_it_happened": (
            "The joint could not move toward its target due to horn interference, pinched wiring, gear bind, or uncalibrated Zero Pose hitting a mechanical stop."
        ),
        "user_doubts": [
            "Motion was halted automatically to prevent gear stripping or coil overheating.",
        ],
        "recovery_steps": [
            "Inspect the listed joint ID physically while relaxed, run 'Audit Servo Registers (Safe)' in #/eval, or open #/servos to calibrate Zero Pose.",
        ],
        "actions": [
            {"id": "eval.servo_audit", "label": "Audit Servo Registers (Safe)", "kind": "primary"},
            {"id": "open_route:/servos", "label": "Open Servo Calibration", "kind": "secondary"},
        ],
    },
    {
        "code": "OVERLOAD_OR_CURRENT_LATCH",
        "pattern": re.compile(r"OVERLOAD_OR_CURRENT_LATCH|latched reg-65 protection alarm|Unload Condition disabled", re.I),
        "pipeline": "servos",
        "stage": "calib_offset",
        "severity": "error",
        "what_went_wrong": "A servo tripped its Feetech overload/current protection latch (reg 65) or has thermal/overcurrent unload protection disabled.",
        "why_it_happened": (
            "Feetech HD-1910 servos latch torque off in reg 65 when Overload Torque (reg 36) / Protection Current (reg 28) thresholds are exceeded until rebooted."
        ),
        "user_doubts": [
            "A soft overload latch can often be cleared safely with a torque-off 0x08 reboot after checking mechanical freedom.",
        ],
        "recovery_steps": [
            "Verify the joint moves freely by hand while relaxed, then run Safe Unjam & Register Audit on #/eval.",
        ],
        "actions": [
            {"id": "eval.servo_audit", "label": "Audit Servo Registers (Safe)", "kind": "primary"},
            {"id": "open_route:/servos", "label": "Open Servo Calibration", "kind": "secondary"},
        ],
    },
    {
        "code": "DEAD_MOTOR_OR_OPEN_DRIVE",
        "pattern": re.compile(r"DEAD_MOTOR_OR_OPEN_DRIVE|open motor/H-bridge fault", re.I),
        "pipeline": "servos",
        "stage": "calib_offset",
        "severity": "error",
        "what_went_wrong": "Servo MCU responds to ping and encoder reads cleanly, but draws zero current and does not move on a bounded torque nudge.",
        "why_it_happened": (
            "Indicates an open motor winding, damaged H-bridge driver, or disconnected internal motor lead inside the servo."
        ),
        "user_doubts": [
            "Serial comms and 3-pin bus wiring to this servo are OK; the fault is inside the actuator power drive.",
        ],
        "recovery_steps": [
            "Replace or bench-service the affected servo unit after confirming it is free mechanically.",
        ],
        "actions": [
            {"id": "open_route:/servos", "label": "Open Servo Calibration", "kind": "secondary"},
        ],
    },
    {
        "code": "ANGLE_LIMIT_TRAP",
        "pattern": re.compile(r"ANGLE_LIMIT_TRAP|pinned against EEPROM angle limits|calibration offset=.*saturated", re.I),
        "pipeline": "servos",
        "stage": "calib_offset",
        "severity": "error",
        "what_went_wrong": "Servo horn is pinned against EEPROM Min/Max Angle Limits (regs 9..12) or saturated calibration offset (reg 31).",
        "why_it_happened": (
            "Horn spline offset exceeds calibrated range or narrow EEPROM angle limits block the joint from reaching HOME/Zero."
        ),
        "user_doubts": [
            "Re-seating the horn near Zero Pose (2048) or auditing regs 9..12 / 31 resolves angle-limit traps.",
        ],
        "recovery_steps": [
            "Run Passive Servo Register Audit on #/eval to inspect Min/Max Angle Limits and Calibration Offset.",
        ],
        "actions": [
            {"id": "eval.servo_audit", "label": "Audit Servo Registers (Safe)", "kind": "primary"},
            {"id": "open_route:/servos", "label": "Open Servo Calibration", "kind": "secondary"},
        ],
    },
    {
        "code": "UNCALIBRATED_JOINT_DRIFT",
        "pattern": re.compile(r"UNCALIBRATED_JOINT_DRIFT|UNSAFE_STAND_PRECONDITION|Unsafe Stand blocked|Unsafe Enable Stance blocked|uncalibrated and .* off Zero", re.I),
        "pipeline": "servos",
        "stage": "calib_offset",
        "severity": "warn",
        "what_went_wrong": "One or more servos are uncalibrated in hd1910-calibration.toml or sit far (>45 deg) from Zero Pose (2048).",
        "why_it_happened": (
            "Standing up with uncalibrated joints or large raw offsets slams uncentered servos (such as Neck Pitch, Left Knee, or Mouth) into hard stops."
        ),
        "user_doubts": [
            "Calibrate Zero Pose (2048) and commit calibration to robotd before Soft Stand or Enable Stance.",
        ],
        "recovery_steps": [
            "Open #/servos, place joints in Zero Pose, run Calibrate All (2048), and Write Calibration to robotd.",
        ],
        "actions": [
            {"id": "open_route:/servos", "label": "Open Servo Calibration", "kind": "primary"},
        ],
    },
    {
        "code": "UNLOAD_PROTECTION_WEAK",
        "pattern": re.compile(r"UNLOAD_PROTECTION_WEAK|unload=4\b|Current\+Load unload disabled", re.I),
        "pipeline": "servos",
        "stage": "calib_offset",
        "severity": "warn",
        "what_went_wrong": "One or more servos have EEPROM Unload Condition (reg 19) set to Temp-only (4) with Overload Torque maxed (255).",
        "why_it_happened": (
            "Factory/unhardened EEPROM defaults leave Current (8) and Overload (32) auto-unload disabled, so a stalled servo keeps pushing against a hard stop."
        ),
        "user_doubts": [
            "Hardening EEPROM protection to unload=44 (Temp+Current+Overload) and overload_torque=120 protects healthy servos from gearbox damage.",
        ],
        "recovery_steps": [
            "Click Harden Servo Protection (unload=44) on #/eval while torque is OFF.",
        ],
        "actions": [
            {"id": "eval.harden_servos", "label": "Harden Servo Protection (unload=44)", "kind": "primary"},
        ],
    },
]


def classify_error(text: str, *, default_pipeline: str = "flash", default_stage: str = "raw_write") -> Optional[dict[str, Any]]:
    """Map an error string or diagnostic message to a structured Eval Map failure record."""
    if not text or not str(text).strip():
        return None
    msg = str(text).strip()
    for entry in ERROR_CATALOG:
        if entry["pattern"].search(msg):
            return {
                "code": entry["code"],
                "pipeline": entry["pipeline"],
                "stage": entry["stage"],
                "severity": entry["severity"],
                "raw_message": msg,
                "what_went_wrong": entry["what_went_wrong"],
                "why_it_happened": entry["why_it_happened"],
                "user_doubts": list(entry["user_doubts"]),
                "recovery_steps": list(entry["recovery_steps"]),
                "actions": list(entry["actions"]),
            }
    return {
        "code": "UNCLASSIFIED_ERROR",
        "pipeline": default_pipeline,
        "stage": default_stage,
        "severity": "error",
        "raw_message": msg,
        "what_went_wrong": msg,
        "why_it_happened": "An operational error occurred during this pipeline stage.",
        "user_doubts": ["Export or copy the AI Error Report for full log context."],
        "recovery_steps": ["Review the raw error text and recent logs, then retry the step."],
        "actions": [{"id": "eval.copy_report", "label": "Copy AI Error Report", "kind": "secondary"}],
    }


def _safe_flash_job(job: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not job:
        return None
    clean = dict(job)
    clean["logs"] = list(clean.get("logs") or [])
    return redact(clean)


def build_eval_map(
    *,
    log=None,
    flasher=None,
    robotd=None,
    duck: Optional[dict[str, Any]] = None,
    net=None,
    updates=None,
    servo=None,
    sensors=None,
    state_dir: Optional[str] = None,
    active_route: str = "/",
    parity_root: str = "/",
) -> dict[str, Any]:
    """Build the full pstack-inspired live Eval Map across all 8 Studio pipelines."""
    recent_logs = log.recent(limit=200) if log is not None else []
    detected_errors: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()

    def add_error(err: Optional[dict[str, Any]], source: str) -> None:
        if not err:
            return
        if err["code"] == "UNCLASSIFIED_ERROR":
            key = (err["code"], err.get("raw_message", "")[:120])
        else:
            key = (err["code"], f"{err.get('pipeline', '')}.{err.get('stage', '')}")
        if key in seen_keys:
            return
        seen_keys.add(key)
        item = dict(err)
        item["source"] = source
        detected_errors.append(item)

    flash_enabled = bool(flasher is not None and flasher.is_host_allowed())
    latest_job = _safe_flash_job(flasher.latest_job()) if flasher is not None and hasattr(flasher, "latest_job") else None
    last_inspect = redact(flasher.last_inspection()) if flasher is not None and hasattr(flasher, "last_inspection") else None

    if latest_job and latest_job.get("error"):
        add_error(
            classify_error(latest_job["error"], default_pipeline="flash", default_stage=latest_job.get("phase") or "raw_write"),
            f"flash_job:{latest_job.get('job_id')}",
        )

    if last_inspect:
        if last_inspect.get("debugfs_error"):
            add_error(classify_error(last_inspect["debugfs_error"], default_pipeline="flash", default_stage="detect_disk"), "card_inspect")
        for diag in last_inspect.get("diagnosis") or []:
            if diag.get("severity") in ("error", "warn"):
                combined = f"{diag.get('title', '')} — {diag.get('detail', '')}"
                mapped = classify_error(combined, default_pipeline="boot", default_stage="armature_firstboot")
                if mapped and mapped["code"] == "UNCLASSIFIED_ERROR":
                    mapped["what_went_wrong"] = diag.get("title", combined)
                    mapped["why_it_happened"] = diag.get("detail", "")
                    mapped["recovery_steps"] = [diag["remediation"]] if diag.get("remediation") else mapped["recovery_steps"]
                    mapped["severity"] = diag.get("severity", "warn")
                add_error(mapped, "card_inspect")

    hello_val = getattr(getattr(robotd, "hello", None), "value", None) if robotd is not None else None
    health_val = getattr(getattr(robotd, "health", None), "value", None) if robotd is not None else None
    bus_val = getattr(getattr(robotd, "bus", None), "value", None) if robotd is not None else None
    is_bench_or_flasher = flash_enabled or (robotd is not None and getattr(robotd, "addr", None) == "none")

    if servo is not None and getattr(servo, "state", None) == "open":
        snap = servo.snapshot()
        volts = snap.get("avg_volts")
        if isinstance(volts, (int, float)) and volts < 6.5:
            add_error(
                classify_error(f"Bus Voltage Sag {volts:.1f} V below brownout threshold", default_pipeline="servos", default_stage="bus_port"),
                "live_servo_bus",
            )
    from .version_manifest import detect_ch343_status
    from .control_graph import build_control_graph, inspect_config_parity

    ch343_st = detect_ch343_status(servo)
    if ch343_st.get("cdc_acm_hijacked"):
        add_error(
            classify_error("CDC_ACM_HIJACKED /dev/ttyACM0 bound instead of ch343", default_pipeline="servos", default_stage="bus_port"),
            "udev_probe",
        )
    parity = inspect_config_parity(servo=servo, root=parity_root)
    for drift in parity.get("drifts") or []:
        if drift.get("kind") in ("port_drift", "device_allow_missing"):
            add_error(
                classify_error(f"SYSTEMD_BUS_PORT_DRIFT {drift.get('summary', '')}", default_pipeline="servos", default_stage="bus_port"),
                "config_parity",
            )
        elif drift.get("kind") == "stale_imu_lock":
            add_error(
                classify_error(f"STALE_IMU_LOCK {drift.get('summary', '')}", default_pipeline="imu", default_stage="mount_verified"),
                "config_parity",
            )

    bus_err = str((bus_val or {}).get("error") or (health_val or {}).get("reason") or "").strip()
    if bus_err and not (servo is not None and getattr(servo, "state", None) == "open"):
        add_error(
            classify_error(bus_err, default_pipeline="imu" if "imu" in bus_err.lower() else "servos", default_stage="bus_port"),
            "robotd_ipc",
        )

    # Find latest robotd recovery entry so earlier transient probe/handback disconnects do not linger when robotd is back up
    recent_slice = list(recent_logs[-120:])
    last_robotd_recovery_idx = -1
    if hello_val:
        for idx, e in enumerate(recent_slice):
            emsg = str(e.get("msg") or "")
            if "Connected to robotd" in emsg or "robotd is back up" in emsg or "Restored poll connection to controller" in emsg:
                last_robotd_recovery_idx = idx

    for idx in range(len(recent_slice) - 1, -1, -1):
        entry = recent_slice[idx]
        if entry.get("level") in ("error", "warn"):
            msg_txt = str(entry.get("msg") or "")
            if "Dev mode: localhost requests bypass login" in msg_txt:
                continue
            if idx < last_robotd_recovery_idx and ("Cannot connect to robotd" in msg_txt or "Connection lost" in msg_txt):
                continue
            if is_bench_or_flasher and (
                "Cannot connect to /run/padd/pad.sock" in msg_txt
                or "Failed to read configd pad.status" in msg_txt
            ):
                continue
            raw_txt = " | ".join(str(x) for x in (entry.get("msg"), entry.get("raw"), entry.get("hint")) if x)
            cat = str(entry.get("cat") or "System").lower()
            default_pipe = "robotd" if cat in ("robotd", "command", "safety") else ("servos" if cat in ("bus", "calibration") else ("imu" if cat == "imu" else "network"))
            mapped = classify_error(raw_txt, default_pipeline=default_pipe, default_stage="health_loop")
            if mapped and mapped["code"] == "UNCLASSIFIED_ERROR":
                mapped["severity"] = entry.get("level", "warn")
                if entry.get("hint"):
                    mapped["recovery_steps"] = [entry["hint"]]
            add_error(mapped, f"log:{entry.get('cat')}")

    # Determine per-stage status across all 8 pipelines
    errors_by_stage: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for err in detected_errors:
        errors_by_stage.setdefault((err["pipeline"], err["stage"]), []).append(err)

    pipelines_out = []
    failed_count = 0
    warn_count = 0
    for pipe in EVAL_PIPELINES:
        pid = pipe["id"]
        stages_out = []
        pipe_status = "idle"
        for st in pipe["stages"]:
            sid = st["id"]
            st_errs = errors_by_stage.get((pid, sid), [])
            status = "idle"
            if any(e["severity"] == "error" for e in st_errs):
                status = "failed"
            elif st_errs:
                status = "warn"
            elif pid == "flash" and latest_job:
                phase = latest_job.get("phase")
                if latest_job.get("ok"):
                    status = "ok"
                elif phase == "blocked_macos_tcc" and sid == "raw_write":
                    status = "blocked"
                elif phase == sid:
                    status = "active"
            elif pid == "robotd" and not is_bench_or_flasher:
                if sid == "socket_connect":
                    status = "ok" if hello_val else "failed"
                elif sid == "hello_handshake" and hello_val:
                    status = "ok"
                elif sid == "health_loop" and health_val:
                    status = "ok"
            elif pid == "servos" and bus_val:
                if sid == "bus_port":
                    status = "ok" if bus_val.get("ok") else "failed"

            if status in ("failed", "blocked"):
                failed_count += 1
                pipe_status = "failed"
            elif status == "warn":
                warn_count += 1
                if pipe_status not in ("failed",):
                    pipe_status = "warn"
            elif status == "ok" and pipe_status == "idle":
                pipe_status = "ok"

            stages_out.append({
                **st,
                "status": status,
                "errors": st_errs,
            })

        pipelines_out.append({
            "id": pid,
            "title": pipe["title"],
            "route": pipe["route"],
            "status": pipe_status,
            "stages": stages_out,
        })

    overall = "failed" if failed_count > 0 else ("warn" if warn_count > 0 else "ok")
    control_graph = build_control_graph(
        robotd=robotd,
        servo=servo,
        sensors=sensors,
        state_dir=state_dir,
        parity=parity,
        eval_errors=detected_errors,
    )
    act_node = next((n for n in control_graph.get("nodes") or [] if n.get("id") == "actuators"), None)
    if act_node:
        for fault in (act_node.get("metrics") or {}).get("faults") or []:
            mapped = classify_error(
                f"{fault.get('code', '')} {fault.get('summary', '')}",
                default_pipeline="servos",
                default_stage="calib_offset",
            )
            if mapped:
                mapped["what_went_wrong"] = fault.get("summary", mapped["what_went_wrong"])
                add_error(mapped, f"servo_health:#{fault.get('id')}")
        for inc in (act_node.get("metrics") or {}).get("incidents") or []:
            mapped = classify_error(
                f"{inc.get('code', '')} {inc.get('summary', '')}",
                default_pipeline="servos",
                default_stage="calib_offset",
            )
            if mapped:
                mapped["what_went_wrong"] = inc.get("summary", mapped["what_went_wrong"])
                add_error(mapped, f"servo_incident:{inc.get('at_utc', '')}")

    evidence_map = _build_actuator_evidence_map(servo=servo, state_dir=state_dir, act_node=act_node)
    if (evidence_map.get("summary") or {}).get("unprotected_unload_ids"):
        u_ids = evidence_map["summary"]["unprotected_unload_ids"]
        mapped = classify_error(
            f"UNLOAD_PROTECTION_WEAK: {len(u_ids)} servos have unload=4 ({u_ids})",
            default_pipeline="servos",
            default_stage="calib_offset",
        )
        if mapped:
            add_error(mapped, "actuator_evidence_map")

    return {
        "schema": "armature-eval-map/1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": "host_flasher" if flash_enabled else ("bench" if is_bench_or_flasher else "robot"),
        "active_route": active_route,
        "duck": redact(duck or {}),
        "summary": {
            "overall_status": overall,
            "failed_stages": failed_count,
            "warning_stages": warn_count,
            "error_count": len(detected_errors),
        },
        "pipelines": pipelines_out,
        "detected_errors": detected_errors,
        "control_graph": control_graph,
        "config_parity": parity,
        "actuator_evidence_map": evidence_map,
        "flasher": {
            "enabled": flash_enabled,
            "latest_job": latest_job,
            "last_inspection": last_inspect,
        },
    }


def _load_calib_backups(state_dir: Optional[str], limit: int = 8) -> list[dict[str, Any]]:
    if not state_dir:
        return []
    calib_dir = os.path.join(state_dir, "servo-calib")
    if not os.path.isdir(calib_dir):
        return []
    files = sorted(f for f in os.listdir(calib_dir) if f.startswith("eeprom-") and f.endswith(".json"))
    out: list[dict[str, Any]] = []
    for fn in files[-limit:]:
        try:
            with open(os.path.join(calib_dir, fn), encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                data["file"] = fn
                out.append(data)
        except (OSError, ValueError):
            continue
    return out


def _build_actuator_evidence_map(*, servo=None, state_dir: Optional[str] = None, act_node: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    from .control_graph import build_control_graph
    from .servo_safety import build_evidence_map

    if act_node is None:
        cg = build_control_graph(servo=servo, state_dir=state_dir)
        act_node = next((n for n in (cg.get("nodes") or []) if n.get("id") == "actuators"), None)

    sv_snap = servo.snapshot() if servo is not None else {}
    rows = list((sv_snap or {}).get("rows") or [])
    incidents = list((sv_snap or {}).get("last_incidents") or [])
    errors_by_id = dict((sv_snap or {}).get("errors_by_id") or {})
    cal_map = {
        int(s["id"]): bool(s["calibrated"])
        for s in ((act_node or {}).get("metrics") or {}).get("servos") or []
        if isinstance(s, dict) and s.get("id") is not None and s.get("calibrated") is not None
    }
    backups = _load_calib_backups(state_dir)
    return build_evidence_map(
        rows,
        cal_map=cal_map,
        calib_backups=backups,
        incidents=incidents,
        errors_by_id=errors_by_id,
    )


def build_agent_report(eval_map: dict[str, Any], *, recent_logs: Optional[list[dict[str, Any]]] = None, fmt: str = "json") -> Any:
    """Format an AI/Antigravity/browser-use ready error report from the Eval Map."""
    clean_logs = redact(list(recent_logs or [])[-40:])
    payload = {
        "schema": "armature-agent-report/1",
        "generated_at": eval_map.get("generated_at"),
        "mode": eval_map.get("mode"),
        "summary": eval_map.get("summary"),
        "detected_errors": eval_map.get("detected_errors", []),
        "control_graph": eval_map.get("control_graph", {}),
        "config_parity": eval_map.get("config_parity", {}),
        "actuator_evidence_map": eval_map.get("actuator_evidence_map", {}),
        "flasher": eval_map.get("flasher", {}),
        "recent_logs": clean_logs,
    }
    if fmt != "markdown":
        return payload

    lines = [
        "# Armature Studio Eval Map & Error Report",
        f"- **Mode**: `{payload['mode']}`",
        f"- **Generated**: `{payload['generated_at']}`",
        f"- **Overall Status**: `{payload['summary']['overall_status']}` "
        f"(failed stages: {payload['summary']['failed_stages']}, warnings: {payload['summary']['warning_stages']})",
        "",
    ]
    cgraph = payload.get("control_graph") or {}
    if cgraph.get("nodes"):
        lines.append("## Control System Map")
        for node in cgraph["nodes"]:
            lines.append(f"- **{node['title']}** (`{node['status']}`): {node['summary']}")
        lines.append("")
    errs = payload["detected_errors"]
    if not errs:
        lines.append("No active errors or warnings detected across the 8 Studio pipelines.")
    else:
        lines.append("## Detected Errors & Root Cause")
        for idx, err in enumerate(errs, 1):
            lines.append(f"### {idx}. [{err['severity'].upper()}] `{err['code']}` (`{err['pipeline']}.{err['stage']}`)")
            lines.append(f"- **What went wrong**: {err['what_went_wrong']}")
            lines.append(f"- **Why it happened**: {err['why_it_happened']}")
            if err.get("raw_message"):
                lines.append(f"- **Raw error**: `{err['raw_message']}`")
            if err.get("recovery_steps"):
                lines.append("- **Recovery steps**:")
                for step in err["recovery_steps"]:
                    lines.append(f"  1. {step}")
            lines.append("")
    job = (payload.get("flasher") or {}).get("latest_job")
    if job:
        lines.append("## Latest Flash Job")
        lines.append(f"- **Job ID**: `{job.get('job_id')}` · **Phase**: `{job.get('phase')}` · **Disk**: `{job.get('device')}`")
        if job.get("logs"):
            lines.append("```text")
            lines.extend(job["logs"][-15:])
            lines.append("```")
    return "\n".join(lines)
