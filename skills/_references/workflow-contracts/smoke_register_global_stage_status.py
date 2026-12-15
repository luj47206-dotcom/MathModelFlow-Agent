#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


with tempfile.TemporaryDirectory(prefix="global-stage-status-") as temporary:
    root = Path(temporary)
    status_path = root / "workflow" / "stage_status.json"
    manifest_path = root / "solve" / "artifacts_manifest.json"
    status = {
        "current_stage": "stage3",
        "stage1": {"status": "passed", "handoff": "handoff/stage1_to_stage2.md"},
        "stage2": {"status": "passed", "handoff": "handoff/stage2_to_stage3.json"},
        "stage3": {"status": "running", "handoff": None},
        "active_mode": "outcome",
        "updated_at": "2026-01-01T00:00:00+08:00",
    }
    write(status_path, status)
    write(manifest_path, {"schema_version": "1.0", "run_id": "smoke", "generated_at": "", "artifacts": []})
    script = Path(__file__).with_name("register_global_stage_status.py")

    subprocess.run([sys.executable, str(script), str(root), "--producer", "05paper-write"], check=True)
    first_hash = sha(status_path)
    status["stage3"]["status"] = "passed"
    status["updated_at"] = "2026-01-01T01:00:00+08:00"
    write(status_path, status)
    subprocess.run([sys.executable, str(script), str(root), "--producer", "06paper-review"], check=True)
    second_hash = sha(status_path)
    subprocess.run([sys.executable, str(script), str(root), "--producer", "06paper-review"], check=True)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    stable = [item for item in manifest["artifacts"] if item["artifact_id"] == "GLOBAL_STAGE_STATUS"]
    history = [item for item in manifest["artifacts"] if item["artifact_id"].startswith("GLOBAL_STAGE_STATUS_HISTORY_")]
    current_path = [item for item in manifest["artifacts"] if item["path"] == "workflow/stage_status.json" and item["status"] == "current"]
    assert len(stable) == 1 and stable[0]["sha256"] == second_hash
    assert stable[0]["producer"] == "06paper-review"
    assert len(history) == 1 and history[0]["sha256"] == first_hash and history[0]["status"] == "stale"
    assert len(current_path) == 1
    assert sha(status_path) == second_hash
    manifest_hash = sha(manifest_path)
    status["stage3"]["status"] = "completed"
    write(status_path, status)
    failed = subprocess.run(
        [sys.executable, str(script), str(root), "--producer", "07paper-polish"],
        capture_output=True,
        text=True,
    )
    assert failed.returncode != 0
    assert sha(manifest_path) == manifest_hash
    print("GLOBAL_STAGE_STATUS_SMOKE_PASS")
