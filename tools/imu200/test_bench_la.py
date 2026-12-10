#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for bench_la.py using synthetic sigrok-cli UART traces."""

import os
import struct
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bench_la  # noqa: E402


def make_packet(pkt_id: int, instr_or_err: int, params):
    length = len(params) + 2
    chk = bench_la.compute_checksum(pkt_id, length, instr_or_err, params)
    return [0xFF, 0xFF, pkt_id, length, instr_or_err, *params, chk]


def to_sigrok_lines(raw_bytes, start_sample=100, step_samples=120):
    """Format bytes as sigrok-cli `-A uart=rx-data` lines at 12 MHz (120 samples = 10 us/byte)."""
    lines = []
    s = start_sample
    for b in raw_bytes:
        lines.append(f"{s}-{s + step_samples} uart-1: {b:02X}")
        s += step_samples
    return "\n".join(lines), s


class TestBenchLa(unittest.TestCase):
    def test_valid_sync_read_and_imu200_reply(self):
        req = make_packet(0xFE, 0x82, [56, 15, 200])
        block = list(struct.pack("<hhhHHHBB", 57, -114, 29, 0, 0, 0, 1, 0)) + [0]
        reply = make_packet(200, 0x00, block)

        req_txt, next_s = to_sigrok_lines(req, start_sample=0)
        # 500 us turnaround (6000 samples @ 12MHz)
        rep_txt, _ = to_sigrok_lines(reply, start_sample=next_s + 6000)
        trace = req_txt + "\n" + rep_txt

        summary = bench_la.analyze_trace(trace, samplerate=12_000_000)
        self.assertTrue(summary["passed"], summary)
        self.assertEqual(summary["packet_count"], 2)
        self.assertEqual(summary["bad_checksum_count"], 0)
        self.assertEqual(summary["sync_read_count"], 1)
        self.assertEqual(summary["missing_reply_tx_count"], 0)
        self.assertEqual(summary["seen_ids"], [200])
        self.assertLess(summary["max_tx_duration_ms"], bench_la.TICK_BUDGET_MS)

    def test_bad_checksum_fails(self):
        reply = make_packet(200, 0x00, [0] * 15)
        reply[-1] ^= 0xFF  # corrupt checksum
        txt, _ = to_sigrok_lines(reply)
        summary = bench_la.analyze_trace(txt)
        self.assertFalse(summary["passed"])
        self.assertEqual(summary["bad_checksum_count"], 1)

    def test_missing_id_fails(self):
        req = make_packet(0xFE, 0x82, [56, 15, 200, 20])
        reply_200 = make_packet(200, 0x00, [0] * 15)
        txt, _ = to_sigrok_lines(req + reply_200)
        summary = bench_la.analyze_trace(txt)
        self.assertFalse(summary["passed"])
        self.assertEqual(summary["missing_reply_tx_count"], 1)
        self.assertEqual(summary["sample_missing_ids"], [20])

    def test_budget_violation_fails(self):
        req = make_packet(0xFE, 0x82, [56, 15, 200])
        reply = make_packet(200, 0x00, [0] * 15)
        req_txt, next_s = to_sigrok_lines(req, start_sample=0)
        # Delay reply by 8 ms (96,000 samples @ 12MHz) -> exceeds 6.0 ms budget
        rep_txt, _ = to_sigrok_lines(reply, start_sample=next_s + 96_000)
        summary = bench_la.analyze_trace(req_txt + "\n" + rep_txt, samplerate=12_000_000)
        self.assertFalse(summary["passed"])
        self.assertEqual(summary["budget_violation_count"], 1)
        self.assertGreater(summary["max_tx_duration_ms"], bench_la.TICK_BUDGET_MS)


if __name__ == "__main__":
    unittest.main()
