#!/bin/sh
# Run on Linux/WSL as root: copy base image, mount p1, apply customizations, shrink filesystem, compress .img.xz.
set -eu
LC_ALL=C
export LC_ALL

STEP=init
ERROR_PRINTED=0
LOOP=
PART=
MNT=
MOUNTED=0
WORK_IMG=
OUT=

usage() {
    echo "Usage: sudo sh build-image.sh BASE_IMG PAYLOAD_TGZ STUDIO_DIR OUT_DIR" >&2
    echo "       sh build-image.sh --selftest   (no root required; tests GPT/MBR partition rewriting)" >&2
}

fail() {
    ERROR_PRINTED=1
    echo "Error at step [$STEP]: $1" >&2
    if [ "$#" -ge 2 ]; then
        echo "Action: $2" >&2
    fi
    exit 1
}

cleanup() {
    rc=$?
    trap '' 0
    if [ "$MOUNTED" -eq 1 ] && [ -n "$MNT" ]; then
        umount "$MNT" 2>/dev/null || echo "Warning: umount $MNT failed; inspect manually." >&2
    fi
    if [ -n "$LOOP" ]; then
        losetup -d "$LOOP" 2>/dev/null || echo "Warning: losetup -d $LOOP failed; inspect manually." >&2
    fi
    if [ -n "$MNT" ] && [ -d "$MNT" ]; then
        rmdir "$MNT" 2>/dev/null || true
    fi
    if [ "$rc" -ne 0 ] && [ "$ERROR_PRINTED" -eq 0 ]; then
        echo "Error: build-image exited unexpectedly during [$STEP] (code $rc)." >&2
        echo "Action: inspect output above; work.img preserved at ${WORK_IMG:-OUT_DIR}." >&2
    fi
    if [ "$rc" -ne 0 ] && [ -n "$WORK_IMG" ]; then
        echo "Failure artifact kept at: $WORK_IMG" >&2
    fi
    exit "$rc"
}
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
trap cleanup 0

find_python() {
    for c in python3 python3.13 python3.12 python3.11 python; do
        if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import tomllib' >/dev/null 2>&1; then
            printf '%s' "$c"
            return 0
        fi
    done
    return 1
}

run_e2fsck() {
    set +e
    e2fsck -f -y "$@"
    rc=$?
    set -e
    case "$rc" in
        0|1) return 0 ;;
    esac
    return "$rc"
}

# Rewrite p1 size field from sfdisk -d output (GPT and MBR).
new_p1_line() {
    dump=$1
    size=$2
    printf '%s\n' "$dump" | awk -v size="$size" '
        !done && index($0, "start=") > 0 && $0 ~ /^[^:]+1[ \t]*:/ {
            line = $0
            if (!sub(/size=[ \t]*[0-9]+/, "size=" size, line)) exit 1
            print line
            done = 1
            exit
        }
        END {
            if (!done) exit 1
        }
    '
}

selftest_partition() {
    gpt='label: gpt
label-id: 34D3C17E-5271-473F-ACB6-7F5D55B3BB28
device: /tmp/work.img
unit: sectors
first-lba: 2048
last-lba: 768511
sector-size: 512

/tmp/work.img1 : start=2048, size=766464, type=0FC63DAF-8483-4772-8E79-3D69D8477DE4, uuid=34D3C17E-5271-473F-ACB6-7F5D55B3BB28, name="rootfs"'
    gpt_want='/tmp/work.img1 : start=2048, size=100000, type=0FC63DAF-8483-4772-8E79-3D69D8477DE4, uuid=34D3C17E-5271-473F-ACB6-7F5D55B3BB28, name="rootfs"'
    gpt_got=$(new_p1_line "$gpt" 100000) || {
        echo "Partition selftest failed: could not parse GPT p1" >&2
        exit 1
    }
    if [ "$gpt_got" != "$gpt_want" ]; then
        echo "Partition selftest failed: GPT rewrite mismatch" >&2
        echo "  Expected: $gpt_want" >&2
        echo "  Actual:   $gpt_got" >&2
        exit 1
    fi

    mbr='label: dos
label-id: 0x12345678
device: /tmp/work.img
unit: sectors
sector-size: 512

/tmp/work.img1 : start=2048, size=766464, type=83, bootable'
    mbr_want='/tmp/work.img1 : start=2048, size=100000, type=83, bootable'
    mbr_got=$(new_p1_line "$mbr" 100000) || {
        echo "Partition selftest failed: could not parse MBR p1" >&2
        exit 1
    }
    if [ "$mbr_got" != "$mbr_want" ]; then
        echo "Partition selftest failed: MBR rewrite mismatch" >&2
        echo "  Expected: $mbr_want" >&2
        echo "  Actual:   $mbr_got" >&2
        exit 1
    fi
    echo "Partition selftest PASSED (GPT / MBR)."
}

