#!/bin/sh
# in WSL / Linux Liyi root Run: copy basemap and mount p1, Apply changes, shrink, compress.
set -eu
LC_ALL=C
export LC_ALL

STEP=Initialization
ERROR_PRINTED=0
LOOP=
PART=
MNT=
MOUNTED=0
WORK_IMG=
OUT=

usage() {
    echo "Usage: sudo sh build-image.sh BASE_IMG PAYLOAD_TGZ STUDIO_DIR OUT_DIR" >&2
    echo "      sh build-image.sh --selftest   (Not required root, Only test partition row rewriting)" >&2
}

fail() {
    ERROR_PRINTED=1
    echo "Error: stuck in‘$STEP’: $1" >&2
    if [ "$#" -ge 2 ]; then
        echo "What to do: $2" >&2
    fi
    exit 1
}

cleanup() {
    rc=$?
    trap '' 0
    if [ "$MOUNTED" -eq 1 ] && [ -n "$MNT" ]; then
        umount "$MNT" 2>/dev/null || echo "Warning: umount $MNT Failed, please check manually." >&2
    fi
    if [ -n "$LOOP" ]; then
        losetup -d "$LOOP" 2>/dev/null || echo "Warning: losetup -d $LOOP Failed, please check manually." >&2
    fi
    if [ -n "$MNT" ] && [ -d "$MNT" ]; then
        rmdir "$MNT" 2>/dev/null || true
    fi
    if [ "$rc" -ne 0 ] && [ "$ERROR_PRINTED" -eq 0 ]; then
        echo "Error: Script in‘$STEP’This step stopped unexpectedly (exit code $rc)." >&2
        echo "What to do: See the error reported by the above command..work.img Keep in ${WORK_IMG:-OUT_DIR}, Convenient for inspection." >&2
    fi
    if [ "$rc" -ne 0 ] && [ -n "$WORK_IMG" ]; then
        echo "Failure scene: $WORK_IMG(Not deleted)" >&2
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

# sfdisk -d The output of → Rewrite p1 size The line of.GPT / MBR General.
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
        echo "Partition self-test failed: GPT The sample was not parsed p1" >&2
        exit 1
    }
    if [ "$gpt_got" != "$gpt_want" ]; then
        echo "Partition self-test failed: GPT Wrong rewriting result" >&2
        echo "  Expectation: $gpt_want" >&2
        echo "  Actual: $gpt_got" >&2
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
        echo "Partition self-test failed: MBR The sample was not parsed p1" >&2
        exit 1
    }
    if [ "$mbr_got" != "$mbr_want" ]; then
        echo "Partition self-test failed: MBR Wrong rewriting result" >&2
        echo "  Expectation: $mbr_want" >&2
        echo "  Actual: $mbr_got" >&2
        exit 1
    fi
    echo "Partition row rewrite self-test passed(GPT / MBR)."
}

if [ "${1:-}" = "--selftest" ]; then
    selftest_partition
    exit 0
fi

[ "$#" -eq 4 ] || { usage; exit 2; }
[ "$(id -u)" -eq 0 ] || fail "Required root" "Please use: sudo sh build-image.sh ..."

BASE_ARG=$1
PAYLOAD_ARG=$2
STUDIO_ARG=$3
OUT_ARG=$4

STEP="Check tools and environment"
echo "==> [1/7] Check tools and environment"
MISSING=
for tool in cp losetup mount umount e2fsck resize2fs truncate xz sha256sum dumpe2fs sync awk sed date mkdir rm rmdir dirname basename id grep openssl; do
    command -v "$tool" >/dev/null 2>&1 || MISSING="$MISSING $tool"
done
if ! command -v sfdisk >/dev/null 2>&1; then
    MISSING="$MISSING sfdisk"
elif ! sfdisk --help 2>&1 | grep -q -- '--relocate'; then
    MISSING="$MISSING sfdisk(--relocate Required util-linux 2.33+)"
fi
    [ -z "$MISSING" ] || fail "These commands are missing: $MISSING" "Running: apt install fdisk e2fsprogs xz-utils openssl"
PYTHON=$(find_python) || fail "Band not found tomllib of python3(Required 3.11+)" "Install on build machine python3.11 or setting PATH Retry later."
echo "    python: $PYTHON"

