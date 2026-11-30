# -*- coding: utf-8 -*-
"""Servo physical examination: One command reads the protection settings and current status of each servo and saves it as a report.**Read only, do not write any registers of the servo.**

  python servo_report.py --port COM5                 # Default 15 pellets: 20-24,30-34,10-14
  python servo_report.py --port COM5 --ids 21        # Only connect on the bus 21 Hour
  python servo_report.py --port COM5 --scan-all      # Don’t know ID(The new servo is shipped from the factory 1): Scan 0–253

The report is written in logs/Physical examination-Date-Time.md(for people to see) and the same name .json(each 0–86 Original value of register).
The serial port cannot be debugged at the same time(server.py)or FD occupied, turn them off first.
The criterion is as per ”Debugging Record” No. 5 Step: Overheating(4), Overcurrent(8), Overvoltage(1)All three protections must be opened, and the red mark is not opened..
"""
import argparse
import json
import os
import sys
import time

import feetech

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_IDS = "20-24,30-34,10-14"
NAMES = {20: "Left hip yaw", 21: "Left hip roll", 22: "Left hip pitch", 23: "Left knee", 24: "Left ankle",
         30: "Neck pitch", 31: "Head pitch", 32: "Head yaw", 33: "Head roll", 34: "Mouth",
         10: "Right hip yaw", 11: "Right hip roll", 12: "Right hip pitch", 13: "Right knee", 14: "Right ankle"}
# Uninstall conditions(19)/ Status bit(65)The meaning of each bit, the two registers have the same set of definitions
BITS = {1: "Voltage", 2: "Magnetic encoding", 4: "Overheating", 8: "Overcurrent", 32: "Overload"}
MUST = (4, 8, 1)          # Debug Record No. 5 Step: Overheating is turned on at the factory, overcurrent and overvoltage must be turned on by yourself.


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
    """Read one: PING → Export 0–86 → Decoding → Red or yellow. Return a row of results; which step cannot be read is written in step inside."""
    row = {"id": sid, "name": NAMES.get(sid, ""), "online": False, "red": [], "yellow": [], "info": []}
    step = "PING"
    try:
        if bus.ping(sid) is None:
            row["red"].append("PING failed: no power, loose wiring, wrong ID, or a damaged driver.")
            return row
        row["online"] = True
        step = "Export 0–86 Register"
        d = bus.dump(sid)
    except Exception as e:
        row["red"].append(f"Stuck in‘{step}’: {type(e).__name__}: {e}")
        return row
    v = {r["addr"]: r["value"] for r in d["rows"]}
    row["raw"] = d["raw"]
    s15 = feetech.sign15
    row.update({
        "firmware": f"{v[0]}.{v[1]}", "servo_ver": f"{v[3]}.{v[4]}",
        "unload": v[19], "status": v[65], "temp_c": v[63], "volt": v[62] / 10,
        "volt_range": (v[15] / 10, v[14] / 10), "temp_limit": v[13],
        # 38 / 35 The unit of 10 ms Conversion, the original value is also written in the report (the unit has not verified it on the real machine))
        "protect_ma": round(v[28] * 6.5), "overcurrent_raw": v[38], "protect_time_raw": v[35],
        "overload_pct": v[36], "max_torque": v[16], "torque_limit": v[48],
        "angle_limit": (v[9], v[11]), "offset": s15(v[31]), "pos": s15(v[56]), "goal": s15(v[42]),
        "current_ma": round(s15(v[69]) * 6.5), "load_pct": feetech.sign10(v[60]) / 10,
        "torque_on": v[40], "lock": v[55], "mode": v[33], "baud": v[6], "reply_level": v[8],
    })
    missing = [BITS[b] for b in MUST if not v[19] & b]
    if missing:
        row["red"].append(f"Uninstall conditions 19 = {v[19]}(open: {bits_text(v[19])}), Not open: {', '.join(missing)}")
    if not v[19] & 32:
        row["yellow"].append("Overload protection(32)Not open: The load exceeds the ”overload torque” and continues for the ”protection time” before it is shut down. There is an additional insurance when the rotor is stalled.")
    if v[65]:
        row["red"].append(f"Status bit 65 = {v[65]}: {bits_text(v[65])} Alarm in progress")
    lo, hi = row["volt_range"]
    if not lo <= row["volt"] <= hi:
        row["red"].append(f"Voltage {row['volt']:.1f} V Not set by the servo itself {lo:.1f}–{hi:.1f} V inside")
    if v[63] >= 60:
        row["yellow"].append(f"Temperature {v[63]} °C, High (upper limit {v[13]} °C Torque off)")
    if abs(row["offset"]) > 200:
        row["yellow"].append(f"Offset {row['offset']} step({row['offset'] * 360 / 4096:+.1f}°), Very large: The steering wheel was missing several teeth when installing it, or it turned half a turn.")
    if v[33] != 4:
        row["yellow"].append(f"Operation mode 33 = {v[33]}, Debugging record requirements 4(Pure position PD)")
    if (v[9], v[11]) == (0, 4095):
        row["info"].append("No angle limit set(0–4095): The command will go wherever it goes, including hitting the mechanical limit.")
    return row


