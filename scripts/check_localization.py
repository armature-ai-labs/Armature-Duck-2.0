#!/usr/bin/env python3
"""Check first-party text and filenames for untranslated Chinese (stdlib only).

Run from any directory with:
    python3 scripts/check_localization.py

Compatibility exceptions are documented in docs/LOCALIZATION.md. Speech strings
are allowlisted by token hash, not by file, so new untranslated strings still fail.
"""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tokenize

ROOT = Path(__file__).resolve().parents[1]
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
POLICY = ROOT / "scripts" / "localization-exceptions.json"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def files() -> list[Path]:
    output = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
    )
    return sorted({ROOT / name for name in output.decode("utf-8").split("\0") if name})


def protected_speech_lines(text: str, allowed: set[str]) -> list[tuple[int, int]]:
    """Return character offsets for exactly the reviewed compatibility tokens."""
    offsets = [0]
    for line in text.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    ranges = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.STRING and digest(token.string) in allowed:
                ranges.append((offsets[token.start[0] - 1] + token.start[1],
                               offsets[token.end[0] - 1] + token.end[1]))
    except (tokenize.TokenError, IndentationError) as exc:
        raise ValueError(f"Cannot tokenize speech source: {exc}") from exc
    return ranges


def check() -> list[str]:
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    hits = []
    for path in files():
        if not path.is_file():
            continue  # Deleted paths remain in the index until the change is staged.
        name = path.relative_to(ROOT).as_posix()
        if HAN.search(name):
            hits.append(f"{name}: untranslated filename")
        if any(name.startswith(prefix) for prefix in policy["vendor_prefixes"]):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeError:
            continue  # Original PDFs, office documents, CAD data, images and archives.
        if name in policy["source_snapshots"]:
            if digest(text) != policy["source_snapshots"][name]:
                hits.append(f"{name}: source snapshot changed; review its localization exception")
            continue
        if path.suffix == ".html" and re.search(r"<html\b[^>]*\blang\s*=\s*['\"]zh(?:[-'\"])", text, re.IGNORECASE):
            hits.append(f"{name}: Chinese page locale in English content")
        allowed = set(policy["speech_tokens"].get(name, []))
        spans = protected_speech_lines(text, allowed) if allowed else []
        offset = 0
        for number, line in enumerate(text.splitlines(keepends=True), 1):
            # Patch context/removals must match the original upstream source.
            if path.suffix == ".patch" and (not line.startswith("+") or line.startswith("+++")):
                offset += len(line)
                continue
            for match in HAN.finditer(line):
                at = offset + match.start()
                if not any(start <= at < end for start, end in spans):
                    hits.append(f"{name}:{number}: untranslated Chinese text")
                    break
            offset += len(line)
    return hits


def main() -> int:
    hits = check()
    if hits:
        print("\n".join(hits))
        print(f"\nLocalization check failed: {len(hits)} issue(s).")
        return 1
    print("Localization check passed: first-party text and paths are in English.")
    print("Reviewed compatibility and original-source exceptions are unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
