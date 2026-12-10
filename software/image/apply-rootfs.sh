#!/bin/sh
# Install payload, Studio, and overlay onto a mounted rootfs directory, and sanitize it.
# Pure file operations: never touches loop devices and never uses chroot.
set -eu
LC_ALL=C
export LC_ALL

STEP=init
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
BASE_IMG_NAME=${BASE_IMG_NAME:-unknown}
BASE_IMG_SHA256=${BASE_IMG_SHA256:-unknown}
PAYLOAD_SHA256=${PAYLOAD_SHA256:-}
IMAGE_VERSION=${IMAGE_VERSION:-}
ALLOW_UNCONFIRMED=${ALLOW_UNCONFIRMED:-0}

usage() {
    echo "Usage: sh apply-rootfs.sh ROOT PAYLOAD_TGZ STUDIO_DIR OVERLAY_DIR" >&2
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
        echo "Error: script exited unexpectedly during [$STEP] (code $rc)." >&2
        echo "Action: review command output above and re-run after fixing. Files under ROOT may be partially updated." >&2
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
    [ -d "$parent" ] || fail "Target parent directory does not exist: $parent" "Verify ROOT layout or remount the image."
    real=$(cd "$parent" && pwd -P)
    case "$real" in
        "$ROOT"|"$ROOT"/*) ;;
        *) fail "Refusing operation outside ROOT: $p (resolved parent $real)" "Check for symlinks inside ROOT pointing outside." ;;
    esac
}

# Create directory (and missing parents) with mode 0755; reject any path resolving outside ROOT.
safe_dir() {
    dir=$1
    case "$dir" in
        "$ROOT"|"$ROOT"/*) ;;
        *) fail "Refusing to create directory outside ROOT: $dir" "Internal path error; inspect arguments." ;;
    esac
    probe=$dir
    while [ ! -e "$probe" ] && [ ! -L "$probe" ]; do
        parent=$(dirname "$probe")
        [ "$parent" != "$probe" ] || break
        probe=$parent
    done
    [ -d "$probe" ] || fail "Non-directory in path: $probe" "Check ROOT filesystem layout."
    real=$(cd "$probe" && pwd -P) || fail "Cannot resolve directory: $probe" "Check permissions."
    case "$real" in
        "$ROOT"|"$ROOT"/*) ;;
        *) fail "Refusing to write outside ROOT: ancestor $probe of $dir resolves to $real" "Remove external symlinks under ROOT and retry." ;;
    esac
    : > "$WORK/absent-dirs.txt"
    probe=$dir
    while [ ! -d "$probe" ] && [ "$probe" != "$ROOT" ] && [ "$probe" != "/" ]; do
        printf '%s\n' "$probe" >> "$WORK/absent-dirs.txt"
        probe=$(dirname "$probe")
    done
    mkdir -p "$dir" || fail "Failed creating directory: $dir" "Check ROOT writeability and disk space."
    if [ -s "$WORK/absent-dirs.txt" ]; then
        while IFS= read -r d; do
            [ -n "$d" ] || continue
            chmod 0755 "$d" || fail "Failed setting permissions on directory: $d" "Check ROOT permissions."
        done < "$WORK/absent-dirs.txt"
    fi
    real=$(cd "$dir" && pwd -P) || fail "Cannot enter directory: $dir" "Check permissions."
    case "$real" in
        "$ROOT"|"$ROOT"/*) ;;
        *) fail "Refusing write outside ROOT: $dir resolves to $real" "Clean up external symlinks under ROOT and retry." ;;
    esac
}

safe_file() {
    file=$1
    case "$file" in
        "$ROOT"/*) ;;
        *) fail "Refusing write outside ROOT: $file" "Internal path error; inspect arguments." ;;
    esac
    if [ "$file" = "$ROOT" ]; then
        fail "Refusing to overwrite ROOT itself" "Target must be a file inside ROOT."
    fi
    safe_dir "$(dirname "$file")"
    if [ -L "$file" ]; then
        echo "  Removing symlink before writing target: $file"
        add_del "$file"
        rm -f "$file" || fail "Failed removing symlink: $file" "Check permissions."
    fi
    if [ -d "$file" ]; then
        fail "Target is a directory, cannot overwrite as file: $file" "Check ROOT layout."
    fi
}

remove_path() {
    p=$1
    if [ ! -e "$p" ] && [ ! -L "$p" ]; then
        return 0
    fi
    case "$p" in
        "$ROOT"/*) ;;
        *) fail "Refusing deletion outside ROOT: $p" "Internal path error; inspect arguments." ;;
    esac
    if [ "$p" = "$ROOT" ]; then
        fail "Refusing deletion of ROOT itself" "Only specific paths inside ROOT may be deleted."
    fi
    assert_parent_in_root "$p"
    echo "  Deleting $p"
    add_del "$p"
    rm -rf "$p" || fail "Deletion failed: $p" "Check permissions; ROOT may be read-only."
}

truncate_regular_file() {
    p=$1
    safe_file "$p"
    : > "$p" || fail "Failed truncating file: $p" "Check permissions."
}

print_list() {
    label=$1
    file=$2
    if [ -s "$file" ]; then
        echo "    $label ($(wc -l < "$file" | tr -d '[:space:]') item(s)):"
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

find_openssl() {
    for c in openssl /opt/homebrew/opt/openssl@3/bin/openssl /opt/homebrew/opt/openssl/bin/openssl /usr/local/opt/openssl@3/bin/openssl; do
        if command -v "$c" >/dev/null 2>&1 && "$c" passwd -6 -salt 1234567890abcdef test >/dev/null 2>&1; then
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

file_uid_gid_mode() {
    stat -c '%u %g %a' "$1" 2>/dev/null || stat -f '%u %g %Lp' "$1"
}

file_mode_oct() {
    stat -c '%a' "$1" 2>/dev/null || stat -f '%Lp' "$1"
}

# Check CRLF byte-by-byte in Python (skipping files containing NUL or known binary extensions).
check_crlf_paths() {
    "$PYTHON" - "$WORK/crlf.txt" "$OVERLAY" "$STUDIO/deploy" "$STUDIO/run.py" <<'PY' || fail "CRLF scan failed" "Check read permissions under overlay and Studio."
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
    [ -e "$file" ] || [ -L "$file" ] || fail "Missing passwd file: $file" "Ensure base rootfs contains etc/passwd and etc/passwd-."
    safe_file "$file"
    [ -f "$file" ] || fail "Account file is not a regular file: $file" "Check ROOT/etc structure."
    "$PYTHON" - "$file" "$WORK/passwd.new" <<'PY' || fail "Failed updating radxa GECOS in $file" "Verify standard 7-field passwd format."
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
            raise SystemExit('radxa line does not have 7 fields')
        fields[4] = b'Microduck'
        lines[index] = b':'.join(fields) + cr
if seen != 1:
    raise SystemExit(f'expected exactly 1 radxa line, found {seen}')
Path(dst).write_bytes(b'\n'.join(lines))
PY
    cat "$WORK/passwd.new" > "$file" || fail "Failed writing $file" "Check permissions."
    echo "  Updated GECOS for radxa in $(rel_path "$file"): Microduck"
    add_add "$file"
}

set_radxa_password_hash() {
    file=$1
    hash=$2
    [ -e "$file" ] || fail "Missing shadow file: $file" "Ensure base rootfs contains etc/shadow."
    safe_file "$file"
    [ -f "$file" ] || fail "Shadow file is not a regular file: $file" "Check ROOT/etc structure."
    "$PYTHON" - "$file" "$WORK/shadow.new" "$hash" <<'PY' || fail "Failed updating radxa password hash in $file" "Verify standard 9-field shadow format."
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
            raise SystemExit("radxa line does not have 9 fields")
        fields[1] = new_hash
        lines[index] = b":".join(fields) + cr
if seen != 1:
    raise SystemExit(f"expected exactly 1 radxa line, found {seen}")
Path(dst).write_bytes(b"\n".join(lines))
PY
    cat "$WORK/shadow.new" > "$file" || fail "Failed writing $file" "Check permissions."
    echo "  Updated default radxa password hash in $(rel_path "$file")"
    add_add "$file"
}

set_updater_dev_keys_false() {
    file=$1
    [ -e "$file" ] || [ -L "$file" ] || fail "Missing updater config: $file" "Ensure base rootfs contains etc/robot/updater.toml."
    safe_file "$file"
    [ -f "$file" ] || fail "Updater config is not a regular file: $file" "Check ROOT/etc/robot structure."
    "$PYTHON" - "$file" "$WORK/updater.toml.new" <<'PY' || fail "Failed updating allow_dev_keys in $file" "Verify exactly one allow_dev_keys assignment exists."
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
    raise SystemExit(f'expected exactly 1 allow_dev_keys line, found {len(matches)}')
index, match, cr = matches[0]
lines[index] = match.group(1) + b'false' + match.group(3) + cr
Path(dst).write_bytes(b'\n'.join(lines))
PY
    if cmp -s "$file" "$WORK/updater.toml.new"; then
        echo "  $(rel_path "$file") already sets allow_dev_keys = false"
    else
        cat "$WORK/updater.toml.new" > "$file" || fail "Failed writing updater config: $file" "Check permissions."
        echo "  Updated $(rel_path "$file"): allow_dev_keys = false"
        add_add "$file"
    fi
}

prune_dev_keys() {
    dir=$1
    [ -d "$dir" ] || fail "Missing trusted_keys directory: $dir" "Ensure etc/robot/trusted_keys exists in base rootfs."
    dev_keys=$WORK/dev-keys.txt
    find "$dir" -mindepth 1 -maxdepth 1 -name '*.dev.pub' -print | LC_ALL=C sort > "$dev_keys" \
        || fail "Failed listing developer public keys: $dir" "Check permissions."
    print_list "Removing developer signing keys" "$dev_keys"
    while IFS= read -r p; do
        [ -n "$p" ] || continue
        remove_path "$p"
    done < "$dev_keys"
    release_keys=$WORK/release-keys.txt
    find "$dir" -mindepth 1 -maxdepth 1 -type f -name 'release-*.pub' -print | LC_ALL=C sort > "$release_keys" \
        || fail "Failed listing release public keys: $dir" "Check permissions."
    if [ ! -s "$release_keys" ]; then
        fail "No release-*.pub found in $dir" "Updater requires at least one release key; restore official release keys before retrying."
    fi
    echo "    Retained release signing keys:"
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
    raise SystemExit('payload.json missing files array')
for item in files:
    path = item['path']
    digest = item['sha256']
    size = int(item['size'])
    if '\t' in path or '\n' in path:
        raise SystemExit('payload path contains tab or newline')
    print(f'{path}\t{digest}\t{size}')
PY
        then
            tr -d '\r' < "$WORK/manifest.raw" > "$out"
        fi
    fi
    if [ ! -s "$out" ]; then
        echo "    Notice: Python failed parsing payload.json, falling back to awk." >&2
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
    [ -s "$out" ] || fail "Unable to parse payload.json" "Regenerate with capture-payload.sh or install Python 3.11+."
}

verify_manifest() {
    base=$1
    label=$2
    while IFS=$(printf '\t') read -r rel expected size; do
        case "$rel" in
            ""|/*|*".."*) fail "Unsafe path in payload manifest: $rel" "Regenerate payload." ;;
        esac
        target=$base/$rel
        if [ ! -e "$target" ] && [ ! -L "$target" ]; then
            fail "Missing file in $label: $rel" "Re-run capture-payload.sh or check tgz integrity."
        fi
        if [ -L "$target" ]; then
            fail "Unexpected symlink in $label: $rel" "Symlinks are forbidden inside payload; regenerate payload."
        fi
        actual=$(sha256_of "$target")
        if [ "$actual" != "$expected" ]; then
            fail "sha256 mismatch in $label for $rel (expected $expected, got $actual)" "Re-transfer payload and verify integrity."
        fi
        actual_size=$(size_of "$target")
        if [ "$actual_size" != "$size" ]; then
            fail "Size mismatch in $label for $rel (expected $size, got $actual_size)" "Re-transfer payload."
        fi
    done < "$WORK/files.tsv"
}

put_file() {
    src=$1
    dst=$2
    mode=$3
    [ -f "$src" ] || fail "Missing source file: $src" "Check completeness of STUDIO_DIR/deploy."
    safe_file "$dst"
    mkdir -p "$(dirname "$dst")" || fail "Failed creating parent directory for $dst" "Check permissions."
    if [ "$(id -u)" -eq 0 ]; then
        install -m "$mode" -o 0 -g 0 "$src" "$dst" || fail "Failed installing file: $dst" "Check ROOT writeability and disk space."
    else
        install -m "$mode" "$src" "$dst" || fail "Failed installing file: $dst" "Check ROOT writeability and disk space."
    fi
    add_add "$dst"
}

write_commissioning_dropin() {
    src=$STAGE/etc/systemd/system/robotd.service.d/zzzz-r17-0151.conf
    dst=$SYSTEMD/robotd.service.d/zzzz-zz-microduck-commissioning.conf
    [ -f "$src" ] || fail "Payload missing robotd drop-in: etc/systemd/system/robotd.service.d/zzzz-r17-0151.conf" "Re-run capture-payload.sh; payload incomplete."
    "$PYTHON" - "$src" "$WORK/commissioning.conf" <<'PY' || fail "Failed generating factory commissioning drop-in from zzzz-r17-0151.conf" "Ensure zzzz-r17-0151.conf has exactly one non-empty ExecStart= without --commissioning."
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
    raise SystemExit("Expected exactly 1 non-empty ExecStart= line in zzzz-r17-0151.conf, found %d" % len(exec_lines))
command = exec_lines[0]
if re.search(r"(^|\s)--commissioning(\s|$)", command):
    raise SystemExit("zzzz-r17-0151.conf already passes --commissioning")
text = (
    "# Microduck image: start robotd in commissioning mode (--commissioning) from factory.\n"
    "# microduck-helper removes this file after hardware write-in succeeds to enable normal motion.\n"
    "[Service]\n"
    "ExecStart=\n"
    "ExecStart=" + command + " --commissioning\n"
)
Path(dst).write_text(text, encoding="utf-8", newline="\n")
PY
    safe_file "$dst"
    cp -f "$WORK/commissioning.conf" "$dst" || fail "Failed writing commissioning drop-in: $dst" "Check ROOT writeability and space."
    chmod 0644 "$dst" || fail "Failed setting permissions on $dst" "Check ROOT filesystem permissions."
    if [ "$(id -u)" -eq 0 ]; then
        chown 0:0 "$dst" || fail "Failed setting owner on $dst (root:root)" "Check ROOT filesystem ownership support."
    fi
    add_add "$dst"
    echo "    Wrote factory commissioning drop-in: $(rel_path "$dst")"
}

make_enable_link() {
    target=$1
    link=$2
    safe_file "$link"
    if ! ln -s "$target" "$link" 2>/dev/null; then
        if [ "$target" = "/dev/null" ]; then
            : > "$link" || fail "Failed masking unit link: $link" "Check permissions."
        else
            source_file=$ROOT$target
            [ -f "$source_file" ] || fail "Unit file missing, cannot enable: $target" "Check OVERLAY_DIR or systemd unit paths."
            cp -f "$source_file" "$link" || fail "Failed creating link: $link" "Check permissions."
        fi
        echo "  Notice: host cannot create symlinks; created fallback copy for $link"
    fi
    echo "  Created symlink $link -> $target"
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
                print key "\t" val "\t" label ":" FNR ": " raw "\t" label
        }
    ' "$file" >> "$WORK/ssh-records.txt"
}

ssh_audit() {
    main=$ROOT/etc/ssh/sshd_config
    : > "$WORK/ssh-records.txt"
    : > "$SSH_WARN"
    if [ ! -f "$main" ]; then
        echo "  Warning: main sshd_config missing ($main); inspect SSH configuration manually."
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
    ssh_file_records "$WORK/ssh-main-before" "sshd_config(before Include)"
    if [ -d "$ROOT/etc/ssh/sshd_config.d" ]; then
        find "$ROOT/etc/ssh/sshd_config.d" -maxdepth 1 -type f -name '*.conf' -print | sort > "$WORK/ssh-dropins.txt" || true
        while IFS= read -r f; do
            [ -n "$f" ] || continue
            ssh_file_records "$f" "sshd_config.d/$(basename "$f")"
        done < "$WORK/ssh-dropins.txt"
    fi
    ssh_file_records "$WORK/ssh-main-after" "sshd_config(after Include)"
    # sshd uses first-match semantics; only flag unexpected overrides preceding or weakening policy.
    awk -F'\t' '!seen[$1]++ && $2 != "no" && $4 != "sshd_config.d/10-microduck.conf" { print $3 }' "$WORK/ssh-records.txt" > "$SSH_WARN"
}

clean_log_dir() {
    dir=$1
    [ -d "$dir" ] || return 0
    if [ -d "$dir/journal" ]; then
        find "$dir/journal" -mindepth 1 -maxdepth 1 -print > "$WORK/journal.txt" || true
        if [ -s "$WORK/journal.txt" ]; then
            echo "    Removing contents of $dir/journal:"
            sed 's/^/      - /' "$WORK/journal.txt"
            while IFS= read -r p; do
                remove_path "$p"
            done < "$WORK/journal.txt"
        fi
    fi
    find "$dir" -type f ! -path "$dir/journal/*" -print > "$WORK/log-files.txt" || true
    if [ -s "$WORK/log-files.txt" ]; then
        echo "    Truncating $(wc -l < "$WORK/log-files.txt" | tr -d '[:space:]') log file(s) in $dir:"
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

[ -n "$ROOT_ARG" ] || fail "ROOT must not be empty" "Pass mounted rootfs directory."
[ "$ROOT_ARG" != "/" ] || fail "ROOT cannot be /" "Never target the running host filesystem."
[ -d "$ROOT_ARG" ] || fail "ROOT is not a directory: $ROOT_ARG" "Mount p1 of the image first."
ROOT=$(cd "$ROOT_ARG" && pwd -P)
case "$ROOT" in
    /|//|///) fail "ROOT resolved to host root: $ROOT" "Use an isolated mount directory." ;;
esac

[ -f "$PAYLOAD_ARG" ] || fail "Payload archive missing: $PAYLOAD_ARG" "Run capture-payload.sh first and check path."
PAYLOAD=$(cd "$(dirname "$PAYLOAD_ARG")" && pwd -P)/$(basename "$PAYLOAD_ARG")
[ -d "$STUDIO_ARG" ] || fail "STUDIO_DIR does not exist: $STUDIO_ARG" "Point to software/studio."
STUDIO=$(cd "$STUDIO_ARG" && pwd -P)
[ -d "$OVERLAY_ARG" ] || fail "OVERLAY_DIR does not exist: $OVERLAY_ARG" "Point to software/image/overlay."
OVERLAY=$(cd "$OVERLAY_ARG" && pwd -P)
HERE=$(cd "$(dirname "$0")" && pwd -P)
SOFTWARE_COMPONENTS_REQUESTED=0
if [ -n "${SOFTWARE_UPDATE_PACKAGE:-}${SOFTWARE_UPDATE_PUBLIC_KEY:-}${SOFTWARE_UPDATE_ENGINE:-}${VOICE_RESOURCES_DIR:-}" ]; then
    SOFTWARE_COMPONENTS_REQUESTED=1
    [ -f "${SOFTWARE_UPDATE_PACKAGE:-}" ] && [ -f "${SOFTWARE_UPDATE_PUBLIC_KEY:-}" ] && \
        [ -f "${SOFTWARE_UPDATE_ENGINE:-}" ] && [ -f "${VOICE_RESOURCES_DIR:-}/resources-manifest.json" ] || \
        fail "Incomplete software component inputs" "Provide valid SOFTWARE_UPDATE_PACKAGE, SOFTWARE_UPDATE_PUBLIC_KEY, SOFTWARE_UPDATE_ENGINE, and VOICE_RESOURCES_DIR."
    [ -f "$HERE/software_components.py" ] && [ -f "$HERE/../updater/bootstrap.py" ] || \
        fail "Missing shared component installer" "Run from complete repository containing software/updater and software/image."
fi
CAL_SRC=$HERE/calib/hd1910-calibration.option-a.toml
UPSTREAM_NOTE_MD=$(printf '\344\275\277\347\224\250\350\257\264\346\230\216.md')

if [ -z "$IMAGE_VERSION" ]; then
    if command -v git >/dev/null 2>&1 && IMAGE_VERSION=$(git -C "$HERE" rev-parse --short HEAD 2>/dev/null); then
        if [ -n "$(git -C "$HERE" status --porcelain -- . 2>/dev/null)" ]; then
            IMAGE_VERSION="$IMAGE_VERSION-dirty"
        fi
    else
        IMAGE_VERSION=unknown
    fi
fi

STEP="Check arguments and ROOT boundaries"
echo "==> [0/9] Check arguments and ROOT boundaries"
MISSING_TOOLS=
for tool in tar sha256sum awk sed find grep cmp cp mkdir chmod chown install ln dirname basename readlink date mktemp rm mv sort tr wc stat openssl; do
    command -v "$tool" >/dev/null 2>&1 || MISSING_TOOLS="$MISSING_TOOLS $tool"
done
[ -z "$MISSING_TOOLS" ] || fail "Missing required tools: $MISSING_TOOLS" "Install coreutils, tar, grep, openssl and retry."
PYTHON=$(find_python) || PYTHON=
[ -n "$PYTHON" ] || fail "No Python 3.11+ interpreter with tomllib found" "Install Python >= 3.11 and retry."

[ -e "$ROOT/etc" ] || fail "ROOT does not look like a rootfs (missing etc/)" "Confirm ROOT points to image partition p1."
[ -e "$ROOT/etc/systemd/system/basic.target.wants/armbian-resize-filesystem.service" ] || [ -L "$ROOT/etc/systemd/system/basic.target.wants/armbian-resize-filesystem.service" ] || fail "Missing basic.target.wants/armbian-resize-filesystem.service" "First-boot SD card auto-expansion would fail; confirm base image is Armbian."
[ ! -e "$ROOT/root/.no_rootfs_resize" ] || fail "Found root/.no_rootfs_resize" "Remove .no_rootfs_resize so first boot expands the root partition."

for d in etc opt var home usr root tmp boot; do
    if [ -d "$ROOT/$d" ]; then
        real_d=$(cd "$ROOT/$d" && pwd -P)
        case "$real_d" in
            "$ROOT"|"$ROOT"/*) ;;
            *) fail "ROOT/$d escapes ROOT: $real_d" "Inspect symlinks in base rootfs before continuing." ;;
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
        STUDIO_VERSION="unknown"
    fi
fi

WORK=$(mktemp -d "${TMPDIR:-/tmp}/microduck-apply.XXXXXX") || fail "Failed creating temporary workspace" "Check TMPDIR and disk space."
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

STEP="Check overlay and Studio line endings"
echo "    Scanning overlay, Studio/deploy, and run.py for CR characters"
: > "$WORK/crlf.txt"
check_crlf_paths
if [ -s "$WORK/crlf.txt" ]; then
    echo "    CRLF files found (will fail on Linux shebangs):"
    sed 's/^/      - /' "$WORK/crlf.txt"
    fail "CRLF line endings detected in overlay or Studio" "Re-checkout with git config core.autocrlf false or convert with dos2unix."
fi

if [ -z "$PAYLOAD_SHA256" ]; then
    PAYLOAD_SHA256=$(sha256_of "$PAYLOAD") || fail "Failed hashing payload: $PAYLOAD" "Check permissions and disk."
fi

STEP="Extract payload and verify sha256"
echo "==> [1/9] Extract payload and verify sha256"
PAYLOAD_META=$WORK/payload-meta.tsv
: > "$PAYLOAD_META"
for rel in etc/robot/feetech-ft5/robotd.toml etc/robot/feetech-ft5/robotd.saved.toml; do
    if [ -f "$ROOT/$rel" ]; then
        meta=$(file_uid_gid_mode "$ROOT/$rel") || fail "Failed reading file attributes: $ROOT/$rel" "Check ROOT readability."
    else
        meta='0 0 644'
    fi
    printf '%s\t%s\n' "$rel" "$meta" >> "$PAYLOAD_META"
done

tar -xzf "$PAYLOAD" -C "$STAGE" --numeric-owner || fail "Failed extracting payload" "Verify archive integrity and free space."
[ -f "$STAGE/payload.json" ] || fail "Payload archive missing payload.json" "Regenerate with capture-payload.sh."
manifest_to_tsv "$STAGE/payload.json" "$WORK/files.tsv"
verify_manifest "$STAGE" "staging directory"

if find "$STAGE" -type l -print | grep -q .; then
    echo "    Symlinks in payload:"
    find "$STAGE" -type l -print | sed 's/^/      - /'
    fail "Symlinks are forbidden inside payload" "Regenerate payload."
fi
if find "$STAGE" ! -type d ! -type f ! -path "$STAGE" -print | grep -q .; then
    echo "    Non-regular files in payload:"
    find "$STAGE" ! -type d ! -type f ! -path "$STAGE" -print | sed 's/^/      - /'
    fail "Unexpected special files in payload" "Regenerate payload."
fi
(
    cd "$STAGE"
    find . -type f ! -name payload.json | sed 's|^\./||' | sort
) > "$WORK/stage-files.txt"
awk -F'\t' '{print $1}' "$WORK/files.tsv" | sort -u > "$WORK/manifest-files.txt"
comm -13 "$WORK/manifest-files.txt" "$WORK/stage-files.txt" > "$WORK/extra-files.txt" || true
if [ -s "$WORK/extra-files.txt" ]; then
    echo "    Unlisted files in payload:"
    sed 's/^/      - /' "$WORK/extra-files.txt"
    fail "Payload contains files unlisted in payload.json" "Rebuild cleanly via capture-payload.sh."
fi

while IFS=$(printf '\t') read -r rel _expected _size; do
    [ -n "$rel" ] || continue
    safe_dir "$ROOT/$(dirname "$rel")"
done < "$WORK/files.tsv"

tar -cf "$WORK/payload.tar" -C "$STAGE" --numeric-owner --exclude='./payload.json' . || fail "Failed repacking payload tarball" "Check temp disk space."
( cd "$ROOT" && find . -type d ) | sort > "$WORK/dirs-before.txt"
TAR_NO_OVERWRITE_DIR=
if tar --help 2>&1 | grep -q -- '--no-overwrite-dir'; then
    TAR_NO_OVERWRITE_DIR=--no-overwrite-dir
else
    : > "$WORK/dirs-modes.tsv"
    while IFS= read -r d; do
        [ -n "$d" ] || continue
        printf '%s\t%s\n' "$d" "$(file_mode_oct "$ROOT/$d")" >> "$WORK/dirs-modes.tsv"
    done < "$WORK/dirs-before.txt"
fi
tar -C "$ROOT" $TAR_NO_OVERWRITE_DIR --numeric-owner -xpf "$WORK/payload.tar" || fail "Failed extracting payload into ROOT" "Check ROOT permissions and free space."
if [ -z "$TAR_NO_OVERWRITE_DIR" ] && [ -s "$WORK/dirs-modes.tsv" ]; then
    while IFS=$(printf '\t') read -r d m; do
        [ -n "$d" ] && [ -n "$m" ] || continue
        chmod "$m" "$ROOT/$d" || true
    done < "$WORK/dirs-modes.tsv"
fi
( cd "$ROOT" && find . -type d ) | sort > "$WORK/dirs-after.txt"
comm -13 "$WORK/dirs-before.txt" "$WORK/dirs-after.txt" > "$WORK/dirs-new.txt" || true
while IFS= read -r d; do
    [ -n "$d" ] || continue
    chmod 0755 "$ROOT/$d" || fail "Failed setting permissions on $ROOT/$d" "Check ROOT writeability."
done < "$WORK/dirs-new.txt"
while IFS=$(printf '\t') read -r rel meta; do
    [ -n "$rel" ] || continue
    set -- $meta
    [ "$#" -eq 3 ] || fail "Invalid stat metadata for $rel ($meta)" "Check stat output."
    uid=$1 gid=$2 mode=$3
    dst=$ROOT/$rel
    [ -f "$dst" ] || fail "Missing payload file after extraction: $dst" "Verify payload completeness."
    if ! chown "$uid:$gid" "$dst" 2>/dev/null; then
        if [ "$(id -u)" -eq 0 ]; then
            fail "Failed setting ownership on $dst ($uid:$gid)" "Check ROOT chown support."
        fi
    fi
    chmod "$mode" "$dst" || fail "Failed setting permissions on $dst ($mode)" "Check ROOT filesystem."
done < "$PAYLOAD_META"
verify_manifest "$ROOT" "ROOT"
STEP="Write factory commissioning drop-in"
write_commissioning_dropin
STEP="Extract payload and verify sha256"
cp -f "$STAGE/payload.json" "$WORK/payload.json"
ROBOTD_SHA=$(awk -F'"' '/"robotd_sha256"/ {for (i=1;i<=NF;i++) if ($i=="robotd_sha256") {print $(i+2); exit}}' "$WORK/payload.json")
if [ -z "$ROBOTD_SHA" ] && [ -f "$ROOT/opt/robot/feetech-ft5-r5/robotd" ]; then
    ROBOTD_SHA=$(sha256_of "$ROOT/opt/robot/feetech-ft5-r5/robotd")
fi
echo "    Payload installed into ROOT with verified sha256."

STEP="Remove third-party legacy units and identifiers"
echo "==> [2/9] Remove legacy third-party services and artifacts"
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
    echo "    Removing legacy ALSA mixer state (prevents overriding aic3104-init volume): $(rel_path "$ASOUND_STATE")"
    cat "$ASOUND_STATE" 2>/dev/null | sed 's/^/      /' || true
    remove_path "$ASOUND_STATE"
fi

queue_delete "$ROOT/etc/microduck-v112-image.txt"
queue_delete "$ROOT/home/radxa/microduck-public-image.sh"
queue_delete "$ROOT/home/radxa/microduck-public-image-R5.sh"

STEP="Harden updater trust"
echo "    Restricting updater trust to release signing keys"
set_updater_dev_keys_false "$ROOT/etc/robot/updater.toml"
prune_dev_keys "$ROOT/etc/robot/trusted_keys"
STEP="Remove third-party legacy units and identifiers"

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
    LC_ALL=C sort -u "$WORK/manifest-files.txt" > "$WORK/manifest-files.C.txt"
    for sub in models roller onnxruntime; do
        [ -d "$OPT/$sub" ] || continue
        ( cd "$ROOT" && find "opt/robot/feetech-ft5-r5/$sub" ! -type d -print ) | LC_ALL=C sort -u > "$WORK/opt-$sub.txt"
        LC_ALL=C comm -23 "$WORK/opt-$sub.txt" "$WORK/manifest-files.C.txt" | sed "s|^|$ROOT/|" >> "$DELETE_LIST"
    done
    for sub in models roller; do
        [ -d "$OPT/$sub" ] || continue
        find "$OPT/$sub" -type f -name "$UPSTREAM_NOTE_MD" -print >> "$DELETE_LIST" || true
    done
fi

sort -u "$DELETE_LIST" -o "$DELETE_LIST"
if [ -s "$DELETE_LIST" ]; then
    echo "    Deleting $(wc -l < "$DELETE_LIST" | tr -d '[:space:]') legacy item(s):"
    sed 's/^/      - /' "$DELETE_LIST"
    while IFS= read -r p; do
        remove_path "$p"
    done < "$DELETE_LIST"
else
    echo "    No legacy services or files required deletion."
fi
for sub in models roller onnxruntime; do
    [ -d "$OPT/$sub" ] || continue
    while :; do
        find "$OPT/$sub" -mindepth 1 -type d -empty -print > "$WORK/opt-empty.txt" || true
        [ -s "$WORK/opt-empty.txt" ] || break
        while IFS= read -r d; do
            [ -n "$d" ] || continue
            echo "  Removing empty directory $d"
            add_del "$d"
            rmdir "$d" || fail "Failed removing empty directory: $d" "Check permissions; ROOT may be read-only."
        done < "$WORK/opt-empty.txt"
    done
done
for d in "$SYSTEMD/alsa-restore.service.d" "$SYSTEMD/alsa-state.service.d"; do
    if [ -d "$d" ] && [ -z "$(ls -A "$d" 2>/dev/null)" ]; then
        echo "  Removing empty directory $d"
        add_del "$d"
        rmdir "$d" || true
    fi
done

EXTLINUX=$ROOT/boot/extlinux/extlinux.conf
if [ -f "$EXTLINUX" ]; then
    changed_extlinux=0
    if grep -q '^menu title' "$EXTLINUX"; then
        safe_file "$EXTLINUX"
        awk 'BEGIN { done=0 }
             /^menu title/ && !done { print "menu title Microduck (Radxa U-Boot)"; done=1; next }
             { print }' "$EXTLINUX" > "$WORK/extlinux.new"
        cat "$WORK/extlinux.new" > "$EXTLINUX" || fail "Failed updating extlinux.conf menu title" "Check permissions."
        echo "  Updated first extlinux.conf menu title: Microduck (Radxa U-Boot)"
        changed_extlinux=1
    else
        echo "  Notice: no menu title line found in extlinux.conf; left unchanged."
    fi
    if grep -Eq '^[[:space:]]*append[[:space:]]+' "$EXTLINUX"; then
        safe_file "$EXTLINUX"
        "$PYTHON" - "$EXTLINUX" "$WORK/extlinux.quiet" <<'PY' || fail "Failed updating extlinux.conf kernel cmdline" "Check extlinux.conf format."
import sys
from pathlib import Path

src, dst = sys.argv[1], sys.argv[2]
lines = Path(src).read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
out = []
for raw in lines:
    stripped = raw.lstrip()
    if stripped.startswith("append "):
        ending = raw[len(raw.rstrip("\r\n")):]
        body = raw.rstrip("\r\n")
        tokens = body.split()
        if "quiet" not in tokens:
            body += " quiet"
        if not any(t.startswith("loglevel=") for t in tokens):
            body += " loglevel=3"
        out.append(body + ending)
    else:
        out.append(raw)
Path(dst).write_text("".join(out), encoding="utf-8")
PY
        if ! cmp -s "$EXTLINUX" "$WORK/extlinux.quiet"; then
            cat "$WORK/extlinux.quiet" > "$EXTLINUX" || fail "Failed writing quiet cmdline to extlinux.conf" "Check permissions."
            echo "  Added quiet loglevel=3 to extlinux.conf append line(s)"
            changed_extlinux=1
        fi
    fi
    if [ "$changed_extlinux" -eq 1 ]; then
        add_add "$EXTLINUX"
    fi
fi

# Mask serial-getty@ttyFIQ0.service if enabled/present in getty.target.wants (prevents 90s ttyFIQ0 boot timeout).
remove_path "$SYSTEMD/getty.target.wants/serial-getty@ttyFIQ0.service"
make_enable_link /dev/null "$SYSTEMD/serial-getty@ttyFIQ0.service"

STEP="Install Studio and microduck-helper"
echo "==> [3/9] Install Studio and root helper"
RADXA_LINE=$(awk -F: '$1=="radxa" {print $3 ":" $4; exit}' "$ROOT/etc/passwd")
[ -n "$RADXA_LINE" ] || fail "Missing radxa account in ROOT/etc/passwd" "Confirm base rootfs contains radxa uid/gid."
rewrite_radxa_gecos "$ROOT/etc/passwd"
rewrite_radxa_gecos "$ROOT/etc/passwd-"

STEP="Set default radxa password"
OPENSSL_BIN=$(find_openssl) || OPENSSL_BIN=openssl
SALT=$("$OPENSSL_BIN" rand -hex 8) || fail "Failed generating salt" "Verify openssl is installed."
[ "${#SALT}" -eq 16 ] || fail "Unexpected salt length: $SALT" "Check openssl rand output."
RADXA_HASH=$("$OPENSSL_BIN" passwd -6 -salt "$SALT" microduck) || fail "Failed hashing default password" "Verify openssl supports passwd -6."
case "$RADXA_HASH" in
    '$6$'*) ;;
    *) fail "Unexpected crypt hash format: $RADXA_HASH" "Check openssl passwd -6 output." ;;
esac
set_radxa_password_hash "$ROOT/etc/shadow" "$RADXA_HASH"
if [ -e "$ROOT/etc/shadow-" ] || [ -L "$ROOT/etc/shadow-" ]; then
    set_radxa_password_hash "$ROOT/etc/shadow-" "$RADXA_HASH"
else
    echo "    Notice: base rootfs has no etc/shadow-; updated etc/shadow only."
fi
STEP="Install Studio and microduck-helper"

STUDIO_DEST=$ROOT/home/radxa/studio-dev
if [ -e "$STUDIO_DEST" ] || [ -L "$STUDIO_DEST" ]; then
    echo "    Clearing existing $STUDIO_DEST"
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
[ -f "$STUDIO/run.py" ] || fail "STUDIO_DIR missing run.py: $STUDIO" "Point to software/studio."
[ -d "$STUDIO/deploy" ] || fail "STUDIO_DIR missing deploy/: $STUDIO" "Verify Studio files are complete."
(
    cd "$STUDIO"
    TAR_ANCHORED=
    if tar --help 2>&1 | grep -q -- '--anchored'; then
        TAR_ANCHORED=--anchored
    fi
    tar -cf "$STUDIO_TAR" --numeric-owner $TAR_ANCHORED \
        --exclude='*/__pycache__' --exclude='*.pyc' $STUDIO_MEMBERS
) || fail "Failed archiving STUDIO_DIR" "Check permissions under STUDIO_DIR."
tar -xpf "$STUDIO_TAR" -C "$STUDIO_DEST" --numeric-owner || fail "Failed extracting Studio" "Check ROOT free space."
find "$STUDIO_DEST" -type d -exec chmod 0755 {} \; || fail "Failed setting Studio directory modes" "Check ROOT writeability."
find "$STUDIO_DEST" -type f -exec chmod 0644 {} \; || fail "Failed setting Studio file modes" "Check ROOT writeability."
if ! chown -R "$RADXA_LINE" "$STUDIO_DEST" 2>/dev/null; then
    if [ "$(id -u)" -eq 0 ]; then
        fail "Failed setting Studio owner to radxa ($RADXA_LINE)" "Check ROOT chown support."
    fi
    echo "    Warning: running unprivileged, skipping radxa chown for Studio."