def report_md(rows, port, t):
    L = [f"# Steering gear physical examination {t}", "", f"Serial port {port}, Read only, no registers are written. Criterion see servo_report.py Beginning.", ""]
    online = [r for r in rows if r["online"]]
    reds = [r for r in rows if r["red"]]
    L.append(f"**Online {len(online)}/{len(rows)} servos; flagged {len(reds)}**" + (f": {' '.join(str(r['id']) for r in reds)}" if reds else ""))
    L += ["", "| ID | Joint | Online | Uninstall conditions 19 | Status 65 | Temperature | Voltage | Current | Reading | Offset | Torque | firmware |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if not r["online"]:
            L.append(f"| {r['id']} | {r['name']} | ✗ | | | | | | | | | |")
            continue
        L.append(f"| {r['id']} | {r['name']} | ✓ | {r['unload']}({bits_text(r['unload'])}) | {r['status']}({bits_text(r['status'])}) "
                 f"| {r['temp_c']} °C | {r['volt']:.1f} V | {r['current_ma']} mA | {r['pos']} | {r['offset']:+d} "
                 f"| {'On' if r['torque_on'] else 'Off'} | {r['firmware']} |")
    L += ["", "## Questions for each piece", ""]
    for r in rows:
        items = [f"- 🔴 {x}" for x in r["red"]] + [f"- 🟡 {x}" for x in r["yellow"]] + [f"- {x}" for x in r["info"]]
        if items:
            L += [f"**#{r['id']} {r['name']}**", *items, ""]
    L += ["## Protection parameters (online)", "", "| ID | Protection current | Overcurrent protection time 38 | Overload torque | Protection time 35 | upper temperature limit | Maximum torque 16 | Torque limit 48 | Angle limit |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in online:
        L.append(f"| {r['id']} | {r['protect_ma']} mA | {r['overcurrent_raw']}(Press 10 ms Calculate {r['overcurrent_raw'] * 10} ms) | {r['overload_pct']} % "
                 f"| {r['protect_time_raw']}(Press 10 ms Calculate {r['protect_time_raw'] * 10} ms) "
                 f"| {r['temp_limit']} °C | {r['max_torque']} | {r['torque_limit']} | {r['angle_limit'][0]}–{r['angle_limit'][1]} |")
    return "\n".join(L) + "\n"


def run(bus, ids, port, out_dir):
    t = time.strftime("%Y-%m-%d %H:%M:%S")
    rows = []
    for sid in ids:
        r = examine(bus, sid)
        if r["online"] or len(ids) <= 32:          # Scan 0–253 Only stay online when
            rows.append(r)
        mark = "✗" if not r["online"] else ("🔴" if r["red"] else ("🟡" if r["yellow"] else "✓"))
        if r["online"] or len(ids) <= 32:
            print(f"#{sid:<3} {r['name']:<8} {mark}  " + "; ".join(r["red"] + r["yellow"])[:160], flush=True)
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, "Physical examination-" + time.strftime("%Y%m%d-%H%M%S"))
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(report_md(rows, port, t))
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump({"time": t, "port": port, "servos": rows}, f, ensure_ascii=False, indent=1)
    return base, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Steering gear physical examination (read only)")
    ap.add_argument("--port", required=True, help="Serial port, such as COM5 / /dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=1_000_000)
    ap.add_argument("--ids", default=DEFAULT_IDS)
    ap.add_argument("--scan-all", action="store_true", help="Scan 0–253, Only report online")
    ap.add_argument("--out", default=os.path.join(HERE, "logs"))
    a = ap.parse_args(argv)
    ids = list(range(0, 254)) if a.scan_all else parse_ids(a.ids)
    try:
        bus = feetech.FeetechBus(a.port, a.baud)
    except Exception as e:
        raise SystemExit(f"Unable to open serial port {a.port}: {type(e).__name__}: {e}(Debug Bench or FD If occupied, turn it off first.)")
    try:
        base, rows = run(bus, ids, a.port, a.out)
    finally:
        bus.close()
    reds = [r["id"] for r in rows if r["red"]]
    print(f"\n Online {sum(r['online'] for r in rows)}/{len(rows)}; red item {reds or 'None'}")
    print(f"Report: {base}.md\n Original register: {base}.json")
    return 1 if reds else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
