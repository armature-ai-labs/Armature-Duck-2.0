# -*- coding: utf-8 -*-
"""Servo health report: read protection settings and live status for every servo and save a report. **Read-only; writes no servo registers.**

  python servo_report.py --port COM5                 # Default 15 servos: 20-24,30-34,10-14
  python servo_report.py --port COM5 --ids 21        # When only ID 21 is on the bus
  python servo_report.py --port COM5 --scan-all      # Unknown ID (factory default is 1): scan 0-253

Reports are saved to logs/report-YYYYMMDD-HHMMSS.md (human-readable) and .json (raw registers 0-86 per servo).
Close the web console (server.py) or FD before running so the serial port is free.
Criteria per debug notes step 5: over-temperature (4), over-current (8), and over-voltage (1) must all be enabled; missing flags are marked red.
"""
import argparse
import json
import os
import sys
import time

import feetech

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_IDS = "20-24,30-34,10-14"
NAMES = {20: "left_hip_yaw", 21: "left_hip_roll", 22: "left_hip_pitch", 23: "left_knee", 24: "left_ankle",
         30: "neck_pitch", 31: "head_pitch", 32: "head_yaw", 33: "head_roll", 34: "mouth",
         10: "right_hip_yaw", 11: "right_hip_roll", 12: "right_hip_pitch", 13: "right_knee", 14: "right_ankle"}
# Bit definitions for unloading condition (19) and status register (65); both share the same bitmask
BITS = {1: "Voltage", 2: "MagEncoder", 4: "OverTemp", 8: "OverCurrent", 32: "Overload"}
MUST = (4, 8, 1)          # Debug notes step 5: OverTemp is factory-enabled; OverCurrent and Voltage must be enabled manually


def parse_ids(text):
    ids = []
    for part in text.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            ids.extend(range(int(a), int(b) + 1))
        elif part:
            ids.append(int(part))
    return ids


def bits_text(v):
    on = [n for b, n in BITS.items() if v & b]
    return ", ".join(on) if on else "None"


def examine(bus, sid):
    """Inspect one servo: PING -> dump 0-86 -> decode -> classify red/yellow flags."""
    row = {"id": sid, "name": NAMES.get(sid, ""), "online": False, "red": [], "yellow": [], "info": []}
    step = "PING"
    try:
        if bus.ping(sid) is None:
            row["red"].append("No PING reply: no power, loose cable, wrong ID, or burned driver")
            return row
        row["online"] = True
        step = "dump registers 0-86"
        d = bus.dump(sid)
    except Exception as e:
        row["red"].append(f"Failed at '{step}': {type(e).__name__}: {e}")
        return row
    v = {r["addr"]: r["value"] for r in d["rows"]}
    row["raw"] = d["raw"]
    s15 = feetech.sign15
    row.update({
        "firmware": f"{v[0]}.{v[1]}", "servo_ver": f"{v[3]}.{v[4]}",
        "unload": v[19], "status": v[65], "temp_c": v[63], "volt": v[62] / 10,
        "volt_range": (v[15] / 10, v[14] / 10), "temp_limit": v[13],
        # Regs 38 / 35 scaled by 10 ms; raw values also included (unit not verified on hardware)
        "protect_ma": round(v[28] * 6.5), "overcurrent_raw": v[38], "protect_time_raw": v[35],
        "overload_pct": v[36], "max_torque": v[16], "torque_limit": v[48],
        "angle_limit": (v[9], v[11]), "offset": s15(v[31]), "pos": s15(v[56]), "goal": s15(v[42]),
        "current_ma": round(s15(v[69]) * 6.5), "load_pct": feetech.sign10(v[60]) / 10,
        "torque_on": v[40], "lock": v[55], "mode": v[33], "baud": v[6], "reply_level": v[8],
    })
    missing = [BITS[b] for b in MUST if not v[19] & b]
    if missing:
        row["red"].append(f"Unloading condition 19 = {v[19]} (enabled: {bits_text(v[19])}), missing: {', '.join(missing)}")
    if not v[19] & 32:
        row["yellow"].append("Overload protection (32) disabled: cuts torque when load exceeds overload torque for protection time (extra stall safeguard)")
    if v[65]:
        row["red"].append(f"Status 65 = {v[65]}: {bits_text(v[65])} alarm active")
    lo, hi = row["volt_range"]
    if not lo <= row["volt"] <= hi:
        row["red"].append(f"Voltage {row['volt']:.1f} V outside servo configured range {lo:.1f}-{hi:.1f} V")
    if v[63] >= 60:
        row["yellow"].append(f"Temperature {v[63]} C is high (torque cut limit {v[13]} C)")
    if abs(row["offset"]) > 200:
        row["yellow"].append(f"Offset {row['offset']} steps ({row['offset'] * 360 / 4096:+.1f} deg) is large: horn may be off by several teeth or half a turn")
    if v[33] != 4:
        row["yellow"].append(f"Operating mode 33 = {v[33]}, debug notes require 4 (pure position PD)")
    if (v[9], v[11]) == (0, 4095):
        row["info"].append("No angle limit set (0-4095): servo will follow commands even into mechanical stops")
    return row


