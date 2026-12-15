#!/usr/bin/env python3
"""Migrate solve/workflow_status.json from schema 1.1 to 1.2.

1.2 adds:
  - stage enum includes `reopened`
  - transition_history from/to enums include `reopened`
  - optional `reopen_context` object（solve 侧仅保留关联 `reopen_id`，
    target/recovery_phase 等恢复上下文由全局 stage_status.reopen_context 持有；
    若旧项目已带精简前的完整 solve reopen_context，需手动裁剪为仅 reopen_id）

Migration does NOT change models, results, or existing state. It only bumps
schema_version and (if the stage/history already reference reopened) adds a
placeholder-free structural upgrade. For existing projects still at 1.1, it
writes schema_version=1.2 and otherwise leaves data untouched.

Usage:
  python migrate_workflow_status_12.py <project_root> [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

STATUS_PATH = "solve/workflow_status.json"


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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    root = args.project_root.resolve()
    status_path = root / STATUS_PATH
    if not status_path.is_file():
        print(f"缺少 {STATUS_PATH}，无需迁移")
        return 0

    before = digest(status_path)
    data = read_json(status_path)
    version = data.get("schema_version")
    if version == "1.2":
        print(f"已是 1.2：{status_path}")
        return 0
    if version not in {"1.0", "1.1"}:
        print(f"未知 schema_version={version}，拒绝迁移")
        return 1

    print(f"迁移前: schema_version={version} stage={data.get('stage')} sha256={before[:12]}")
    migrated = dict(data)
    migrated["schema_version"] = "1.2"
    # no structural changes — 1.2 widens enums; reopen_context (若已存在) 需为仅 reopen_id 的关联形式

    if args.dry_run:
        print("DRY-RUN: 仅报告，不写文件。")
        print(f"迁移后: schema_version=1.2（数据其余部分不变）")
        return 0

    atomic_json_write(status_path, migrated)
    after = digest(status_path)
    print(f"迁移完成: schema_version 1.1->1.2 sha256 {before[:12]} -> {after[:12]}")
    print("MIGRATE_WORKFLOW_STATUS_12_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