fi
add_add "$STUDIO_DEST"

put_file "$STUDIO/deploy/microduck-helper" "$ROOT/usr/local/sbin/microduck-helper" 0755
put_file "$STUDIO/deploy/zzzz-studio-bus.conf" "$SYSTEMD/robotd.service.d/zzzz-studio-bus.conf" 0644
put_file "$STUDIO/deploy/sudoers-microduck-studio" "$ROOT/etc/sudoers.d/microduck-studio" 0440
put_file "$STUDIO/deploy/microduck-studio.service" "$SYSTEMD/microduck-studio.service" 0644

if command -v visudo >/dev/null 2>&1; then
    if visudo -cf "$ROOT/etc/sudoers.d/microduck-studio" >/dev/null 2>&1; then
        echo "    Verified sudoers syntax with visudo -cf."
    else
        remove_path "$ROOT/etc/sudoers.d/microduck-studio"
        fail "sudoers syntax error: $ROOT/etc/sudoers.d/microduck-studio" "Inspect deploy/sudoers-microduck-studio."
    fi
else
    echo "    Notice: visudo not available on host; skipped sudoers check."
fi

make_enable_link /etc/systemd/system/microduck-studio.service \
    "$SYSTEMD/multi-user.target.wants/microduck-studio.service"

STEP="Install OVERLAY and enable.list"
echo "==> [4/9] Install OVERLAY and process enable.list"
if find "$OVERLAY" -type l -print | grep -q .; then
    find "$OVERLAY" -type l -print | sed 's/^/      - /'
    fail "OVERLAY_DIR contains symlinks" "Only regular files are permitted in overlay."