[ -f "$BASE_ARG" ] || fail "Basemap does not exist: $BASE_ARG" "Check R1 Mirror path."
[ -f "$PAYLOAD_ARG" ] || fail "payload does not exist: $PAYLOAD_ARG" "Run on duck number two first capture-payload.sh."
[ -d "$STUDIO_ARG" ] || fail "STUDIO_DIR does not exist: $STUDIO_ARG" "Point to software/studio."
[ -d "$OUT_ARG" ] || mkdir -p "$OUT_ARG" || fail "Unable to create OUT_DIR: $OUT_ARG" "Change to a writable directory."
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
        IMAGE_VERSION=Unknown
    fi
fi
BASE_IMG_NAME=$(basename "$BASE_IMG")
BASE_IMG_SHA256=$(sha256sum "$BASE_IMG" | awk '{print $1}') || fail "Unable to calculate basemap sha256: $BASE_IMG" "Check file permissions and disk."
PAYLOAD_SHA256=$(sha256sum "$PAYLOAD" | awk '{print $1}') || fail "Unable to calculate payload sha256: $PAYLOAD" "Check file permissions and disk."
export IMAGE_VERSION BASE_IMG_NAME BASE_IMG_SHA256 PAYLOAD_SHA256
echo "    Mirror script version: $IMAGE_VERSION"

