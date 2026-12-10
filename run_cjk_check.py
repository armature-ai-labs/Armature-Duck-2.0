#!/usr/bin/env python3
"""Repository-wide CJK check across active firmware, software, and tooling trees."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
CJK_RE = re.compile(r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]")

TARGETS = (
    "software/studio",
    "software/image",
    "software/updater",
    "software/duck-echo",
    "tools",
)

EXCLUDED_DIRS = {"__pycache__", ".git", "node_modules", "_testlogs", ".venv", "venv"}
EXCLUDED_PREFIXES = (
    REPO_ROOT / "software" / "studio" / "web" / "vendor",
    REPO_ROOT / "tools" / "rufus",
    REPO_ROOT / "tools" / "FeeTech_HD1910M_Servo",
)
EXCLUDED_FILES = {
    REPO_ROOT / "software" / "studio" / "deps" / "idna" / "uts46data.py",
    REPO_ROOT / "software" / "studio" / "deps" / "idna-3.10.dist-info" / "METADATA",
}
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2",
    ".bin", ".pyc", ".glb", ".gltf", ".7z", ".whl", ".zip", ".xz", ".img",
    ".stl", ".obj", ".blend", ".pdf",
}


def scan_tree(root: Path) -> list[str]:
    hits: list[str] = []
    if not root.exists():
        return hits
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
        dp = Path(dirpath)
        if any(dp == p or p in dp.parents for p in EXCLUDED_PREFIXES):
            dirnames[:] = []
            continue
        for fn in sorted(filenames):
            p = dp / fn
            if p in EXCLUDED_FILES or p.suffix.lower() in BINARY_SUFFIXES:
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for lineno, line in enumerate(text.splitlines(), 1):
                if CJK_RE.search(line):
                    rel = p.relative_to(REPO_ROOT)
                    hits.append(f"{rel}:{lineno}: {line.strip()[:100]}")
                    if len(hits) >= 100:
                        return hits
    return hits


def main() -> int:
    all_hits: list[str] = []
    for target in TARGETS:
        all_hits.extend(scan_tree(REPO_ROOT / target))
    if all_hits:
        print(f"FAIL: found {len(all_hits)} CJK hit(s):", file=sys.stderr)
        for hit in all_hits:
            print(f"  {hit}", file=sys.stderr)
        return 1
    print("OK: 0 CJK hits across:", ", ".join(TARGETS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