fi
: > "$WORK/overlay-modes.tsv"
if [ -f "$OVERLAY/modes.list" ]; then
    awk 'NF >= 2 && $1 !~ /^#/ { p=$1; sub(/^\.\//, "", p); print p "\t" $2 }' "$OVERLAY/modes.list" > "$WORK/overlay-modes.tsv"
    while IFS=$(printf '\t') read -r p m; do
        [ -n "$p" ] || continue
        case "$m" in
            [0-7][0-7][0-7]|[0-7][0-7][0-7][0-7]) ;;
            *) fail "Invalid mode in modes.list: $p $m" "Use 3 or 4 octal digits such as 0755." ;;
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
    mkdir -p "$(dirname "$dst")" || fail "Failed creating directory for overlay file: $dst" "Check permissions."
    if [ "$(id -u)" -eq 0 ]; then
        install -m "$mode" -o 0 -g 0 "$OVERLAY/$rel" "$dst" || fail "Failed installing overlay file: $dst" "Check permissions and space."
    else
        install -m "$mode" "$OVERLAY/$rel" "$dst" || fail "Failed installing overlay file: $dst" "Check permissions and space."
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
                echo "    Warning: skipping non-unit entry in enable.list: $line"
                continue
                ;;
        esac
        if [ -f "$SYSTEMD/$unit" ]; then
            target=/etc/systemd/system/$unit
        elif [ -f "$ROOT/usr/lib/systemd/system/$unit" ]; then
            target=/usr/lib/systemd/system/$unit
        else
            fail "Unit listed in enable.list missing: $unit" "Check OVERLAY_DIR unit paths."
        fi
        make_enable_link "$target" "$SYSTEMD/multi-user.target.wants/$unit"
        echo "    Enabled: $unit"
    done < "$OVERLAY/enable.list"
