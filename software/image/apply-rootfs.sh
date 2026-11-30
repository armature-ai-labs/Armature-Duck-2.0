#!/bin/sh
# In an already mounted rootfs Install on directory payload, Studio and overlay, And clean up.
# Pure file operation: do not touch loop Equipment, no chroot.
set -eu
LC_ALL=C
export LC_ALL

STEP=Initialization
ERROR_PRINTED=0
WORK=
ROOT=
DEL_LOG=
ADD_LOG=
SSH_WARN=
PYTHON=
STUDIO_DEST=
SYSTEMD=
DELETE_LIST=
PAYLOAD_META=
STUDIO_VERSION=${STUDIO_VERSION:-}
BASE_IMG_NAME=${BASE_IMG_NAME:-Unknown}
BASE_IMG_SHA256=${BASE_IMG_SHA256:-Unknown}
PAYLOAD_SHA256=${PAYLOAD_SHA256:-}
IMAGE_VERSION=${IMAGE_VERSION:-}
ALLOW_UNCONFIRMED=${ALLOW_UNCONFIRMED:-0}

usage() {
    echo "Usage: sh apply-rootfs.sh ROOT PAYLOAD_TGZ STUDIO_DIR OVERLAY_DIR" >&2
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
        echo "What to do: See the above command for an error; fix it and run again..ROOT The file in may have been partially modified." >&2
    fi
    if [ -n "$WORK" ] && [ -d "$WORK" ]; then
        rm -rf "$WORK" || true
    fi
    exit "$rc"
}
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
trap on_exit 0

rel_path() {
    p=$1
    case "$p" in
        "$ROOT"/*) p=${p#"$ROOT"/} ;;
    esac
    printf '%s' "$p"
}

add_del() {
    printf '%s\n' "$(rel_path "$1")" >> "$DEL_LOG"
}

add_add() {
    printf '%s\n' "$(rel_path "$1")" >> "$ADD_LOG"
}

assert_parent_in_root() {
    p=$1
    parent=$(dirname "$p")
    [ -d "$parent" ] || fail "Target parent directory does not exist: $parent" "Confirm first ROOT The structure is complete, or remount the image."
    real=$(cd "$parent" && pwd -P)
    case "$real" in
        "$ROOT"|"$ROOT"/*) ;;
        *) fail "Operation refused ROOT Path outside: $p(Actual parent directory $real)" "Check ROOT Is there a symbolic link pointing to the host machine?." ;;
    esac
}

# Create a directory (including missing superiors), all new directories are 0755; Any existing or to be created
# Path resolved to ROOT Foreign capital fails directly, never write first and then check.
safe_dir() {
    dir=$1
    case "$dir" in
        "$ROOT"|"$ROOT"/*) ;;
        *) fail "Reject in ROOT Create directory externally: $dir" "This is an internal error; stop and check parameters." ;;
    esac
    probe=$dir
    while [ ! -e "$probe" ] && [ ! -L "$probe" ]; do
        parent=$(dirname "$probe")
        [ "$parent" != "$probe" ] || break
        probe=$parent
    done
    [ -d "$probe" ] || fail "There is a non-directory on the path: $probe" "Check ROOT File structure in."
    real=$(cd "$probe" && pwd -P) || fail "Unable to parse directory: $probe" "Check permissions."
    case "$real" in
        "$ROOT"|"$ROOT"/*) ;;
        *) fail "Write refused ROOT outside: $dir superior $probe Actually $real" "ROOT There is a symbolic link pointing outside the image; clean it up and try again." ;;
    esac
    : > "$WORK/absent-dirs.txt"
    probe=$dir
    while [ ! -d "$probe" ] && [ "$probe" != "$ROOT" ] && [ "$probe" != "/" ]; do
        printf '%s\n' "$probe" >> "$WORK/absent-dirs.txt"
        probe=$(dirname "$probe")
    done
    mkdir -p "$dir" || fail "Unable to create directory: $dir" "Check ROOT Whether it is writable and whether the disk space is sufficient."
    if [ -s "$WORK/absent-dirs.txt" ]; then
        while IFS= read -r d; do
            [ -n "$d" ] || continue
            chmod 0755 "$d" || fail "Unable to set directory permissions: $d" "Check ROOT Is it writable?."
        done < "$WORK/absent-dirs.txt"
    fi
    real=$(cd "$dir" && pwd -P) || fail "Unable to enter directory: $dir" "Check permissions."
    case "$real" in
        "$ROOT"|"$ROOT"/*) ;;
        *) fail "Write refused ROOT outside: $dir Actually $real" "ROOT There is a symbolic link pointing outside the image; clean it up and try again." ;;
    esac
}

# If the target is a symbolic link, delete it first (only the link itself is deleted), and then hand it over to the caller for writing; the parent directory is safe_dir.
safe_file() {
    file=$1
    case "$file" in
        "$ROOT"/*) ;;
        *) fail "Write refused ROOT outside: $file" "This is an internal error; stop and check parameters." ;;
    esac
    if [ "$file" = "$ROOT" ]; then
        fail "Write refused ROOT itself" "Script write only ROOT Specific files in."
    fi
    safe_dir "$(dirname "$file")"
    if [ -L "$file" ]; then
        echo "  Remove symbolic link (avoid writing to link target): $file"
        add_del "$file"
        rm -f "$file" || fail "Unable to delete symbolic link: $file" "Check permissions."
    fi
    if [ -d "$file" ]; then
        fail "The target is a directory and cannot be written as a file.: $file" "Check ROOT Structure."
    fi
}

remove_path() {
    p=$1
    if [ ! -e "$p" ] && [ ! -L "$p" ]; then
        return 0
    fi
    case "$p" in
        "$ROOT"/*) ;;
        *) fail "Refuse to delete ROOT Outer path: $p" "This is an internal error; stop and check parameters." ;;
    esac
    if [ "$p" = "$ROOT" ]; then
        fail "Refuse to delete ROOT itself" "Script delete only ROOT The specific path in."
    fi
    assert_parent_in_root "$p"
    echo "  Delete $p"
    add_del "$p"
    rm -rf "$p" || fail "Delete failed: $p" "Check permissions; ROOT May be read only."
}

truncate_regular_file() {
    p=$1
    safe_file "$p"
    : > "$p" || fail "Unable to clear file: $p" "Check permissions."
}

print_list() {
    label=$1
    file=$2
    if [ -s "$file" ]; then
        echo "    $label($(wc -l < "$file" | tr -d '[:space:]') Item): "
        sed 's/^/      - /' "$file"
    fi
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

sha256_of() {
    sha256sum "$1" | awk '{print $1}'
}

size_of() {
    wc -c < "$1" | tr -d '[:space:]'
}

# Windows on grep/awk Can swallow CR, So use Python Read file in binary format.
# Including NUL Or files with common binary suffixes are skipped(png Waiting may contain 0x0d).
check_crlf_paths() {
    "$PYTHON" - "$WORK/crlf.txt" "$OVERLAY" "$STUDIO/deploy" "$STUDIO/run.py" <<'PY' || fail "Line break check failed" "Check overlay and Studio Is the directory readable?."
import sys
from pathlib import Path

out = Path(sys.argv[1])
found = []
binary_suffixes = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tif", ".tiff",
    ".pdf", ".zip", ".gz", ".xz", ".tgz", ".bz2", ".7z", ".so", ".bin", ".pyc",
    ".ttf", ".otf", ".woff", ".woff2", ".mp3", ".wav", ".ogg", ".mp4", ".webm",
}
for raw in sys.argv[2:]:
    path = Path(raw)
    files = [path] if path.is_file() else (list(path.rglob("*")) if path.is_dir() else [])
    for item in files:
        if not item.is_file():
            continue
        if item.suffix.lower() in binary_suffixes:
            continue
        try:
            data = item.read_bytes()
        except OSError:
            continue
        if b"\x00" in data:
            continue
        if b"\r" in data:
            found.append(str(item))
out.write_text("".join(line + "\n" for line in sorted(found)), encoding="utf-8")
PY
}

rewrite_radxa_gecos() {
    file=$1
    [ -e "$file" ] || [ -L "$file" ] || fail "Missing account file: $file" "Confirm that it is in the base map etc/passwd and etc/passwd-."
    safe_file "$file"
    [ -f "$file" ] || fail "The account file is not an ordinary file: $file" "Check ROOT/etc The structure of."
    "$PYTHON" - "$file" "$WORK/passwd.new" <<'PY' || fail "Cannot just change radxa full name: $file" "Confirm that the document is standard passwd Format(7 colon-separated fields)."
import sys
from pathlib import Path

src, dst = sys.argv[1], sys.argv[2]
raw = Path(src).read_bytes()
lines = raw.split(b'\n')
seen = 0
for index, line in enumerate(lines):
    cr = b''
    if line.endswith(b'\r'):
        line = line[:-1]
        cr = b'\r'
    fields = line.split(b':')
    if fields and fields[0] == b'radxa':
        seen += 1
        if len(fields) != 7:
            raise SystemExit('radxa OK or not 7 fields')
        fields[4] = b'Microduck'
        lines[index] = b':'.join(fields) + cr
if seen != 1:
    raise SystemExit(f'radxa The line should be just right 1 Article, actual {seen} Article')
Path(dst).write_bytes(b'\n'.join(lines))
PY
    cat "$WORK/passwd.new" > "$file" || fail "Unable to write back account file: $file" "Check permissions."
    echo "  changed $(rel_path "$file") of radxa Full name: Microduck"
    add_add "$file"
}

# Change only radxa The number of that row 2 fields (password hash), other fields, other lines, and file attributes are not changed.
set_radxa_password_hash() {
    file=$1
    hash=$2
    [ -e "$file" ] || fail "Missing account file: $file" "Confirm that it is in the base map etc/shadow(Yes shadow- If so, check it too)."
    safe_file "$file"
    [ -f "$file" ] || fail "The account file is not an ordinary file: $file" "Check ROOT/etc The structure of."
    "$PYTHON" - "$file" "$WORK/shadow.new" "$hash" <<'PY' || fail "Cannot just change radxa Password hash of: $file" "Confirm that the document is standard shadow Format(9 colon-separated fields), and radxa Exactly one line."
import sys
from pathlib import Path

src, dst, new_hash = sys.argv[1], sys.argv[2], sys.argv[3].encode("ascii")
raw = Path(src).read_bytes()
lines = raw.split(b"\n")
seen = 0
for index, line in enumerate(lines):
    cr = b""
    if line.endswith(b"\r"):
        line = line[:-1]
        cr = b"\r"
    fields = line.split(b":")
    if fields and fields[0] == b"radxa":
        seen += 1
        if len(fields) != 9:
            raise SystemExit("radxa OK or not 9 fields")
        fields[1] = new_hash
        lines[index] = b":".join(fields) + cr
if seen != 1:
    raise SystemExit(f"radxa The line should be just right 1 Article, actual {seen} Article")
Path(dst).write_bytes(b"\n".join(lines))
PY
    cat "$WORK/shadow.new" > "$file" || fail "Unable to write back account file: $file" "Check permissions."
    echo "  Already set $(rel_path "$file") inside radxa Default password hash for"
    add_add "$file"
}

set_updater_dev_keys_false() {
    file=$1
    [ -e "$file" ] || [ -L "$file" ] || fail "Missing updater configuration: $file" "Confirm that it is in the base map etc/robot/updater.toml."
    safe_file "$file"
    [ -f "$file" ] || fail "Updater configuration is not an ordinary file: $file" "Check ROOT/etc/robot The structure of."
    "$PYTHON" - "$file" "$WORK/updater.toml.new" <<'PY' || fail "Cannot just change allow_dev_keys value of: $file" "Confirm the configuration file allow_dev_keys Only one line."
import re
import sys
from pathlib import Path

src, dst = sys.argv[1], sys.argv[2]
raw = Path(src).read_bytes()
lines = raw.split(b'\n')
pattern = re.compile(rb'^([ \t]*allow_dev_keys[ \t]*=[ \t]*)(true|false)([ \t]*(?:#.*)?)$')
matches = []
for index, line in enumerate(lines):
    cr = b''
    if line.endswith(b'\r'):
        line = line[:-1]
        cr = b'\r'
    match = pattern.match(line)
    if match:
        matches.append((index, match, cr))
if len(matches) != 1:
    raise SystemExit(f'allow_dev_keys should be just right 1 OK, actual {len(matches)} OK')
index, match, cr = matches[0]
lines[index] = match.group(1) + b'false' + match.group(3) + cr
Path(dst).write_bytes(b'\n'.join(lines))
PY
    if cmp -s "$file" "$WORK/updater.toml.new"; then
        echo "  $(rel_path "$file") Already allow_dev_keys = false"
    else
        cat "$WORK/updater.toml.new" > "$file" || fail "Unable to write back updater configuration: $file" "Check permissions."
        echo "  changed $(rel_path "$file"): allow_dev_keys = false"
        add_add "$file"
    fi
}

prune_dev_keys() {
    dir=$1
    [ -d "$dir" ] || fail "Missing updater public key directory: $dir" "Confirm that it is in the base map etc/robot/trusted_keys."
    dev_keys=$WORK/dev-keys.txt
    find "$dir" -mindepth 1 -maxdepth 1 -name '*.dev.pub' -print | LC_ALL=C sort > "$dev_keys" \
        || fail "Unable to list developer signing public key: $dir" "Check directory permissions."
    print_list "The developer signing public key will be deleted" "$dev_keys"
    while IFS= read -r p; do
        [ -n "$p" ] || continue
        remove_path "$p"
    done < "$dev_keys"
    release_keys=$WORK/release-keys.txt
    find "$dir" -mindepth 1 -maxdepth 1 -type f -name 'release-*.pub' -print | LC_ALL=C sort > "$release_keys" \
        || fail "Unable to list official signing public key: $dir" "Check directory permissions."
    if [ ! -s "$release_keys" ]; then
        fail "Not in the trust directory release-*.pub: $dir" "The updater will not be able to start when it encounters an empty trust directory; restore the official version first release Public key and try again."
    fi
    echo "    Keep the official signing public key: "
    sed 's/^/      - /' "$release_keys"
}

manifest_to_tsv() {
    manifest=$1
    out=$2
    : > "$out"
    if [ -n "$PYTHON" ]; then
        if "$PYTHON" - "$manifest" > "$WORK/manifest.raw" 2>/dev/null <<'PY'
import json
import sys
with open(sys.argv[1], encoding='utf-8') as fh:
    data = json.load(fh)
files = data.get('files')
if not isinstance(files, list):
    raise SystemExit('payload.json Missing files Array')
for item in files:
    path = item['path']
    digest = item['sha256']
    size = int(item['size'])
    if '\t' in path or '\n' in path:
        raise SystemExit('payload Path contains tab or newline character')
    print(f'{path}\t{digest}\t{size}')
PY
        then
            tr -d '\r' < "$WORK/manifest.raw" > "$out"
        fi
    fi
    if [ ! -s "$out" ]; then
        echo "    Note: python Analysis payload.json Failed, use instead awk Tell the truth." >&2
        awk '
            {
                line = $0
                if (match(line, /"path"[ \t]*:[ \t]*"[^"]*"/)) {
                    p = substr(line, RSTART, RLENGTH)
                    sub(/^"path"[ \t]*:[ \t]*"/, "", p)
                    sub(/"$/, "", p)
                    rest = substr(line, RSTART + RLENGTH)
                    h = ""
                    s = ""
                    if (match(rest, /"sha256"[ \t]*:[ \t]*"[0-9a-fA-F]+"/)) {
                        h = substr(rest, RSTART, RLENGTH)
                        sub(/^"sha256"[ \t]*:[ \t]*"/, "", h)
                        sub(/"$/, "", h)
                    }
                    if (match(line, /"size"[ \t]*:[ \t]*[0-9]+/)) {
                        s = substr(line, RSTART, RLENGTH)
                        sub(/^"size"[ \t]*:[ \t]*/, "", s)
                    }
                    if (h != "" && s != "") print p "\t" h "\t" s
                }
            }
        ' "$manifest" > "$out"
    fi
    [ -s "$out" ] || fail "Unable to parse payload.json" "use capture-payload.sh Rebuild, or install python3 Retry later."
}

