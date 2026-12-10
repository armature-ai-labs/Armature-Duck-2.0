"""Append-only TSV decision & verification ledger (pstack show-me-your-work)."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Any

HEADER = ("id", "ts", "run_id", "phase", "skill", "decision", "evidence", "status", "supersedes")


def _clean_cell(value: Any) -> str:
    txt = "" if value is None else str(value)
    return " ".join(txt.replace("\t", " ").splitlines()).strip()[:500]


class DecisionLedger:
    """Thread-safe append-only TSV ledger under <state_dir>/agent/decisions.tsv."""

    def __init__(self, state_dir: str | Path):
        self.dir = Path(state_dir) / "agent"
        self.path = self.dir / "decisions.tsv"
        self._lock = threading.Lock()
        self._seq = 0
        self._init_seq()

    def _init_seq(self) -> None:
        if not self.path.is_file():
            return
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
            self._seq = max(0, len(lines) - 1)
        except OSError:
            self._seq = 0

    def _ensure_header(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not self.path.is_file() or self.path.stat().st_size == 0:
            self.path.write_text("\t".join(HEADER) + "\n", encoding="utf-8")

    def append(
        self,
        *,
        run_id: str,
        phase: str,
        skill: str,
        decision: str,
        evidence: str,
        status: str = "ok",
        supersedes: str = "",
    ) -> dict[str, str]:
        with self._lock:
            self._ensure_header()
            self._seq += 1
            row_id = f"d-{self._seq:04d}"
            ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            row = {
                "id": row_id,
                "ts": ts,
                "run_id": _clean_cell(run_id),
                "phase": _clean_cell(phase),
                "skill": _clean_cell(skill),
                "decision": _clean_cell(decision),
                "evidence": _clean_cell(evidence),
                "status": _clean_cell(status),
                "supersedes": _clean_cell(supersedes),
            }
            line = "\t".join(row[k] for k in HEADER) + "\n"
            with self.path.open("a", encoding="utf-8") as f:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())
            return row

    def read(self, *, run_id: str | None = None, limit: int = 100) -> list[dict[str, str]]:
        with self._lock:
            if not self.path.is_file():
                return []
            lines = self.path.read_text(encoding="utf-8").splitlines()
        rows: list[dict[str, str]] = []
        for ln in lines[1:]:
            parts = ln.split("\t")
            if len(parts) < len(HEADER):
                parts += [""] * (len(HEADER) - len(parts))
            item = dict(zip(HEADER, parts[: len(HEADER)]))
            if run_id and item.get("run_id") != run_id:
                continue
            rows.append(item)
        return rows[-max(1, limit) :]

    def audit(self, *, run_id: str | None = None) -> dict[str, Any]:
        """Summarize ledger integrity and verification counts."""
        rows = self.read(run_id=run_id, limit=500)
        superseded = {r["supersedes"] for r in rows if r.get("supersedes")}
        active = [r for r in rows if r["id"] not in superseded]
        statuses: dict[str, int] = {}
        for r in active:
            st = r.get("status") or "unknown"
            statuses[st] = statuses.get(st, 0) + 1
        return {
            "total_rows": len(rows),
            "active_rows": len(active),
            "superseded_count": len(superseded),
            "statuses": statuses,
            "path": str(self.path),
        }
