#!/usr/bin/env bash
# Gated deploy of individual Studio web files to the duck, with drift check, backup and rollback.
# Unlike deploy_to_duck.py it needs no sudo: the live web folder is owned by radxa.
#
#   tools/gate_deploy.sh <gate-name> web/styles.css web/tokens.css ...   (paths relative to software/studio)
#   tools/gate_deploy.sh --rollback <gate-name>
#   DUCK=radxa@duck-c4ef.local tools/gate_deploy.sh ...

set -euo pipefail

H="${DUCK:-radxa@duck-c4ef.local}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STUDIO_DIR="$(dirname "$SCRIPT_DIR")/software/studio"
cd "$STUDIO_DIR"

md5_hex() {
  if command -v md5 >/dev/null 2>&1; then
    md5 -q "$1"
  else
    md5sum "$1" | awk '{print $1}'
  fi
}

md5_stdin() {
  if command -v md5 >/dev/null 2>&1; then
    md5 -q
  else
    md5sum | awk '{print $1}'
  fi
}

W="$(ssh -o BatchMode=yes "$H" 'readlink -f /opt/microduck/software/current/studio/web')"
[ -n "$W" ] || { echo "Cannot resolve Studio web folder on $H" >&2; exit 1; }

if [ "${1:-}" = "--rollback" ]; then
  [ -n "${2:-}" ] || { echo "Usage: $0 --rollback <gate-name>" >&2; exit 1; }
  ssh -o BatchMode=yes "$H" "cd ~/studio-backups/gate-$2 && cp -p * '$W/' && ls"
  echo "ROLLED BACK gate-$2"
  exit 0
fi

G="${1:-}"
[ -n "$G" ] || { echo "Usage: $0 <gate-name> web/<file> [...]" >&2; exit 1; }
shift
[ "$#" -gt 0 ] || { echo "No web files specified." >&2; exit 1; }

REL_NAMES=()
for f in "$@"; do
  n="${f#web/}"
  REL_NAMES+=("$n")
  case "$f" in
    *.css)
      python3 - "$f" <<'PY' || { echo "CSS CHECK FAIL $f" >&2; exit 1; }
import re, sys
s = re.sub(r"/\*.*?\*/", "", open(sys.argv[1], encoding="utf-8").read(), flags=re.S)
d = 0
for ch in s:
    d += (ch == "{")
    d -= (ch == "}")
    if d < 0:
        sys.exit(1)
sys.exit(1 if d else 0)
PY
      ;;
    *.js)
      node --check "$f" || exit 1
      ;;
  esac
  if [ -f ".deployed/$n" ]; then
    want="$(md5_hex ".deployed/$n")"
  else
    want="$(git show "HEAD:software/studio/$f" 2>/dev/null | md5_stdin || echo none)"
  fi
  have="$(ssh -o BatchMode=yes "$H" "md5sum '$W/$n' 2>/dev/null" | awk '{print $1}' || true)"
  [ "$want" = "$have" ] || { echo "DRIFT on $n (live != last deployed), abort" >&2; exit 1; }
done

ssh -o BatchMode=yes "$H" "mkdir -p ~/studio-backups/gate-$G && cd '$W' && cp -p ${REL_NAMES[*]} ~/studio-backups/gate-$G/"
scp -q "$@" "$H:$W/"
mkdir -p .deployed
for f in "$@"; do
  cp "$f" ".deployed/${f#web/}"
done

host="${H#*@}"
for n in "${REL_NAMES[@]}"; do
  code="$(curl -s -o /dev/null -w '%{http_code}' "http://$host:8000/$n" || echo 000)"
  echo "deployed $n -> HTTP $code"
done