verify_manifest() {
    base=$1
    label=$2
    while IFS=$(printf '\t') read -r rel expected size; do
        case "$rel" in
            ""|/*|*".."*) fail "payload There are unsafe paths in the list: $rel" "Regenerate payload." ;;
        esac
        target=$base/$rel
        if [ ! -e "$target" ] && [ ! -L "$target" ]; then
            fail "$label Missing file: $rel" "Rerun capture-payload.sh, or check tgz Is it complete?."
        fi
        if [ -L "$target" ]; then
            fail "$label There is a symbolic link in: $rel" "payload Symbolic links not allowed; rebuild payload."
        fi
        actual=$(sha256_of "$target")
        if [ "$actual" != "$expected" ]; then
            fail "$label of sha256 Does not match: $rel(Expectation $expected, Actual $actual)" "Do not continue: pull again payload, Confirm that the transmission is not corrupted."
        fi
        actual_size=$(size_of "$target")
        if [ "$actual_size" != "$size" ]; then
            fail "$label The size does not match: $rel(Expectation $size, Actual $actual_size)" "Pull again payload."
        fi
    done < "$WORK/files.tsv"
}

put_file() {
    src=$1
    dst=$2
    mode=$3
    [ -f "$src" ] || fail "Source file missing: $src" "Check STUDIO_DIR/deploy Is it complete?."
    safe_file "$dst"
    if [ "$(id -u)" -eq 0 ]; then
        install -D -m "$mode" -o 0 -g 0 "$src" "$dst" || fail "Failed to install file: $dst" "Check ROOT Whether it is writable and whether the disk space is sufficient."
    else
        install -D -m "$mode" "$src" "$dst" || fail "Failed to install file: $dst" "Check ROOT Whether it is writable and whether the disk space is sufficient."
    fi
    add_add "$dst"
}

# When leaving the factory, the main program runs in calibration mode. The little assistant is on the Getting Started List 3 Delete this file after successful step.
# The file content and comments are agreed with the assistant and cannot be changed..
write_commissioning_dropin() {
    src=$STAGE/etc/systemd/system/robotd.service.d/zzzz-r17-0151.conf
    dst=$SYSTEMD/robotd.service.d/zzzz-zz-microduck-commissioning.conf
    [ -f "$src" ] || fail "payload Missing robotd of drop-in: etc/systemd/system/robotd.service.d/zzzz-r17-0151.conf" "Rerun capture-payload.sh; payload Incomplete."
    "$PYTHON" - "$src" "$WORK/commissioning.conf" <<'PY' || fail "Unable to access from payload of zzzz-r17-0151.conf Generate factory calibration mode drop-in" "Check payload Inside drop-in: Exactly one line must be non-empty ExecStart=, and cannot be brought already --commissioning."
import re
import sys
from pathlib import Path

src, dst = sys.argv[1], sys.argv[2]
exec_lines = []
for raw in Path(src).read_text(encoding="utf-8", errors="strict").splitlines():
    line = raw.strip()
    if not line or line.startswith("#") or line.startswith(";"):
        continue
    if line.startswith("ExecStart="):
        value = line[len("ExecStart="):].strip()
        if value:
            exec_lines.append(value)
if len(exec_lines) != 1:
    raise SystemExit("zzzz-r17-0151.conf is not empty ExecStart= should be just right 1 OK, actual %d OK" % len(exec_lines))
command = exec_lines[0]
if re.search(r"(^|\s)--commissioning(\s|$)", command):
    raise SystemExit("zzzz-r17-0151.conf Already brought --commissioning, payload Wrong")
text = (
    "# Microduck Re-engraved image: Let the main program run in calibration mode before leaving the factory(--commissioning).\n"
    "# Getting Started List No. 3 After step ”Write into main program” is successful, root The assistant deletes this file and the main program returns to sports mode..\n"
    "[Service]\n"
    "ExecStart=\n"
    "ExecStart=" + command + " --commissioning\n"
)
Path(dst).write_text(text, encoding="utf-8", newline="\n")
PY
    safe_file "$dst"
    cp -f "$WORK/commissioning.conf" "$dst" || fail "Unable to write factory calibration mode drop-in: $dst" "Check ROOT Whether it is writable and whether the disk space is sufficient."
    chmod 0644 "$dst" || fail "Unable to set permissions: $dst" "Check ROOT File system permissions."
    if [ "$(id -u)" -eq 0 ]; then
        chown 0:0 "$dst" || fail "Unable to set owner: $dst(root:root)" "Check ROOT Does the file system support chown."
    fi
    add_add "$dst"
    echo "    Factory calibration mode has been written drop-in: $(rel_path "$dst")"
}

make_enable_link() {
    target=$1
    link=$2
    safe_file "$link"
    if ! ln -s "$target" "$link" 2>/dev/null; then
        source_file=$ROOT$target
        [ -f "$source_file" ] || fail "The unit file does not exist and cannot be created. enable Link: $target" "Check OVERLAY_DIR or systemd Unit path."
        cp -f "$source_file" "$link" || fail "Unable to create link: $link" "Check permissions."
        echo "  Warning: This machine cannot create symbolic links. The test environment is changed to copy unit files.: $link"
    fi
    echo "  Create link $link -> $target"
    add_add "$link"
}

queue_delete() {
    p=$1
    if [ -e "$p" ] || [ -L "$p" ]; then
        printf '%s\n' "$p" >> "$DELETE_LIST"
    fi
}

queue_unit_links() {
    name=$1
    find "$ROOT" \( -type d -name '*.wants' -o -type d -name '*.requires' \) -print > "$WORK/unit-dirs.txt" 2>/dev/null || true
    while IFS= read -r d; do
        [ -n "$d" ] || continue
        queue_delete "$d/$name"
    done < "$WORK/unit-dirs.txt"
}

purge_unit() {
    name=$1
    queue_delete "$SYSTEMD/$name"
    queue_delete "$SYSTEMD/$name.d"
    queue_unit_links "$name"
}

ssh_file_records() {
    file=$1
    label=$2
    awk -v label="$label" '
        {
            raw=$0
            line=raw
            sub(/^[ \t]+/, "", line)
            if (line == "" || line ~ /^#/) next
            n=split(line, a, /[ \t=]+/)
            key=tolower(a[1])
            if (key == "include") next
            val=tolower(a[2])
            if (key=="passwordauthentication" || key=="permitrootlogin" || key=="kbdinteractiveauthentication" || key=="challengeresponseauthentication")
                print key "\t" val "\t" label ":" FNR ": " raw
        }
    ' "$file" >> "$WORK/ssh-records.txt"
}

ssh_audit() {
    main=$ROOT/etc/ssh/sshd_config
    : > "$WORK/ssh-records.txt"
    : > "$SSH_WARN"
    if [ ! -f "$main" ]; then
        echo "  Warning: ROOT None sshd Main configuration: $main(Please confirm manually SSH Strategy)"
        return 0
    fi
    include_line=$(awk '
        {
            line=$0
            sub(/^[ \t]+/, "", line)
            if (line ~ /^#/) next
            if (tolower(line) ~ /^include[ \t]+/ && index(line, "/etc/ssh/sshd_config.d/") > 0) {
                print NR
                exit
            }
        }
    ' "$main")
    if [ -n "$include_line" ]; then
        awk -v upto="$include_line" 'NR < upto' "$main" > "$WORK/ssh-main-before"
        awk -v from="$include_line" 'NR > from' "$main" > "$WORK/ssh-main-after"
    else
        cp "$main" "$WORK/ssh-main-before"
        : > "$WORK/ssh-main-after"
    fi
    ssh_file_records "$WORK/ssh-main-before" "sshd_config(Include before)"
    if [ -d "$ROOT/etc/ssh/sshd_config.d" ]; then
        find "$ROOT/etc/ssh/sshd_config.d" -maxdepth 1 -type f -name '*.conf' -print | sort > "$WORK/ssh-dropins.txt" || true
        while IFS= read -r f; do
            [ -n "$f" ] || continue
            ssh_file_records "$f" "sshd_config.d/$(basename "$f")"
        done < "$WORK/ssh-dropins.txt"
    fi
    ssh_file_records "$WORK/ssh-main-after" "sshd_config(Include After)"
    # sshd Take the value of the first occurrence of each option; 10-microduck.conf previous drop-in Only then can a comeback be possible.
    awk -F'\t' '!seen[$1]++ && $2 != "no" { print $3 }' "$WORK/ssh-records.txt" > "$SSH_WARN"
}

clean_log_dir() {
    dir=$1
    [ -d "$dir" ] || return 0
    if [ -d "$dir/journal" ]; then
        find "$dir/journal" -mindepth 1 -maxdepth 1 -print > "$WORK/journal.txt" || true
        if [ -s "$WORK/journal.txt" ]; then
            echo "    Will be deleted $dir/journal Contents: "
            sed 's/^/      - /' "$WORK/journal.txt"
            while IFS= read -r p; do
                remove_path "$p"
            done < "$WORK/journal.txt"
        fi
    fi
    find "$dir" -type f ! -path "$dir/journal/*" -print > "$WORK/log-files.txt" || true
    if [ -s "$WORK/log-files.txt" ]; then
        echo "    Clear $(wc -l < "$WORK/log-files.txt" | tr -d '[:space:]') log files (preserve directory structure): $dir"
        while IFS= read -r p; do
            truncate_regular_file "$p"
        done < "$WORK/log-files.txt"
    fi
}

[ "$#" -eq 4 ] || { usage; exit 2; }
ROOT_ARG=$1
PAYLOAD_ARG=$2
STUDIO_ARG=$3
OVERLAY_ARG=$4

[ -n "$ROOT_ARG" ] || fail "ROOT cannot be empty" "Pass in the already mounted rootfs Directory."
[ "$ROOT_ARG" != "/" ] || fail "ROOT Can’t be /" "Never operate on the root directory of the machine running the script.."
[ -d "$ROOT_ARG" ] || fail "ROOT Not a directory: $ROOT_ARG" "Mount the image first p1."
ROOT=$(cd "$ROOT_ARG" && pwd -P)
case "$ROOT" in
    /|//|///) fail "ROOT After parsing, it is the root directory: $ROOT" "Change to a separate mounting directory." ;;
esac

[ -f "$PAYLOAD_ARG" ] || fail "payload File does not exist: $PAYLOAD_ARG" "Run first capture-payload.sh, and confirm that the path is correct."
PAYLOAD=$(cd "$(dirname "$PAYLOAD_ARG")" && pwd -P)/$(basename "$PAYLOAD_ARG")
[ -d "$STUDIO_ARG" ] || fail "STUDIO_DIR does not exist: $STUDIO_ARG" "Point to software/studio Directory."
STUDIO=$(cd "$STUDIO_ARG" && pwd -P)
[ -d "$OVERLAY_ARG" ] || fail "OVERLAY_DIR does not exist: $OVERLAY_ARG" "Point to this directory overlay."
OVERLAY=$(cd "$OVERLAY_ARG" && pwd -P)
HERE=$(cd "$(dirname "$0")" && pwd -P)
SOFTWARE_COMPONENTS_REQUESTED=0
if [ -n "${SOFTWARE_UPDATE_PACKAGE:-}${SOFTWARE_UPDATE_PUBLIC_KEY:-}${SOFTWARE_UPDATE_ENGINE:-}${VOICE_RESOURCES_DIR:-}" ]; then
    SOFTWARE_COMPONENTS_REQUESTED=1
    [ -f "${SOFTWARE_UPDATE_PACKAGE:-}" ] && [ -f "${SOFTWARE_UPDATE_PUBLIC_KEY:-}" ] && \
        [ -f "${SOFTWARE_UPDATE_ENGINE:-}" ] && [ -f "${VOICE_RESOURCES_DIR:-}/resources-manifest.json" ] || \
        fail "Incomplete input of software upgrade components" "Also available SOFTWARE_UPDATE_PACKAGE, SOFTWARE_UPDATE_PUBLIC_KEY, SOFTWARE_UPDATE_ENGINE and VOICE_RESOURCES_DIR, and the file must exist."
    [ -f "$HERE/software_components.py" ] && [ -f "$HERE/../updater/bootstrap.py" ] || \
        fail "Software upgrade component input missing shared installer" "Use include software/updater with software/image Complete frozen source code."
fi
CAL_SRC=$HERE/calib/hd1910-calibration.option-a.toml

if [ -z "$IMAGE_VERSION" ]; then
    if command -v git >/dev/null 2>&1 && IMAGE_VERSION=$(git -C "$HERE" rev-parse --short HEAD 2>/dev/null); then
        if [ -n "$(git -C "$HERE" status --porcelain -- . 2>/dev/null)" ]; then
            IMAGE_VERSION="$IMAGE_VERSION-dirty"
        fi
    else
        IMAGE_VERSION=Unknown
    fi
fi

STEP="Check parameters and ROOT Boundary"
echo "==> [0/9] Check parameters and ROOT Boundary"
MISSING_TOOLS=
for tool in tar sha256sum awk sed find grep cmp cp mkdir chmod chown install ln dirname basename readlink date mktemp rm mv sort tr wc stat openssl; do
    command -v "$tool" >/dev/null 2>&1 || MISSING_TOOLS="$MISSING_TOOLS $tool"
done
    [ -z "$MISSING_TOOLS" ] || fail "Missing command: $MISSING_TOOLS" "in WSL / Debian Install in coreutils, tar, grep, openssl Retry later."
PYTHON=$(find_python) || PYTHON=
[ -n "$PYTHON" ] || fail "Band not found tomllib of python3(Required 3.11+)" "Installation python3(>=3.11)Retry later."

[ -e "$ROOT/etc" ] || fail "ROOT Unlikely rootfs: Missing etc/" "Confirm that the mounted R1 of p1."
[ -e "$ROOT/etc/systemd/system/basic.target.wants/armbian-resize-filesystem.service" ] || [ -L "$ROOT/etc/systemd/system/basic.target.wants/armbian-resize-filesystem.service" ] || fail "Missing basic.target.wants/armbian-resize-filesystem.service" "The card will not be automatically expanded to the entire card when it is turned on for the first time; confirm that the base image is Armbian R1."
[ ! -e "$ROOT/root/.no_rootfs_resize" ] || fail "exists root/.no_rootfs_resize" "This will disable automatic expansion on first boot; delete the mark and try again."

# If the top-level directory points to ROOT In addition, subsequent replication will change the host’s /etc Bad writing or something like that.
for d in etc opt var home usr root tmp boot; do
    if [ -d "$ROOT/$d" ]; then
        real_d=$(cd "$ROOT/$d" && pwd -P)
        case "$real_d" in
            "$ROOT"|"$ROOT"/*) ;;
            *) fail "ROOT/$d Point to ROOT outside: $real_d" "Check symbolic links in the image, do not continue." ;;
        esac
    fi
done

if [ -n "${STUDIO_VERSION:-}" ]; then
    :
else
    STUDIO_VERSION=
    VERSION_FILE=$STUDIO/studio/__init__.py
    if [ -f "$VERSION_FILE" ]; then
        parsed=$(awk -F'"' '/^[ \t]*__version__[ \t]*=/ {k=$1; sub(/[ \t]*=.*$/,"",k); gsub(/[ \t]/,"",k); if (k=="__version__") {print $2; exit}}' "$VERSION_FILE")
        if [ -n "$parsed" ]; then
            STUDIO_VERSION=$parsed
        fi
    fi
    if [ -z "$STUDIO_VERSION" ]; then
        STUDIO_VERSION="Unknown"
    fi
fi

WORK=$(mktemp -d "${TMPDIR:-/tmp}/microduck-apply.XXXXXX") || fail "Unable to create temporary directory" "Check TMPDIR and disk space."
DEL_LOG=$WORK/deleted.txt
ADD_LOG=$WORK/added.txt
SSH_WARN=$WORK/ssh-warnings.txt
DELETE_LIST=$WORK/delete.list
: > "$DEL_LOG"
: > "$ADD_LOG"
: > "$SSH_WARN"
: > "$DELETE_LIST"
SYSTEMD=$ROOT/etc/systemd/system
STAGE=$WORK/payload
mkdir -p "$STAGE"

STEP="Check overlay, Studio newline character for"
echo "    Check overlay, Studio/deploy and run.py Does it contain CR(Windows Line feed)"
: > "$WORK/crlf.txt"
check_crlf_paths
if [ -s "$WORK/crlf.txt" ]; then
    echo "    These files contain CR(Windows newline), the script will not run after loading the image.: "
    sed 's/^/      - /' "$WORK/crlf.txt"
    fail "overlay or Studio There is CRLF Line-wrapped text file" "use git config core.autocrlf false Reset clone, Or run on these files dos2unix."
fi

if [ -z "$PAYLOAD_SHA256" ]; then
    PAYLOAD_SHA256=$(sha256_of "$PAYLOAD") || fail "Unable to calculate payload of sha256: $PAYLOAD" "Check file permissions and disk."
fi

STEP="Unpack payload and check one by one sha256"
echo "==> [1/9] Unpack payload and check one by one sha256"
PAYLOAD_META=$WORK/payload-meta.tsv
: > "$PAYLOAD_META"
for rel in etc/robot/feetech-ft5/robotd.toml etc/robot/feetech-ft5/robotd.saved.toml; do
    if [ -f "$ROOT/$rel" ]; then
        meta=$(stat -c '%u %g %a' "$ROOT/$rel") || fail "Failed to read basemap file properties: $ROOT/$rel" "Check ROOT Is it readable?."
    else
        meta='0 0 644'
    fi
    printf '%s\t%s\n' "$rel" "$meta" >> "$PAYLOAD_META"
done

tar -xzf "$PAYLOAD" -C "$STAGE" --numeric-owner || fail "payload Unpacking failed" "Check tgz Is it complete and has enough disk space?."
[ -f "$STAGE/payload.json" ] || fail "payload None payload.json" "use capture-payload.sh Regenerate."
manifest_to_tsv "$STAGE/payload.json" "$WORK/files.tsv"
verify_manifest "$STAGE" "Temporary unpacking"

if find "$STAGE" -type l -print | grep -q .; then
    echo "    payload Symbolic links in: "
    find "$STAGE" -type l -print | sed 's/^/      - /'
    fail "payload There is a symbolic link in" "Regenerate payload; Image does not accept symbolic links."
fi
if find "$STAGE" ! -type d ! -type f ! -path "$STAGE" -print | grep -q .; then
    echo "    payload Unconventional files in: "
    find "$STAGE" ! -type d ! -type f ! -path "$STAGE" -print | sed 's/^/      - /'
    fail "payload There are irregular files in" "Regenerate payload."
fi
(
    cd "$STAGE"
    find . -type f ! -name payload.json | sed 's|^\./||' | sort
) > "$WORK/stage-files.txt"
awk -F'\t' '{print $1}' "$WORK/files.tsv" | sort -u > "$WORK/manifest-files.txt"
comm -13 "$WORK/manifest-files.txt" "$WORK/stage-files.txt" > "$WORK/extra-files.txt" || true
if [ -s "$WORK/extra-files.txt" ]; then
    echo "    payload Files not included in the list: "
    sed 's/^/      - /' "$WORK/extra-files.txt"
    fail "payload There are files outside the list" "Don’t do it manually tgz add something; use capture-payload.sh Regenerate."
fi

while IFS=$(printf '\t') read -r rel _expected _size; do
    [ -n "$rel" ] || continue
    safe_dir "$ROOT/$(dirname "$rel")"
done < "$WORK/files.tsv"

tar -cf "$WORK/payload.tar" -C "$STAGE" --numeric-owner --exclude='./payload.json' . || fail "Repackage payload Failed" "Check temporary directory space."
( cd "$ROOT" && find . -type d ) | sort > "$WORK/dirs-before.txt"
tar -C "$ROOT" --no-overwrite-dir --numeric-owner -xpf "$WORK/payload.tar" || fail "put payload Got it ROOT Failed" "Check ROOT Whether it is writable and whether the disk space is sufficient."
( cd "$ROOT" && find . -type d ) | sort > "$WORK/dirs-after.txt"
comm -13 "$WORK/dirs-before.txt" "$WORK/dirs-after.txt" > "$WORK/dirs-new.txt" || true
while IFS= read -r d; do
    [ -n "$d" ] || continue
    chmod 0755 "$ROOT/$d" || fail "Unable to set new directory permissions: $ROOT/$d" "Check ROOT Is it writable?."
done < "$WORK/dirs-new.txt"
while IFS=$(printf '\t') read -r rel meta; do
    [ -n "$rel" ] || continue
    set -- $meta
    [ "$#" -eq 3 ] || fail "The base map file attribute format is incorrect.: $rel($meta)" "Check stat Output."
    uid=$1 gid=$2 mode=$3
    dst=$ROOT/$rel
    [ -f "$dst" ] || fail "payload Missing files after installation: $dst" "Check payload Is it complete?."
    chown "$uid:$gid" "$dst" || fail "Unable to set owner: $dst($uid:$gid)" "Check ROOT Does the file system support chown."
    chmod "$mode" "$dst" || fail "Unable to set permissions: $dst($mode)" "Check ROOT File system permissions."
done < "$PAYLOAD_META"
verify_manifest "$ROOT" "ROOT"
STEP="Generate factory calibration mode drop-in"
write_commissioning_dropin
STEP="Unpack payload and check one by one sha256"
cp -f "$STAGE/payload.json" "$WORK/payload.json"
ROBOTD_SHA=$(awk -F'"' '/"robotd_sha256"/ {for (i=1;i<=NF;i++) if ($i=="robotd_sha256") {print $(i+2); exit}}' "$WORK/payload.json")
if [ -z "$ROBOTD_SHA" ] && [ -f "$ROOT/opt/robot/feetech-ft5-r5/robotd" ]; then
    ROBOTD_SHA=$(sha256_of "$ROOT/opt/robot/feetech-ft5-r5/robotd")
fi
echo "    payload File has been placed ROOT, sha256 All consistent."

STEP="Remove services and name of another author"
echo "==> [2/9] Remove services and name of another author"
purge_unit microduck-setup.service
queue_delete "$SYSTEMD/microduck-setup.service.wants"
queue_delete "$ROOT/usr/local/libexec/microduck-setup-portal.py"
queue_delete "$ROOT/usr/local/libexec/__pycache__"
queue_delete "$ROOT/usr/local/sbin/microduck-public-image"
queue_delete "$ROOT/etc/NetworkManager/system-connections/Microduck-Setup.nmconnection"

purge_unit gamesir-xboxd.service
queue_delete "$ROOT/usr/local/sbin/gamesir-xboxd"
queue_delete "$ROOT/usr/local/sbin/gamesir-xbox-status"
queue_delete "$ROOT/etc/udev/rules.d/70-gamesir-xbox-bridge.rules"
queue_delete "$ROOT/etc/modules-load.d/gamesir-xbox.conf"

queue_delete "$ROOT/etc/systemd/system/alsa-restore.service.d/microduck-audio.conf"
queue_delete "$ROOT/etc/systemd/system/alsa-state.service.d/microduck-audio.conf"
queue_delete "$ROOT/etc/sudoers.d/microduck-alsa-volume"
ASOUND_STATE=$ROOT/var/lib/alsa/asound.state
if [ -e "$ASOUND_STATE" ] || [ -L "$ASOUND_STATE" ]; then
    echo "    Base map left by duck ALSA Mixing status (will be alsa-restore Used to cover aic3104-init the volume of): $(rel_path "$ASOUND_STATE")"
    cat "$ASOUND_STATE" 2>/dev/null | sed 's/^/      /' || true
    remove_path "$ASOUND_STATE"
fi

queue_delete "$ROOT/etc/microduck-v112-image.txt"
queue_delete "$ROOT/home/radxa/microduck-public-image.sh"
queue_delete "$ROOT/home/radxa/microduck-public-image-R5.sh"

STEP="Tighten updater trust"
echo "    Tighten updater trust (only trust official release Signature)"
set_updater_dev_keys_false "$ROOT/etc/robot/updater.toml"
prune_dev_keys "$ROOT/etc/robot/trusted_keys"
STEP="Remove services and name of another author"

if [ -d "$SYSTEMD/padd.service.d" ]; then
    find "$SYSTEMD/padd.service.d" -mindepth 1 -maxdepth 1 -print > "$WORK/padd-dropins.txt" || true
    while IFS= read -r p; do
        [ -n "$p" ] || continue
        base=$(basename "$p")
        case "$base" in
            zzzz-replica-padd.conf|zzzz-replica-netpad.conf) ;;
            *) printf '%s\n' "$p" >> "$DELETE_LIST" ;;
        esac
    done < "$WORK/padd-dropins.txt"
fi

# Another author remains opt Things in the directory (outside the whitelist).
OPT=$ROOT/opt/robot/feetech-ft5-r5
if [ -d "$OPT" ]; then
    for entry in "$OPT"/* "$OPT"/.[!.]* "$OPT"/..?*; do
        if [ ! -e "$entry" ] && [ ! -L "$entry" ]; then
            continue
        fi
        base=$(basename "$entry")
        case "$base" in
            robotd|padd|mediad|onnxruntime|models|roller|padd.service|padd-sysusers.conf|LICENSE)
                ;;
            *) printf '%s\n' "$entry" >> "$DELETE_LIST" ;;
        esac
    done
    # models/, roller/, onnxruntime/ with payload Subject to change: delete all extra items in the base map (training archives, old unused models).
    LC_ALL=C sort -u "$WORK/manifest-files.txt" > "$WORK/manifest-files.C.txt"
    for sub in models roller onnxruntime; do
        [ -d "$OPT/$sub" ] || continue
        ( cd "$ROOT" && find "opt/robot/feetech-ft5-r5/$sub" ! -type d -print ) | LC_ALL=C sort -u > "$WORK/opt-$sub.txt"
        LC_ALL=C comm -23 "$WORK/opt-$sub.txt" "$WORK/manifest-files.C.txt" | sed "s|^|$ROOT/|" >> "$DELETE_LIST"
    done
    # Generated by the model author export tool usage.md Does not match the actual situation in the picture; payload Delete if present.
    for sub in models roller; do
        [ -d "$OPT/$sub" ] || continue
        find "$OPT/$sub" -type f -name 'usage.md' -print >> "$DELETE_LIST" || true
    done
fi

sort -u "$DELETE_LIST" -o "$DELETE_LIST"
if [ -s "$DELETE_LIST" ]; then
    echo "    The following will be deleted $(wc -l < "$DELETE_LIST" | tr -d '[:space:]') Item: "
    sed 's/^/      - /' "$DELETE_LIST"
    while IFS= read -r p; do
        remove_path "$p"
    done < "$DELETE_LIST"
else
    echo "    No old services and files found that need to be deleted."
fi
for sub in models roller onnxruntime; do
    [ -d "$OPT/$sub" ] || continue
    # Delete layer by layer until there is no empty directory..
    while :; do
        find "$OPT/$sub" -mindepth 1 -type d -empty -print > "$WORK/opt-empty.txt" || true
        [ -s "$WORK/opt-empty.txt" ] || break
        while IFS= read -r d; do
            [ -n "$d" ] || continue
            echo "  Delete empty directories $d"
            add_del "$d"
            rmdir "$d" || fail "Failed to delete empty directory: $d" "Check permissions; ROOT May be read only."
        done < "$WORK/opt-empty.txt"
    done
done
for d in "$SYSTEMD/alsa-restore.service.d" "$SYSTEMD/alsa-state.service.d"; do
    if [ -d "$d" ] && [ -z "$(ls -A "$d" 2>/dev/null)" ]; then
        echo "  Delete empty directories $d"
        add_del "$d"
        rmdir "$d" || true
    fi
done

EXTLINUX=$ROOT/boot/extlinux/extlinux.conf
if [ -f "$EXTLINUX" ]; then
    if grep -q '^menu title' "$EXTLINUX"; then
        safe_file "$EXTLINUX"
        awk 'BEGIN { done=0 }
             /^menu title/ && !done { print "menu title Microduck (Radxa U-Boot)"; done=1; next }
             { print }' "$EXTLINUX" > "$WORK/extlinux.new"
        cat "$WORK/extlinux.new" > "$EXTLINUX" || fail "Cannot be rewritten extlinux.conf" "Check permissions."
        echo "  changed extlinux.conf The first line of menu title: Microduck (Radxa U-Boot)"
        add_add "$EXTLINUX"
    else
        echo "  Note: extlinux.conf There is no previous menu title At the beginning of the line, the menu title has not been changed.."
    fi
fi

STEP="Installation Studio and root Assistant"
echo "==> [3/9] Installation Studio and root Assistant"
RADXA_LINE=$(awk -F: '$1=="radxa" {print $3 ":" $4; exit}' "$ROOT/etc/passwd")
[ -n "$RADXA_LINE" ] || fail "ROOT/etc/passwd None radxa User" "Confirm that the base map is R1; Studio Required radxa of uid/gid."
rewrite_radxa_gecos "$ROOT/etc/passwd"
rewrite_radxa_gecos "$ROOT/etc/passwd-"

STEP="Settings radxa Default password"
SALT=$(openssl rand -hex 8) || fail "Unable to generate radxa Password salt" "Check openssl Is it available?."
[ "${#SALT}" -eq 16 ] || fail "The generated password salt length is incorrect.: $SALT" "Check openssl rand The output of."
RADXA_HASH=$(openssl passwd -6 -salt "$SALT" microduck) || fail "Unable to generate radxa Password hash" "Check openssl Does the version support passwd -6."
case "$RADXA_HASH" in
    '$6$'*) ;;
    *) fail "radxa Password hash is not SHA-512 crypt: $RADXA_HASH" "Check openssl passwd -6 The output of." ;;
esac
set_radxa_password_hash "$ROOT/etc/shadow" "$RADXA_HASH"
if [ -e "$ROOT/etc/shadow-" ] || [ -L "$ROOT/etc/shadow-" ]; then
    set_radxa_password_hash "$ROOT/etc/shadow-" "$RADXA_HASH"
else
    echo "    Tip: There is no base map etc/shadow-, Only changed etc/shadow."
fi
STEP="Installation Studio and root Assistant"

STUDIO_DEST=$ROOT/home/radxa/studio-dev
if [ -e "$STUDIO_DEST" ] || [ -L "$STUDIO_DEST" ]; then
    echo "    Clear existing ones $STUDIO_DEST"
    remove_path "$STUDIO_DEST"
fi
safe_dir "$STUDIO_DEST"
STUDIO_TAR=$WORK/studio.tar
STUDIO_MEMBERS=
for rel in run.py README.md LICENSE studio web deps deploy; do
    if [ -e "$STUDIO/$rel" ] || [ -L "$STUDIO/$rel" ]; then
        STUDIO_MEMBERS="$STUDIO_MEMBERS $rel"
    fi
done
[ -f "$STUDIO/run.py" ] || fail "STUDIO_DIR Missing run.py: $STUDIO" "Confirm pointing software/studio."
[ -d "$STUDIO/deploy" ] || fail "STUDIO_DIR Missing deploy/: $STUDIO" "Confirm Studio The running file is complete."
(
    cd "$STUDIO"
    # Compilation cache does not enter the image: old .pyc It may have been made up before the name was changed, and the scan will catch it..
    tar -cf "$STUDIO_TAR" --numeric-owner --anchored \
        --exclude='*/__pycache__' --exclude='*.pyc' $STUDIO_MEMBERS
) || fail "Packing STUDIO_DIR Failed" "Check STUDIO_DIR Is it readable?."
tar -xpf "$STUDIO_TAR" -C "$STUDIO_DEST" --numeric-owner || fail "Unpack Studio Failed" "Check ROOT Disk space."
find "$STUDIO_DEST" -type d -exec chmod 0755 {} \; || fail "Unable to set Studio Directory permissions" "Check ROOT Is it writable?."
find "$STUDIO_DEST" -type f -exec chmod 0644 {} \; || fail "Unable to set Studio File permissions" "Check ROOT Is it writable?."
if ! chown -R "$RADXA_LINE" "$STUDIO_DEST" 2>/dev/null; then
    if [ "$(id -u)" -eq 0 ]; then
        fail "Unable to Studio The owner of radxa($RADXA_LINE)" "Confirm mounting rootfs Support chown."
    fi
    echo "    Warning: Not currently root, Not set Studio Owner (the test environment can be ignored; the official build will be set to radxa)."