else
    echo "    No enable.list found in OVERLAY."
fi

if [ -f "$ROOT/usr/lib/systemd/system/ssh.service" ]; then
    make_enable_link /usr/lib/systemd/system/ssh.service "$SYSTEMD/sshd.service"
fi

STEP="Audit sshd configuration"
echo "==> [5/9] Audit sshd configuration"
ssh_audit
if [ -s "$SSH_WARN" ]; then
    echo "    Warning: unexpected SSH configuration overrides found (not auto-removed):"
    sed 's/^/      /' "$SSH_WARN"
else
    echo "    No unexpected sshd overrides found preceding or weakening policy."
fi

STEP="Clean machine-id, logs, history, and temp state"
echo "==> [6/9] Clean machine-id, logs, history, and temporary state"
safe_file "$ROOT/etc/machine-id"
: > "$ROOT/etc/machine-id"
chmod 0644 "$ROOT/etc/machine-id"
echo "  Cleared $ROOT/etc/machine-id"
add_add "$ROOT/etc/machine-id"
remove_path "$ROOT/var/lib/dbus/machine-id"

if [ -d "$ROOT/etc/ssh" ]; then
    find "$ROOT/etc/ssh" -maxdepth 1 -name 'ssh_host_*' -print > "$WORK/ssh-host-keys.txt" || true
    if [ -s "$WORK/ssh-host-keys.txt" ]; then
        echo "    Removing baked-in SSH host keys:"
        sed 's/^/      - /' "$WORK/ssh-host-keys.txt"
        while IFS= read -r p; do
            remove_path "$p"
        done < "$WORK/ssh-host-keys.txt"
    fi
