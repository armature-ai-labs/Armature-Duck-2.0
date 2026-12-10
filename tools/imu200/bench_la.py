#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Logic Analyzer (24MHz 8CH / sigrok-cli) capture and Feetech/IMU200 bus validator.

Pairs with `repo/docs/HARDWARE_BENCH_BRINGUP_AND_LA_GUIDE.md` and `imu200.py`:
  python3 bench_la.py decode-uart --input uart_dump.txt
  python3 bench_la.py decode-uart --input uart_dump.txt --samplerate 12000000 --expect-full-bus
  python3 bench_la.py capture --port /dev/cu.usbserial-0001 --duration 3
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from typing import List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))

IMU_ID = 200
JOINT_IDS = [20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 10, 11, 12, 13, 14]
FULL_IDS = [IMU_ID] + JOINT_IDS
TICK_BUDGET_MS = 6.0
SYNC_READ_INSTR = 0x82
BROADCAST_ID = 0xFE
DEFAULT_SAMPLERATE = 12_000_000
DEFAULT_BAUD = 1_000_000

# Matches sigrok-cli -A uart=rx-data lines, e.g.:
#   "120-240 uart-1: FF"  or  "120-240 FF"  or  "0.001200 FF"
_SIGROK_SPAN_RE = re.compile(r"^\s*(\d+)-(\d+)\s+(?:[\w-]+:\s+)?([0-9A-Fa-f]{2})\s*$")
_TIME_BYTE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*[,:\s]\s*(?:0x)?([0-9A-Fa-f]{2})\s*$")
_PLAIN_HEX_RE = re.compile(r"\b(?:0x)?([0-9A-Fa-f]{2})\b")


@dataclass
class ByteEvent:
    """Single decoded UART byte with optional sample/time bounds."""

    value: int
    start_s: Optional[float] = None
    end_s: Optional[float] = None


@dataclass
class Packet:
    """Parsed Feetech/Dynamixel v1.0-style frame."""

    pkt_id: int
    length: int
    instr_or_err: int
    params: List[int]
    checksum: int
    expected_checksum: int
    checksum_ok: bool
    start_s: Optional[float] = None
    end_s: Optional[float] = None
    raw: List[int] = field(default_factory=list)

    @property
    def is_sync_read(self) -> bool:
        return self.pkt_id == BROADCAST_ID and self.instr_or_err == SYNC_READ_INSTR

    @property
    def sync_read_ids(self) -> List[int]:
        if not self.is_sync_read or len(self.params) < 2:
            return []
        return self.params[2:]


@dataclass
class SyncReadTransaction:
    """One sync_read request and all status replies before the next request."""

    request: Packet
    expected_ids: List[int]
    replies: List[Packet] = field(default_factory=list)

    @property
    def replied_ids(self) -> List[int]:
        return [r.pkt_id for r in self.replies]

    @property
    def missing_ids(self) -> List[int]:
        got = set(self.replied_ids)
        return [i for i in self.expected_ids if i not in got]

    @property
    def duration_ms(self) -> Optional[float]:
        if self.request.start_s is None:
            return None
        last = self.replies[-1] if self.replies else self.request
        if last.end_s is None:
            return None
        return (last.end_s - self.request.start_s) * 1000.0


def compute_checksum(pkt_id: int, length: int, instr_or_err: int, params: List[int]) -> int:
    """Feetech SCS/STS checksum: ~(ID + LEN + INSTR/ERR + sum(params)) & 0xFF."""
    total = (pkt_id + length + instr_or_err + sum(params)) & 0xFF
    return (~total) & 0xFF


def parse_uart_lines(text: str, samplerate: int = DEFAULT_SAMPLERATE) -> List[ByteEvent]:
    """Parse sigrok-cli UART annotation output, timestamped CSV, or raw hex text."""
    events: List[ByteEvent] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith(";"):
            continue
        m_span = _SIGROK_SPAN_RE.match(stripped)
        if m_span:
            s0, s1, hex_b = m_span.groups()
            events.append(
                ByteEvent(
                    value=int(hex_b, 16),
                    start_s=int(s0) / samplerate,
                    end_s=int(s1) / samplerate,
                )
            )
            continue
        m_time = _TIME_BYTE_RE.match(stripped)
        if m_time:
            t_s, hex_b = m_time.groups()
            t_val = float(t_s)
            events.append(ByteEvent(value=int(hex_b, 16), start_s=t_val, end_s=t_val))
            continue
        # Fallback: space-separated hex bytes on a line
        for hx in _PLAIN_HEX_RE.findall(stripped):
            events.append(ByteEvent(value=int(hx, 16)))
    return events