if [ "${1:-}" = "--selftest" ]; then
    selftest_partition
    exit 0
fi

[ "$#" -eq 4 ] || { usage; exit 2; }
[ "$(id -u)" -eq 0 ] || fail "Root privileges required" "Run: sudo sh build-image.sh ..."

BASE_ARG=$1
PAYLOAD_ARG=$2
STUDIO_ARG=$3
OUT_ARG=$4

STEP="Check tools and host environment"
echo "==> [1/7] Checking tools and environment"
MISSING=
for tool in cp losetup mount umount e2fsck resize2fs truncate xz sha256sum dumpe2fs sync awk sed date mkdir rm rmdir dirname basename id grep openssl; do
    command -v "$tool" >/dev/null 2>&1 || MISSING="$MISSING $tool"
done
if ! command -v sfdisk >/dev/null 2>&1; then
    MISSING="$MISSING sfdisk"
elif ! sfdisk --help 2>&1 | grep -q -- '--relocate'; then
    MISSING="$MISSING sfdisk(--relocate requires util-linux 2.33+)"
fi
[ -z "$MISSING" ] || fail "Missing required tools: $MISSING" "Install fdisk e2fsprogs xz-utils openssl."
PYTHON=$(find_python) || fail "No Python 3.11+ interpreter with tomllib found" "Install Python >= 3.11 or adjust PATH."
echo "    python: $PYTHON"

[ -f "$BASE_ARG" ] || fail "Base image not found: $BASE_ARG" "Check path to base image."
[ -f "$PAYLOAD_ARG" ] || fail "Payload tarball not found: $PAYLOAD_ARG" "Run capture-payload.sh first."
[ -d "$STUDIO_ARG" ] || fail "STUDIO_DIR not found: $STUDIO_ARG" "Point to software/studio."
[ -d "$OUT_ARG" ] || mkdir -p "$OUT_ARG" || fail "Failed creating OUT_DIR: $OUT_ARG" "Choose a writable output path."
BASE_IMG=$(cd "$(dirname "$BASE_ARG")" && pwd -P)/$(basename "$BASE_ARG")
PAYLOAD=$(cd "$(dirname "$PAYLOAD_ARG")" && pwd -P)/$(basename "$PAYLOAD_ARG")
STUDIO=$(cd "$STUDIO_ARG" && pwd -P)
OUT=$(cd "$OUT_ARG" && pwd -P)
HERE=$(cd "$(dirname "$0")" && pwd -P)
APPLY=$HERE/apply-rootfs.sh
OVERLAY=$HERE/overlay
WORK_IMG=$OUT/work.img

if [ -z "${IMAGE_VERSION:-}" ]; then
    if command -v git >/dev/null 2>&1 && IMAGE_VERSION=$(git -C "$HERE" rev-parse --short HEAD 2>/dev/null); then
        if [ -n "$(git -C "$HERE" status --porcelain -- . 2>/dev/null)" ]; then
            IMAGE_VERSION="$IMAGE_VERSION-dirty"
        fi
    else
        IMAGE_VERSION=unknown
    fi
