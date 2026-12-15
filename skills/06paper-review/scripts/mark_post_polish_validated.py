#!/usr/bin/env python3
"""Atomically mark a completed 06 post-polish validation in POLISH_REPORT.json.

This is the sole writer for the transition
``post_polish_validation: pending -> passed``.  It first invokes the shared
checker in its pending-only prevalidation mode, records the exact current
COMPILE_REPORT.json hash, writes the report atomically, and finally runs the
strict checker.  A strict-check failure restores the exact original bytes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


POLISH_REPORT = "write/POLISH_REPORT.json"
COMPILE_REPORT = "write/COMPILE_REPORT.json"
CHECKER = Path(__file__).resolve().parents[2] / "03model-solve" / "scripts" / "check_post_polish_report.py"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json_write(path: Path, value: dict) -> None:
    handle, temporary = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def atomic_bytes_write(path: Path, value: bytes) -> None:
    handle, temporary = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".rollback", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def run_checker(root: Path, *, pending: bool) -> subprocess.CompletedProcess[str]:
    args = [sys.executable, str(CHECKER), str(root)]
    if pending:
        args.append("--prevalidate-pending")
    return subprocess.run(args, text=True, capture_output=True, encoding="utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    args = parser.parse_args()
    root = args.project_root.resolve()
    polish_path = root / POLISH_REPORT
    compile_path = root / COMPILE_REPORT
    if not CHECKER.is_file():
        raise FileNotFoundError(f"缺少严格校验器: {CHECKER}")
    if not polish_path.is_file() or not compile_path.is_file():
        raise FileNotFoundError(f"缺少 {POLISH_REPORT} 或 {COMPILE_REPORT}")

    original = polish_path.read_bytes()
    try:
        polish = json.loads(original.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"POLISH_REPORT.json 无法解析: {exc}") from exc
    if polish.get("post_polish_validation") != "pending":
        raise RuntimeError(
            "mark-post-polish 只允许 pending -> passed；"
            f"当前为 {polish.get('post_polish_validation')!r}"
        )

    preflight = run_checker(root, pending=True)
    if preflight.returncode != 0:
        raise RuntimeError(f"post-polish pending 预校验失败:\n{preflight.stdout}{preflight.stderr}")

    compile_sha = digest(compile_path)
    polish["post_polish_validation"] = "passed"
    polish["post_polish_validated_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    polish["post_polish_compile_report_sha256"] = compile_sha
    atomic_json_write(polish_path, polish)

    strict = run_checker(root, pending=False)
    if strict.returncode != 0:
        atomic_bytes_write(polish_path, original)
        raise RuntimeError(f"post-polish 严格复验失败，已回滚 POLISH_REPORT.json:\n{strict.stdout}{strict.stderr}")
    print(f"POST_POLISH_VALIDATION_MARKED compile_report_sha256={compile_sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
