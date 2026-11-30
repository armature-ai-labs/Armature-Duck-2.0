#!/bin/sh
# On duck number two with root Run, read only the source file; output a verifiable payload tgz.
set -eu
LC_ALL=C
export LC_ALL

STEP=Initialization
ERROR_PRINTED=0
TMP=
OUT=
PYTHON=

usage() {
    echo "Usage: sudo sh capture-payload.sh /tmp/microduck-payload.tgz" >&2
    echo "      sh capture-payload.sh --clean-toml IN.toml OUT.toml   (Test the cleaning function separately on the computer)" >&2
}

fail() {
    ERROR_PRINTED=1
    echo "Error: stuck in‘$STEP’: $1" >&2
    if [ "$#" -ge 2 ]; then
        echo "What to do: $2" >&2
    fi
    exit 1
}

on_exit() {
    rc=$?
    trap '' 0
    if [ "$rc" -ne 0 ] && [ "$ERROR_PRINTED" -eq 0 ]; then
        echo "Error: Script in‘$STEP’This step stopped unexpectedly (exit code $rc)." >&2
        echo "What to do: Look at the error report above; the source file has not been changed, just repair it and rerun it.." >&2
    fi
    if [ -n "$TMP" ] && [ -d "$TMP" ]; then
        rm -rf "$TMP" || true
    fi
    exit "$rc"
}
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
trap on_exit 0

