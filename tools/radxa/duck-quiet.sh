#!/bin/bash
# Motherboard cooling: see who is generating heat, record the temperature curve, and turn off services that are not needed when walking (can be restored with one click)).
#   sudo bash duck-quiet.sh status                 # Current temperature, frequency, favorite CPU Process and related service status
#   sudo bash duck-quiet.sh measure 120 idle        # Every 5 Record once per second, record 120 seconds, label ”idle”’
#   sudo bash duck-quiet.sh quiet                  # Close the lower part QUIET List the services that are starting automatically at power on, and note the original status.
#   sudo bash duck-quiet.sh restore                # Press the record to restore the shut down service as it is.
#
# Why this?: 2026-10-12 The first unit is installed kissqy After the whole set, the motherboard 85–92°C, CPU Always locked in lowest setting 408 MHz,
# The web joystick therefore has no time to respond. When the camera is not connected mediad Keeps crashing and restarting, GStreamer Scanning takes up one core.
# Just walk robotd(Control), padd And web handle (joystick), SSH, Network.
# Log: /var/log/duck-quiet/<Date>.log(classification, classification), temperature curve: /var/log/duck-quiet/thermal-<Time>-<Label>.csv
set -euo pipefail
export LC_ALL=C.UTF-8

# Not needed for walking. Bluetooth(bluetooth.service)Not in the default list: you will need to use it when connecting a Bluetooth controller in the future..
QUIET=(mediad tofd btd configd gamesir-xboxd updaterd robot-boot-check.timer)
STATE=/var/lib/duck-quiet/disabled.txt
LOGDIR=/var/log/duck-quiet
mkdir -p "$LOGDIR" "$(dirname "$STATE")"
LOG="$LOGDIR/$(date +%F).log"
log(){ printf '%s [%s][%s] %s\n' "$(date '+%F %T')" "$1" "$2" "$3" | tee -a "$LOG" >&2; }
[ "$(id -u)" = 0 ] || { echo "Yes root: sudo bash $0 ..."; exit 1; }

temp_c(){ awk '{printf "%.1f", $1/1000}' /sys/class/thermal/thermal_zone0/temp; }
freq_mhz(){ awk '{printf "%d", $1/1000}' /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq; }
unit_name(){ case "$1" in *.*) echo "$1" ;; *) echo "$1.service" ;; esac; }

status(){
  log Temperature INFO "CPU $(temp_c)°C, Frequency $(freq_mhz) MHz(408 = lowest gear, reducing frequency)"
  log Load INFO "1/5/15 Minute load $(cut -d' ' -f1-3 /proc/loadavg)"
  # Take twice, take the second time, the first time CPU Occupancy is the average since power on
  top -b -n 2 -d 2 -o %CPU | awk '/^top/{n++} n==2' | sed -n '7,14p' | while read -r line; do log Process INFO "$line"; done
  for u in robotd padd microduck-webpad.socket "${QUIET[@]}" bluetooth; do
    n=$(unit_name "$u")
    # is-enabled Yes disabled Also returns non 0, Not available || Keep it to yourself, or else‘disabled’There will be one more ”None” later.’
    en=$(systemctl is-enabled "$n" 2>/dev/null || true); [ -n "$en" ] || en=None
    log Service INFO "$(printf '%-24s Start automatically at power on=%-8s now=%s' "$n" "$en" "$(systemctl is-active "$n" 2>/dev/null || true)")"
  done
}

measure(){
  local secs="${1:-120}" label="${2:-Unnamed}" out
  out="$LOGDIR/thermal-$(date +%Y%m%d-%H%M%S)-${label}.csv"
  echo "seconds,Temperature C,Frequency MHz,Load 1 minutes" > "$out"
  log Temperature measurement INFO "Start: $label, $secs seconds, every 5 once per second → $out"
  local t=0
  while [ "$t" -le "$secs" ]; do
    echo "$t,$(temp_c),$(freq_mhz),$(cut -d' ' -f1 /proc/loadavg)" >> "$out"
    sleep 5; t=$((t + 5))
  done
  awk -F, 'NR>1 {n++; s+=$2; if($2>mx)mx=$2; if(mn==""||$2<mn)mn=$2; if($3<=408)low++}
           END {printf "Temperature lowest %.1f / average %.1f / highest %.1f °C; %d/%d times in 408 MHz\n", mn, s/n, mx, low, n}' "$out" \
    | while read -r line; do log Temperature measurement INFO "$label: $line"; done
}

quiet(){
  [ -f "$STATE" ] && { log Service WARN "There is already a closing record $STATE, First restore Again quiet, Prevent records from being overwritten"; exit 1; }
  : > "$STATE"
  for u in "${QUIET[@]}"; do
    n=$(unit_name "$u")
    if [ "$(systemctl is-enabled "$n" 2>/dev/null || true)" = enabled ]; then
      systemctl disable --now "$n" >/dev/null 2>&1 && { echo "$n" >> "$STATE"; log Service INFO "Closed: $n"; } \
        || log Service ERROR "Can’t turn it off: $n"
    else
      systemctl stop "$n" >/dev/null 2>&1 || true
      log Service INFO "It doesn’t start automatically after powering on, it just stops.: $n"
    fi
  done
  log Service INFO "recorded in $STATE; Recovery: sudo bash $0 restore"
}

restore(){
  [ -f "$STATE" ] || { log Service WARN "No record closed, nothing to restore"; exit 0; }
  while read -r n; do
    [ -n "$n" ] || continue
    systemctl enable --now "$n" >/dev/null 2>&1 && log Service INFO "Restored: $n" || log Service ERROR "Recovery failed: $n"
  done < "$STATE"
  mv "$STATE" "$STATE.restored-$(date +%Y%m%d-%H%M%S)"
}

case "${1:-status}" in
  status) status ;;
  measure) measure "${2:-120}" "${3:-Unnamed}" ;;
  quiet) quiet ;;
  restore) restore ;;
  *) echo "Usage: sudo bash $0 status | measure [seconds] [Label] | quiet | restore"; exit 1 ;;
esac
