# -*- coding: utf-8 -*-
"""Debugbench backend self-test: true server.handle + FeetechBus, Against the protocol level simulator(sim_bus)Run it once and you will be able to write the function of the servo..

  python selftest.py

changed feetech.py or server.py Where you deal with the servo, run this first and then use the real machine..
Don’t touch the real servo, don’t touch the one in the warehouse poses/ and calib/(Use temporary directory).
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
    print(("  ✓ " if cond else "  ✗ ") + what)
    if not cond:
        FAILS.append(what)


def main():
    tmp = tempfile.mkdtemp(prefix="servo-web-selftest-")
    server.CALIB_DIR = os.path.join(tmp, "calib")
    server.POSES_DIR = os.path.join(tmp, "poses")
    server.LOG_DIR = os.path.join(tmp, "logs")
    server.DIRS_FILE = os.path.join(tmp, "directions.json")   # Consistent with the actual machine: 15 Complete −1; Do not read files in the warehouse
    with open(server.DIRS_FILE, "w", encoding="utf-8") as f:
        json.dump({str(i): -1 for i in IDS}, f)
    os.makedirs(server.POSES_DIR)
    # placed in a distance 2048 quite far away
    start = {i: 2048 + (k * 37 - 250) for k, i in enumerate(IDS)}
    port = SimSerial(IDS, phys=start)
    server.BUS = feetech.FeetechBus(None, ser=port)
    server.IDS = IDS
    server.PRESENT = []
    H = server.handle
    sv = {s.r[5]: s for s in port.servos.values()}

    print("Scanning and reading status")
    H({"op": "scan"})
    check(server.PRESENT == IDS, f"15 Everything is online({len(server.PRESENT)})")
    st = server.BUS.states(IDS)
    check(all(st[i]["pos"] == start[i] for i in IDS), "The position of synchronous reading is correct")

    print("Save a posture, turn on the torque, and stay still")
    H({"op": "torque", "on": 1})
    H({"op": "save_pose", "name": "Test stance"})
    before = {i: sv[i].phys for i in IDS}

    print("Calibrate to zero position with one click (torque on, 0x0B)")
    r = H({"op": "calib_mid_all", "ids": IDS})
    check(len(r["ok"]) == 15 and not r["bad"], f"15 Success (success {len(r['ok'])}, Failed {r['bad']})")
    check(all(sv[i].calibrations == 1 for i in IDS), "Each one has actually been calibrated (not pulled over)")
    check(all(sv[i].phys == before[i] for i in IDS), "The physical position does not move a step")
    st = server.BUS.states(IDS)
    check(all(abs(st[i]["pos"] - 2048) <= 1 for i in IDS), "Read both after calibration 2048")
    check(all(sv[i].r[55] == 1 for i in IDS), "Each one is re-locked")
    check(all(sv[i].r[40] == 1 for i in IDS), "Torque returns to on")
    poses = server.list_poses()
    p = [x for x in poses if x["name"] == "Test stance"][0]
    check(all(abs(p["goals"][i] - 2048) <= 1 for i in IDS), "The saved posture is converted to the new zero point (the same posture is now 2048)")

    print("Do not move when returning to zero position")
    H({"op": "goals", "goals": {str(i): 2048 for i in IDS}})
    server.BUS.states(IDS)
    check(all(sv[i].phys == before[i] for i in IDS), "Send 2048 The physical location will remain unchanged in the future.")

    print("Cancel")
    r = H({"op": "calib_undo"})
    check(len(r["ok"]) == 15, f"15 offset writeback({len(r['ok'])})")
    st = server.BUS.states(IDS)
    check(all(st[i]["pos"] == start[i] for i in IDS), "Reading returns to before calibration")
    check(all(sv[i].phys == before[i] for i in IDS), "The physical position does not move when canceling.")
    check(all(sv[i].r[55] == 1 for i in IDS), "All locked after revocation")
    p = [x for x in server.list_poses() if x["name"] == "Test stance"][0]
    check(all(p["goals"][i] == start[i] for i in IDS), "Convert the saved posture back to the original value")

    print("The postures newly saved after calibration must be moved back when undoing them.")
    H({"op": "calib_mid_all", "ids": IDS})
    H({"op": "save_pose", "name": "Saved after calibration"})
    phys_at_save = {i: sv[i].phys for i in IDS}     # The physical position of each joint when saving it
    H({"op": "calib_undo"})
    after = [x for x in server.list_poses() if x["name"] == "Saved after calibration"][0]["goals"]
    # What we really want to ensure: after canceling and sending this posture, the joints will still return to the physical posture when they were saved.
    want = {i: round(phys_at_save[i] + sv[i].off) for i in IDS}
    worst = max(abs(after[i] - want[i]) for i in IDS)
    check(worst <= 2, f"After canceling, the number in the posture still points to the physical posture when it was saved (maximum difference {worst} step)")
    server.delete_pose([x for x in server.list_poses() if x["name"] == "Saved after calibration"][0]["file"])

    print("Calibration by official fold: target = Official FOLD angle × ±, It’s official at zero o’clock after calibration 2048, The saving gesture follows the conversion")
    fold_ids = IDS                                      # The legs are folded according to the official method and the head and neck are straightened., 15 Mark each piece together
    H({"op": "save_pose", "name": "Saved before folding"})
    saved_before = [x for x in server.list_poses() if x["name"] == "Saved before folding"][0]["goals"]
    phys = {i: sv[i].phys for i in IDS}
    _, want = server.official_targets("@official:FOLD")
    r = H({"op": "calib_mid_all", "ids": fold_ids, "ref": "@official:FOLD"})
    st = server.BUS.states(IDS)
    check(sorted(r["ok"]) == sorted(fold_ids), f"15 Everything is successful({len(r['ok'])}, Failed {r['bad']})")
    check(all(want[i] == 2048 for i in (20, 21, 24, 30, 31, 32, 33, 34, 10, 11, 14)),
          "Knee, hip pitch All other goals (including head and neck straightening, mouth closing) are 2048")
    check(all(abs(st[i]["pos"] - want[i]) <= 1 for i in fold_ids),
          "The reading changes to the official folded value(" + " ".join(f"{i}→{want[i]}" for i in fold_ids) + ")")
    check(all(sv[i].phys == phys[i] for i in IDS), "The physical location has not moved.")
    check((want[22], want[23], want[12], want[13]) == (1025, 1025, 3071, 3071),
          f"± Full −1: Left hip pitch / Write on left knee 1025, Right hip pitch / Write on the right knee 3071({want[22]} {want[23]} {want[12]} {want[13]})")
    saved_after = [x for x in server.list_poses() if x["name"] == "Saved before folding"][0]["goals"]
    check(all(abs((saved_after[i] - saved_before[i]) - (st[i]["pos"] - start_fold)) <= 1
              for i, start_fold in ((i, saved_before[i]) for i in fold_ids)),
          "The posture saved before folding is converted (same physical posture, new reading)")
    r = H({"op": "calib_undo"})
    check(len(r["ok"]) == 15 and all(sv[i].phys == phys[i] for i in IDS), "Folding calibration can also be undone, and the joints do not move.")
    check([x for x in server.list_poses() if x["name"] == "Saved before folding"][0]["goals"] == saved_before, "After cancellation, the attitude is converted back to the original value.")
    server.delete_pose([x for x in server.list_poses() if x["name"] == "Saved before folding"][0]["file"])

    print("When the torque is turned off, it is calibrated according to the official folding method (actual usage: hand swing). After calibration, it is unfolded by hand. When turned on, the torque will not jump.")
    H({"op": "torque", "on": 0})
    for i in IDS:                                       # The hands are folded for calibration, the zero point is not calibrated, and the difference is a few steps; the right knee is wrong 150°(transferred while pretending)
        sv[i].phys = want[i] - sv[i].off + (1700 if i == 13 else 5)
    plan = H({"op": "calib_plan", "ids": IDS, "ref": "@official:FOLD", "for": "all"})
    rows = {x["id"]: x for x in plan["rows"]}
    check(rows[22]["target"] == 1025 and rows[22]["diff_deg"] == -0.4 and rows[13]["diff_deg"] == -149.4,
          f"Preview: Every now → Target, how many degrees to miss(#22 {rows[22]['pos']}→{rows[22]['target']} {rows[22]['diff_deg']}°, #13 {rows[13]['diff_deg']}°)")
    phys = {i: sv[i].phys for i in IDS}
    r = H({"op": "calib_mid_all", "ids": IDS, "ref": "@official:FOLD"})
    st = server.BUS.states(IDS)
    check(sorted(r["ok"]) == sorted(IDS) and list(r["big"]) == ["13"], f"15 A success, a much worse one #13 Calibrate as usual, mark separately({r['big']})")
    check(all(abs(st[i]["pos"] - want[i]) <= 1 for i in IDS), "Reading becomes folded value for calibration")
    check(all(sv[i].r[40] == 0 for i in IDS), "The torque was originally off, but remains off after calibration.")
    check(all(sv[i].goal == st[i]["pos"] for i in IDS), "Destination register = Current reading")
    check(all(sv[i].phys == phys[i] for i in IDS), "No joint movement")
    for i in IDS:                                       # Spread the duck with your hands
        sv[i].phys = 2048 - sv[i].off
    r = H({"op": "torque", "on": 1})
    server.BUS.states(IDS)
    check(len(r["aligned"]) == 15 and not r["bad"], f"Before turning on torque 15 All targets are aimed at the current position({len(r['aligned'])})")
    check(all(sv[i].phys == 2048 - sv[i].off for i in IDS), "After turning on the torque, the joint does not move a step and will not be thrown back and folded.")
    H({"op": "calib_undo"})

    print("When the torque is turned off and the posture is released, it cannot jump when the torque is turned on again.")
    H({"op": "torque", "ids": [24], "on": 0})
    H({"op": "goals", "goals": {"24": 2800}})          # The target with the engine turned off remains in the servo.
    sv[24].phys = 1900 - sv[24].off
    H({"op": "torque", "ids": [24], "on": 1})
    server.BUS.states([24])
    check(sv[24].phys == 1900 - sv[24].off and sv[24].goal == 1900, "Open torque and stop in place (the target is changed to 1900, No 2800)")

    print("Calibrate according to attitude: place the duck in a shrinking position, and the reading is calibrated back to the value stored in ”shrinking”")
    H({"op": "save_pose", "name": "shrink"})
    H({"op": "save_pose", "name": "Others"})
    ref = [x for x in server.list_poses() if x["name"] == "shrink"][0]
    other_before = [x for x in server.list_poses() if x["name"] == "Others"][0]["goals"]
    legs = [22, 23, 24, 12, 13, 14]
    H({"op": "torque", "ids": legs, "on": 0})          # crouched on the ground, legs torqued closed
    for i in legs:                                     # Simulated steering wheel reinstallation: The readings at the same physical position are offset. 7 step
        sv[i].off += 7
    phys = {i: sv[i].phys for i in IDS}
    r = H({"op": "calib_mid_all", "ids": legs, "ref": ref["file"]})
    st = server.BUS.states(IDS)
    check(sorted(r["ok"]) == sorted(legs), f"6 Successful leg({r['ok']}, Failed {r['bad']})")
    check(all(st[i]["pos"] == ref["goals"][i] for i in legs), "The reading returns to the value stored in ”abbreviation”")
    check(all(sv[i].phys == phys[i] for i in IDS), "The physical location has not moved.")
    now = {x["name"]: x["goals"] for x in server.list_poses()}
    check(now["shrink"] == ref["goals"], "The base posture itself has not been moved")
    check(now["Others"] == other_before, "No other postures have been moved (same set of readings as the benchmark))")
    H({"op": "calib_undo"})
    st = server.BUS.states(IDS)
    check(all(st[i]["pos"] == ref["goals"][i] + 7 for i in legs), "Cancel back to bias 7 Step appearance")

    print("The servo does not recognize 0x0B: Automatically change the bottom (calculate the offset and write the register by yourself) 31)")
    sv[31].support_0b = False
    H({"op": "goals", "goals": {"31": 2300}})
    server.BUS.states([31])
    p31 = sv[31].phys
    r = H({"op": "calibrate", "id": 31})
    st = server.BUS.states([31])
    check(r["ok"] == [31], f"Calibrated it at all costs (failed {r['bad']})")
    check(abs(p31 + sv[31].off - 2048) <= 2, "The bottom of the pocket is also calibrated to the arranged position. 2048")
    check(abs(sv[31].phys - p31) <= 20 and sv[31].r[40] == 1 and sv[31].r[55] == 1, "The joint is not pulled away, the torque is restored, and it is locked.")
    sv[31].support_0b = True

    print("0x0B Neither the write offset nor the write offset is recognized: the offset is restored without leaving any half-measures.")
    sv[31].support_0b = False
    sv[31].ignore_offset_writes = True
    H({"op": "goals", "goals": {"31": 2300}})     # Move away first, otherwise"Already there 2048"It will be directly counted as a success.
    server.BUS.states([31])
    o31 = sv[31].off
    r = H({"op": "calibrate", "id": 31})
    check(not r["ok"] and "31" in r["bad"], f"Report failure({r['bad'].get('31', '')[:40]})")
    check(sv[31].off == o31, "Restore the offset as is")
    sv[31].support_0b = True
    sv[31].ignore_offset_writes = False

    print("Write 128 in HD-1910 Does not take effect (the simulator is consistent with the real machine))")
    sv[32].calibrations = 0
    server.BUS.unlock(32)
    server.BUS.write_u8(32, 40, 0)
    server.BUS.write_u8(32, 40, 128)
    server.BUS.lock(32)
    check(sv[32].calibrations == 0, "Unlock, torque off and write 128 Not calibrated either")

    print("Single center calibration button")
    r = H({"op": "calibrate", "id": 32})
    check(r["ok"] == [32] and sv[32].calibrations == 1, "Single pieces also follow the same process.")

    print("Disconnected midway: 0x0B The position cannot be read in the future.")
    sv[33].mute_after_calib = {56}
    r = H({"op": "calibrate", "id": 33})
    sv[33].mute_after_calib.clear(); sv[33].muted.clear()
    why = r["bad"].get("33", "")
    check("Stuck in‘" in why, f"The reason for failure indicates which step it is stuck at.({why[:40]}…)")
    check(sv[33].r[55] == 1, "An error occurred and the lock was re-locked.(finally)")
    check(sv[33].r[40] == 0, "If the position cannot be read, the torque will not be restored to avoid pulling the joint away according to the old target.")
    line = [e for e in server.LOG if e["cat"] == "Calibration" and e["msg"].startswith("#33") and e["level"] == "warn"]
    check(bool(line) and "Lock✓" in line[-1]["msg"], "The log line contains the results of each step.")
    with open(server.log_path(), encoding="utf-8") as f:
        text = f.read()
    check("Traceback" in text and "[Calibration][Error]" in text, "There are categories and traceback")
    H({"op": "torque", "id": 33, "on": 1})

    print("Serial port original transmission and reception into log file")
    server.BUS.trace = server.bus_trace
    H({"op": "calibrate", "id": 32})
    text = open(server.log_path(), encoding="utf-8").read()
    check("→ #32 Position calibration" in text, "Sent out 0x0B The package is recorded (including hexadecimal)")
    check("Address 40‘Torque switch’" in text and "Address 31" in text, "The address and name are recorded in the read-write register.")
    check("← #32 Status 0x00" in text, "The response of the servo is also recorded.")
    check("SYNC_READ" not in text, "10 Hz The status polling is not recorded, otherwise the log will be all about it.")
    server.BUS.trace = None

    print("Log classification")
    cats = {e["cat"] for e in server.LOG}
    check({"Bus", "Movement", "Calibration", "Posture"} <= cats, f"Appearing categories {sorted(cats)}")
    ok_line = [e for e in server.LOG if e["cat"] == "Calibration" and e["msg"].startswith("#20 ")]
    check(bool(ok_line) and "Offset" in ok_line[0]["msg"] and "0x0B→2048✓" in ok_line[0]["msg"], "The successful one also records every step before and after the deviation.")
    if ok_line:
        print("    Example: " + ok_line[0]["msg"])

    print("Joints that will droop (real machine neck 0.62 step/milliseconds, bus per packet 1.5 ms)")
    port.latency_ms = 1.5
    for i in IDS:
        sv[i].droop = 0.62
    H({"op": "torque", "on": 1})
    server.BUS.states(IDS)
    held = {i: sv[i].phys for i in IDS}          # Torque is on, the servo is not moving
    r = H({"op": "calib_mid_all", "ids": IDS})
    st = server.BUS.states(IDS)
    check(len(r["ok"]) == 15, f"15 Everything is successful({len(r['ok'])} success, failure {list(r['bad'])[:3]})")
    # The real accuracy index: Substitute ”the physical position you set” into the new coordinate system, it should read exactly 2048.
    # It is a physical reality that a joint is hung down by gravity for a few steps and cannot be stopped; what can be stopped is"The zero position is damaged".
    worst = max(abs(held[i] + sv[i].off - 2048) for i in IDS)
    check(worst <= 2, f"Read after calibrating the position 2048(Maximum error {worst:.0f} step = {worst * 360 / 4096:.2f}°)")
    yank = max(abs(sv[i].phys - held[i]) for i in IDS)
    check(yank <= 20, f"The joint is not pulled away (maximum movement {yank:.1f} Step, which is the few milliseconds when the torque is turned off.)")
    for i in IDS:
        sv[i].droop = 0.0
    port.latency_ms = 0.0
    H({"op": "calib_undo"})

    print("Export register")
    r = H({"op": "dump", "id": 20})
    check(len(r["raw"]) == feetech.DUMP_END, f"read {len(r['raw'])} Byte, to address 86 So far")

    print("Unlock write register, change ID")
    H({"op": "write_reg", "id": 21, "addr": 21, "size": 1, "value": 40, "unlock": True})
    check(sv[21].r[21] == 40 and sv[21].r[55] == 1, "Write P=40, Lock after writing")
    ok = server.BUS.set_id(34, 35)
    check(ok and sv[34].r[5] == 35 and sv[34].r[55] == 1, "Change ID 34 → 35 Successful and locked")

    shutil.rmtree(tmp)
    print()
    print("All passed" if not FAILS else f"{len(FAILS)} The item failed: {FAILS}")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