fi
add_add "$STUDIO_DEST"

put_file "$STUDIO/deploy/microduck-helper" "$ROOT/usr/local/sbin/microduck-helper" 0755
put_file "$STUDIO/deploy/zzzz-studio-bus.conf" "$SYSTEMD/robotd.service.d/zzzz-studio-bus.conf" 0644
put_file "$STUDIO/deploy/sudoers-microduck-studio" "$ROOT/etc/sudoers.d/microduck-studio" 0440
put_file "$STUDIO/deploy/microduck-studio.service" "$SYSTEMD/microduck-studio.service" 0644

if command -v visudo >/dev/null 2>&1; then
    if visudo -cf "$ROOT/etc/sudoers.d/microduck-studio" >/dev/null 2>&1; then
        echo "    sudoers Passed visudo -cf Verification."
    else
        remove_path "$ROOT/etc/sudoers.d/microduck-studio"
        fail "sudoers Verification failed: $ROOT/etc/sudoers.d/microduck-studio" "Check deploy/sudoers-microduck-studio Contents and Permissions of."
    fi
else
    echo "    Tip: This machine does not have visudo, Not verified sudoers; Formal build recommendations in WSL/Debian Interior sudo Rerun after run."
fi

make_enable_link /etc/systemd/system/microduck-studio.service \
    "$SYSTEMD/multi-user.target.wants/microduck-studio.service"