fi
BASE_IMG_NAME=$(basename "$BASE_IMG")
BASE_IMG_SHA256=$(sha256sum "$BASE_IMG" | awk '{print $1}') || fail "Failed hashing base image: $BASE_IMG" "Check file permissions."
PAYLOAD_SHA256=$(sha256sum "$PAYLOAD" | awk '{print $1}') || fail "Failed hashing payload: $PAYLOAD" "Check file permissions."
export IMAGE_VERSION BASE_IMG_NAME BASE_IMG_SHA256 PAYLOAD_SHA256
echo "    Image script version: $IMAGE_VERSION"

case "$OUT" in
    /mnt|/mnt/*)
        fail "OUT_DIR cannot reside under /mnt: $OUT" "Use a native Linux filesystem (e.g. ~/microduck-out)."
        ;;
esac

if [ "$BASE_IMG" = "$WORK_IMG" ]; then
    fail "BASE_IMG matches OUT_DIR/work.img: $BASE_IMG" "Use a distinct OUT_DIR so the base image is not overwritten."
fi
[ -f "$APPLY" ] || fail "Missing apply-rootfs.sh: $APPLY" "Keep build-image.sh alongside apply-rootfs.sh."
[ -d "$OVERLAY" ] || fail "Missing overlay directory: $OVERLAY" "Verify software/image/overlay exists."

if [ -n "${STUDIO_VERSION:-}" ]; then
    :
elif command -v git >/dev/null 2>&1 && git -C "$STUDIO" rev-parse --short HEAD >/dev/null 2>&1; then
    STUDIO_VERSION=$(git -C "$STUDIO" rev-parse --short HEAD)
    if [ -n "$(git -C "$STUDIO" status --porcelain -- . 2>/dev/null)" ]; then
        STUDIO_VERSION="$STUDIO_VERSION-dirty"
    fi
else
    STUDIO_VERSION=unknown
fi
export STUDIO_VERSION
echo "    Studio version: $STUDIO_VERSION"

STEP="Copy base image and attach loop device"
echo "==> [2/7] Copying base image and mounting p1"
if [ -e "$WORK_IMG" ]; then
    echo "    Removing previous $WORK_IMG"
    rm -f "$WORK_IMG" || fail "Failed removing stale work.img" "Remove manually and retry."
fi
if ! cp --reflink=auto --sparse=always "$BASE_IMG" "$WORK_IMG" 2>/dev/null; then
    cp "$BASE_IMG" "$WORK_IMG"
fi
LOOP=$(losetup -f --show -P "$WORK_IMG") || fail "losetup failed" "Verify loop device support and root permissions."
PART=$LOOP"p1"
if command -v udevadm >/dev/null 2>&1; then
    udevadm settle >/dev/null 2>&1 || true
fi
tries=0
while [ ! -b "$PART" ] && [ "$tries" -lt 50 ]; do
    sleep 0.1
    tries=$((tries + 1))
done
[ -b "$PART" ] || fail "Partition device $PART did not appear within 5s" "Ensure base image has p1 ext4 rootfs."
echo "    $WORK_IMG -> $LOOP, p1 = $PART"

set +e
e2fsck -f -n "$PART"
RC=$?
set -e
[ "$RC" -eq 0 ] || fail "Base image p1 filesystem check failed (e2fsck -fn exit $RC)" "Upgrade e2fsprogs or replace base image."

MNT=$(mktemp -d "${TMPDIR:-/tmp}/microduck-mnt.XXXXXX") || fail "Failed creating mountpoint" "Check /tmp permissions."
mount -o rw "$PART" "$MNT" || fail "Mount failed: $PART -> $MNT" "Check loop device health."
MOUNTED=1
[ -d "$MNT/etc" ] || fail "p1 missing etc/" "Wrong partition or invalid base image."
echo "    Mounted p1 at $MNT"

STEP="Apply payload, Studio, overlay, and sanitization"
echo "==> [3/7] Applying payload, Studio, overlay, and cleanup"
sh "$APPLY" "$MNT" "$PAYLOAD" "$STUDIO" "$OVERLAY" || fail "apply-rootfs.sh failed" "Fix reported error; work.img preserved."
[ -f "$MNT/usr/share/doc/microduck/IMAGE_MANIFEST.txt" ] || fail "apply-rootfs.sh did not write IMAGE_MANIFEST.txt" "Check permissions."
cp -f "$MNT/usr/share/doc/microduck/IMAGE_MANIFEST.txt" "$OUT/IMAGE_MANIFEST.txt" || fail "Failed copying manifest to OUT_DIR" "Check OUT_DIR permissions."
echo "    Copied manifest to $OUT/IMAGE_MANIFEST.txt"
for doc in LICENSE_OPEN_SOURCE.txt THIRD_PARTY.txt MODEL_NOTES.txt; do
    cp -f "$MNT/usr/share/doc/microduck/$doc" "$OUT/$doc" || fail "Failed copying $doc to OUT_DIR" "Check OUT_DIR permissions."
done
echo "    Copied licenses and model notes to $OUT"

STEP="Unmount, discard free blocks, and shrink filesystem"
echo "==> [4/7] Unmounting and shrinking ext4 filesystem"
sync
umount "$MNT" || fail "umount failed" "Ensure no processes reference the mountpoint."
MOUNTED=0
rmdir "$MNT" 2>/dev/null || true
MNT=
run_e2fsck -E discard "$PART" || fail "e2fsck -fy -E discard failed" "work.img preserved for inspection."
resize2fs -M "$PART" || fail "resize2fs -M failed" "Verify ext4 rootfs; work.img preserved."
BLOCKS=$(dumpe2fs -h "$PART" 2>/dev/null | awk -F: '/^Block count:/ {gsub(/[ \t]/,"",$2); print $2; exit}')
BSIZE=$(dumpe2fs -h "$PART" 2>/dev/null | awk -F: '/^Block size:/ {gsub(/[ \t]/,"",$2); print $2; exit}')
[ -n "$BLOCKS" ] && [ -n "$BSIZE" ] || fail "Failed reading ext4 block geometry" "Check $PART with dumpe2fs."
FS_BYTES=$((BLOCKS * BSIZE))
echo "    Minimized filesystem size: $FS_BYTES bytes"

STEP="Evaluate partition shrink"
echo "==> [5/7] Checking partition shrink target"
DUMP=$(sfdisk -d "$WORK_IMG") || fail "sfdisk -d failed" "Inspect partition table on work.img."
LABEL=$(printf '%s\n' "$DUMP" | awk -F': ' '$1 == "label" { print $2; exit }')
P1_LINE=$(printf '%s\n' "$DUMP" | awk 'index($0, "start=") > 0 && $0 ~ /^[^:]+1[ \t]*:/ { print; exit }')
[ -n "$P1_LINE" ] || fail "Failed locating p1 entry in sfdisk dump" "Inspect sfdisk -d output."
START=$(printf '%s\n' "$P1_LINE" | sed -n 's/.*start=[[:space:]]*\([0-9][0-9]*\).*/\1/p')
ORIG_SECTORS=$(printf '%s\n' "$P1_LINE" | sed -n 's/.*size=[[:space:]]*\([0-9][0-9]*\).*/\1/p')
[ -n "$START" ] && [ -n "$ORIG_SECTORS" ] || fail "Failed parsing p1 start/size" "Inspect sfdisk -d output."
ORIG_PART_BYTES=$((ORIG_SECTORS * 512))

