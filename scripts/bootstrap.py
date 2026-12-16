#!/usr/bin/env python3
"""Cross-machine workstation bootstrapper for Armature Duck 2.0.

Zero external dependencies and compatible with Python 3.9+ (including macOS
system /usr/bin/python3) so a fresh clone can locate or provision Python 3.12,
generate .mcp.json for Antigravity/Cursor/Claude Code, and run local verification.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
STUDIO_DIR = REPO_ROOT / "software" / "studio"
MCP_TEMPLATE = REPO_ROOT / ".mcp.json.example"
MCP_LOCAL = REPO_ROOT / ".mcp.json"
MIN_PYTHON = (3, 10)
DEFAULT_HOST = "duck-c4ef.local"
DEFAULT_USER = "radxa"


def python_version_tuple(exe: str) -> Optional[tuple]:
    """Return (major, minor, micro) for an executable, or None on error."""
    try:
        out = subprocess.check_output(
            [exe, "-c", "import sys; print(sys.version_info[0], sys.version_info[1], sys.version_info[2])"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        ).strip()
        parts = [int(x) for x in out.split()]
        return tuple(parts[:3]) if len(parts) >= 3 else None
    except Exception:
        return None


def find_compatible_python(preferred: Optional[str] = None) -> Optional[str]:
    """Locate a Python >= 3.10 interpreter across venv, uv, ~/.local, Homebrew, and PATH."""
    candidates = []
    if preferred:
        candidates.append(preferred)
    venv_py = REPO_ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    candidates.append(str(venv_py))
    home = Path.home()
    for ver in ("3.13", "3.12", "3.11", "3.10"):
        candidates.extend([
            str(home / ".local" / "bin" / f"python{ver}"),
            f"/opt/homebrew/bin/python{ver}",
            f"/usr/local/bin/python{ver}",
            shutil.which(f"python{ver}") or "",
        ])
    candidates.extend([sys.executable, shutil.which("python3") or "", shutil.which("python") or ""])

    seen = set()
    for raw in candidates:
        if not raw or raw in seen:
            continue
        seen.add(raw)
        if not Path(raw).exists() and shutil.which(raw) is None:
            continue
        ver = python_version_tuple(raw)
        if ver and ver[:2] >= MIN_PYTHON:
            return str(Path(raw).resolve()) if Path(raw).exists() else raw
    return None


def ensure_uv_python(install_uv: bool = True) -> Optional[str]:
    """Use uv to install Python 3.12 locally when no >= 3.10 interpreter is installed."""
    uv_bin = shutil.which("uv") or str(Path.home() / ".local" / "bin" / "uv")
    if not Path(uv_bin).exists() and shutil.which(uv_bin) is None:
        return None
    try:
        print("Installing Python 3.12 via uv...")
        subprocess.run([uv_bin, "python", "install", "3.12"], check=True)
        found = subprocess.check_output([uv_bin, "python", "find", "3.12"], text=True).strip()
        return found or find_compatible_python()
    except Exception as exc:
        print(f"Warning: uv python install 3.12 failed: {exc}", file=sys.stderr)
        return None


def ensure_venv(python_exe: str, dry_run: bool = False) -> Path:
    """Create repo .venv backed by the >= 3.10 interpreter so tooling shares one env."""
    venv_dir = REPO_ROOT / ".venv"
    venv_py = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if venv_py.exists():
        ver = python_version_tuple(str(venv_py))
        if ver and ver[:2] >= MIN_PYTHON:
            return venv_py
    if dry_run:
        return Path(python_exe)
    uv_bin = shutil.which("uv")
    if uv_bin:
        subprocess.run([uv_bin, "venv", "--allow-existing", "--python", python_exe, str(venv_dir)], check=True)
    else:
        subprocess.run([python_exe, "-m", "venv", str(venv_dir)], check=True)
    for sp in venv_dir.glob("lib/python*/site-packages"):
        (sp / "armature_studio.pth").write_text(
            "\n".join([
                str(STUDIO_DIR / "deps"),
                str(STUDIO_DIR),
                str(STUDIO_DIR / "dev"),
                str(REPO_ROOT / "tools"),
            ]) + "\n",
            encoding="utf-8",
        )
    win_sp = venv_dir / "Lib" / "site-packages"
    if win_sp.is_dir():
        (win_sp / "armature_studio.pth").write_text(
            "\n".join([
                str(STUDIO_DIR / "deps"),
                str(STUDIO_DIR),
                str(STUDIO_DIR / "dev"),
                str(REPO_ROOT / "tools"),
            ]) + "\n",
            encoding="utf-8",
        )
    return venv_py if venv_py.exists() else Path(python_exe)


def build_mcp_entry(python_exe: str, host: str, user: str, studio_url: Optional[str] = None) -> dict:
    """Construct the canonical MCP server configuration dict for this clone."""
    url = studio_url or f"http://{host}:8000"
    return {
        "command": str(python_exe),
        "args": [str(REPO_ROOT / "tools" / "studio_mcp.py")],
        "env": {
            "ARMATURE_STUDIO_URL": url,
            "ARMATURE_RADXA_HOST": host,
            "ARMATURE_RADXA_USER": user,
        },
    }


def write_repo_mcp(entry: dict, dry_run: bool = False) -> None:
    """Write repo-local gitignored .mcp.json for Cursor / Claude / local tools."""
    payload = {"mcpServers": {"armature-studio": entry}}
    if dry_run:
        print(f"[dry-run] Would write {MCP_LOCAL} -> command={entry['command']} url={entry['env']['ARMATURE_STUDIO_URL']}")
        return
    MCP_LOCAL.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {MCP_LOCAL}")


def install_antigravity_mcp(entry: dict, dry_run: bool = False) -> None:
    """Safely merge armature-studio into Antigravity's global ~/.gemini/config/mcp_config.json."""
    cfg_path = Path.home() / ".gemini" / "config" / "mcp_config.json"
    existing: dict = {}
    had_content = False
    if cfg_path.exists():
        raw = cfg_path.read_text(encoding="utf-8").strip()
        if raw:
            had_content = True
            existing = json.loads(raw)
    servers = existing.setdefault("mcpServers", {})
    servers["armature-studio"] = entry
    if dry_run:
        print(f"[dry-run] Would update {cfg_path}")
        return
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    if had_content:
        backup = cfg_path.with_suffix(".json.bak")
        shutil.copy2(cfg_path, backup)
    cfg_path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {cfg_path}")


