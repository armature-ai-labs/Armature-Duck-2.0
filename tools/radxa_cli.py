#!/usr/bin/env python3
"""Radxa-side hardware diagnostics and Feetech servo bus CLI for Armature Duck 2.0.

Outputs structured JSON for both direct SSH/local use and Antigravity 2.0 MCP calls.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

STUDIO_DIR = Path("/opt/microduck/software/current/studio")
if not STUDIO_DIR.is_dir():
    STUDIO_DIR = Path(__file__).resolve().parents[1] / "software" / "studio"
for _p in (STUDIO_DIR / "deps", STUDIO_DIR):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

CANONICAL_IDS = [20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 10, 11, 12, 13, 14]
JOINT_NAMES = {
    20: "Left Hip Yaw", 21: "Left Hip Roll", 22: "Left Hip Pitch", 23: "Left Knee", 24: "Left Ankle",
    30: "Neck Pitch", 31: "Head Pitch", 32: "Head Yaw", 33: "Head Roll", 34: "Mouth",
    10: "Right Hip Yaw", 11: "Right Hip Roll", 12: "Right Hip Pitch", 13: "Right Knee", 14: "Right Ankle",
}
IMU_BUS_ID = 200
HELPER = "/usr/local/sbin/microduck-helper"
SERVICES = ("microduck-studio", "robotd", "tofd", "duck-echo", "microduck-netcheck")


def _run(cmd: list[str], timeout: float = 10.0, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        input=input_text,
        stdin=subprocess.DEVNULL if input_text is None else None,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _service_states() -> dict[str, str]:
    out: dict[str, str] = {}
    for svc in SERVICES:
        try:
            res = _run(["systemctl", "is-active", svc], timeout=4.0)
            out[svc] = (res.stdout or res.stderr or "unknown").strip()
        except Exception as exc:  # noqa: BLE001
            out[svc] = f"error:{exc}"
    return out


def _bus_holder(port: str = "/dev/ttyS2") -> str:
    try:
        res = _run(["fuser", port], timeout=3.0)
        pids = (res.stdout or "").strip().split()
        if not pids:
            return ""
        ps = _run(["ps", "-p", ",".join(pids), "-o", "pid=,comm="], timeout=3.0)
        return ps.stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


@contextlib.contextmanager
def _acquire_bus(port: str = "/dev/ttyS2", timeout_ms: int = 15):
    holder = _bus_holder(port)
    if "python" in holder.lower():
        raise RuntimeError(
            f"Studio Servo Tuning currently holds {port} ({holder}). "
            "Click 'Hand Back to robotd' in #/servos first."
        )
    took = False
    if port == "/dev/ttyS2" and Path(HELPER).is_file():
        res = _run(["sudo", "-n", HELPER, "bus-take"], timeout=12.0, input_text=json.dumps({"by": "radxa_cli"}))
        if res.returncode != 0:
            detail = (res.stderr or res.stdout or "").strip()
            raise RuntimeError(f"microduck-helper bus-take failed: {detail}")
        took = True
    try:
        from studio.bus.feetech import FeetechBus
        bus = FeetechBus(port, timeout=max(0.005, timeout_ms / 1000.0))
        try:
            yield bus
        finally:
            bus.close()
    finally:
        if took:
            with contextlib.suppress(Exception):
                _run(["sudo", "-n", HELPER, "bus-give-back"], timeout=12.0, input_text=json.dumps({"by": "radxa_cli", "soft": True}))


def cmd_preflight(port: str = "/dev/ttyS2") -> dict:
    from studio.servo_ops import pihat_preflight
    data = pihat_preflight(bus_path=port)
    data["services"] = _service_states()
    data["bus_holder"] = _bus_holder(port)
    return {"ok": True, "data": data}


def cmd_bus_scan(port: str = "/dev/ttyS2", start: int = 0, end: int = 253, timeout_ms: int = 15, bus_factory=None) -> dict:
    ctx = bus_factory(port, timeout_ms) if bus_factory else _acquire_bus(port, timeout_ms)
    with ctx as bus:
        found = []
        for sid in range(max(0, start), min(253, end) + 1):
            err = bus.ping(sid)
            if err is None:
                continue
            item = {
                "id": sid,
                "kind": "imu" if sid == IMU_BUS_ID else "servo",
                "known": sid in JOINT_NAMES,
                "joint": JOINT_NAMES.get(sid, "IMU Board" if sid == IMU_BUS_ID else "Unassigned"),
                "err": err,
            }
            if sid != IMU_BUS_ID:
                with contextlib.suppress(Exception):
                    item["pos"] = bus.read_u16(sid, 56)
                with contextlib.suppress(Exception):
                    item["volts"] = round(bus.read_u8(sid, 62) * 0.1, 1)
            found.append(item)
        present_servos = {f["id"] for f in found if f["kind"] == "servo"}
        missing_canonical = [i for i in CANONICAL_IDS if i not in present_servos]
        return {
            "ok": True,
            "data": {
                "port": port,
                "found": found,
                "servo_count": len(present_servos),
                "imu_200": any(f["id"] == IMU_BUS_ID for f in found),
                "missing_canonical": missing_canonical,
            },
        }


def cmd_servo_pulse(sid: int, port: str = "/dev/ttyS2", bus_factory=None) -> dict:
    if sid == IMU_BUS_ID:
        raise ValueError(f"ID {IMU_BUS_ID} is the IMU board, not a servo")
    ctx = bus_factory(port, 25) if bus_factory else _acquire_bus(port, 25)
    with ctx as bus:
        pos = bus.read_u16(sid, 56)
        target = min(4095, pos + 55) if pos + 55 <= 4095 else max(0, pos - 55)
        bus.write_u8(sid, 40, 1)
        bus.write_u16(sid, 42, target)
        time.sleep(0.22)
        bus.write_u16(sid, 42, pos)
        time.sleep(0.22)
        bus.write_u8(sid, 40, 0)
        return {"ok": True, "data": {"id": sid, "pos": pos, "target": target}}


def cmd_servo_set_id(old_id: int, new_id: int, port: str = "/dev/ttyS2", bus_factory=None) -> dict:
    if not (0 <= new_id <= 253) or IMU_BUS_ID in (old_id, new_id):
        raise ValueError(f"Invalid ID (must be 0..253 and not {IMU_BUS_ID})")
    ctx = bus_factory(port, 25) if bus_factory else _acquire_bus(port, 25)
    with ctx as bus:
        if bus.ping(old_id) is None:
            raise RuntimeError(f"Servo #{old_id} did not respond")
        swapped_to = None
        if new_id != old_id and bus.ping(new_id) is not None:
            for cand in range(240, 253):
                if cand != old_id and bus.ping(cand) is None:
                    if not bus.set_id(new_id, cand):
                        raise RuntimeError(f"Failed moving occupant #{new_id} -> #{cand}")
                    swapped_to = cand
                    break
            if swapped_to is None:
                raise RuntimeError(f"ID {new_id} is occupied and no temp ID (240..252) is free")
        ok = bool(bus.set_id(old_id, new_id))
        return {"ok": ok, "data": {"old_id": old_id, "new_id": new_id, "swapped_occupant_to": swapped_to}}


def cmd_logs(unit: str = "robotd", lines: int = 30) -> dict:
    clean_unit = unit.strip()
    if clean_unit not in SERVICES:
        raise ValueError(f"Unit must be one of {SERVICES}")
    res = _run(["journalctl", "-u", clean_unit, "-n", str(max(1, min(100, lines))), "--no-pager"], timeout=6.0)
    return {"ok": res.returncode == 0, "data": {"unit": clean_unit, "lines": res.stdout.splitlines()}}


def _resolve_port(port: str) -> str:
    if port and port != "auto":
        return port
    for cand in ("/dev/ttyCH343USB0", "/dev/ttyUSB0", "/dev/ttyS2"):
        if os.path.exists(cand):
            return cand
    return "/dev/ttyS2"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Armature Radxa Hardware CLI")
    p.add_argument("--port", default="auto")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("preflight")
    sc = sub.add_parser("bus-scan")
    sc.add_argument("--start", type=int, default=0)
    sc.add_argument("--end", type=int, default=253)
    sc.add_argument("--timeout-ms", type=int, default=15)
    pu = sub.add_parser("servo-pulse")
    pu.add_argument("id", type=int)
    si = sub.add_parser("servo-set-id")
    si.add_argument("old_id", type=int)
    si.add_argument("new_id", type=int)
    lg = sub.add_parser("logs")
    lg.add_argument("--unit", default="robotd")
    lg.add_argument("--lines", type=int, default=30)

    args = p.parse_args(argv)
    port = _resolve_port(args.port)
    try:
        if args.cmd == "preflight":
            res = cmd_preflight(port)
        elif args.cmd == "bus-scan":
            res = cmd_bus_scan(port, args.start, args.end, args.timeout_ms)
        elif args.cmd == "servo-pulse":
            res = cmd_servo_pulse(args.id, port)
        elif args.cmd == "servo-set-id":
            res = cmd_servo_set_id(args.old_id, args.new_id, port)
        elif args.cmd == "logs":
            res = cmd_logs(args.unit, args.lines)
        else:
            raise ValueError(f"Unknown command: {args.cmd}")
        print(json.dumps(res))
        return 0
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