STEP="Installation OVERLAY and process enable.list"
echo "==> [4/9] Installation OVERLAY and process enable.list"
if find "$OVERLAY" -type l -print | grep -q .; then
    find "$OVERLAY" -type l -print | sed 's/^/      - /'
    fail "OVERLAY_DIR There is a symbolic link in" "overlay Only put ordinary files; delete the link and try again."
fi
: > "$WORK/overlay-modes.tsv"
if [ -f "$OVERLAY/modes.list" ]; then
    awk 'NF >= 2 && $1 !~ /^#/ { p=$1; sub(/^\.\//, "", p); print p "\t" $2 }' "$OVERLAY/modes.list" > "$WORK/overlay-modes.tsv"
    while IFS=$(printf '\t') read -r p m; do
        [ -n "$p" ] || continue
        case "$m" in
            [0-7][0-7][0-7]|[0-7][0-7][0-7][0-7]) ;;
            *) fail "modes.list The pattern in is illegal: $p $m" "Written as three or four octal digits, for example 0755." ;;
        esac
    done < "$WORK/overlay-modes.tsv"
fi
(
    cd "$OVERLAY"
    find . -type f ! -path './enable.list' ! -path './modes.list' | sed 's|^\./||' | sort
) > "$WORK/overlay-files.txt"
while IFS= read -r rel; do
    [ -n "$rel" ] || continue
    mode=$(awk -F'\t' -v r="$rel" '$1==r {print $2; exit}' "$WORK/overlay-modes.tsv")
    [ -n "$mode" ] || mode=0644
    dst=$ROOT/$rel
    safe_file "$dst"
    if [ "$(id -u)" -eq 0 ]; then
        install -D -m "$mode" -o 0 -g 0 "$OVERLAY/$rel" "$dst" || fail "Installation overlay File failed: $dst" "Check permissions and space."
    else
        install -D -m "$mode" "$OVERLAY/$rel" "$dst" || fail "Installation overlay File failed: $dst" "Check permissions and space."
    fi
    add_add "$dst"
