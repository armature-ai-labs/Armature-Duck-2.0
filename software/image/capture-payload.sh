#!/bin/sh
# Run on the reference robot as root (read-only on live config/binaries) to archive a verifiable payload .tgz.
set -eu
LC_ALL=C
export LC_ALL

STEP=init
ERROR_PRINTED=0
TMP=
OUT=
PYTHON=

usage() {
    echo "Usage: sudo sh capture-payload.sh /tmp/microduck-payload.tgz" >&2
    echo "       sh capture-payload.sh --clean-toml IN.toml OUT.toml   (test TOML sanitization locally)" >&2
}

fail() {
    ERROR_PRINTED=1
    echo "Error at step [$STEP]: $1" >&2
    if [ "$#" -ge 2 ]; then
        echo "Action: $2" >&2
    fi
    exit 1
}

on_exit() {
    rc=$?
    trap '' 0
    if [ "$rc" -ne 0 ] && [ "$ERROR_PRINTED" -eq 0 ]; then
        echo "Error: capture-payload exited unexpectedly during [$STEP] (code $rc)." >&2
        echo "Action: inspect output above; source files on robot were never modified." >&2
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
    [ -n "$PYTHON" ] || fail "Python 3.11+ with tomllib required" "Install Python >= 3.11 and retry."
    "$PYTHON" - "$file" <<'PY' || fail "Sanitized TOML failed validation: $file" "Inspect multi-line blocks around removed keys."
import sys
import tomllib
with open(sys.argv[1], 'rb') as fh:
    tomllib.load(fh)
PY
}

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
                    print "Line " FNR ": removed continuation of key " delkey ": " raw >> report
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
                    print "Line " FNR ": removed section [" name "]: " raw >> report
                    next
                }
                drop = 0
                section = name
                print raw
                next
            }
            if (drop) {
                print "Line " FNR ": removed inside [trunk_imu]: " raw >> report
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
                print "Line " FNR ": reset audio.bank to official sound pack: " raw >> report
                print "\"bank\" = \"/var/lib/robot/sounds\""
                keep = bracket_delta(rest)
                if (keep > 0) { cont = keep; delcont = 1; delkey = key }
                next
            }

            if (is_certain_key(key, section)) {
                print "Line " FNR ": removed key " key ": " raw >> report
                d = bracket_delta(rest)
                if (d > 0) { cont = d; delcont = 1; delkey = key }
                next
            }
            if (looks_calibration_related(key)) {
                print "Line " FNR ": retained uncertain key " key ": " raw >> report
            }
            print raw
            d = bracket_delta(rest)
            if (d > 0) cont = d
        }
    ' "$src" > "$dst"
}

if [ "${1:-}" = "--clean-toml" ]; then
    [ "$#" -eq 3 ] || { usage; exit 2; }
    [ -f "$2" ] || fail "Input TOML not found: $2" "Check file path."
    PYTHON=$(find_python) || PYTHON=
    TMP=$(mktemp -d "${TMPDIR:-/tmp}/microduck-clean.XXXXXX") || fail "Failed creating temp dir" "Check /tmp permissions."
    REPORT=$TMP/report.txt
    : > "$REPORT"
    sanitize_robotd_toml "$2" "$3" "$REPORT"
    if [ -s "$REPORT" ]; then
        sed 's/^/  /' "$REPORT"
    fi
    validate_toml "$3"
    echo "Cleaned: $3"
    exit 0
fi

[ "$#" -eq 1 ] || { usage; exit 2; }
[ "$(id -u)" -eq 0 ] || fail "Root required to read runtime files" "Run: sudo sh capture-payload.sh /tmp/microduck-payload.tgz"

OUT_ARG=$1
OUT_PARENT=$(dirname "$OUT_ARG")
[ -d "$OUT_PARENT" ] || fail "Output directory does not exist: $OUT_PARENT" "Create parent directory first."
OUT=$(cd "$OUT_PARENT" && pwd -P)/$(basename "$OUT_ARG")
[ -d "$OUT" ] && fail "Output path is a directory: $OUT" "Specify a .tgz filename."

STEP="Check tools and source paths"
echo "==> [1/6] Checking tools and source paths"
for tool in tar sha256sum awk sed find cp mkdir date uname mktemp rm sort tr wc basename dirname id; do
    command -v "$tool" >/dev/null 2>&1 || fail "Missing tool $tool" "Install coreutils and tar on the target."
done
PYTHON=$(find_python) || fail "Python 3.11+ with tomllib required" "Install Python >= 3.11 on target."

PREFIX=/opt/robot/feetech-ft5-r5
ROBOTD_TOML=/etc/robot/feetech-ft5/robotd.toml
DROPIN=/etc/systemd/system/robotd.service.d/zzzz-r17-0151.conf
NETPAD=/etc/systemd/system/padd.service.d/zzzz-replica-netpad.conf
MARKER=/var/lib/robot/weird-ble
UPSTREAM_NOTE_MD=$(printf '\344\275\277\347\224\250\350\257\264\346\230\216.md')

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
[ -z "$MISSING" ] || fail "Missing required source path(s):$MISSING" "Run on a provisioned robot with feetech-ft5-r5 installed."

STEP="Create staging tree and copy whitelisted files"
echo "==> [2/6] Staging whitelisted files"
TMP=$(mktemp -d "${TMPDIR:-/tmp}/microduck-payload.XXXXXX") || fail "Failed creating temp dir" "Check /tmp writeability."
mkdir -p "$TMP/stage"