MARGIN=$((256 * 1024 * 1024))
ALIGN=$((1024 * 1024))
WANT=$((FS_BYTES + MARGIN))
WANT=$(( (WANT + ALIGN - 1) / ALIGN * ALIGN ))

if [ "$WANT" -ge "$ORIG_PART_BYTES" ]; then
    echo "    Target size ($WANT bytes) >= original p1 ($ORIG_PART_BYTES bytes); keeping partition size"
    resize2fs "$PART" || fail "Failed growing filesystem back to full partition" "Inspect work.img."
else
    SECTORS=$((WANT / 512))
    END=$((START + SECTORS - 1))
    NEW_LINE=$(new_p1_line "$DUMP" "$SECTORS") || fail "Failed constructing new p1 line" "Inspect sfdisk -d output."
    echo "    Old p1: start=$START size=$ORIG_SECTORS sectors ($ORIG_PART_BYTES bytes)"
    echo "    New p1: start=$START size=$SECTORS sectors ($WANT bytes)"

    losetup -d "$LOOP" || fail "Failed detaching $LOOP" "Run losetup -d manually."
    LOOP=
    PART=
    printf '%s\n' "$NEW_LINE" | sfdisk --wipe-partitions never --no-reread -N 1 "$WORK_IMG" \
        || fail "sfdisk update failed" "Inspect partition table on work.img."
    IMAGE_BYTES=$(( (END + 1) * 512 + ALIGN ))
    truncate -s "$IMAGE_BYTES" "$WORK_IMG" || fail "truncate failed" "Check disk space and permissions."
    if [ "$LABEL" = "gpt" ]; then
        sfdisk --relocate gpt-bak-std "$WORK_IMG" || fail "sfdisk --relocate failed" "Inspect GPT backup header."
        sfdisk --verify "$WORK_IMG" || fail "sfdisk --verify failed" "Inspect GPT integrity."
    fi
    echo "    Truncated image to $IMAGE_BYTES bytes"

    LOOP=$(losetup -f --show -P "$WORK_IMG") || fail "Failed re-attaching loop device" "Check loop devices."
    PART=$LOOP"p1"
    if command -v udevadm >/dev/null 2>&1; then
        udevadm settle >/dev/null 2>&1 || true
    fi
    tries=0
    while [ ! -b "$PART" ] && [ "$tries" -lt 50 ]; do
        sleep 0.1
        tries=$((tries + 1))
    done
    [ -b "$PART" ] || fail "Partition $PART missing after re-attach" "Inspect partition table."
    resize2fs "$PART" || fail "Failed resizing ext4 to partition bounds" "Inspect work.img."
    run_e2fsck -E discard "$PART" || fail "Post-shrink e2fsck failed" "Inspect work.img."
