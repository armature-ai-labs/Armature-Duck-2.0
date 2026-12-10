#!/bin/bash
# Thermal relief & diagnostic helper: inspect hot processes, log thermal curves, and temporarily disable unused services.
#   sudo bash duck-quiet.sh status                 # Show CPU temp, freq, top CPU processes, and unit states
#   sudo bash duck-quiet.sh measure 120 idle       # Sample every 5s for 120s labeled "idle"
#   sudo bash duck-quiet.sh quiet                  # Disable non-walking background services in QUIET list (saves state)
#   sudo bash duck-quiet.sh restore                # Re-enable previously disabled services
set -euo pipefail
export LC_ALL=C.UTF-8

# Services not needed for basic walking telemetry; bluetooth.service is kept enabled for physical gamepads.
QUIET=(mediad tofd btd configd gamesir-xboxd updaterd robot-boot-check.timer)
STATE=/var/lib/duck-quiet/disabled.txt
LOGDIR=/var/log/duck-quiet
mkdir -p "$LOGDIR" "$(dirname "$STATE")"
LOG="$LOGDIR/$(date +%F).log"
log(){ printf '%s [%s][%s] %s\n' "$(date '+%F %T')" "$1" "$2" "$3" | tee -a "$LOG" >&2; }
[ "$(id -u)" = 0 ] || { echo "Root required: sudo bash $0 ..."; exit 1; }

temp_c(){ awk '{printf "%.1f", $1/1000}' /sys/class/thermal/thermal_zone0/temp; }
freq_mhz(){ awk '{printf "%d", $1/1000}' /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq; }
unit_name(){ case "$1" in *.*) echo "$1" ;; *) echo "$1.service" ;; esac; }

status(){
  log thermal INFO "CPU $(temp_c)C, freq $(freq_mhz) MHz (408 = minimum throttled floor)"
  log load INFO "1/5/15m load $(cut -d' ' -f1-3 /proc/loadavg)"
  top -b -n 2 -d 2 -o %CPU | awk '/^top/{n++} n==2' | sed -n '7,14p' | while read -r line; do log proc INFO "$line"; done
  for u in robotd padd microduck-webpad.socket "${QUIET[@]}" bluetooth; do
    n=$(unit_name "$u")
    en=$(systemctl is-enabled "$n" 2>/dev/null || true); [ -n "$en" ] || en=none
    log svc INFO "$(printf '%-24s enabled=%-8s active=%s' "$n" "$en" "$(systemctl is-active "$n" 2>/dev/null || true)")"
  done
}

measure(){
  local secs="${1:-120}" label="${2:-unlabeled}" out
  out="$LOGDIR/thermal-$(date +%Y%m%d-%H%M%S)-${label}.csv"
  echo "sec,temp_c,freq_mhz,load_1m" > "$out"
  log measure INFO "Started: $label, ${secs}s @ 5s interval -> $out"
  local t=0
  while [ "$t" -le "$secs" ]; do
    echo "$t,$(temp_c),$(freq_mhz),$(cut -d' ' -f1 /proc/loadavg)" >> "$out"
    sleep 5; t=$((t + 5))
  done
  awk -F, 'NR>1 {n++; s+=$2; if($2>mx)mx=$2; if(mn==""||$2<mn)mn=$2; if($3<=408)low++}
           END {printf "Temp min %.1f / avg %.1f / max %.1f C; %d/%d samples at 408 MHz\n", mn, s/n, mx, low, n}' "$out" \
    | while read -r line; do log measure INFO "$label: $line"; done
}

quiet(){
  [ -f "$STATE" ] && { log svc WARN "Existing state file $STATE; run restore before quiet"; exit 1; }
  : > "$STATE"
  for u in "${QUIET[@]}"; do
    n=$(unit_name "$u")
    if [ "$(systemctl is-enabled "$n" 2>/dev/null || true)" = enabled ]; then
      systemctl disable --now "$n" >/dev/null 2>&1 && { echo "$n" >> "$STATE"; log svc INFO "Disabled: $n"; } \
        || log svc ERROR "Failed to disable: $n"
    else
      systemctl stop "$n" >/dev/null 2>&1 || true
      log svc INFO "Stopped non-enabled unit: $n"
    fi
  done
  log svc INFO "State saved to $STATE; restore with: sudo bash $0 restore"
}

restore(){
  [ -f "$STATE" ] || { log svc WARN "No disabled-services record found; nothing to restore"; exit 0; }
  while read -r n; do
    [ -n "$n" ] || continue
    systemctl enable --now "$n" >/dev/null 2>&1 && log svc INFO "Restored: $n" || log svc ERROR "Failed to restore: $n"
  done < "$STATE"
  mv "$STATE" "$STATE.restored-$(date +%Y%m%d-%H%M%S)"
}

case "${1:-status}" in
  status) status ;;
  measure) measure "${2:-120}" "${3:-unlabeled}" ;;
  quiet) quiet ;;
  restore) restore ;;
  *) echo "Usage: sudo bash $0 status | measure [seconds] [label] | quiet | restore"; exit 1 ;;
esac