def parse_packets(events: List[ByteEvent]) -> Tuple[List[Packet], int]:
    """Extract Feetech frames from a ByteEvent stream; returns (packets, orphan_bytes)."""
    packets: List[Packet] = []
    orphans = 0
    i = 0
    n = len(events)

    while i < n:
        if i + 3 >= n:
            orphans += n - i
            break
        if events[i].value != 0xFF or events[i + 1].value != 0xFF:
            orphans += 1
            i += 1
            continue

        pkt_id = events[i + 2].value
        length = events[i + 3].value
        # Valid Feetech length is at least 2 (instr/err + chk) and at most 253
        if length < 2 or i + 4 + length > n:
            orphans += 1
            i += 1
            continue

        instr_or_err = events[i + 4].value
        param_count = length - 2
        params = [events[i + 5 + k].value for k in range(param_count)]
        chk = events[i + 4 + length - 1].value
        exp_chk = compute_checksum(pkt_id, length, instr_or_err, params)
        raw = [events[k].value for k in range(i, i + 4 + length)]

        packets.append(
            Packet(
                pkt_id=pkt_id,
                length=length,
                instr_or_err=instr_or_err,
                params=params,
                checksum=chk,
                expected_checksum=exp_chk,
                checksum_ok=(chk == exp_chk),
                start_s=events[i].start_s,
                end_s=events[i + 3 + length].end_s,
                raw=raw,
            )
        )
        i += 4 + length

    return packets, orphans


def analyze_trace(
    text: str,
    samplerate: int = DEFAULT_SAMPLERATE,
    expect_ids: Optional[List[int]] = None,
    tick_budget_ms: float = TICK_BUDGET_MS,
) -> dict:
    """Analyze a decoded UART trace and return a structured PASS/FAIL summary."""
    events = parse_uart_lines(text, samplerate=samplerate)
    packets, orphans = parse_packets(events)

    bad_checksums = [p for p in packets if not p.checksum_ok]
    transactions: List[SyncReadTransaction] = []
    current_tx: Optional[SyncReadTransaction] = None

    for pkt in packets:
        if pkt.is_sync_read:
            if current_tx is not None:
                transactions.append(current_tx)
            exp = expect_ids if expect_ids is not None else pkt.sync_read_ids
            current_tx = SyncReadTransaction(request=pkt, expected_ids=exp)
        elif current_tx is not None and pkt.pkt_id != BROADCAST_ID:
            current_tx.replies.append(pkt)

    if current_tx is not None:
        transactions.append(current_tx)

    missing_reply_txs = [tx for tx in transactions if tx.missing_ids]
    budget_violations = [
        tx for tx in transactions if tx.duration_ms is not None and tx.duration_ms > tick_budget_ms
    ]
    durations = [tx.duration_ms for tx in transactions if tx.duration_ms is not None]

    passed = (
        len(packets) > 0
        and len(bad_checksums) == 0
        and len(missing_reply_txs) == 0
        and len(budget_violations) == 0
    )

    return {
        "passed": passed,
        "byte_count": len(events),
        "packet_count": len(packets),
        "orphan_bytes": orphans,
        "bad_checksum_count": len(bad_checksums),
        "sync_read_count": len(transactions),
        "missing_reply_tx_count": len(missing_reply_txs),
        "budget_violation_count": len(budget_violations),
        "tick_budget_ms": tick_budget_ms,
        "max_tx_duration_ms": round(max(durations), 3) if durations else None,
        "seen_ids": sorted({p.pkt_id for p in packets if p.pkt_id != BROADCAST_ID}),
        "sample_missing_ids": missing_reply_txs[0].missing_ids if missing_reply_txs else [],
        "bad_checksum_packets": [
            {"id": p.pkt_id, "got": hex(p.checksum), "expected": hex(p.expected_checksum)}
            for p in bad_checksums[:5]
        ],
    }


def _print_report(summary: dict, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(summary, indent=2))
        return
    status = "PASS" if summary["passed"] else "FAIL"
    print(f"[{status}] Bytes={summary['byte_count']} Packets={summary['packet_count']} "
          f"Orphans={summary['orphan_bytes']} BadCRC={summary['bad_checksum_count']}")
    print(f"       SyncReads={summary['sync_read_count']} "
          f"MissingReplyTxs={summary['missing_reply_tx_count']} "
          f"BudgetViolations(>{summary['tick_budget_ms']}ms)={summary['budget_violation_count']}")
    if summary["max_tx_duration_ms"] is not None:
        print(f"       MaxTxDuration={summary['max_tx_duration_ms']} ms")
    print(f"       SeenIDs={summary['seen_ids']}")
    if summary["sample_missing_ids"]:
        print(f"       FirstMissingIDs={summary['sample_missing_ids']}")
    if summary["bad_checksum_packets"]:
        print(f"       BadCRCSamples={summary['bad_checksum_packets']}")