fi

for f in root/.ssh/authorized_keys root/.ssh/known_hosts home/radxa/.ssh/authorized_keys home/radxa/.ssh/known_hosts; do
    remove_path "$ROOT/$f"
done

DEV_KEY_NOTE=
if [ -n "${DEV_AUTHORIZED_KEY:-}" ]; then
    case "$DEV_AUTHORIZED_KEY" in
        "ssh-ed25519 "*|"ssh-rsa "*|"ecdsa-sha2-"*) ;;
        *) fail "DEV_AUTHORIZED_KEY is not a valid SSH public key line" "Pass a single public key line (e.g. from ~/.ssh/id_ed25519.pub)." ;;
    esac
    case "$DEV_AUTHORIZED_KEY" in
        *"
"*) fail "DEV_AUTHORIZED_KEY must be a single line" "Pass exactly one public key." ;;
    esac
    RADXA_IDS=$(awk -F: '$1=="radxa" {print $3":"$4; exit}' "$ROOT/etc/passwd")
    [ -n "$RADXA_IDS" ] || fail "Missing radxa in ROOT/etc/passwd" "Verify base rootfs."
    SSH_DIR=$ROOT/home/radxa/.ssh
    safe_dir "$SSH_DIR"
    safe_file "$SSH_DIR/authorized_keys"
    printf '%s\n' "$DEV_AUTHORIZED_KEY" > "$SSH_DIR/authorized_keys" || fail "Failed writing $SSH_DIR/authorized_keys" "Check permissions."
    chmod 0700 "$SSH_DIR" && chmod 0600 "$SSH_DIR/authorized_keys" || fail "Failed setting .ssh permissions" "Check ROOT filesystem."
    if [ "$(id -u)" -eq 0 ]; then
        chown "$RADXA_IDS" "$SSH_DIR" "$SSH_DIR/authorized_keys" || fail "Failed setting .ssh ownership $RADXA_IDS" "Check ROOT filesystem."
    fi
    add_add "$SSH_DIR/authorized_keys"
    DEV_KEY_NOTE="Acceptance build: radxa includes development SSH public key (${DEV_AUTHORIZED_KEY##* }); omit for public releases."
    echo "    $DEV_KEY_NOTE"