json_escape() {
    printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

sha256_of() {
    sha256sum "$1" | awk '{print $1}'
}

size_of() {
    wc -c < "$1" | tr -d '[:space:]'
}

find_python() {
    for c in python3 python3.13 python3.12 python3.11 python; do
        if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import tomllib' >/dev/null 2>&1; then
            printf '%s' "$c"
            return 0
        fi
    done
    return 1
}

validate_toml() {
    file=$1
    [ -n "$PYTHON" ] || fail "Band not found tomllib of python3(Required 3.11+)" "Installation python3 Try again later, or change to another machine for verification.."
    "$PYTHON" - "$file" <<'PY' || fail "Cleaned TOML Can’t read: $file" "Keep the scene and check whether the deleted key is written across rows.."
import sys
import tomllib
with open(sys.argv[1], 'rb') as fh:
    tomllib.load(fh)
PY
}

# independent TOML Cleaning function: only delete calibrations that have been determined / IMU Installation key.
# Only record, but not delete, keys whose meanings are uncertain but whose names appear to be related..
# Section name may have quotes(["bus"]), Remove quotation marks before comparison; values across rows (array, inline table) consecutive rows are processed together.
sanitize_robotd_toml() {
    src=$1
    dst=$2
    report=$3
    awk -v report="$report" '
        function trim(s) {
            gsub(/^[ \t]+/, "", s)
            gsub(/[ \t]+$/, "", s)
            return s
        }
        function unquote(s,    q) {
            s = trim(s)
            if (length(s) >= 2) {
                q = substr(s, 1, 1)
                if ((q == "\"" || q == sprintf("%c", 39)) && substr(s, length(s), 1) == q) {
                    s = substr(s, 2, length(s) - 2)
                }
            }
            return s
        }
        function bracket_delta(s,    i, c, inq, esc, d) {
            inq = 0; esc = 0; d = 0
            for (i = 1; i <= length(s); i++) {
                c = substr(s, i, 1)
                if (inq) {
                    if (esc) esc = 0
                    else if (c == "\\") esc = 1
                    else if (c == "\"") inq = 0
                    continue
                }
                if (c == "\"") { inq = 1; continue }
                if (c == "[") d++
                else if (c == "]") d--
                else if (c == "{") d++
                else if (c == "}") d--
            }
            return d
        }
        function is_calibration_section(name) {
            return name == "calibration" ||
                   name == "joints" ||
                   name ~ /(^|\.)calibration($|\.)/ ||
                   name ~ /(^|\.)joints($|\.)/
        }
        function is_certain_key(key, section) {
            return key == "imu_mount" ||
                   key == "imu_mount_quat" ||
                   key == "imu_mount_verified" ||
                   key == "imu_direction" ||
                   key == "mount" ||
                   key == "calibrated" ||
                   key == "calibration" ||
                   key == "zero" ||
                   key == "zero_raw" ||
                   key == "zero_offset" ||
                   key == "zero_rad" ||
                   key == "min_rad" ||
                   key == "max_rad" ||
                   key == "current_ma_per_count" ||
                   key == "units_verified" ||
                   key == "motion_enabled" ||
                   key == "joints" ||
                   key ~ /^imu_(mount|direction|zero|offset|verified)/ ||
                   key ~ /^(mount|zero)_/ ||
                   (section ~ /imu/ && key ~ /^(direction|mount|verified|zero|offset)/)
        }
        function looks_calibration_related(key) {
            return key ~ /imu|mount|calib|zero|direction|joint|verified/
        }
        {
            raw = $0
            line = trim(raw)

            if (cont > 0) {
                if (delcont) {
                    print "No. " FNR " OK, delete key " delkey " continuation of: " raw >> report
                    cont += bracket_delta(raw)
                    if (cont <= 0) { cont = 0; delcont = 0 }
                    next
                }
                print raw
                cont += bracket_delta(raw)
                if (cont <= 0) cont = 0
                next
            }

            if (line ~ /^\[\[?/) {
                name = line
                sub(/^\[\[?/, "", name)
                sub(/\]\].*$/, "", name)
                sub(/\].*$/, "", name)
                name = unquote(name)
                gsub(/[ \t]/, "", name)
                if (name == "trunk_imu") {
                    drop = 1
                    print "No. " FNR " Line, delete the entire paragraph [" name "]: " raw >> report
                    next
                }
                drop = 0
                section = name
                print raw
                next
            }
            if (drop) {
                print "No. " FNR " OK, trunk_imu Delete within segment: " raw >> report
                next
            }

            if (line == "" || line ~ /^#/) {
                print raw
                next
            }

            eq = index(line, "=")
            if (eq == 0) {
                print raw
                next
            }
            key = unquote(substr(line, 1, eq - 1))
            rest = substr(line, eq + 1)

            if (section == "audio" && key == "bank") {
                print "No. " FNR " OK, audio.bank Changed to official sound package: " raw >> report
                print "\"bank\" = \"/var/lib/robot/sounds\""
                keep = bracket_delta(rest)
                if (keep > 0) { cont = keep; delcont = 1; delkey = key }
                next
            }

            if (is_certain_key(key, section)) {
                print "No. " FNR " OK, delete key " key ": " raw >> report
                d = bracket_delta(rest)
                if (d > 0) { cont = d; delcont = 1; delkey = key }
                next
            }
            if (looks_calibration_related(key)) {
                print "No. " FNR " row, reserved key " key "(Not sure): " raw >> report
            }
            print raw
            d = bracket_delta(rest)
            if (d > 0) cont = d
        }
    ' "$src" > "$dst"
}

if [ "${1:-}" = "--clean-toml" ]; then
    [ "$#" -eq 3 ] || { usage; exit 2; }
    [ -f "$2" ] || fail "input TOML does not exist: $2" "Check path."
    PYTHON=$(find_python) || PYTHON=
    TMP=$(mktemp -d "${TMPDIR:-/tmp}/microduck-clean.XXXXXX") || fail "Unable to create temporary directory" "Check /tmp."
    REPORT=$TMP/report.txt
    : > "$REPORT"
    sanitize_robotd_toml "$2" "$3" "$REPORT"
    if [ -s "$REPORT" ]; then
        sed 's/^/  /' "$REPORT"
    fi
    validate_toml "$3"
    echo "Cleanup completed: $3"
    exit 0
fi

[ "$#" -eq 1 ] || { usage; exit 2; }
[ "$(id -u)" -eq 0 ] || fail "Required root To read the complete file" "Please use: sudo sh capture-payload.sh /tmp/microduck-payload.tgz"

OUT_ARG=$1
OUT_PARENT=$(dirname "$OUT_ARG")
[ -d "$OUT_PARENT" ] || fail "Output directory does not exist: $OUT_PARENT" "Create a directory first, or change an existing output path."
OUT=$(cd "$OUT_PARENT" && pwd -P)/$(basename "$OUT_ARG")
[ -d "$OUT" ] && fail "The output path is a directory: $OUT" "Please give one .tgz file name."

STEP="Check tools and source files"
echo "==> [1/6] Check tools and source files"
for tool in tar sha256sum awk sed find cp mkdir date uname mktemp rm sort tr wc basename dirname id; do
    command -v "$tool" >/dev/null 2>&1 || fail "Missing command $tool" "Install on Duck No. 2 coreutils / tar Retry later."
done
PYTHON=$(find_python) || fail "Band not found tomllib of python3(Required 3.11+)" "Confirm that duck number two has python3 >= 3.11."

PREFIX=/opt/robot/feetech-ft5-r5
ROBOTD_TOML=/etc/robot/feetech-ft5/robotd.toml
DROPIN=/etc/systemd/system/robotd.service.d/zzzz-r17-0151.conf
NETPAD=/etc/systemd/system/padd.service.d/zzzz-replica-netpad.conf
MARKER=/var/lib/robot/weird-ble

MISSING=
for p in \
    "$PREFIX/robotd" "$PREFIX/padd" "$PREFIX/mediad" \
    "$PREFIX/onnxruntime" "$PREFIX/models" "$PREFIX/roller" \
    "$PREFIX/padd.service" "$PREFIX/padd-sysusers.conf" \
    "$PREFIX/LICENSE" \
    "$ROBOTD_TOML" "$DROPIN" "$MARKER"
do
    if [ ! -e "$p" ]; then
        MISSING="$MISSING
  $p"
    fi
done
[ -z "$MISSING" ] || fail "These required paths are missing: $MISSING" "Confirm that this is Duck No. 2, and feetech-ft5-r5 Already installed; do not use the semi-finished directory in the image."

STEP="Create a temporary directory and copy the whitelist files"
echo "==> [2/6] Create a temporary directory and copy the whitelist files"
TMP=$(mktemp -d "${TMPDIR:-/tmp}/microduck-payload.XXXXXX") || fail "Unable to create temporary directory" "Check /tmp Whether it is writable and whether the disk is full."
mkdir -p "$TMP/stage"

copy_file() {
    src=$1
    rel=$2
    mkdir -p "$TMP/stage/$(dirname "$rel")"
    cp -pL "$src" "$TMP/stage/$rel" || fail "Copy failed: $src" "Check permissions and disk space; source files will not be modified."
}

copy_models() {
    src=$1
    rel=$2
    dest=$TMP/stage/$rel
    mkdir -p "$dest"
    (
        cd "$src"
        find . -mindepth 1 \
            \( -name export-data.zip -o -name 'training-*.json' -o -name upstream-params \
               -o -name '*.pt' -o -name '*.ckpt' -o -name 'usage.md' \) -prune -print
    ) > "$TMP/skipped.txt" || true
    if [ -s "$TMP/skipped.txt" ]; then
        echo "    Skip the training product (do not enter the image): "
        sed "s|^\./|      - $rel/|" "$TMP/skipped.txt"
    fi
    tar -C "$src" --numeric-owner \
        --exclude='export-data.zip' --exclude='training-*.json' --exclude='upstream-params' \
        --exclude='*.pt' --exclude='*.ckpt' --exclude='usage.md' \
        -cf - . | tar -C "$dest" --numeric-owner -xf - \
        || fail "Failed to copy model directory: $src" "Check permissions and disk space; source files will not be modified."
}

copy_models "$PREFIX/models" opt/robot/feetech-ft5-r5/models
copy_models "$PREFIX/roller" opt/robot/feetech-ft5-r5/roller
mkdir -p "$TMP/stage/opt/robot/feetech-ft5-r5/onnxruntime"
tar -C "$PREFIX/onnxruntime" --numeric-owner -cf - . | tar -C "$TMP/stage/opt/robot/feetech-ft5-r5/onnxruntime" --numeric-owner -xf - \
    || fail "Copy onnxruntime Failed" "Check permissions and disk space."

for f in robotd padd mediad padd.service padd-sysusers.conf LICENSE; do
    copy_file "$PREFIX/$f" "opt/robot/feetech-ft5-r5/$f"
done
copy_file "$DROPIN" etc/systemd/system/robotd.service.d/zzzz-r17-0151.conf
if [ -f "$NETPAD" ]; then
    copy_file "$NETPAD" etc/systemd/system/padd.service.d/zzzz-replica-netpad.conf
else
    echo "    Warning: Not available on duck number two $NETPAD; in the mirror UDP The handle may lack network permissions, please confirm manually.."
fi
if [ -d "$MARKER" ]; then
    mkdir -p "$TMP/stage/var/lib/robot/weird-ble"
    tar -C "$MARKER" --numeric-owner -cf - . | tar -C "$TMP/stage/var/lib/robot/weird-ble" --numeric-owner -xf - \
        || fail "Copy $MARKER Failed" "Check permissions."
else
    copy_file "$MARKER" var/lib/robot/weird-ble
fi

STEP="Clean up robotd.toml Calibration sum in IMU Installation information"
echo "==> [3/6] Clean up robotd.toml Calibration sum in IMU Installation information"
mkdir -p "$TMP/stage/etc/robot/feetech-ft5"
REPORT=$TMP/robotd-clean-report.txt
: > "$REPORT"
sanitize_robotd_toml "$ROBOTD_TOML" "$TMP/stage/etc/robot/feetech-ft5/robotd.toml" "$REPORT"
if [ -s "$REPORT" ]; then
    echo "    robotd.toml Clear records: "
    sed 's/^/      /' "$REPORT"
else
    echo "    robotd.toml No calibration key identified; not deleted."
fi
validate_toml "$TMP/stage/etc/robot/feetech-ft5/robotd.toml"
cp -f "$TMP/stage/etc/robot/feetech-ft5/robotd.toml" "$TMP/stage/etc/robot/feetech-ft5/robotd.saved.toml"
echo "    generated simultaneously robotd.saved.toml(Contents and Cleaned robotd.toml Same)."

STEP="Generate payload.json List"
echo "==> [4/6] Generate payload.json List"
(
    cd "$TMP/stage"
    find . -type f ! -name payload.json | sed 's|^\./||' | sort
) > "$TMP/files.txt"
[ -s "$TMP/files.txt" ] || fail "No files collected" "Check if the whitelist path is empty."

ROBOTD_SHA=$(sha256_of "$TMP/stage/opt/robot/feetech-ft5-r5/robotd")
CAPTURED_AT=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
KERNEL=$(uname -r)
{
    printf '{\n'
    printf '  "captured_at": "%s",\n' "$(json_escape "$CAPTURED_AT")"
    printf '  "uname_r": "%s",\n' "$(json_escape "$KERNEL")"
    printf '  "robotd_sha256": "%s",\n' "$ROBOTD_SHA"
    printf '  "notes": "robotd.toml Determinable calibration sum removed IMU Install key and delete it trunk_imu segment; audio.bank Point to official sound package; unspecified keys left in file, line-by-line listing printed on capture.",\n'
    printf '  "files": [\n'
    first=1
    while IFS= read -r rel; do
        abs=$TMP/stage/$rel
        hash=$(sha256_of "$abs")
        bytes=$(size_of "$abs")
        if [ "$first" -eq 1 ]; then
            first=0
        else
            printf ',\n'
        fi
        printf '    {"path": "%s", "sha256": "%s", "size": %s}' \
            "$(json_escape "$rel")" "$hash" "$bytes"
    done < "$TMP/files.txt"
    printf '\n  ]\n}\n'
} > "$TMP/stage/payload.json"

# The list itself is also checked for readability to avoid discovering it after the package is finished. JSON broken.
"$PYTHON" -c 'import json,sys; json.load(open(sys.argv[1], encoding="utf-8"))' "$TMP/stage/payload.json" \
    || fail "payload.json Not legal JSON" "Keep the scene and check whether there are any abnormal characters in the path."

STEP="Package and verify output"
echo "==> [5/6] Package and verify output"
tar -czf "$OUT" -C "$TMP/stage" --numeric-owner . || fail "tar Packaging failed: $OUT" "Check output directory space and permissions."
[ -s "$OUT" ] || fail "Output file is empty: $OUT" "Check disk space."

STEP="Complete"
echo "==> [6/6] Complete"
echo "    payload: $OUT"
echo "    Size: $(size_of "$OUT") Byte"
echo "    robotd sha256: $ROBOTD_SHA"
echo "    Pull time: $CAPTURED_AT"
echo "    robotd.toml The copy has been cleaned. See the output above for each record; the original file of Duck No. 2 has not been changed.."