done < "$WORK/overlay-files.txt"

if [ -f "$OVERLAY/enable.list" ]; then
    while IFS= read -r raw || [ -n "$raw" ]; do
        line=$(printf '%s' "$raw" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
        case "$line" in
            ""|\#*) continue ;;
        esac
        unit=$line
        unit=${unit#/}
        unit=${unit#etc/systemd/system/}
        case "$unit" in
            */*)
                echo "    Warning: enable.list is not a unit name, skip: $line"
                continue
                ;;
        esac
        if [ -f "$SYSTEMD/$unit" ]; then
            target=/etc/systemd/system/$unit
        elif [ -f "$ROOT/usr/lib/systemd/system/$unit" ]; then
            target=/usr/lib/systemd/system/$unit
        else
            fail "enable.list The specified unit does not exist: $unit" "Check OVERLAY_DIR The actual path in."
        fi
        make_enable_link "$target" "$SYSTEMD/multi-user.target.wants/$unit"
        echo "    Already enable: $unit"
    done < "$OVERLAY/enable.list"
else
    echo "    OVERLAY No enable.list."
fi

# sshd Alias: systemd written as an absolute path within the image, not an escape.
if [ -f "$ROOT/usr/lib/systemd/system/ssh.service" ]; then
    make_enable_link /usr/lib/systemd/system/ssh.service "$SYSTEMD/sshd.service"
fi

STEP="Check sshd Configure whether to reopen the security item"
echo "==> [5/9] Check sshd Configure whether to reopen the security item"
ssh_audit
if [ -s "$SSH_WARN" ]; then
    echo "    Warning: The following configuration may re-enable password login or root Login; no automatic deletion: "
    sed 's/^/      /' "$SSH_WARN"
else
    echo "    Reopen not found PasswordAuthentication / PermitRootLogin / KbdInteractiveAuthentication Configuration of."
fi

STEP="Clean machine identity, logs, history and temporary files"
echo "==> [6/9] Clean machine identity, logs, history and temporary files"
safe_file "$ROOT/etc/machine-id"
: > "$ROOT/etc/machine-id"
chmod 0644 "$ROOT/etc/machine-id"
echo "  Clear $ROOT/etc/machine-id"
add_add "$ROOT/etc/machine-id"
remove_path "$ROOT/var/lib/dbus/machine-id"

if [ -d "$ROOT/etc/ssh" ]; then
    find "$ROOT/etc/ssh" -maxdepth 1 -name 'ssh_host_*' -print > "$WORK/ssh-host-keys.txt" || true
    if [ -s "$WORK/ssh-host-keys.txt" ]; then
        echo "    Will be deleted SSH Host key: "
        sed 's/^/      - /' "$WORK/ssh-host-keys.txt"
        while IFS= read -r p; do
            remove_path "$p"
        done < "$WORK/ssh-host-keys.txt"
    fi
fi

for f in root/.ssh/authorized_keys root/.ssh/known_hosts home/radxa/.ssh/authorized_keys home/radxa/.ssh/known_hosts; do
    remove_path "$ROOT/$f"
done

# Only for your own acceptance card: DEV_AUTHORIZED_KEY(One line SSH Public key) written in radxa of authorized_keys,
# If a problem is detected, it can be corrected remotely without reburning the card. Do not set up the officially released image: that is equivalent to leaving a backdoor for all users..
DEV_KEY_NOTE=
if [ -n "${DEV_AUTHORIZED_KEY:-}" ]; then
    case "$DEV_AUTHORIZED_KEY" in
        "ssh-ed25519 "*|"ssh-rsa "*|"ecdsa-sha2-"*) ;;
        *) fail "DEV_AUTHORIZED_KEY Not like a line SSH Public key" "Give a line ssh-ed25519 public key at the beginning(.pub Contents of file)." ;;
    esac
    case "$DEV_AUTHORIZED_KEY" in
        *"
"*) fail "DEV_AUTHORIZED_KEY Can only be one line" "Only give one public key." ;;
    esac
    RADXA_IDS=$(awk -F: '$1=="radxa" {print $3":"$4; exit}' "$ROOT/etc/passwd")
    [ -n "$RADXA_IDS" ] || fail "ROOT/etc/passwd None radxa" "Confirm base map."
    SSH_DIR=$ROOT/home/radxa/.ssh
    safe_dir "$SSH_DIR"
    safe_file "$SSH_DIR/authorized_keys"
    printf '%s\n' "$DEV_AUTHORIZED_KEY" > "$SSH_DIR/authorized_keys" || fail "Failed to write $SSH_DIR/authorized_keys" "Check permissions."
    chmod 0700 "$SSH_DIR" && chmod 0600 "$SSH_DIR/authorized_keys" || fail "Unable to set .ssh Permissions" "Check ROOT File system."
    if [ "$(id -u)" -eq 0 ]; then
        chown "$RADXA_IDS" "$SSH_DIR" "$SSH_DIR/authorized_keys" || fail "Unable to set .ssh The owner of $RADXA_IDS" "Check ROOT File system."
    fi
    add_add "$SSH_DIR/authorized_keys"
    DEV_KEY_NOTE="Acceptance Card: radxa Brought a handful for development SSH Public key(${DEV_AUTHORIZED_KEY##* }), The officially released image does not contain."
    echo "    $DEV_KEY_NOTE"
fi

: > "$WORK/official-install-residue.txt"
if [ -d "$ROOT/home/radxa" ]; then
    find "$ROOT/home/radxa" -mindepth 1 -maxdepth 1 \
        \( -name 'microduck-official-init' -o -name 'microduck-official-install-*' \) \
        -print | LC_ALL=C sort > "$WORK/official-install-residue.txt" || true
fi
print_list "The installation remnants of the official daemon will be removed" "$WORK/official-install-residue.txt"
while IFS= read -r p; do
    [ -n "$p" ] || continue
    remove_path "$p"
done < "$WORK/official-install-residue.txt"

clean_log_dir "$ROOT/var/log"
clean_log_dir "$ROOT/var/log.hdd"

remove_path "$ROOT/var/lib/systemd/random-seed"
for d in "$ROOT/var/lib/bluetooth" "$ROOT/var/lib/NetworkManager"; do
    if [ -d "$d" ]; then
        find "$d" -mindepth 1 -maxdepth 1 -print > "$WORK/state-clean.txt" || true
        if [ -s "$WORK/state-clean.txt" ]; then
            echo "    Clear $d: "
            sed 's/^/      - /' "$WORK/state-clean.txt"
            while IFS= read -r p; do
                remove_path "$p"
            done < "$WORK/state-clean.txt"
        fi
    fi
done

for home in "$ROOT/root" "$ROOT/home/radxa"; do
    [ -d "$home" ] || continue
    for rel in .python_history .viminfo .lesshst .wget-hsts .cache; do
        remove_path "$home/$rel"
    done
    for p in "$home/.local/share/recently-used"*; do
        if [ -e "$p" ] || [ -L "$p" ]; then
            remove_path "$p"
        fi
    done
done

remove_path "$ROOT/root/.bash_history"
remove_path "$ROOT/home/radxa/.bash_history"
remove_path "$ROOT/var/lib/microduck-helper"
if [ -d "$STUDIO_DEST" ]; then
    for p in "$STUDIO_DEST"/state* "$STUDIO_DEST"/logs*; do
        if [ -e "$p" ] || [ -L "$p" ]; then
            remove_path "$p"
        fi
    done
fi

NM_DIR=$ROOT/etc/NetworkManager/system-connections
if [ -d "$NM_DIR" ]; then
    find "$NM_DIR" -mindepth 1 -maxdepth 1 -print > "$WORK/nm.txt" || true
    while IFS= read -r p; do
        [ -n "$p" ] || continue
        base=$(basename "$p")
        overlay_nm=$OVERLAY/etc/NetworkManager/system-connections/$base
        if [ -e "$overlay_nm" ] || [ -L "$overlay_nm" ]; then
            echo "    Reserved OVERLAY Brought NM Connect: $base"
        else
            remove_path "$p"
        fi
    done < "$WORK/nm.txt"
fi

if [ -d "$ROOT/tmp" ]; then
    find "$ROOT/tmp" -mindepth 1 -maxdepth 1 -print > "$WORK/tmp.txt" || true
    if [ -s "$WORK/tmp.txt" ]; then
        echo "    Clear $ROOT/tmp"
        while IFS= read -r p; do
            remove_path "$p"
        done < "$WORK/tmp.txt"
    fi
fi
if [ -d "$ROOT/var/cache/apt/archives" ]; then
    find "$ROOT/var/cache/apt/archives" -maxdepth 1 -type f -name '*.deb' -print > "$WORK/debs.txt" || true
    while IFS= read -r p; do
        [ -n "$p" ] || continue
        remove_path "$p"
    done < "$WORK/debs.txt"
fi

HWCLOCK=$ROOT/etc/fake-hwclock.data
HWCLOCK_EPOCH=0
if [ -f "$HWCLOCK" ] && grep -qE '^[0-9]+$' "$HWCLOCK" 2>/dev/null; then
    HWCLOCK_EPOCH=1
fi
if [ "$HWCLOCK_EPOCH" -eq 1 ]; then
    BUILD_TIME=$(date -u '+%s')
else
    BUILD_TIME=$(date -u '+%Y-%m-%d %H:%M:%S')
fi
safe_file "$HWCLOCK"
printf '%s\n' "$BUILD_TIME" > "$HWCLOCK" || fail "Unable to write etc/fake-hwclock.data" "Check permissions."
chmod 0644 "$HWCLOCK"
echo "  etc/fake-hwclock.data Write build time(UTC): $BUILD_TIME"
add_add "$HWCLOCK"

STEP="Install factory calibration and clean up old calibration files"
echo "==> [7/9] Install factory calibration and clean up old calibration files"
[ -f "$CAL_SRC" ] || fail "Missing calibration source file: $CAL_SRC" "Confirm software/image/calib/hd1910-calibration.option-a.toml exists."
CAL_DIR=$ROOT/etc/robot/feetech-ft5
CAL_ACTIVE=$CAL_DIR/hd1910-calibration.toml
safe_dir "$CAL_DIR"
find "$CAL_DIR" -maxdepth 1 \( -name 'hd1910-calibration.*.toml' -o -name '*.bak-*' -o -name '*.previous' -o -name '*.tmp.*' \) -print | sort > "$WORK/cal-stale.txt" || true
print_list "Old calibration files and backups will be deleted" "$WORK/cal-stale.txt"
while IFS= read -r p; do
    [ -n "$p" ] || continue
    remove_path "$p"
done < "$WORK/cal-stale.txt"

ROBOT_GID=$(awk -F: '$1=="robot" {print $3; exit}' "$ROOT/etc/group")
[ -n "$ROBOT_GID" ] || fail "ROOT/etc/group None robot Group" "Confirm the base map robotd of robot Group exists."

safe_file "$CAL_ACTIVE"
cp -f "$CAL_SRC" "$CAL_ACTIVE" || fail "Unable to write calibration file: $CAL_ACTIVE" "Check permissions and space."
chmod 0644 "$CAL_ACTIVE"
if [ "$(id -u)" -eq 0 ]; then
    chown 0:"$ROBOT_GID" "$CAL_ACTIVE" || fail "Unable to set calibration file owner root:robot($ROBOT_GID)" "Check mounted rootfs."
fi
add_add "$CAL_ACTIVE"
echo "    Factory calibration installed: $CAL_ACTIVE(root:robot, 0644)"

CAL_COUNT=$(find "$CAL_DIR" -maxdepth 1 -name 'hd1910-calibration*.toml' -print | wc -l | tr -d '[:space:]')
[ "$CAL_COUNT" = "1" ] || fail "There are still some items left in the calibration directory. $CAL_COUNT Only the servo with number 0001: can completely receive this command and return the response message. hd1910-calibration*.toml" "Clean up old calibration files and try again."

"$PYTHON" - "$CAL_ACTIVE" <<'PY' || fail "Calibration file self-test failed: $CAL_ACTIVE" "Do not continue; check calib/hd1910-calibration.option-a.toml."
import sys
import tomllib

path = sys.argv[1]
with open(path, 'rb') as fh:
    data = tomllib.load(fh)

expected = [
    ('left_hip_yaw', 20), ('left_hip_roll', 21), ('left_hip_pitch', 22),
    ('left_knee', 23), ('left_ankle', 24),
    ('neck_pitch', 30), ('head_pitch', 31), ('head_yaw', 32),
    ('head_roll', 33), ('mouth', 34),
    ('right_hip_yaw', 10), ('right_hip_roll', 11), ('right_hip_pitch', 12),
    ('right_knee', 13), ('right_ankle', 14),
]
errors = []
top = set(data)
want_top = {'motion_enabled', 'imu_mount_verified', 'imu_mount_quat',
            'units_verified', 'current_ma_per_count', 'joints'}
if top != want_top:
    errors.append(f'Wrong top-level key: extra {sorted(top - want_top)}, Missing {sorted(want_top - top)}')
if data.get('motion_enabled') is not False:
    errors.append('motion_enabled Must be false')
if data.get('imu_mount_verified') is not False:
    errors.append('imu_mount_verified Must be false')
if data.get('units_verified') is not False:
    errors.append('units_verified Must be false')
if data.get('current_ma_per_count') != 0.0:
    errors.append('current_ma_per_count Must be 0.0')
if data.get('imu_mount_quat') != [0.7071067811865476, 0.0, 0.7071067811865476, 0.0]:
    errors.append('imu_mount_quat Must be official +90 Degree winding Y Quaternion of')
joints = data.get('joints')
if not isinstance(joints, list) or len(joints) != 15:
    errors.append('joints Must be 15 Only the servo with number 0001: can completely receive this command and return the response message.')
else:
    for index, (name, joint_id) in enumerate(expected):
        joint = joints[index]
        if set(joint) != {'name', 'id', 'zero_raw', 'direction', 'calibrated'}:
            errors.append(f'{name}: Wrong key {sorted(joint)}')
            continue
        if joint['name'] != name:
            errors.append(f'No. {index + 1} The joint name is {joint["name"]}, should be {name}')
        if joint['id'] != joint_id:
            errors.append(f'{name}: id Yes {joint["id"]}, should be {joint_id}')
        if joint['zero_raw'] != 2048:
            errors.append(f'{name}: zero_raw Must be 2048')
        if joint['direction'] != -1:
            errors.append(f'{name}: direction Must be -1')
        if joint['calibrated'] is not False:
            errors.append(f'{name}: calibrated Must be false')
if errors:
    print('Calibration file verification failed: ')
    for item in errors:
        print('  - ' + item)
    raise SystemExit(1)
PY

# Official configuration [media] The base map uses the camera by default; on the duck that is not connected to the camera mediad Can’t get up, every time 5 Restart once every second.
# The mirror is changed to the test screen by default, and the person who connected the camera changes it back. "camera" Restart mediad.
MEDIA_TOML=$ROOT/etc/robot/robotd.toml
[ -f "$MEDIA_TOML" ] || fail "Missing official configuration: $MEDIA_TOML" "Confirm that the base map is R1-V112."
safe_file "$MEDIA_TOML"
awk 'BEGIN { sec=""; done=0 }
     /^\[/ { sec=$0 }
     sec=="[media]" && /^#? *source *=/ && !done {
         print "source = \"test\"   # Replicate image default: it can be started without a camera. After connecting the camera, it was changed to \"camera\", Again sudo systemctl restart mediad"
         done=1; next
     }
     { print }
     END { if (!done) exit 3 }' "$MEDIA_TOML" > "$WORK/robotd-media.new" \
    || fail "Officially configured [media] Not found in source This line: $MEDIA_TOML" "Has the base map been changed? Take a look first [media] segment."
# Overwriting the content without changing the file, the owner and permissions remain the same..
cat "$WORK/robotd-media.new" > "$MEDIA_TOML" || fail "Unable to write $MEDIA_TOML" "Check permissions and space."
echo "    Official configuration [media] source Change to \"test\"(You can get up without connecting the camera)"

STEP="Write model description and image list"
echo "==> [8/9] Write model description and image list"
DOC_DIR=$ROOT/usr/share/doc/microduck
safe_dir "$DOC_DIR"
safe_file "$DOC_DIR/payload.json"
cp -f "$WORK/payload.json" "$DOC_DIR/payload.json" || fail "Unable to write payload.json Copy" "Check permissions."
chmod 0644 "$DOC_DIR/payload.json"
add_add "$DOC_DIR/payload.json"

MODEL_LIST=$WORK/models.txt
{
    printf '%-58s %s\n' 'Model directory (relative to /opt/robot/feetech-ft5-r5)' 'policy.onnx sha256'
    printf '%-58s %s\n' '----------------------------------------------------------' '------------------------------------------------'
    found=0
    : > "$WORK/model-paths.txt"
    for base in models roller; do
        [ -d "$ROOT/opt/robot/feetech-ft5-r5/$base" ] || continue
        find "$ROOT/opt/robot/feetech-ft5-r5/$base" -type f -name policy.onnx -print >> "$WORK/model-paths.txt" 2>/dev/null || true
    done
    if [ -s "$WORK/model-paths.txt" ]; then
        sort "$WORK/model-paths.txt" -o "$WORK/model-paths.txt"
        while IFS= read -r p; do
            [ -n "$p" ] || continue
            found=1
            d=$(dirname "$p")
            rel=${d#"$ROOT"/opt/robot/feetech-ft5-r5/}
            hash=$(sha256_of "$p")
            printf '%-58s %s\n' "$rel" "$hash"
        done < "$WORK/model-paths.txt"
    fi
    if [ "$found" -eq 0 ]; then
        echo "(Not found policy.onnx)"
    fi
} > "$MODEL_LIST"

MODEL_DOC=$DOC_DIR/model-notes.txt
safe_file "$MODEL_DOC"
if [ -f "$MODEL_DOC" ] && grep -qx '@@MODEL_LIST@@' "$MODEL_DOC"; then
    awk -v listfile="$MODEL_LIST" '
        $0 == "@@MODEL_LIST@@" {
            while ((getline line < listfile) > 0) print line
            close(listfile)
            next
        }
        { print }
    ' "$MODEL_DOC" > "$WORK/model-doc.new"
    cat "$WORK/model-doc.new" > "$MODEL_DOC" || fail "Unable to override model description" "Check permissions."
else
    {
        echo ""
        echo "Model file list (generated when building): "
        cat "$MODEL_LIST"
    } >> "$MODEL_DOC"
fi
chmod 0644 "$MODEL_DOC"

MANIFEST=$DOC_DIR/Image list.txt
TO_CONFIRM=$WORK/to-confirm.txt
: > "$TO_CONFIRM"
CONFIRM_HAS_FILE=0
UNCONFIRMED_ALLOWED=0
for rel in var/lib/robot/config; do
    p=$ROOT/$rel
    if [ -L "$p" ]; then
        printf '%s  Symbolic link -> %s(Not followed, not counted as an ordinary file)\n' "$rel" "$(readlink "$p")" >> "$TO_CONFIRM"
    elif [ -d "$p" ]; then
        find "$p" -type f -print | LC_ALL=C sort > "$WORK/confirm-files.txt" || true
        if [ -s "$WORK/confirm-files.txt" ]; then
            while IFS= read -r file; do
                [ -n "$file" ] || continue
                file_rel=${file#"$ROOT"/}
                printf '%s  Size=%s  sha256=%s\n' "$file_rel" "$(size_of "$file")" "$(sha256_of "$file")" >> "$TO_CONFIRM"
            done < "$WORK/confirm-files.txt"
            CONFIRM_HAS_FILE=1
        else
            printf '%s  Empty directory\n' "$rel" >> "$TO_CONFIRM"
        fi
    elif [ -f "$p" ]; then
        printf '%s  Size=%s  sha256=%s\n' "$rel" "$(size_of "$p")" "$(sha256_of "$p")" >> "$TO_CONFIRM"
        CONFIRM_HAS_FILE=1
    elif [ -e "$p" ]; then
        printf '%s  (Not an ordinary file, not calculated sha256, Not counting pending confirmation)\n' "$rel" >> "$TO_CONFIRM"
    fi
done
if [ -s "$TO_CONFIRM" ]; then
    echo "    Pending manual confirmation (not deleted)): "
    sed 's/^/      - /' "$TO_CONFIRM"
fi
if [ "$CONFIRM_HAS_FILE" -eq 1 ]; then
    if [ "$ALLOW_UNCONFIRMED" = "1" ]; then
        UNCONFIRMED_ALLOWED=1
        echo "    Note: There are still ordinary files to be confirmed, click ALLOW_UNCONFIRMED=1 Release."
    else
        fail "There are still ordinary files waiting for manual confirmation (see above)" "First confirm whether these files contain personal data; after confirming that you want to keep them, use ALLOW_UNCONFIRMED=1 Rerun release."
    fi
fi

safe_file "$MANIFEST"
{
    echo "Microduck Replicate image list"
    echo "================================"
    echo "Build time(UTC): $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "Basemap file name: $BASE_IMG_NAME"
    echo "Base map sha256: $BASE_IMG_SHA256"
    echo "payload sha256: $PAYLOAD_SHA256"
    echo "Mirror script version: $IMAGE_VERSION"
    echo "payload of robotd sha256: $ROBOTD_SHA"
    echo "Studio version: $STUDIO_VERSION"
    echo "Studio Only the running files are installed (excluding tests/dev/docs)."
    echo "radxa Default password microduck(Only the local machine or key can be logged in sudo Use; please use it when logging in for the first time. passwd Change)."
    [ -z "$DEV_KEY_NOTE" ] || echo "$DEV_KEY_NOTE"
    echo ""
    echo "Delete (path relative to mirror root directory)"
    echo "--------------------------------"
    if [ -s "$DEL_LOG" ]; then
        sort -u "$DEL_LOG"
    else
        echo "(None)"
    fi
    echo ""
    echo "Add / Installation (path relative to image root directory)"
    echo "--------------------------------"
    if [ -s "$ADD_LOG" ]; then
        sort -u "$ADD_LOG"
    else
        echo "(None)"
    fi
    echo ""
    echo "Pending manual confirmation (no automatic deletion, please confirm whether personal data is included))"
    echo "--------------------------------"
    if [ -s "$TO_CONFIRM" ]; then
        cat "$TO_CONFIRM"
    else
        echo "(None)"
    fi
    if [ "$UNCONFIRMED_ALLOWED" -eq 1 ]; then
        echo "Note: This build uses ALLOW_UNCONFIRMED=1 The above ordinary file is released."
    fi
    echo ""
    echo "SSH Configuration warning (no automatic removal)"
    echo "--------------------------------"
    if [ -s "$SSH_WARN" ]; then
        while IFS= read -r line; do
            case "$line" in
                "$ROOT"/*) line=${line#"$ROOT"/} ;;
            esac
            echo "  $line"
        done < "$SSH_WARN"
    else
        echo "(None)"
    fi
    echo ""
    echo "License and model description: in the same directory open-source-licenses.txt, third-party.txt, model-notes.txt."
} > "$MANIFEST" || fail "Unable to write image manifest" "Check permissions."
chmod 0644 "$MANIFEST"
if [ "$(id -u)" -eq 0 ]; then
    chown 0:0 "$MANIFEST" || fail "Unable to set image list owner" "Check mounted rootfs."
fi

STEP="Residual Scan"
NAME_SCAN='kis''sqy'
echo "==> [9/9] Residual scanning (third-party author names, dangling links, deleted references)"
SCAN_START=$(date +%s)
: > "$WORK/name-leak.txt"
# Entire ROOT Scan all ordinary files, including binary files(-a); Not case sensitive, no need to -w.
find "$ROOT" -type f -exec grep -ailE "$NAME_SCAN" {} + >> "$WORK/name-leak.txt" 2>/dev/null || true
LC_ALL=C sort -u "$WORK/name-leak.txt" -o "$WORK/name-leak.txt"
if [ -s "$WORK/name-leak.txt" ]; then
    # The source list and model signature must be retained; only these two fixed files are excluded, and other paths continue to be checked..
    printf '%s\n' "$ROOT/usr/share/doc/microduck/model-notes.txt" \
        "$ROOT/usr/share/doc/microduck/payload.json" > "$WORK/name-scan-attribution.txt"
    grep -v -x -F -f "$WORK/name-scan-attribution.txt" "$WORK/name-leak.txt" > "$WORK/name-leak-left.txt" || true
    if [ -s "$WORK/name-leak-left.txt" ]; then
        echo "    Files still containing third-party author names: "
        sed 's/^/      - /' "$WORK/name-leak-left.txt"
        fail "There are still third-party author names remaining in the image." "Clear the above files, or apply-rootfs.sh Add deletion rules here."
    fi
fi
SCAN_END=$(date +%s)
echo "    Scanning time for third-party author names: $((SCAN_END - SCAN_START)) seconds"

: > "$WORK/dangling.txt"
: > "$WORK/link-dirs.txt"
: > "$WORK/link-list.txt"
for d in "$ROOT/etc/systemd/system" "$ROOT/etc/udev/rules.d"; do
    [ -d "$d" ] && printf '%s\n' "$d" >> "$WORK/link-dirs.txt"
done
for d in "$ROOT"/etc/cron*; do
    { [ -e "$d" ] || [ -L "$d" ]; } && printf '%s\n' "$d" >> "$WORK/link-dirs.txt"
done
while IFS= read -r d; do
    [ -n "$d" ] || continue
    find "$d" -type l -print >> "$WORK/link-list.txt" 2>/dev/null || true
done < "$WORK/link-dirs.txt"
if [ -s "$WORK/link-list.txt" ]; then
    while IFS= read -r l; do
        [ -n "$l" ] || continue
        t=$(readlink "$l") || continue
        case "$t" in
            # systemctl mask link, mounted rootfs None /dev/null, But not hanging
            /dev/null) continue ;;
            /*) target="$ROOT$t" ;;
            *) target="$(dirname "$l")/$t" ;;
        esac
        if [ ! -e "$target" ]; then
            printf '%s -> %s\n' "$l" "$t" >> "$WORK/dangling.txt"
        fi
    done < "$WORK/link-list.txt"
fi
if [ -s "$WORK/dangling.txt" ]; then
    echo "    Dangling link (press ROOT Analysis): "
    sed 's/^/      - /' "$WORK/dangling.txt"
    fail "There is a dangling link to a non-existent target." "Delete the link above, or delete the unit/Clean up together with rules."
fi

: > "$WORK/deleted-refs.txt"
if [ -s "$DELETE_LIST" ]; then
    "$PYTHON" - "$ROOT" "$DELETE_LIST" "$WORK/deleted-refs.txt" <<'PY' || fail "Failed to check for deleted references" "See above Python Error reported; fix it and try again."
import sys
from pathlib import Path

root, delete_list, out_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
deleted = {line.strip() for line in delete_list.read_text(encoding="utf-8").splitlines() if line.strip()}
# Search by the full path in the image(/opt/.../robotctl Deleted, cannot put /usr/local/bin/robotctl The formulation of is also included);
# Only deleted ones are systemd Only search by unit name(After=xxx.service The name is written, not the path.).
UNIT_SUFFIXES = (".service", ".socket", ".timer", ".path", ".target", ".mount")
needles = set()
for p in deleted:
    path = Path(p)
    try:
        rel = path.relative_to(root).as_posix()
    except ValueError:
        continue
    needles.add("/" + rel)
    if path.name.endswith(UNIT_SUFFIXES):
        needles.add(path.name)
bases = needles
dirs = [root / "etc/systemd", root / "etc/udev", root / "etc/sudoers.d"]
dirs += sorted((root / "etc").glob("cron*")) if (root / "etc").is_dir() else []
rows = set()
for directory in dirs:
    if not directory.exists():
        continue
    items = [directory] if directory.is_file() else list(directory.rglob("*"))
    for item in items:
        if not item.is_file() or item.is_symlink():
            continue
        if str(item) in deleted:
            continue
        try:
            data = item.read_bytes()
        except OSError:
            continue
        for base in bases:
            if base.encode("utf-8") in data:
                rows.add("%s Still quoted %s" % (item.relative_to(root).as_posix(), base))
out_path.write_text("".join(row + "\n" for row in sorted(rows)), encoding="utf-8")
PY
fi
if [ -s "$WORK/deleted-refs.txt" ]; then
    echo "    The following live files also reference deleted file names: "
    sed 's/^/      - /' "$WORK/deleted-refs.txt"
    fail "The file name in the delete list is still referenced in the live file" "Change the above unit/Rules, or delete the corresponding files together and try again.."
fi

STEP="Confirm opt There is no training product in the directory"
echo "    Check opt/robot/feetech-ft5-r5 Are there any training archives and model descriptions below?"
find "$ROOT/opt/robot/feetech-ft5-r5" \
    \( -name export-data.zip -o -name 'training-*.json' -o -name upstream-params \
       -o -name '*.pt' -o -name '*.ckpt' -o -name 'usage.md' \) \
    -print | LC_ALL=C sort > "$WORK/training-left.txt" 2>/dev/null || true
if [ -s "$WORK/training-left.txt" ]; then
    echo "    These training products still remain: "
    sed 's/^/      - /' "$WORK/training-left.txt"
    fail "opt The directory also contains instructions for use by the author of the training product or model." "from payload Remove these files from the apply-rootfs.sh Fill in and delete rules."
fi

STEP="Confirm that the official sound card initialization is complete"
echo "    Check whether the official sound card initialization file is complete"
AIC_UNIT=$ROOT/etc/systemd/system/aic3104-init.service
AIC_WANTS=$ROOT/etc/systemd/system/multi-user.target.wants/aic3104-init.service
AIC_SCRIPT=$ROOT/usr/local/bin/aic3104-init.sh
[ -f "$AIC_UNIT" ] || fail "Missing official sound card initialization unit: $(rel_path "$AIC_UNIT")" "aic3104-init.service It is an official document and cannot be deleted.."
[ -e "$AIC_WANTS" ] || [ -L "$AIC_WANTS" ] || fail "Lack of official sound card initialization enable Link: $(rel_path "$AIC_WANTS")" "multi-user.target.wants/aic3104-init.service Must be retained."
[ -f "$AIC_SCRIPT" ] || fail "Missing official sound card initialization script: $(rel_path "$AIC_SCRIPT")" "aic3104-init.sh It is an official document and cannot be deleted.."
AIC_MODE=$(stat -c '%a' "$AIC_SCRIPT") || fail "Unable to read official sound card initialization script permissions: $(rel_path "$AIC_SCRIPT")" "Check ROOT Is it readable?."
if [ "$AIC_MODE" != "755" ]; then
    if [ -n "${MSYS:-}${CYGWIN:-}" ]; then
        echo "    Note: Git Bash Not reserved Unix Permission bit(stat Report $AIC_MODE), Test environment skipped 0755 Accurate check."
    else
        fail "aic3104-init.sh Permission is not 0755: $AIC_MODE" "chmod 0755 $(rel_path "$AIC_SCRIPT") Retry later; official files should be executable."
    fi
fi
echo "    Official sound card initialization has been retained: aic3104-init.service, multi-user.target.wants Link, aic3104-init.sh(0755)"

if [ "$SOFTWARE_COMPONENTS_REQUESTED" -eq 1 ]; then
    STEP="Install signature software package and offline voice resources"
    echo "==> Install the same signed component package as the online upgrade"
    "$PYTHON" "$HERE/software_components.py" --root "$ROOT" \
        --package "$SOFTWARE_UPDATE_PACKAGE" --public-key "$SOFTWARE_UPDATE_PUBLIC_KEY" \
        --engine "$SOFTWARE_UPDATE_ENGINE" --resources "$VOICE_RESOURCES_DIR" \
        --engine-command-json "${SOFTWARE_UPDATE_ENGINE_COMMAND_JSON:-[]}" || \
        fail "Signed software component installation failed" "View the signature and resources of the shared upgrader hash Or installation error; do not bypass verification."
    printf '\n Software upgrades and local voice: Shared signature component installer used; see details software-components.json.\n' >> "$MANIFEST"
    printf '%s\n' 'Local Chinese sit-stand voice: Vosk small-cn-0.22(Apache-2.0); Source https://alphacephei.com/vosk/models .' \
        'ARM64/cp313 Dependencies and licenses come with /opt/microduck/resources/asr-deps Reserved together; resources hash See you resources-manifest.json.' \
        'Default R3 Click the switch; monitoring is turned off by default. After turning it on, it will identify and clearly sit down./Stand up and command is not freedom. AI Dialogue.' > "$DOC_DIR/Voice resource description.txt"
    chmod 0644 "$DOC_DIR/Voice resource description.txt"
fi

STEP="Complete"
echo "==> Complete"
echo "    ROOT: $ROOT"
echo "    Image list: $MANIFEST"
echo "    deleted $(wc -l < "$DEL_LOG" | tr -d '[:space:]') records added $(wc -l < "$ADD_LOG" | tr -d '[:space:]') records."
if [ -s "$SSH_WARN" ]; then
    echo "    Note: Yes $(wc -l < "$SSH_WARN" | tr -d '[:space:]') Article SSH Configuration warning, please handle manually."
fi