fi

: > "$WORK/official-install-residue.txt"
if [ -d "$ROOT/home/radxa" ]; then
    find "$ROOT/home/radxa" -mindepth 1 -maxdepth 1 \
        \( -name 'microduck-official-init' -o -name 'microduck-official-install-*' \) \
        -print | LC_ALL=C sort > "$WORK/official-install-residue.txt" || true
fi
print_list "Removing official daemon install leftovers" "$WORK/official-install-residue.txt"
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
            echo "    Cleaning $d:"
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
            echo "    Retaining NM profile from OVERLAY: $base"
        else
            remove_path "$p"
        fi
    done < "$WORK/nm.txt"
fi

if [ -d "$ROOT/tmp" ]; then
    find "$ROOT/tmp" -mindepth 1 -maxdepth 1 -print > "$WORK/tmp.txt" || true
    if [ -s "$WORK/tmp.txt" ]; then
        echo "    Clearing $ROOT/tmp"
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
printf '%s\n' "$BUILD_TIME" > "$HWCLOCK" || fail "Failed writing etc/fake-hwclock.data" "Check permissions."
chmod 0644 "$HWCLOCK"
echo "  Updated etc/fake-hwclock.data (UTC): $BUILD_TIME"
add_add "$HWCLOCK"

STEP="Install factory calibration and prune stale calibration files"
echo "==> [7/9] Install factory calibration and prune old calibration files"
[ -f "$CAL_SRC" ] || fail "Missing calibration file: $CAL_SRC" "Verify software/image/calib/hd1910-calibration.option-a.toml."
CAL_DIR=$ROOT/etc/robot/feetech-ft5
CAL_ACTIVE=$CAL_DIR/hd1910-calibration.toml
safe_dir "$CAL_DIR"
find "$CAL_DIR" -maxdepth 1 \( -name 'hd1910-calibration.*.toml' -o -name '*.bak-*' -o -name '*.previous' -o -name '*.tmp.*' \) -print | sort > "$WORK/cal-stale.txt" || true
print_list "Removing stale calibration files and backups" "$WORK/cal-stale.txt"
while IFS= read -r p; do
    [ -n "$p" ] || continue
    remove_path "$p"
done < "$WORK/cal-stale.txt"

ROBOT_GID=$(awk -F: '$1=="robot" {print $3; exit}' "$ROOT/etc/group")
[ -n "$ROBOT_GID" ] || fail "Missing robot group in ROOT/etc/group" "Verify base rootfs."

safe_file "$CAL_ACTIVE"
cp -f "$CAL_SRC" "$CAL_ACTIVE" || fail "Failed writing calibration file: $CAL_ACTIVE" "Check permissions and space."
chmod 0644 "$CAL_ACTIVE"
if [ "$(id -u)" -eq 0 ]; then
    chown 0:"$ROBOT_GID" "$CAL_ACTIVE" || fail "Failed setting ownership root:robot($ROBOT_GID) on $CAL_ACTIVE" "Check ROOT filesystem."