def cmd_decode_uart(args: argparse.Namespace) -> int:
    with open(args.input, "r", encoding="utf-8") as fh:
        text = fh.read()
    expect_ids = FULL_IDS if args.expect_full_bus else None
    summary = analyze_trace(text, samplerate=args.samplerate, expect_ids=expect_ids)
    _print_report(summary, as_json=args.json)
    return 0 if summary["passed"] else 1


def cmd_capture(args: argparse.Namespace) -> int:
    sigrok_bin = shutil.which("sigrok-cli")
    if not sigrok_bin:
        print(
            "[ERROR] sigrok-cli not found in PATH.\n"
            "Install it on macOS with: brew install sigrok-cli\n"
            "Then verify your 24MHz 8CH analyzer with: sigrok-cli --scan",
            file=sys.stderr,
        )
        return 2

    with tempfile.TemporaryDirectory(prefix="tduck_la_") as tmpdir:
        sr_path = args.save_sr or os.path.join(tmpdir, "capture.sr")
        time_ms = int(args.duration * 1000)
        cap_cmd = [
            sigrok_bin,
            "--driver", args.driver,
            "--config", f"samplerate={args.samplerate}",
            "--time", str(time_ms),
            "--channels", args.channels,
            "-o", sr_path,
        ]
        print(f"[LA] Starting capture ({args.duration}s @ {args.samplerate} Hz): {' '.join(cap_cmd)}")
        la_proc = subprocess.Popen(cap_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        imu_rc = 0
        if args.port:
            time.sleep(0.25)
            imu_cmd = [sys.executable, os.path.join(HERE, "imu200.py"), "check", "--port", args.port]
            print(f"[BUS] Running: {' '.join(imu_cmd)}")
            imu_res = subprocess.run(imu_cmd, check=False)
            imu_rc = imu_res.returncode

        la_out, la_err = la_proc.communicate(timeout=args.duration + 15)
        if la_proc.returncode != 0:
            print(f"[ERROR] sigrok-cli capture failed (rc={la_proc.returncode}):\n{la_err}", file=sys.stderr)
            return la_proc.returncode

        dec_cmd = [
            sigrok_bin,
            "-i", sr_path,
            "-P", f"uart:rx={args.uart_channel}:baudrate={DEFAULT_BAUD}",
            "-A", "uart=rx-data",
        ]
        dec_res = subprocess.run(dec_cmd, capture_output=True, text=True, check=False)
        if dec_res.returncode != 0:
            print(f"[ERROR] sigrok-cli decode failed:\n{dec_res.stderr}", file=sys.stderr)
            return dec_res.returncode

        expect_ids = FULL_IDS if args.expect_full_bus else None
        summary = analyze_trace(dec_res.stdout, samplerate=args.samplerate, expect_ids=expect_ids)
        _print_report(summary, as_json=args.json)
        return 0 if (summary["passed"] and imu_rc == 0) else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="24MHz 8CH Logic Analyzer & Feetech/IMU200 bench validator")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("decode-uart", help="Decode and validate a UART text/CSV dump")
    d.add_argument("--input", required=True, help="Path to sigrok-cli UART dump or hex log")
    d.add_argument("--samplerate", type=int, default=DEFAULT_SAMPLERATE, help="Sample rate in Hz (default 12M)")
    d.add_argument("--expect-full-bus", action="store_true", help="Require all 16 IDs (200 + 15 servos) per sync_read")
    d.add_argument("--json", action="store_true", help="Output JSON summary")
    d.set_defaults(func=cmd_decode_uart)

    c = sub.add_parser("capture", help="Capture via sigrok-cli (and optionally run imu200.py check)")
    c.add_argument("--port", help="Optional serial port (e.g. /dev/cu.usbserial-XXXX) to run imu200.py check")
    c.add_argument("--duration", type=float, default=3.0, help="Capture duration in seconds (default 3.0)")
    c.add_argument("--driver", default="fx2lafw", help="sigrok driver (default fx2lafw)")
    c.add_argument("--samplerate", type=int, default=DEFAULT_SAMPLERATE, help="Sample rate in Hz (default 12M)")
    c.add_argument("--channels", default="D0=DXL_BUS", help="sigrok channels spec (default D0=DXL_BUS)")
    c.add_argument("--uart-channel", default="DXL_BUS", help="Channel name for UART RX decode")
    c.add_argument("--save-sr", help="Optional path to save raw .sr capture for PulseView")
    c.add_argument("--expect-full-bus", action="store_true", help="Require all 16 IDs per sync_read")
    c.add_argument("--json", action="store_true", help="Output JSON summary")
    c.set_defaults(func=cmd_capture)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