case "$OUT" in
    /mnt|/mnt/*)
        fail "OUT_DIR cannot be placed /mnt Down: $OUT" "WSL of Windows On the plate loop Very slow and incorrect permissions; change to ~/microduck-out."
        ;;
esac

if [ "$BASE_IMG" = "$WORK_IMG" ]; then
    fail "BASE_IMG That’s it OUT_DIR/work.img: $BASE_IMG" "The base image will be overwritten; replace it with another one. OUT_DIR(Example ~/microduck-out)."
fi
[ -f "$APPLY" ] || fail "Missing apply-rootfs.sh: $APPLY" "Confirm build-image.sh In the same directory as it."
[ -d "$OVERLAY" ] || fail "Missing overlay Directory: $OVERLAY" "Confirm in the warehouse software/image/overlay Complete."

if [ -n "${STUDIO_VERSION:-}" ]; then
    :
elif command -v git >/dev/null 2>&1 && git -C "$STUDIO" rev-parse --short HEAD >/dev/null 2>&1; then
    STUDIO_VERSION=$(git -C "$STUDIO" rev-parse --short HEAD)
    if [ -n "$(git -C "$STUDIO" status --porcelain -- . 2>/dev/null)" ]; then
        STUDIO_VERSION="$STUDIO_VERSION-dirty"
    fi
else
    STUDIO_VERSION=Unknown
fi
export STUDIO_VERSION
echo "    Studio version: $STUDIO_VERSION"

STEP="Copy the basemap and mount it p1"
echo "==> [2/7] Copy the basemap and mount it p1"
if [ -e "$WORK_IMG" ]; then
    echo "    Delete the last one left $WORK_IMG"
    rm -f "$WORK_IMG" || fail "Unable to delete old work.img" "Manually delete and try again."
fi
if ! cp --reflink=auto --sparse=always "$BASE_IMG" "$WORK_IMG" 2>/dev/null; then
    cp "$BASE_IMG" "$WORK_IMG"
fi
LOOP=$(losetup -f --show -P "$WORK_IMG") || fail "losetup Failed" "Confirm WSL Mounted loop Equipment and given root Permissions."
PART=$LOOP"p1"
if command -v udevadm >/dev/null 2>&1; then
    udevadm settle >/dev/null 2>&1 || true
fi
tries=0
while [ ! -b "$PART" ] && [ "$tries" -lt 50 ]; do
    sleep 0.1
    tries=$((tries + 1))
done
[ -b "$PART" ] || fail "losetup -P After 5 No partition appears within seconds: $PART" "Confirm that the base map is p1 for rootfs Single partition of ext4 Mirror; or manual losetup -P Check."
echo "    $WORK_IMG -> $LOOP, p1 = $PART"

set +e
e2fsck -f -n "$PART"
RC=$?
set -e
[ "$RC" -eq 0 ] || fail "Base map p1 File system check failed(e2fsck -fn exit code $RC)" "e2fsprogs If it is too old and cannot recognize the characteristics, it will be reported here; upgrade e2fsprogs Or change the base map."

MNT=$(mktemp -d "${TMPDIR:-/tmp}/microduck-mnt.XXXXXX") || fail "Unable to create mount point" "Check /tmp and permissions."
mount -o rw "$PART" "$MNT" || fail "Mount failed: $PART -> $MNT" "Confirm that the image is not mounted read-only, loop Device available."
MOUNTED=1
[ -d "$MNT/etc" ] || fail "p1 None etc/" "Wrong partition or incorrect basemap."
echo "    p1 Already hung $MNT"

STEP="Application payload, Studio, overlay and cleanup"
echo "==> [3/7] Application payload, Studio, overlay and cleanup"
sh "$APPLY" "$MNT" "$PAYLOAD" "$STUDIO" "$OVERLAY" || fail "apply-rootfs.sh Failed" "Repair according to the steps output above; work.img Reserved."
[ -f "$MNT/usr/share/doc/microduck/Image list.txt" ] || fail "apply-rootfs.sh No image manifest generated" "Check /usr/share/doc/microduck Permissions."
cp -f "$MNT/usr/share/doc/microduck/Image list.txt" "$OUT/Image list.txt" || fail "Copy the image list to OUT_DIR Failed" "Check OUT_DIR Permissions."
echo "    The image list has been copied to $OUT/Image list.txt"
for doc in open-source-licenses.txt third-party.txt model-notes.txt; do
    cp -f "$MNT/usr/share/doc/microduck/$doc" "$OUT/$doc" || fail "Copy $doc Arrive OUT_DIR Failed" "Check OUT_DIR Permissions."
done
echo "    License and model description have been copied $OUT"

STEP="Unmount, clear free blocks and shrink the file system to minimum size"
echo "==> [4/7] Unmount, clear free blocks and shrink the file system to minimum size"
sync
umount "$MNT" || fail "umount Failed" "Confirm that no process occupies the mount point."
MOUNTED=0
rmdir "$MNT" 2>/dev/null || true
MNT=
run_e2fsck -E discard "$PART" || fail "e2fsck -fy -E discard Failed" "work.img Reserved, first repair the file system or change the base map."
resize2fs -M "$PART" || fail "resize2fs -M Failed" "Confirm rootfs Yes ext4; work.img Reserved."
BLOCKS=$(dumpe2fs -h "$PART" 2>/dev/null | awk -F: '/^Block count:/ {gsub(/[ \t]/,"",$2); print $2; exit}')
BSIZE=$(dumpe2fs -h "$PART" 2>/dev/null | awk -F: '/^Block size:/ {gsub(/[ \t]/,"",$2); print $2; exit}')
[ -n "$BLOCKS" ] && [ -n "$BSIZE" ] || fail "Unable to read ext4 Size" "use dumpe2fs Manual inspection $PART."
FS_BYTES=$((BLOCKS * BSIZE))
echo "    Minimum file system size: $FS_BYTES Byte"

STEP="Decide whether to shrink the partition"
echo "==> [5/7] Decide whether to shrink the partition"
DUMP=$(sfdisk -d "$WORK_IMG") || fail "sfdisk -d Failed" "work.img Reserved; manually check partition table."
LABEL=$(printf '%s\n' "$DUMP" | awk -F': ' '$1 == "label" { print $2; exit }')
P1_LINE=$(printf '%s\n' "$DUMP" | awk 'index($0, "start=") > 0 && $0 ~ /^[^:]+1[ \t]*:/ { print; exit }')
[ -n "$P1_LINE" ] || fail "Unable to parse p1 Partition row" "use sfdisk -d work.img Manual inspection."
START=$(printf '%s\n' "$P1_LINE" | sed -n 's/.*start=[[:space:]]*\([0-9][0-9]*\).*/\1/p')
ORIG_SECTORS=$(printf '%s\n' "$P1_LINE" | sed -n 's/.*size=[[:space:]]*\([0-9][0-9]*\).*/\1/p')
[ -n "$START" ] && [ -n "$ORIG_SECTORS" ] || fail "Unable to parse p1 of start/size" "use sfdisk -d work.img Manual inspection."
ORIG_PART_BYTES=$((ORIG_SECTORS * 512))

MARGIN=$((256 * 1024 * 1024))
ALIGN=$((1024 * 1024))
WANT=$((FS_BYTES + MARGIN))
WANT=$(( (WANT + ALIGN - 1) / ALIGN * ALIGN ))