fi
add_add "$CAL_ACTIVE"
echo "    Installed factory calibration: $CAL_ACTIVE (root:robot, 0644)"

CAL_COUNT=$(find "$CAL_DIR" -maxdepth 1 -name 'hd1910-calibration*.toml' -print | wc -l | tr -d '[:space:]')
[ "$CAL_COUNT" = "1" ] || fail "Expected 1 hd1910-calibration*.toml, found $CAL_COUNT" "Clean up stale calibration files."

"$PYTHON" - "$CAL_ACTIVE" <<'PY' || fail "Calibration self-check failed: $CAL_ACTIVE" "Inspect calib/hd1910-calibration.option-a.toml."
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
    errors.append(f'Unexpected keys: extra={sorted(top - want_top)}, missing={sorted(want_top - top)}')
if data.get('motion_enabled') is not False:
    errors.append('motion_enabled must be false')
if data.get('imu_mount_verified') is not False:
    errors.append('imu_mount_verified must be false')
if data.get('units_verified') is not False:
    errors.append('units_verified must be false')
if data.get('current_ma_per_count') != 0.0:
    errors.append('current_ma_per_count must be 0.0')
if data.get('imu_mount_quat') != [0.7071067811865476, 0.0, 0.7071067811865476, 0.0]:
    errors.append('imu_mount_quat must match +90deg Y quaternion')
joints = data.get('joints')
if not isinstance(joints, list) or len(joints) != 15:
    errors.append('joints must contain 15 entries')
else:
    for index, (name, joint_id) in enumerate(expected):
        joint = joints[index]
        if set(joint) != {'name', 'id', 'zero_raw', 'direction', 'calibrated'}:
            errors.append(f'{name}: invalid keys {sorted(joint)}')
            continue
        if joint['name'] != name:
            errors.append(f'Joint {index + 1} is {joint["name"]}, expected {name}')
        if joint['id'] != joint_id:
            errors.append(f'{name}: id is {joint["id"]}, expected {joint_id}')
        if joint['zero_raw'] != 2048:
            errors.append(f'{name}: zero_raw must be 2048')
        if joint['direction'] != -1:
            errors.append(f'{name}: direction must be -1')
        if joint['calibrated'] is not False:
            errors.append(f'{name}: calibrated must be false')
if errors:
    print('Calibration validation failed:')
    for item in errors:
        print('  - ' + item)
    raise SystemExit(1)
PY

MEDIA_TOML=$ROOT/etc/robot/robotd.toml
[ -f "$MEDIA_TOML" ] || fail "Missing official daemon config: $MEDIA_TOML" "Verify base rootfs."
safe_file "$MEDIA_TOML"
awk 'BEGIN { sec=""; done=0 }
     /^\[/ { sec=$0 }
     sec=="[media]" && /^#? *source *=/ && !done {
         print "source = \"test\"   # Image default: boot cleanly without camera; set \"camera\" if attached and restart mediad"
         done=1; next
     }
     { print }
     END { if (!done) exit 3 }' "$MEDIA_TOML" > "$WORK/robotd-media.new" \
    || fail "Cannot find source entry under [media] in $MEDIA_TOML" "Inspect [media] section in robotd.toml."
cat "$WORK/robotd-media.new" > "$MEDIA_TOML" || fail "Failed writing $MEDIA_TOML" "Check permissions and space."
echo "    Set [media] source = \"test\" so mediad boots without a camera"

STEP="Write model notes and image manifest"
echo "==> [8/9] Write model notes and image manifest"
DOC_DIR=$ROOT/usr/share/doc/microduck
safe_dir "$DOC_DIR"
safe_file "$DOC_DIR/payload.json"
cp -f "$WORK/payload.json" "$DOC_DIR/payload.json" || fail "Failed copying payload.json" "Check permissions."
chmod 0644 "$DOC_DIR/payload.json"
add_add "$DOC_DIR/payload.json"

MODEL_LIST=$WORK/models.txt
{
    printf '%-58s %s\n' 'Policy directory (relative to /opt/robot/feetech-ft5-r5)' 'policy.onnx sha256'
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
        echo "(no policy.onnx files found)"
    fi
} > "$MODEL_LIST"

MODEL_DOC=$DOC_DIR/MODEL_NOTES.txt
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
    cat "$WORK/model-doc.new" > "$MODEL_DOC" || fail "Failed updating MODEL_NOTES.txt" "Check permissions."
else
    {
        echo ""
        echo "Installed policy checksums (generated at build time):"
        cat "$MODEL_LIST"
    } >> "$MODEL_DOC"
fi
chmod 0644 "$MODEL_DOC"