def verify_doc_links() -> list:
    """Verify local Markdown links in key onboarding docs resolve to existing repo paths."""
    docs = [
        "AGENTS.md",
        "README.md",
        "HANDOFF.md",
        "RESUME_GUIDE.md",
        ".agent/skills/armature-studio-browser/SKILL.md",
    ]
    missing = []
    for doc in docs:
        p = REPO_ROOT / doc
        if not p.is_file():
            missing.append(f"{doc} (missing file)")
            continue
        text = p.read_text(encoding="utf-8")
        for link in re.findall(r"\[[^\]]+\]\(([^)#]+)", text):
            if link.startswith(("http://", "https://", "mailto:")):
                continue
            target = (p.parent / link).resolve()
            if not target.exists():
                missing.append(f"{doc} -> {link}")
    return missing


def run_verification(python_exe: str, include_full_tests: bool = False) -> int:
    """Run CJK invariant, Studio selfcheck, JS syntax, and tests."""
    core_modules = [
        "tests.test_servo_safety",
        "tests.test_evidence_map",
        "tests.test_control_graph",
        "tests.test_orchestrator_pipeline",
        "tests.test_studio_mcp",
        "tests.test_eval_map",
        "tests.test_backend",
        "tests.test_armature_v21",
        "tests.test_startup_status",
        "tests.test_servo",
    ]
    runner_code = (
        "import os, sys, unittest; "
        "HERE = os.getcwd(); "
        "sys.path[:0] = [os.path.join(HERE, 'deps'), HERE, os.path.join(HERE, 'dev'), os.path.abspath(os.path.join(HERE, '../../tools'))]; "
        f"suite = unittest.defaultTestLoader.loadTestsFromNames({core_modules!r}); "
        "res = unittest.TextTestRunner(verbosity=1).run(suite); "
        "sys.exit(0 if res.wasSuccessful() else 1)"
    )
    steps = [
        ("CJK repo scan", [python_exe, str(REPO_ROOT / "run_cjk_check.py")], REPO_ROOT),
        ("CJK Studio test", [python_exe, "-I", str(STUDIO_DIR / "tests" / "test_no_cjk.py")], REPO_ROOT),
        ("Studio selfcheck", [python_exe, "-I", str(STUDIO_DIR / "run.py"), "--selfcheck"], STUDIO_DIR),
    ]
    if include_full_tests:
        steps.append(("Full Studio test suite", [python_exe, "-I", str(STUDIO_DIR / "run_tests.py")], STUDIO_DIR))
    else:
        steps.append(("Core v2.2 & MCP unit suite", [python_exe, "-I", "-c", runner_code], STUDIO_DIR))

    for label, cmd, cwd in steps:
        print(f"==> [{label}] {cmd[0]} ...")
        res = subprocess.run(cmd, cwd=str(cwd))
        if res.returncode != 0:
            print(f"FAIL: {label} exited with {res.returncode}", file=sys.stderr)
            return res.returncode

    if shutil.which("node"):
        js_files = sorted(STUDIO_DIR.glob("web/*.js"))
        for js in js_files:
            res = subprocess.run(["node", "--check", str(js)])
            if res.returncode != 0:
                print(f"FAIL: node --check {js}", file=sys.stderr)
                return res.returncode
        print(f"==> [JS syntax] Verified {len(js_files)} web/*.js files OK")
    return 0


