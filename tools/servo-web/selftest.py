# -*- coding: utf-8 -*-
"""Backend self-test: exercises real server.handle + FeetechBus against protocol-level simulator (sim_bus).

  python selftest.py

Run before testing on hardware whenever feetech.py or server.py servo logic changes.
Uses temporary directories so real servos, poses/, and calib/ are never touched.
"""
import json
import os
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
import feetech
import server
from sim_bus import SimSerial

IDS = [20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 10, 11, 12, 13, 14]
FAILS = []


def check(cond, what):
    print(("  OK " if cond else "  FAIL ") + what)
    if not cond:
        FAILS.append(what)


def main():
    tmp = tempfile.mkdtemp(prefix="servo-web-selftest-")
    server.CALIB_DIR = os.path.join(tmp, "calib")
    server.POSES_DIR = os.path.join(tmp, "poses")
    server.LOG_DIR = os.path.join(tmp, "logs")
    server.DIRS_FILE = os.path.join(tmp, "directions.json")   # Match hardware: all 15 directions = -1
    with open(server.DIRS_FILE, "w", encoding="utf-8") as f:
        json.dump({str(i): -1 for i in IDS}, f)
    os.makedirs(server.POSES_DIR)
    # Start far from 2048
    start = {i: 2048 + (k * 37 - 250) for k, i in enumerate(IDS)}
    port = SimSerial(IDS, phys=start)
    server.BUS = feetech.FeetechBus(None, ser=port)
    server.IDS = IDS
    server.PRESENT = []
    H = server.handle
    sv = {s.r[5]: s for s in port.servos.values()}

    print("Scan and read states")
    H({"op": "scan"})
    check(server.PRESENT == IDS, f"All 15 servos online ({len(server.PRESENT)})")
    st = server.BUS.states(IDS)
    check(all(st[i]["pos"] == start[i] for i in IDS), "sync_read positions match")

    print("Save a pose with torque on, holding stationary")
    H({"op": "torque", "on": 1})
    H({"op": "save_pose", "name": "test_stand"})
    before = {i: sv[i].phys for i in IDS}

    print("Calibrate all to zero (torque on, 0x0B)")
    r = H({"op": "calib_mid_all", "ids": IDS})
    check(len(r["ok"]) == 15 and not r["bad"], f"15 succeeded (ok={len(r['ok'])}, bad={r['bad']})")
    check(all(sv[i].calibrations == 1 for i in IDS), "Each servo ran calibration once (not yanked)")
    check(all(sv[i].phys == before[i] for i in IDS), "Physical positions unchanged")
    st = server.BUS.states(IDS)
    check(all(abs(st[i]["pos"] - 2048) <= 1 for i in IDS), "All read 2048 after calibration")
    check(all(sv[i].r[55] == 1 for i in IDS), "All EEPROMs re-locked")
    check(all(sv[i].r[40] == 1 for i in IDS), "Torque restored to ON")
    poses = server.list_poses()
    p = [x for x in poses if x["name"] == "test_stand"][0]
    check(all(abs(p["goals"][i] - 2048) <= 1 for i in IDS), "Saved pose shifted to new zero (now 2048)")

    print("Commanding 2048 should not move")
    H({"op": "goals", "goals": {str(i): 2048 for i in IDS}})
    server.BUS.states(IDS)
    check(all(sv[i].phys == before[i] for i in IDS), "Physical positions stay put after sending 2048")

    print("Undo calibration")
    r = H({"op": "calib_undo"})
    check(len(r["ok"]) == 15, f"15 offsets restored ({len(r['ok'])})")
    st = server.BUS.states(IDS)
    check(all(st[i]["pos"] == start[i] for i in IDS), "Readings reverted to pre-calibration values")
    check(all(sv[i].phys == before[i] for i in IDS), "Physical positions unchanged on undo")
    check(all(sv[i].r[55] == 1 for i in IDS), "All re-locked after undo")
    p = [x for x in server.list_poses() if x["name"] == "test_stand"][0]
    check(all(p["goals"][i] == start[i] for i in IDS), "Saved pose reverted to original values")

    print("Pose saved after calibration also reverts on undo")
    H({"op": "calib_mid_all", "ids": IDS})
    H({"op": "save_pose", "name": "saved_post_calib"})
    phys_at_save = {i: sv[i].phys for i in IDS}
    H({"op": "calib_undo"})
    after = [x for x in server.list_poses() if x["name"] == "saved_post_calib"][0]["goals"]
    want = {i: round(phys_at_save[i] + sv[i].off) for i in IDS}
    worst = max(abs(after[i] - want[i]) for i in IDS)
    check(worst <= 2, f"Reverted post-calib pose still maps to same physical pose (max error {worst} steps)")
    server.delete_pose([x for x in server.list_poses() if x["name"] == "saved_post_calib"][0]["file"])

    print("Official FOLD calibration: target = official FOLD * dir, zero becomes official 2048, poses shift")
    fold_ids = IDS
    H({"op": "save_pose", "name": "pre_fold"})
    saved_before = [x for x in server.list_poses() if x["name"] == "pre_fold"][0]["goals"]
    phys = {i: sv[i].phys for i in IDS}
    _, want = server.official_targets("@official:FOLD")
    r = H({"op": "calib_mid_all", "ids": fold_ids, "ref": "@official:FOLD"})
    st = server.BUS.states(IDS)
    check(sorted(r["ok"]) == sorted(fold_ids), f"All 15 succeeded ({len(r['ok'])}, bad={r['bad']})")
    check(all(want[i] == 2048 for i in (20, 21, 24, 30, 31, 32, 33, 34, 10, 11, 14)),
          "Non-hip-pitch/knee joints (including upright head/neck and closed mouth) target 2048")
    check(all(abs(st[i]["pos"] - want[i]) <= 1 for i in fold_ids),
          "Readings match official fold targets (" + " ".join(f"{i}->{want[i]}" for i in fold_ids) + ")")
    check(all(sv[i].phys == phys[i] for i in IDS), "Physical positions unchanged")
    check((want[22], want[23], want[12], want[13]) == (1025, 1025, 3071, 3071),
          f"All -1 dirs: left hip pitch/knee = 1025, right = 3071 ({want[22]} {want[23]} {want[12]} {want[13]})")
    saved_after = [x for x in server.list_poses() if x["name"] == "pre_fold"][0]["goals"]
    check(all(abs((saved_after[i] - saved_before[i]) - (st[i]["pos"] - start_fold)) <= 1
              for i, start_fold in ((i, saved_before[i]) for i in fold_ids)),
          "Pre-fold saved pose shifted to new zero frame")
    r = H({"op": "calib_undo"})
    check(len(r["ok"]) == 15 and all(sv[i].phys == phys[i] for i in IDS), "Fold calibration undoes without moving joints")
    check([x for x in server.list_poses() if x["name"] == "pre_fold"][0]["goals"] == saved_before, "Saved pose reverted after undo")
    server.delete_pose([x for x in server.list_poses() if x["name"] == "pre_fold"][0]["file"])

    print("Official FOLD calibration with torque off (hand-posed), then unfold by hand and enable torque without jump")
    H({"op": "torque", "on": 0})
    for i in IDS:                                       # Hand-posed near fold; right knee off by ~150 deg
        sv[i].phys = want[i] - sv[i].off + (1700 if i == 13 else 5)
    plan = H({"op": "calib_plan", "ids": IDS, "ref": "@official:FOLD", "for": "all"})
    rows = {x["id"]: x for x in plan["rows"]}
    check(rows[22]["target"] == 1025 and rows[22]["diff_deg"] == -0.4 and rows[13]["diff_deg"] == -149.4,
          f"Preview current->target and deg delta (#22 {rows[22]['pos']}->{rows[22]['target']} {rows[22]['diff_deg']} deg, #13 {rows[13]['diff_deg']} deg)")
    phys = {i: sv[i].phys for i in IDS}
    r = H({"op": "calib_mid_all", "ids": IDS, "ref": "@official:FOLD"})
    st = server.BUS.states(IDS)
    check(sorted(r["ok"]) == sorted(IDS) and list(r["big"]) == ["13"], f"15 succeeded, large-delta #13 flagged ({r['big']})")
    check(all(abs(st[i]["pos"] - want[i]) <= 1 for i in IDS), "Readings match calibration fold targets")
    check(all(sv[i].r[40] == 0 for i in IDS), "Torque remains OFF")
    check(all(sv[i].goal == st[i]["pos"] for i in IDS), "Goal register == current reading")
    check(all(sv[i].phys == phys[i] for i in IDS), "Joints did not move")
    for i in IDS:                                       # Unfold duck by hand
        sv[i].phys = 2048 - sv[i].off
    r = H({"op": "torque", "on": 1})
    server.BUS.states(IDS)
    check(len(r["aligned"]) == 15 and not r["bad"], f"All 15 goals aligned before torque-on ({len(r['aligned'])})")
    check(all(sv[i].phys == 2048 - sv[i].off for i in IDS), "Torque-on does not snap back to fold")
    H({"op": "calib_undo"})

    print("Pose sent while torque off must not jump on subsequent torque-on")
    H({"op": "torque", "ids": [24], "on": 0})
    H({"op": "goals", "goals": {"24": 2800}})
    sv[24].phys = 1900 - sv[24].off
    H({"op": "torque", "ids": [24], "on": 1})
    server.BUS.states([24])
    check(sv[24].phys == 1900 - sv[24].off and sv[24].goal == 1900, "Stays in place on torque-on (goal aligned to 1900, not 2800)")

    print("Pose-reference calibration: calibrate leg readings back to saved 'crouch' values")
    H({"op": "save_pose", "name": "crouch"})
    H({"op": "save_pose", "name": "other"})
    ref = [x for x in server.list_poses() if x["name"] == "crouch"][0]
    other_before = [x for x in server.list_poses() if x["name"] == "other"][0]["goals"]
    legs = [22, 23, 24, 12, 13, 14]
    H({"op": "torque", "ids": legs, "on": 0})
    for i in legs:                                     # Simulate re-assembled horn shifted by 7 steps
        sv[i].off += 7
    phys = {i: sv[i].phys for i in IDS}
    r = H({"op": "calib_mid_all", "ids": legs, "ref": ref["file"]})
    st = server.BUS.states(IDS)
    check(sorted(r["ok"]) == sorted(legs), f"6 leg servos succeeded ({r['ok']}, bad={r['bad']})")
    check(all(st[i]["pos"] == ref["goals"][i] for i in legs), "Readings match saved 'crouch' values")
    check(all(sv[i].phys == phys[i] for i in IDS), "Physical positions unchanged")
    now = {x["name"]: x["goals"] for x in server.list_poses()}
    check(now["crouch"] == ref["goals"], "Reference pose itself unchanged")
    check(now["other"] == other_before, "Other poses unchanged (same reading frame)")
    H({"op": "calib_undo"})
    st = server.BUS.states(IDS)
    check(all(st[i]["pos"] == ref["goals"][i] + 7 for i in legs), "Undo restores +7 offset readings")

    print("Servo ignores 0x0B: automatic fallback writes reg 31")
    sv[31].support_0b = False
    H({"op": "goals", "goals": {"31": 2300}})
    server.BUS.states([31])
    p31 = sv[31].phys
    r = H({"op": "calibrate", "id": 31})
    st = server.BUS.states([31])
    check(r["ok"] == [31], f"Fallback calibrated #31 (bad={r['bad']})")
    check(abs(p31 + sv[31].off - 2048) <= 2, "Fallback sets posed position to 2048")
    check(abs(sv[31].phys - p31) <= 20 and sv[31].r[40] == 1 and sv[31].r[55] == 1, "No yank, torque restored, EEPROM locked")
    sv[31].support_0b = True

    print("Both 0x0B and reg 31 writes ignored: original offset preserved cleanly")
    sv[31].support_0b = False
    sv[31].ignore_offset_writes = True
    H({"op": "goals", "goals": {"31": 2300}})     # Move away from 2048 first
    server.BUS.states([31])
    o31 = sv[31].off
    r = H({"op": "calibrate", "id": 31})
    check(not r["ok"] and "31" in r["bad"], f"Reported failure ({r['bad'].get('31', '')[:40]})")
    check(sv[31].off == o31, "Offset preserved intact")
    sv[31].support_0b = True
    sv[31].ignore_offset_writes = False

    print("Writing 128 to reg 40 is a no-op on HD-1910 (matches hardware)")
    sv[32].calibrations = 0
    server.BUS.unlock(32)
    server.BUS.write_u8(32, 40, 0)
    server.BUS.write_u8(32, 40, 128)
    server.BUS.lock(32)
    check(sv[32].calibrations == 0, "Unlocked + torque off + write 128 does not calibrate")

    print("Single-servo zero calibration")
    r = H({"op": "calibrate", "id": 32})
    check(r["ok"] == [32] and sv[32].calibrations == 1, "Single servo uses same calibration path")

    print("Mid-calibration disconnect: position unreadable after 0x0B")
    sv[33].mute_after_calib = {56}
    r = H({"op": "calibrate", "id": 33})
    sv[33].mute_after_calib.clear(); sv[33].muted.clear()
    why = r["bad"].get("33", "")
    check("Failed at '" in why, f"Failure reason names failing step ({why[:40]}...)")
    check(sv[33].r[55] == 1, "Re-locked on error (finally)")
    check(sv[33].r[40] == 0, "Torque kept off when position unreadable to avoid yanking")
    line = [e for e in server.LOG if e["cat"] == "Calibration" and e["msg"].startswith("#33") and e["level"] == "warn"]
    check(bool(line) and "lock OK" in line[-1]["msg"], "Log line records per-step outcome")
    with open(server.log_path(), encoding="utf-8") as f:
        text = f.read()
    check("Traceback" in text and "[Calibration][ERROR]" in text, "Log file includes category and traceback")
    H({"op": "torque", "id": 33, "on": 1})

    print("Raw serial wire trace logged to file")
    server.BUS.trace = server.bus_trace
    H({"op": "calibrate", "id": 32})
    text = open(server.log_path(), encoding="utf-8").read()
    check("-> #32 CALIBRATE" in text, "Outgoing 0x0B packet logged with hex")
    check("addr 40 [Torque Enable]" in text and "addr 31" in text, "Register R/W logs address and name")
    check("<- #32 status=0x00" in text, "Servo reply logged")
    check("SYNC_READ" not in text, "High-rate SYNC_READ polling omitted from trace")
    server.BUS.trace = None

    print("Log categories")
    cats = {e["cat"] for e in server.LOG}
    check({"Bus", "Motion", "Calibration", "Pose"} <= cats, f"Observed categories {sorted(cats)}")
    ok_line = [e for e in server.LOG if e["cat"] == "Calibration" and e["msg"].startswith("#20 ")]
    check(bool(ok_line) and "offset" in ok_line[0]["msg"] and "0x0B->2048 OK" in ok_line[0]["msg"], "Successful servo logs before/after offset and steps")
    if ok_line:
        print("    e.g. " + ok_line[0]["msg"])

    print("Gravity droop compensation (0.62 steps/ms, 1.5 ms packet latency)")
    port.latency_ms = 1.5
    for i in IDS:
        sv[i].droop = 0.62
    H({"op": "torque", "on": 1})
    server.BUS.states(IDS)
    held = {i: sv[i].phys for i in IDS}          # Torque on, holding against gravity
    r = H({"op": "calib_mid_all", "ids": IDS})
    st = server.BUS.states(IDS)
    check(len(r["ok"]) == 15, f"All 15 succeeded ({len(r['ok'])} ok, failed {list(r['bad'])[:3]})")
    # Posed physical location should read 2048 in the calibrated frame even after droop during torque-off
    worst = max(abs(held[i] + sv[i].off - 2048) for i in IDS)
    check(worst <= 2, f"Posed physical location reads 2048 after calibration (max error {worst:.0f} steps = {worst * 360 / 4096:.2f} deg)")
    yank = max(abs(sv[i].phys - held[i]) for i in IDS)
    check(yank <= 20, f"Joints not yanked (max move {yank:.1f} steps from brief torque-off droop)")
    for i in IDS:
        sv[i].droop = 0.0
    port.latency_ms = 0.0
    H({"op": "calib_undo"})

    print("Dump registers")
    r = H({"op": "dump", "id": 20})
    check(len(r["raw"]) == feetech.DUMP_END, f"Read {len(r['raw'])} bytes up to addr 86")

    print("Unlock, write register, change ID")
    H({"op": "write_reg", "id": 21, "addr": 21, "size": 1, "value": 40, "unlock": True})
    check(sv[21].r[21] == 40 and sv[21].r[55] == 1, "Wrote P=40 and re-locked")
    ok = server.BUS.set_id(34, 35)
    check(ok and sv[34].r[5] == 35 and sv[34].r[55] == 1, "Changed ID 34 -> 35 and re-locked")

    shutil.rmtree(tmp)
    print()
    print("ALL PASSED" if not FAILS else f"{len(FAILS)} FAILED: {FAILS}")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