copy_file() {
    src=$1
    rel=$2
    mkdir -p "$TMP/stage/$(dirname "$rel")"
    cp -pL "$src" "$TMP/stage/$rel" || fail "Copy failed: $src" "Check permissions and free space."
}

copy_models() {
    src=$1
    rel=$2
    dest=$TMP/stage/$rel
    note_md=$(printf '\344\275\277\347\224\250\350\257\264\346\230\216.md')
    mkdir -p "$dest"
    (
        cd "$src"
        find . -mindepth 1 \
            \( -name export-data.zip -o -name 'training-*.json' -o -name upstream-params \
               -o -name '*.pt' -o -name '*.ckpt' -o -name "$note_md" \) -prune -print
    ) > "$TMP/skipped.txt" || true
    if [ -s "$TMP/skipped.txt" ]; then
        echo "    Skipping training/note artifacts:"
        sed "s|^\./|      - $rel/|" "$TMP/skipped.txt"
    fi
    tar -C "$src" --numeric-owner \
        --exclude='export-data.zip' --exclude='training-*.json' --exclude='upstream-params' \
        --exclude='*.pt' --exclude='*.ckpt' --exclude="$note_md" \
        -cf - . | tar -C "$dest" --numeric-owner -xf - \
        || fail "Failed copying models from $src" "Check permissions and space."
}

copy_models "$PREFIX/models" opt/robot/feetech-ft5-r5/models
copy_models "$PREFIX/roller" opt/robot/feetech-ft5-r5/roller
mkdir -p "$TMP/stage/opt/robot/feetech-ft5-r5/onnxruntime"
tar -C "$PREFIX/onnxruntime" --numeric-owner -cf - . | tar -C "$TMP/stage/opt/robot/feetech-ft5-r5/onnxruntime" --numeric-owner -xf - \
    || fail "Failed copying onnxruntime" "Check permissions and space."

for f in robotd padd mediad padd.service padd-sysusers.conf LICENSE; do
    copy_file "$PREFIX/$f" "opt/robot/feetech-ft5-r5/$f"
done
copy_file "$DROPIN" etc/systemd/system/robotd.service.d/zzzz-r17-0151.conf
if [ -f "$NETPAD" ]; then
    copy_file "$NETPAD" etc/systemd/system/padd.service.d/zzzz-replica-netpad.conf
else
    echo "    Notice: $NETPAD absent on reference robot; skipping."
fi
if [ -d "$MARKER" ]; then
    mkdir -p "$TMP/stage/var/lib/robot/weird-ble"
    tar -C "$MARKER" --numeric-owner -cf - . | tar -C "$TMP/stage/var/lib/robot/weird-ble" --numeric-owner -xf - \
        || fail "Failed copying $MARKER" "Check permissions."
else
    copy_file "$MARKER" var/lib/robot/weird-ble
fi

STEP="Sanitize calibration and IMU fields in robotd.toml"
echo "==> [3/6] Sanitizing robotd.toml"
mkdir -p "$TMP/stage/etc/robot/feetech-ft5"
REPORT=$TMP/robotd-clean-report.txt
: > "$REPORT"
sanitize_robotd_toml "$ROBOTD_TOML" "$TMP/stage/etc/robot/feetech-ft5/robotd.toml" "$REPORT"
if [ -s "$REPORT" ]; then
    echo "    Sanitization actions:"
    sed 's/^/      /' "$REPORT"
else
    echo "    No calibration keys removed from robotd.toml."
fi
validate_toml "$TMP/stage/etc/robot/feetech-ft5/robotd.toml"
cp -f "$TMP/stage/etc/robot/feetech-ft5/robotd.toml" "$TMP/stage/etc/robot/feetech-ft5/robotd.saved.toml"
echo "    Created matching robotd.saved.toml."

STEP="Generate payload.json manifest"
echo "==> [4/6] Writing payload.json manifest"
(
    cd "$TMP/stage"
    find . -type f ! -name payload.json | sed 's|^\./||' | sort
) > "$TMP/files.txt"
[ -s "$TMP/files.txt" ] || fail "No files collected" "Verify source paths."

ROBOTD_SHA=$(sha256_of "$TMP/stage/opt/robot/feetech-ft5-r5/robotd")
CAPTURED_AT=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
KERNEL=$(uname -r)
{
    printf '{\n'
    printf '  "captured_at": "%s",\n' "$(json_escape "$CAPTURED_AT")"
    printf '  "uname_r": "%s",\n' "$(json_escape "$KERNEL")"
    printf '  "robotd_sha256": "%s",\n' "$ROBOTD_SHA"
    printf '  "notes": "robotd.toml sanitized for calibration and trunk_imu; audio.bank reset to /var/lib/robot/sounds.",\n'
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

"$PYTHON" -c 'import json,sys; json.load(open(sys.argv[1], encoding="utf-8"))' "$TMP/stage/payload.json" \
    || fail "Generated invalid payload.json" "Inspect paths for invalid characters."

STEP="Archive payload tarball"
echo "==> [5/6] Archiving tarball"
tar -czf "$OUT" -C "$TMP/stage" --numeric-owner . || fail "Failed writing archive: $OUT" "Check permissions and free space."
[ -s "$OUT" ] || fail "Output archive empty: $OUT" "Check disk space."

STEP="Done"
echo "==> [6/6] Done"
echo "    Payload:       $OUT"
echo "    Size:          $(size_of "$OUT") bytes"
echo "    robotd sha256: $ROBOTD_SHA"
echo "    Captured at:   $CAPTURED_AT"