def check_robot_ssh(host: str, user: str) -> None:
    """Non-blocking diagnostic probe for Radxa SSH reachability."""
    res = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=2", f"{user}@{host}", "echo OK"],
        capture_output=True,
        text=True,
    )
    if res.returncode == 0:
        print(f"Robot SSH OK: {user}@{host}")
    else:
        print(f"Robot SSH offline/unpaired ({user}@{host}); run ssh-copy-id when robot is powered.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap Armature Duck 2.0 on any workstation.")
    parser.add_argument("--python", help="Explicit Python >= 3.10 executable path")
    parser.add_argument("--host", default=os.environ.get("ARMATURE_RADXA_HOST", DEFAULT_HOST), help="Robot hostname or IP")
    parser.add_argument("--user", default=os.environ.get("ARMATURE_RADXA_USER", DEFAULT_USER), help="Robot SSH user")
    parser.add_argument("--studio-url", default=os.environ.get("ARMATURE_STUDIO_URL"), help="Override Studio URL in .mcp.json")
    parser.add_argument("--check", action="store_true", help="Read-only check mode (suitable for CI / dry runs)")
    parser.add_argument("--dry-run", action="store_true", help="Preview writes without modifying files")
    parser.add_argument("--verify", action="store_true", help="Run CJK, selfcheck, JS check, and Studio test suites")
    parser.add_argument("--full-tests", action="store_true", help="Run complete run_tests.py during --verify")
    parser.add_argument("--install-antigravity", action="store_true", help="Register armature-studio in ~/.gemini/config/mcp_config.json")
    parser.add_argument("--check-robot", action="store_true", help="Probe Radxa SSH reachability")
    args = parser.parse_args()

    dry = args.check or args.dry_run
    if not MCP_TEMPLATE.is_file():
        print(f"FAIL: missing {MCP_TEMPLATE}", file=sys.stderr)
        return 1
    json.loads(MCP_TEMPLATE.read_text(encoding="utf-8"))

    py_exe = find_compatible_python(args.python)
    if not py_exe and not dry:
        py_exe = ensure_uv_python()
    if not py_exe:
        print(
            "FAIL: Python >= 3.10 is required. Install uv + Python 3.12 "
            "(`curl -LsSf https://astral.sh/uv/install.sh | sh && uv python install 3.12`) "
            "or `brew install python@3.12`.",
            file=sys.stderr,
        )
        return 1

    ver = python_version_tuple(py_exe)
    print(f"Python >= 3.10 OK: {py_exe} ({'.'.join(map(str, ver or ()))})")

    broken_links = verify_doc_links()
    if broken_links:
        print("FAIL: broken local Markdown links detected:", broken_links, file=sys.stderr)
        return 1

    if args.check:
        rc = run_verification(py_exe, include_full_tests=False) if args.verify else 0
        print("Bootstrap --check OK.")
        return rc

    target_py = ensure_venv(py_exe, dry_run=dry)
    entry = build_mcp_entry(str(target_py), args.host, args.user, args.studio_url)
    write_repo_mcp(entry, dry_run=dry)
    if args.install_antigravity:
        install_antigravity_mcp(entry, dry_run=dry)

    if args.check_robot:
        check_robot_ssh(args.host, args.user)

    if args.verify:
        rc = run_verification(str(target_py), include_full_tests=args.full_tests)
        if rc != 0:
            return rc

    print("Bootstrap ready. Start with AGENTS.md, RESUME_GUIDE.md, and HANDOFF.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
