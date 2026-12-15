#!/usr/bin/env python3
"""Smoke-test semantic figure naming for plot tasks and chart manifests."""
from __future__ import annotations
import json, subprocess, sys, tempfile
from pathlib import Path

SCRIPT = Path(__file__).with_name("validate_workflow_contracts.py")

def run(*args: str) -> None:
    result = subprocess.run([sys.executable, str(SCRIPT), *args], text=True, capture_output=True)
    if result.returncode:
        raise SystemExit(result.stdout + result.stderr)

def must_fail(*args: str) -> None:
    result = subprocess.run([sys.executable, str(SCRIPT), *args], text=True, capture_output=True)
    if result.returncode == 0:
        raise SystemExit("expected validation failure, but command passed")

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    data = root / "solve" / "q1" / "baseline"; data.mkdir(parents=True)
    (data / "T1.csv").write_text("x,cost\n1,2\n", encoding="utf-8")
    naming = {"subject": "不同运输方式", "relation": "对单位配送成本的影响", "core_metric": "单位配送成本", "caption": "不同运输方式对单位配送成本的影响", "file_slug": "运输方式对单位成本的影响"}
    task = {"task_id": "Q1_F1", "chart_id": "F1_1", "problem": "Q1", "data_artifact_id": "DATA", "data_file": "solve/q1/baseline/T1.csv", "required_columns": ["x", "cost"], "recommended_chart": "comparison", "purpose": "比较成本", "argument_role": "支持方案比较", "core_claim": "运输方式影响单位配送成本。", "evidence_role": "comparison", "comparison_scope": ["baseline"], "required": True, "output_dir": "plot/baseline/q1", "suggested_file": "F1_1_运输方式对单位成本的影响_baseline.png", "naming": naming}
    tasks = {"schema_version": "1.1", "mode": "baseline", "generated_from": "solve/report.md", "generated_at": "2026-07-17T00:00:00+08:00", "tasks": [task]}
    task_path = root / "solve" / "plot_tasks_baseline.json"; task_path.parent.mkdir(parents=True, exist_ok=True); task_path.write_text(json.dumps(tasks, ensure_ascii=False), encoding="utf-8")
    run("plot", str(task_path), "--project-root", str(root))
    legacy = dict(tasks); legacy["schema_version"] = "1.0"; legacy_task = dict(task); legacy_task.pop("chart_id"); legacy_task.pop("naming"); legacy["tasks"] = [legacy_task]
    legacy_path = root / "solve" / "plot_tasks_legacy.json"; legacy_path.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
    run("plot", str(legacy_path), "--project-root", str(root))
    # 1.1 must include chart_id + naming — schema-level negative cases
    missing_ci = json.loads(json.dumps(tasks)); missing_ci["tasks"][0].pop("chart_id")
    missing_ci_path = root / "solve" / "plot_tasks_missing_chart_id.json"; missing_ci_path.write_text(json.dumps(missing_ci, ensure_ascii=False), encoding="utf-8")
    must_fail("plot", str(missing_ci_path), "--project-root", str(root))
    missing_naming = json.loads(json.dumps(tasks)); missing_naming["tasks"][0].pop("naming")
    missing_naming_path = root / "solve" / "plot_tasks_missing_naming.json"; missing_naming_path.write_text(json.dumps(missing_naming, ensure_ascii=False), encoding="utf-8")
    must_fail("plot", str(missing_naming_path), "--project-root", str(root))
    invalid = json.loads(json.dumps(tasks)); invalid["tasks"][0]["naming"]["caption"] = "单位配送成本柱状图"
    invalid_path = root / "solve" / "plot_tasks_invalid.json"; invalid_path.write_text(json.dumps(invalid, ensure_ascii=False), encoding="utf-8")
    must_fail("plot", str(invalid_path), "--project-root", str(root))
    chart_dir = root / "plot" / "baseline" / "q1"; chart_dir.mkdir(parents=True)
    png = chart_dir / task["suggested_file"]; png.write_bytes(b"png")
    chart = {"chart_id": "F1_1", "file": png.name, "type": "bar", "caption": naming["caption"], "argument_role": task["argument_role"], "core_claim": task["core_claim"], "evidence_role": task["evidence_role"], "data_source": "T1.csv", "width_hint": "wide", "naming": naming}
    manifest = {"schema_version": "1.1", "question": 1, "mode": "baseline", "generated_at": "2026-07-17T00:00:00+08:00", "charts": [chart], "tables": []}
    manifest_path = chart_dir / "charts_manifest.json"; manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    run("charts", str(manifest_path), "--project-root", str(root))
print("PLOT_CONTRACT_SMOKE_PASS")