def report_md(rows, port, t):
    L = [f"# Servo Health Report {t}", "", f"Port {port}, read-only (no registers written). Criteria in servo_report.py header.", ""]
    online = [r for r in rows if r["online"]]
    reds = [r for r in rows if r["red"]]
    L.append(f"**Online {len(online)}/{len(rows)}; Red flags: {len(reds)}**" + (f": {' '.join(str(r['id']) for r in reds)}" if reds else ""))
    L += ["", "| ID | Joint | Online | Unload 19 | Status 65 | Temp | Volt | Current | Pos | Offset | Torque | FW |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if not r["online"]:
            L.append(f"| {r['id']} | {r['name']} | N | | | | | | | | | |")
            continue
        L.append(f"| {r['id']} | {r['name']} | Y | {r['unload']} ({bits_text(r['unload'])}) | {r['status']} ({bits_text(r['status'])}) "
                 f"| {r['temp_c']} C | {r['volt']:.1f} V | {r['current_ma']} mA | {r['pos']} | {r['offset']:+d} "
                 f"| {'ON' if r['torque_on'] else 'OFF'} | {r['firmware']} |")
    L += ["", "## Per-Servo Findings", ""]
    for r in rows:
        items = [f"- [RED] {x}" for x in r["red"]] + [f"- [YELLOW] {x}" for x in r["yellow"]] + [f"- {x}" for x in r["info"]]
        if items:
            L += [f"**#{r['id']} {r['name']}**", *items, ""]
    L += ["## Protection Parameters (Online)", "", "| ID | Prot Current | Overcurrent Time 38 | Overload Torque | Prot Time 35 | Temp Limit | Max Torque 16 | Torque Limit 48 | Angle Limit |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in online:
        L.append(f"| {r['id']} | {r['protect_ma']} mA | {r['overcurrent_raw']} ({r['overcurrent_raw'] * 10} ms at 10 ms/LSB) | {r['overload_pct']} % "
                 f"| {r['protect_time_raw']} ({r['protect_time_raw'] * 10} ms at 10 ms/LSB) "
                 f"| {r['temp_limit']} C | {r['max_torque']} | {r['torque_limit']} | {r['angle_limit'][0]}-{r['angle_limit'][1]} |")
    return "\n".join(L) + "\n"


def run(bus, ids, port, out_dir):
    t = time.strftime("%Y-%m-%d %H:%M:%S")
    rows = []
    for sid in ids:
        r = examine(bus, sid)
        if r["online"] or len(ids) <= 32:          # When scanning 0-253, keep only online servos
            rows.append(r)
        mark = "X" if not r["online"] else ("RED" if r["red"] else ("WARN" if r["yellow"] else "OK"))
        if r["online"] or len(ids) <= 32:
            print(f"#{sid:<3} {r['name']:<15} {mark:<4}  " + "; ".join(r["red"] + r["yellow"])[:160], flush=True)
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, "report-" + time.strftime("%Y%m%d-%H%M%S"))
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(report_md(rows, port, t))
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump({"time": t, "port": port, "servos": rows}, f, ensure_ascii=False, indent=1)
    return base, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Servo health report (read-only)")
    ap.add_argument("--port", required=True, help="Serial port, e.g. COM5 / /dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=1_000_000)
    ap.add_argument("--ids", default=DEFAULT_IDS)
    ap.add_argument("--scan-all", action="store_true", help="Scan 0-253, reporting only online IDs")
    ap.add_argument("--out", default=os.path.join(HERE, "logs"))
    a = ap.parse_args(argv)
    ids = list(range(0, 254)) if a.scan_all else parse_ids(a.ids)
    try:
        bus = feetech.FeetechBus(a.port, a.baud)
    except Exception as e:
        raise SystemExit(f"Cannot open serial port {a.port}: {type(e).__name__}: {e} (close web console or FD if in use)")
    try:
        base, rows = run(bus, ids, a.port, a.out)
    finally:
        bus.close()
    reds = [r["id"] for r in rows if r["red"]]
    print(f"\nOnline {sum(r['online'] for r in rows)}/{len(rows)}; red flags: {reds or 'none'}")
    print(f"Report: {base}.md\nRaw registers: {base}.json")
    return 1 if reds else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