fi

STEP="Compress image and write SHA-256 checksum"
echo "==> [6/7] Compressing image and writing checksums"
if [ -n "$LOOP" ]; then
    losetup -d "$LOOP" || fail "Failed detaching $LOOP" "Run losetup -d manually."
    LOOP=
fi
DATE=$(date +%Y%m%d)
case "${IMAGE_TAG:-}" in
    ''|*[!0-9a-z]*) [ -z "${IMAGE_TAG:-}" ] || fail "IMAGE_TAG must be alphanumeric lowercase: $IMAGE_TAG" "Example: 20261104b." ;;
esac
XZ_NAME=microduck-replica-${IMAGE_TAG:-$DATE}.img.xz
xz -T0 -6 -c "$WORK_IMG" > "$OUT/$XZ_NAME" || fail "xz compression failed" "Check OUT_DIR disk space."
(
    cd "$OUT"
    sha256sum "$XZ_NAME" > "$XZ_NAME.sha256"
) || fail "Failed writing sha256 checksum file" "Check OUT_DIR permissions."

STEP="Done"
echo "==> [7/7] Done"
echo "    Image:    $OUT/$XZ_NAME"
echo "    Checksum: $OUT/$XZ_NAME.sha256"
echo "    Manifest: $OUT/IMAGE_MANIFEST.txt"
echo "    work.img preserved at $WORK_IMG (delete manually once verified)."