MANIFEST=$DOC_DIR/IMAGE_MANIFEST.txt
TO_CONFIRM=$WORK/to-confirm.txt
: > "$TO_CONFIRM"
CONFIRM_HAS_FILE=0
UNCONFIRMED_ALLOWED=0
for rel in var/lib/robot/config; do
    p=$ROOT/$rel
    if [ -L "$p" ]; then
        printf '%s  symlink -> %s (unfollowed)\n' "$rel" "$(readlink "$p")" >> "$TO_CONFIRM"
    elif [ -d "$p" ]; then
        find "$p" -type f -print | LC_ALL=C sort > "$WORK/confirm-files.txt" || true
        if [ -s "$WORK/confirm-files.txt" ]; then
            while IFS= read -r file; do
                [ -n "$file" ] || continue
                file_rel=${file#"$ROOT"/}
                printf '%s  size=%s  sha256=%s\n' "$file_rel" "$(size_of "$file")" "$(sha256_of "$file")" >> "$TO_CONFIRM"
            done < "$WORK/confirm-files.txt"
            CONFIRM_HAS_FILE=1
        else
            printf '%s  empty directory\n' "$rel" >> "$TO_CONFIRM"
        fi
    elif [ -f "$p" ]; then
        printf '%s  size=%s  sha256=%s\n' "$rel" "$(size_of "$p")" "$(sha256_of "$p")" >> "$TO_CONFIRM"
        CONFIRM_HAS_FILE=1
    elif [ -e "$p" ]; then
        printf '%s  (non-regular file; skipped)\n' "$rel" >> "$TO_CONFIRM"
    fi
done
if [ -s "$TO_CONFIRM" ]; then
    echo "    Manual confirmation items (retained):"
    sed 's/^/      - /' "$TO_CONFIRM"
fi
if [ "$CONFIRM_HAS_FILE" -eq 1 ]; then
    if [ "$ALLOW_UNCONFIRMED" = "1" ]; then
        UNCONFIRMED_ALLOWED=1
        echo "    Notice: regular file(s) retained per ALLOW_UNCONFIRMED=1."
    else
        fail "Regular file(s) remain in manual-confirmation path (see above)" "Verify no personal data remains, then re-run with ALLOW_UNCONFIRMED=1 to allow."
    fi
fi

safe_file "$MANIFEST"
{
    echo "Microduck Replica Image Manifest"
    echo "================================"
    echo "Build timestamp (UTC): $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "Base image filename: $BASE_IMG_NAME"
    echo "Base image sha256: $BASE_IMG_SHA256"
    echo "Payload sha256: $PAYLOAD_SHA256"
    echo "Image script version: $IMAGE_VERSION"
    echo "Payload robotd sha256: $ROBOTD_SHA"
    echo "Studio version: $STUDIO_VERSION"
    echo "Studio runtime files only (excludes tests/dev/docs)."
    echo "Default radxa password: microduck (change via passwd on first login)."
    [ -z "$DEV_KEY_NOTE" ] || echo "$DEV_KEY_NOTE"
    echo ""
    echo "Removed (relative to ROOT)"
    echo "--------------------------------"
    if [ -s "$DEL_LOG" ]; then
        sort -u "$DEL_LOG"
    else
        echo "(none)"
    fi
    echo ""
    echo "Added / Installed (relative to ROOT)"
    echo "--------------------------------"
    if [ -s "$ADD_LOG" ]; then
        sort -u "$ADD_LOG"
    else
        echo "(none)"
    fi
    echo ""
    echo "Manual Confirmation (not auto-deleted)"
    echo "--------------------------------"
    if [ -s "$TO_CONFIRM" ]; then
        cat "$TO_CONFIRM"
    else
        echo "(none)"
    fi
    if [ "$UNCONFIRMED_ALLOWED" -eq 1 ]; then
        echo "Note: build explicitly allowed regular files via ALLOW_UNCONFIRMED=1."
    fi
    echo ""
    echo "SSH Configuration Warnings (not auto-deleted)"
    echo "--------------------------------"
    if [ -s "$SSH_WARN" ]; then
        while IFS= read -r line; do
            case "$line" in
                "$ROOT"/*) line=${line#"$ROOT"/} ;;
            esac
            echo "  $line"
        done < "$SSH_WARN"
    else
        echo "(none)"
    fi
    echo ""
    echo "Licenses & model notes: LICENSE_OPEN_SOURCE.txt, THIRD_PARTY.txt, MODEL_NOTES.txt."
} > "$MANIFEST" || fail "Failed writing image manifest" "Check permissions."
chmod 0644 "$MANIFEST"
if [ "$(id -u)" -eq 0 ]; then
    chown 0:0 "$MANIFEST" || fail "Failed setting manifest owner" "Check ROOT filesystem."
fi

STEP="Residual leak and integrity scan"
NAME_SCAN='kis''sqy'
echo "==> [9/9] Residual scan (third-party identifier, dangling links, deleted refs)"
SCAN_START=$(date +%s)
: > "$WORK/name-leak.txt"
find "$ROOT" -type f -exec grep -ailE "$NAME_SCAN" {} + >> "$WORK/name-leak.txt" 2>/dev/null || true
LC_ALL=C sort -u "$WORK/name-leak.txt" -o "$WORK/name-leak.txt"
if [ -s "$WORK/name-leak.txt" ]; then
    printf '%s\n' "$ROOT/usr/share/doc/microduck/MODEL_NOTES.txt" \
        "$ROOT/usr/share/doc/microduck/payload.json" > "$WORK/name-scan-attribution.txt"
    grep -v -x -F -f "$WORK/name-scan-attribution.txt" "$WORK/name-leak.txt" > "$WORK/name-leak-left.txt" || true
    if [ -s "$WORK/name-leak-left.txt" ]; then
        echo "    Files still containing third-party author identifier:"
        sed 's/^/      - /' "$WORK/name-leak-left.txt"
        fail "Residual third-party author identifier found in image" "Remove listed files or add cleanup rules in apply-rootfs.sh."
    fi
fi
SCAN_END=$(date +%s)
echo "    Residual identifier scan finished in $((SCAN_END - SCAN_START))s"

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
    echo "    Dangling symlinks found (resolved within ROOT):"
    sed 's/^/      - /' "$WORK/dangling.txt"
    fail "Dangling symlinks found in image" "Remove or fix broken links in units/rules."
fi

: > "$WORK/deleted-refs.txt"
if [ -s "$DELETE_LIST" ]; then
    "$PYTHON" - "$ROOT" "$DELETE_LIST" "$WORK/deleted-refs.txt" <<'PY' || fail "Failed scanning references to deleted files" "Review Python error above."
import sys
from pathlib import Path

root, delete_list, out_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
deleted = {line.strip() for line in delete_list.read_text(encoding="utf-8").splitlines() if line.strip()}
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
                rows.add("%s still references %s" % (item.relative_to(root).as_posix(), base))
out_path.write_text("".join(row + "\n" for row in sorted(rows)), encoding="utf-8")
PY
fi
if [ -s "$WORK/deleted-refs.txt" ]; then
    echo "    Active config files still referencing deleted paths:"
    sed 's/^/      - /' "$WORK/deleted-refs.txt"
    fail "Deleted unit/file still referenced in active configuration" "Update referencing units/rules or delete them."
fi

STEP="Verify no training artifacts remain in opt"
echo "    Verifying no training archives remain under opt/robot/feetech-ft5-r5"
find "$ROOT/opt/robot/feetech-ft5-r5" \
    \( -name export-data.zip -o -name 'training-*.json' -o -name upstream-params \
       -o -name '*.pt' -o -name '*.ckpt' -o -name "$UPSTREAM_NOTE_MD" \) \
    -print | LC_ALL=C sort > "$WORK/training-left.txt" 2>/dev/null || true
if [ -s "$WORK/training-left.txt" ]; then
    echo "    Remaining training artifacts:"
    sed 's/^/      - /' "$WORK/training-left.txt"
    fail "Training artifacts remain under opt" "Exclude from payload or remove in apply-rootfs.sh."
fi

STEP="Verify official audio init intact"
echo "    Verifying official audio init service intact"
AIC_UNIT=$ROOT/etc/systemd/system/aic3104-init.service
AIC_WANTS=$ROOT/etc/systemd/system/multi-user.target.wants/aic3104-init.service
AIC_SCRIPT=$ROOT/usr/local/bin/aic3104-init.sh
[ -f "$AIC_UNIT" ] || fail "Missing official audio init unit: $(rel_path "$AIC_UNIT")" "aic3104-init.service must be preserved."
[ -e "$AIC_WANTS" ] || [ -L "$AIC_WANTS" ] || fail "Missing enable link for audio init: $(rel_path "$AIC_WANTS")" "multi-user.target.wants/aic3104-init.service must be preserved."
[ -f "$AIC_SCRIPT" ] || fail "Missing official audio init script: $(rel_path "$AIC_SCRIPT")" "aic3104-init.sh must be preserved."
AIC_MODE=$(file_mode_oct "$AIC_SCRIPT") || fail "Failed checking mode on $(rel_path "$AIC_SCRIPT")" "Check ROOT readability."
if [ "$AIC_MODE" != "755" ]; then
    if [ -n "${MSYS:-}${CYGWIN:-}" ]; then
        echo "    Notice: Git Bash omits Unix exec bit ($AIC_MODE); skipping strict 0755 check."
    else
        fail "aic3104-init.sh mode is $AIC_MODE, expected 0755" "chmod 0755 $(rel_path "$AIC_SCRIPT") and retry."
    fi
fi
echo "    Official audio init preserved: aic3104-init.service, wants link, aic3104-init.sh (0755)"

if [ "$SOFTWARE_COMPONENTS_REQUESTED" -eq 1 ]; then
    STEP="Install signed software release and offline voice resources"
    echo "==> Installing signed software bundle and voice resources"
    "$PYTHON" "$HERE/software_components.py" --root "$ROOT" \
        --package "$SOFTWARE_UPDATE_PACKAGE" --public-key "$SOFTWARE_UPDATE_PUBLIC_KEY" \
        --engine "$SOFTWARE_UPDATE_ENGINE" --resources "$VOICE_RESOURCES_DIR" \
        --engine-command-json "${SOFTWARE_UPDATE_ENGINE_COMMAND_JSON:-[]}" || \
        fail "Signed software component installation failed" "Inspect signature, resource hashes, or installer logs."
    printf '\nSoftware updates & local ASR: installed via shared signed updater; see software-components.json.\n' >> "$MANIFEST"
    printf '%s\n' 'Local English sit/stand ASR: Vosk small-en-us-0.15 (Apache-2.0) from https://alphacephei.com/vosk/models.' \
        'ARM64/cp313 wheels & licenses live under /opt/microduck/resources/asr-deps (hashes in resources-manifest.json).' \
        'Default R3 click toggles listening (starts disabled on boot); executes explicit sit/stand phrases only.' > "$DOC_DIR/VOICE_RESOURCES.txt"
    chmod 0644 "$DOC_DIR/VOICE_RESOURCES.txt"
fi

STEP="Done"
echo "==> Done"
echo "    ROOT: $ROOT"
echo "    Manifest: $MANIFEST"
echo "    Removed $(wc -l < "$DEL_LOG" | tr -d '[:space:]') item(s), added $(wc -l < "$ADD_LOG" | tr -d '[:space:]') item(s)."
if [ -s "$SSH_WARN" ]; then
    echo "    Notice: $(wc -l < "$SSH_WARN" | tr -d '[:space:]') SSH warning(s) reported above."
fi