if [ "$WANT" -ge "$ORIG_PART_BYTES" ]; then
    echo "    Minimal file system + 256 MB = $WANT Bytes, not less than the original p1 of $ORIG_PART_BYTES Byte"
    echo "    Do not shrink the partition, rely on clearing + xz Press small"
    resize2fs "$PART" || fail "Failed to restore file system to original partition size" "work.img Reserved; manual inspection."
else
    SECTORS=$((WANT / 512))
    END=$((START + SECTORS - 1))
    NEW_LINE=$(new_p1_line "$DUMP" "$SECTORS") || fail "Unable to generate new p1 Partition row" "use sfdisk -d work.img Manual inspection."
    echo "    original p1: start=$START size=$ORIG_SECTORS sectors($ORIG_PART_BYTES Byte)"
    echo "    new p1: start=$START size=$SECTORS sectors($WANT Byte)"

    losetup -d "$LOOP" || fail "Unable detach $LOOP" "Handmade losetup -d Retry later."
    LOOP=
    PART=
    printf '%s\n' "$NEW_LINE" | sfdisk --wipe-partitions never --no-reread -N 1 "$WORK_IMG" \
        || fail "sfdisk Modification p1 Failed" "work.img Reserved; manually check partition table."
    IMAGE_BYTES=$(( (END + 1) * 512 + ALIGN ))
    truncate -s "$IMAGE_BYTES" "$WORK_IMG" || fail "truncate Failed" "Check disk space and permissions."
    if [ "$LABEL" = "gpt" ]; then
        sfdisk --relocate gpt-bak-std "$WORK_IMG" || fail "sfdisk --relocate Failed" "work.img Reserve; check GPT Backup header."
        sfdisk --verify "$WORK_IMG" || fail "sfdisk --verify Failed" "work.img Reserved; check partition table."
    fi
    echo "    The image has been cut off $IMAGE_BYTES Byte"

    LOOP=$(losetup -f --show -P "$WORK_IMG") || fail "Reset losetup Failed" "Check loop Equipment."
    PART=$LOOP"p1"
    if command -v udevadm >/dev/null 2>&1; then
        udevadm settle >/dev/null 2>&1 || true
    fi
    tries=0
    while [ ! -b "$PART" ] && [ "$tries" -lt 50 ]; do
        sleep 0.1
        tries=$((tries + 1))
    done
    [ -b "$PART" ] || fail "After remounting 5 Did not appear within seconds $PART" "Check for partition table changes."
    resize2fs "$PART" || fail "Failed to fill the new partition with the file system" "work.img Reserved; manual inspection."
    run_e2fsck -E discard "$PART" || fail "reduced e2fsck -fy -E discard Failed" "work.img Reserved, the file system needs manual repair."
fi

STEP="Compress and generate verification file"
echo "==> [6/7] Compress and generate verification file"
if [ -n "$LOOP" ]; then
    losetup -d "$LOOP" || fail "Unable detach $LOOP" "Handmade losetup -d Retry later."
    LOOP=
fi
DATE=$(date +%Y%m%d)
# IMAGE_TAG: Used when a second edition is published on the same day (e.g. 20261021b), If you don’t give it, it’s the date.
case "${IMAGE_TAG:-}" in
    ''|*[!0-9a-z]*) [ -z "${IMAGE_TAG:-}" ] || fail "IMAGE_TAG Only numbers and lowercase letters: $IMAGE_TAG" "For example 20261021b." ;;
esac
XZ_NAME=microduck-replica-${IMAGE_TAG:-$DATE}.img.xz
xz -T0 -6 -c "$WORK_IMG" > "$OUT/$XZ_NAME" || fail "xz Compression failed" "Check OUT_DIR space."
(
    cd "$OUT"
    sha256sum "$XZ_NAME" > "$XZ_NAME.sha256"
) || fail "Generate sha256 Failed" "Check OUT_DIR Permissions."

STEP="Complete"
echo "==> [7/7] Complete"
echo "    image: $OUT/$XZ_NAME"
echo "    Verification: $OUT/$XZ_NAME.sha256"
echo "    List: $OUT/Image list.txt"
echo "    work.img Always remain in $WORK_IMG(Can be deleted manually after confirmation)."
