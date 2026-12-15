#!/usr/bin/env python3
"""Register the mutable global stage status without changing the status file."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from jsonschema import Draft202012Validator, FormatChecker

STABLE_ID = "GLOBAL_STAGE_STATUS"
STATUS_PATH = "workflow/stage_status.json"
MANIFEST_PATH = "solve/artifacts_manifest.json"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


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


def collect_path_values(value: object) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for child in value.values():
            found.update(collect_path_values(child))
    elif isinstance(value, list):
        for child in value:
            found.update(collect_path_values(child))
    elif isinstance(value, str) and "/" in value and not value.startswith(("http://", "https://")):
        found.add(value.replace("\\", "/"))
    return found


def validate_status(status: dict) -> None:
    schema_path = Path(__file__).with_name("stage_status.schema.json")
    schema = read_json(schema_path)
    errors = sorted(
        Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(status),
        key=lambda error: list(error.absolute_path),
    )
    if errors:
        details = "; ".join(error.message for error in errors[:5])
        raise ValueError(f"stage_status.json 未通过 Schema: {details}")
    current = status.get("current_stage")
    selected = status.get(current)
    if selected["status"] == "pending":
        raise ValueError(f"current_stage={current}，但 {current}.status 仍为 pending。")


def archive_id(sha256: str) -> str:
    return f"GLOBAL_STAGE_STATUS_HISTORY_{sha256[:12].upper()}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root", type=Path)
    parser.add_argument("--producer", required=True, help="实际修改 stage_status.json 的 skill 或脚本")
    parser.add_argument("--source-artifact", action="append", default=[])
    args = parser.parse_args()

    root = args.project_root.resolve()
    status_path = root / STATUS_PATH
    manifest_path = root / MANIFEST_PATH
    if not status_path.is_file() or not manifest_path.is_file():
        raise FileNotFoundError(f"缺少 {STATUS_PATH} 或 {MANIFEST_PATH}")

    before = digest(status_path)
    status = read_json(status_path)
    validate_status(status)
    manifest = read_json(manifest_path)
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list):
        raise ValueError("artifacts_manifest.json 缺少 artifacts 数组。")

    stable = next((item for item in artifacts if item.get("artifact_id") == STABLE_ID), None)
    if stable and stable.get("sha256", "").lower() == before.lower() and stable.get("status") == "current":
        print(f"GLOBAL_STAGE_STATUS_CURRENT sha256={before}")
        return 0

    now = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    previous_sources: list[str] = []
    if stable:
        previous_sources = list(stable.get("source_artifacts") or [])
        old_hash = stable.get("sha256", "")
        if old_hash:
            history = dict(stable)
            history["artifact_id"] = archive_id(old_hash)
            history["status"] = "stale"
            if not any(item.get("artifact_id") == history["artifact_id"] for item in artifacts):
                artifacts.append(history)

    for item in artifacts:
        if item.get("path") == STATUS_PATH and item.get("status") == "current":
            item["status"] = "stale"

    current_by_path = {
        item.get("path"): item.get("artifact_id")
        for item in artifacts
        if item.get("status") == "current" and item.get("path") and item.get("artifact_id")
    }
    discovered = [current_by_path[path] for path in sorted(collect_path_values(status)) if path in current_by_path]
    sources = list(dict.fromkeys([*args.source_artifact, *discovered, *previous_sources]))
    record = {
        "artifact_id": STABLE_ID,
        "kind": "manifest",
        "phase": "main",
        "problem": "GLOBAL",
        "path": STATUS_PATH,
        "sha256": before,
        "producer": args.producer,
        "source_artifacts": sources,
        "created_at": now,
        "status": "current",
        "role": "pipeline",
    }
    if stable:
        stable.clear()
        stable.update(record)
    else:
        artifacts.append(record)
    manifest["generated_at"] = now

    if digest(status_path) != before:
        raise RuntimeError("登记期间 stage_status.json 发生变化，已停止写入。")
    atomic_json_write(manifest_path, manifest)
    if digest(status_path) != before:
        raise RuntimeError("登记完成后 stage_status.json 哈希变化。")
    print(f"GLOBAL_STAGE_STATUS_REGISTER_PASS sha256={before} producer={args.producer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
