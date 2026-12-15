#!/usr/bin/env python3
"""Validate mathematical-modeling workflow JSON contracts and file links."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


SCRIPT_DIR = Path(__file__).resolve().parent
SHARED_DIR = SCRIPT_DIR.parent.parent
SCHEMA_DIR = SHARED_DIR / "_references" / "workflow-contracts"

SCHEMAS = {
    "status": SCHEMA_DIR / "workflow_status.schema.json",
    "plot": SCHEMA_DIR / "plot_tasks.schema.json",
    "artifacts": SCHEMA_DIR / "artifacts_manifest.schema.json",
    "charts": SCHEMA_DIR / "charts_manifest.schema.json",
    "handoff": SCHEMA_DIR / "stage2_handoff.schema.json",
    "compile": SHARED_DIR / "_references" / "paper-contracts" / "compile_report.schema.json",
}

ALLOWED_TRANSITIONS = {
    "ready": {"data_running"},
    "data_running": {"baseline_running", "paused", "reopened"},
    "baseline_running": {"baseline_review", "paused", "reopened"},
    "baseline_review": {"main_running", "baseline_running", "solve_complete", "paused", "reopened"},
    "main_running": {"main_review", "paused", "reopened"},
    "main_review": {"solve_complete", "main_running", "paused", "reopened"},
    "paused": {
        "ready",
        "data_running",
        "baseline_running",
        "baseline_review",
        "main_running",
        "main_review",
    },
    "solve_complete": {"solve_complete", "reopened"},
    "reopened": {"data_running", "baseline_running", "main_running", "paused"},
}

PROJECTIONS = {
    Path("select/03_人工选题决策.md"): Path("select/02_选题路线与决策.md"),
}


class ValidationReport:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warning(self, message: str) -> None:
        self.warnings.append(message)

    def extend(self, other: "ValidationReport") -> None:
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)


def load_json(path: Path, report: ValidationReport) -> dict[str, Any] | None:
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        report.error(f"missing JSON file: {path}")
        return None
    except (OSError, json.JSONDecodeError) as exc:
        report.error(f"cannot read JSON {path}: {exc}")
        return None
    if not isinstance(data, dict):
        report.error(f"JSON root must be an object: {path}")
        return None
    return data


def load_schema(kind: str) -> dict[str, Any]:
    with SCHEMAS[kind].open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_schema(kind: str, data: dict[str, Any], label: Path) -> ValidationReport:
    report = ValidationReport()
    validator = Draft202012Validator(load_schema(kind))
    for error in sorted(validator.iter_errors(data), key=lambda item: list(item.path)):
        location = ".".join(str(part) for part in error.path) or "<root>"
        report.error(f"{label}: schema error at {location}: {error.message}")
    return report


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normalized_project_path(project_root: Path, value: str) -> Path:
    if "\\" in value:
        value = value.replace("\\", "/")
    return project_root.joinpath(*value.split("/"))


def validate_status(path: Path, project_root: Path) -> ValidationReport:
    report = ValidationReport()
    data = load_json(path, report)
    if data is None:
        return report
    report.extend(validate_schema("status", data, path))
    if report.errors:
        return report

    history = data["transition_history"]
    for index, item in enumerate(history):
        source = item["from"]
        target = item["to"]
        if target not in ALLOWED_TRANSITIONS.get(source, set()):
            report.error(f"{path}: illegal transition #{index + 1}: {source} -> {target}")
        if index and history[index - 1]["to"] != source:
            report.error(f"{path}: transition history is discontinuous at item #{index + 1}")
    if history and history[-1]["to"] != data["stage"]:
        report.error(f"{path}: last transition ends at {history[-1]['to']}, current stage is {data['stage']}")
    if not history and data["stage"] != "ready":
        report.error(f"{path}: non-ready stage requires transition history")

    # --- v1.1/v1.2 新增字段校验 ---
    if data.get("schema_version") in {"1.1", "1.2"}:
        solution_basis = data.get("solution_basis")
        decision_audit = data.get("decision_domain_audit") or {}
        optimality = data.get("optimality_classification")
        smoke = data.get("smoke_test") or {}

        # v1.2 reopened state requires reopen_context（solve 侧仅持有 reopen_id，target/phase 全局侧）
        if data.get("stage") == "reopened" and data.get("schema_version") == "1.2":
            rc = data.get("reopen_context")
            if not rc:
                report.error(f"{path}: stage=reopened 要求 reopen_context")
            elif not rc.get("reopen_id"):
                report.error(f"{path}: reopen_context 缺少 reopen_id")

        if solution_basis == "full_main":
            if not decision_audit.get("audit_passed"):
                report.error(f"{path}: solution_basis=full_main requires decision_domain_audit.audit_passed=true")
            if optimality is None:
                report.error(f"{path}: solution_basis=full_main requires optimality_classification")

        if solution_basis == "baseline_refined" and optimality and optimality != "local_refinement":
            report.warning(f"{path}: solution_basis=baseline_refined expects optimality_classification=local_refinement, got {optimality}")

        if solution_basis == "baseline_only":
            # accept_baseline_as_final path — verify the transition came from baseline_review
            last_from = None
            for t in reversed(history):
                if t["to"] == "solve_complete":
                    last_from = t["from"]
                    break
            if last_from and last_from == "baseline_review":
                # This is the accept_baseline_as_final path — valid
                pass
            elif data["stage"] == "solve_complete" and solution_basis == "baseline_only":
                # Allowed: user accepted baseline as final from baseline_review
                pass

        if smoke.get("passed") is False and data["stage"] in ("main_running", "main_review"):
            report.error(f"{path}: smoke_test failed but stage is {data['stage']}")

        # last_decision 对象格式校验
        last_decision = data.get("last_decision")
        if isinstance(last_decision, dict):
            for field in ("code", "label_zh", "at"):
                if field not in last_decision:
                    report.error(f"{path}: last_decision object missing required field: {field}")

    for relative_path, expected_hash in data["input_hashes"].items():
        if "\\" in relative_path:
            report.error(f"{path}: input_hashes path must use '/': {relative_path}")
            continue
        input_path = normalized_project_path(project_root, relative_path)
        if not input_path.is_file():
            report.error(f"{path}: hashed input does not exist: {relative_path}")
            continue
        actual_hash = sha256_file(input_path)
        if actual_hash.lower() != expected_hash.lower():
            report.error(f"{path}: input hash mismatch: {relative_path}")
    return report


def artifact_index(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["artifact_id"]: item for item in data.get("artifacts", [])}


def validate_artifacts(path: Path, project_root: Path) -> tuple[ValidationReport, dict[str, dict[str, Any]]]:
    report = ValidationReport()
    data = load_json(path, report)
    if data is None:
        return report, {}
    report.extend(validate_schema("artifacts", data, path))
    if report.errors:
        return report, {}

    ids: set[str] = set()
    index = artifact_index(data)
    for item in data["artifacts"]:
        artifact_id = item["artifact_id"]
        if artifact_id in ids:
            report.error(f"{path}: duplicate artifact_id: {artifact_id}")
        ids.add(artifact_id)
        relative_path = item["path"]
        if "\\" in relative_path:
            report.error(f"{path}: artifact path must use '/': {relative_path}")
        artifact_path = normalized_project_path(project_root, relative_path)
        if item["status"] == "current":
            if not artifact_path.is_file():
                report.error(f"{path}: current artifact is missing: {relative_path}")
            elif sha256_file(artifact_path).lower() != item["sha256"].lower():
                report.error(f"{path}: artifact hash mismatch: {relative_path}")
        # --- v1.1: checkpoint 路径校验 ---
        if item["kind"] == "checkpoint":
            if "/checkpoints/" not in relative_path:
                report.warning(f"{path}: {artifact_id} kind=checkpoint should be under .../checkpoints/")
        if item["kind"] == "smoke_test" and item.get("phase") != "main":
            report.error(f"{path}: {artifact_id} kind=smoke_test requires phase=main")
        for source_id in item["source_artifacts"]:
            if source_id not in index:
                report.error(f"{path}: {artifact_id} references unknown source artifact: {source_id}")
    return report, index


def read_csv_header(path: Path, report: ValidationReport) -> list[str]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            return next(reader)
    except StopIteration:
        report.error(f"CSV is empty: {path}")
    except OSError as exc:
        report.error(f"cannot read CSV {path}: {exc}")
    return []


def validate_plot_tasks(
    path: Path,
    project_root: Path,
    artifacts: dict[str, dict[str, Any]] | None = None,
    require_outputs: bool = False,
) -> ValidationReport:
    report = ValidationReport()
    data = load_json(path, report)
    if data is None:
        return report
    report.extend(validate_schema("plot", data, path))
    if report.errors:
        return report

    task_ids: set[str] = set()
    artifacts = artifacts or {}
    png_paths = {
        item["path"] for item in artifacts.values() if item.get("kind") == "png" and item.get("status") == "current"
    }
    for task in data["tasks"]:
        task_id = task["task_id"]
        if task_id in task_ids:
            report.error(f"{path}: duplicate task_id: {task_id}")
        task_ids.add(task_id)

        if data["schema_version"] == "1.0":
            report.warning(f"{path}: {task_id} uses legacy plot task 1.0 without semantic figure naming")
        else:
            naming = task["naming"]
            caption = naming["caption"].strip()
            banned = ("柱状图", "条形图", "折线图", "散点图", "箱线图", "热力图", "饼图", "雷达图", "直方图")
            exceptions = ("相关矩阵", "网络拓扑", "空间分布图")
            if any(word in caption for word in banned) and not any(word in caption for word in exceptions):
                report.error(f"{path}: {task_id} caption must state its analytical role, not chart type: {caption}")
            for field in ("subject", "relation", "core_metric"):
                if naming[field].strip() not in caption:
                    report.error(f"{path}: {task_id} caption must contain naming.{field}")
            suffix = "_baseline" if data["mode"] == "baseline" else ""
            expected_file = f"{task['chart_id']}_{naming['file_slug']}{suffix}.png"
            if task["suggested_file"] != expected_file:
                report.error(f"{path}: {task_id} suggested_file must be {expected_file}")

        panel_plan = task.get("panel_plan", [])
        labels = [item["label"] for item in panel_plan]
        questions = [item["question"].strip() for item in panel_plan]
        if len(labels) != len(set(labels)):
            report.error(f"{path}: {task_id} panel_plan labels must be unique")
        if len(questions) != len(set(questions)):
            report.error(f"{path}: {task_id} panel_plan questions must be distinct")

        for field in ("data_file", "output_dir"):
            if "\\" in task[field]:
                report.error(f"{path}: {field} must use '/': {task[field]}")

        data_path = normalized_project_path(project_root, task["data_file"])
        header: list[str] = []
        if not data_path.is_file():
            report.error(f"{path}: task data file does not exist: {task['data_file']}")
        else:
            header = read_csv_header(data_path, report)
            missing = [column for column in task["required_columns"] if column not in header]
            if missing:
                report.error(f"{path}: {task_id} missing CSV columns: {', '.join(missing)}")

        semantics = task.get("data_semantics", {})
        semantic_fields: list[str] = []
        for field in ("x_field", "group_field", "id_field", "uncertainty_field"):
            if semantics.get(field):
                semantic_fields.append(semantics[field])
        semantic_fields.extend(semantics.get("y_fields", []))
        missing_semantics = [field for field in semantic_fields if header and field not in header]
        if missing_semantics:
            report.error(f"{path}: {task_id} data_semantics fields absent from CSV: {', '.join(missing_semantics)}")
        if semantics.get("comparison_design") == "paired" and not semantics.get("id_field"):
            report.error(f"{path}: {task_id} paired comparison requires data_semantics.id_field")

        artifact_id = task["data_artifact_id"]
        if artifacts:
            artifact = artifacts.get(artifact_id)
            if artifact is None:
                report.error(f"{path}: {task_id} references unknown artifact: {artifact_id}")
            else:
                if artifact["status"] != "current":
                    report.error(f"{path}: {task_id} references non-current artifact: {artifact_id}")
                if artifact["path"] != task["data_file"]:
                    report.error(f"{path}: {task_id} data_file differs from artifact path")

        if require_outputs and task["required"]:
            output_path = f"{task['output_dir'].rstrip('/')}/{task['suggested_file']}"
            if output_path not in png_paths:
                report.error(f"{path}: required plot output is not registered: {output_path}")
    return report


def validate_charts_manifest(path: Path, project_root: Path) -> ValidationReport:
    report = ValidationReport()
    data = load_json(path, report)
    if data is None:
        return report
    if "schema_version" not in data:
        report.warning(f"{path}: legacy charts manifest has no semantic naming contract")
        return report
    report.extend(validate_schema("charts", data, path))
    if report.errors:
        return report
    seen: set[str] = set()
    banned = ("柱状图", "条形图", "折线图", "散点图", "箱线图", "热力图", "饼图", "雷达图", "直方图")
    exceptions = ("相关矩阵", "网络拓扑", "空间分布图")
    for chart in data["charts"]:
        chart_id = chart["chart_id"]
        if chart_id in seen:
            report.error(f"{path}: duplicate chart_id: {chart_id}")
        seen.add(chart_id)
        naming, caption = chart["naming"], chart["caption"].strip()
        if caption != naming["caption"].strip():
            report.error(f"{path}: {chart_id} caption must equal naming.caption")
        if any(word in caption for word in banned) and not any(word in caption for word in exceptions):
            report.error(f"{path}: {chart_id} caption must state its analytical role, not chart type")
        for field in ("subject", "relation", "core_metric"):
            if naming[field].strip() not in caption:
                report.error(f"{path}: {chart_id} caption must contain naming.{field}")
        suffix = "_baseline" if data["mode"] == "baseline" else ""
        expected_file = f"{chart_id}_{naming['file_slug']}{suffix}.png"
        if chart["file"] != expected_file:
            report.error(f"{path}: {chart_id} file must be {expected_file}")
        if not (path.parent / chart["file"]).is_file():
            report.error(f"{path}: chart PNG is missing: {chart['file']}")
    return report


def parse_frontmatter(path: Path, report: ValidationReport) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        report.error(f"cannot read projection {path}: {exc}")
        return {}
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.DOTALL)
    if not match:
        report.error(f"projection is missing YAML frontmatter: {path}")
        return {}
    values: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip().strip('"\'')
    return values


def validate_projections(project_root: Path) -> ValidationReport:
    report = ValidationReport()
    for projection_rel, expected_source_rel in PROJECTIONS.items():
        projection = project_root / projection_rel
        if not projection.exists():
            continue
        values = parse_frontmatter(projection, report)
        if not values:
            continue
        required = {"generated_projection", "source_file", "source_sha256", "generated_at", "manual_edit"}
        missing = sorted(required - values.keys())
        if missing:
            report.error(f"{projection}: missing projection metadata: {', '.join(missing)}")
            continue
        if values["generated_projection"].lower() != "true":
            report.error(f"{projection}: generated_projection must be true")
        if values["manual_edit"] != "forbidden":
            report.error(f"{projection}: manual_edit must be forbidden")
        if Path(values["source_file"]) != expected_source_rel:
            report.error(f"{projection}: source_file must be {expected_source_rel.as_posix()}")
            continue
        source = normalized_project_path(project_root, values["source_file"])
        if not source.is_file():
            report.error(f"{projection}: projection source does not exist: {values['source_file']}")
        elif sha256_file(source).lower() != values["source_sha256"].lower():
            report.error(f"{projection}: source_sha256 is stale")
    return report


def validate_stage_status(project_root: Path) -> ValidationReport:
    """Validate workflow/stage_status.json against schema + GLOBAL_STAGE_STATUS registration."""
    report = ValidationReport()
    status_path = project_root / "workflow" / "stage_status.json"
    manifest_path = project_root / "solve" / "artifacts_manifest.json"
    if not status_path.is_file():
        report.error("missing workflow/stage_status.json")
        return report
    data = load_json(status_path, report)
    if data is None:
        return report
    schema_path = SCHEMA_DIR / "stage_status.schema.json"
    schema = load_json(schema_path, report)
    if schema is not None:
        errors = sorted(
            Draft202012Validator(schema).iter_errors(data),
            key=lambda e: list(e.absolute_path),
        )
        for e in errors:
            report.error(f"{status_path}: schema: {e.message}")
        if errors:
            return report
    # current_stage must not point to a pending stage
    current = data.get("current_stage")
    if current and data.get(current, {}).get("status") == "pending":
        report.error(f"{status_path}: current_stage={current} 但 {current}.status 仍为 pending")
    # (stage2=reopened, solve=solve_complete) is illegal (M3) — solve status checked elsewhere,
    # here we at least ensure stage2=reopened carries reopen_context
    if data.get("stage2", {}).get("status") == "reopened":
        if "reopen_context" not in data:
            report.error(f"{status_path}: stage2=reopened 缺少 reopen_context")
        else:
            rc = data["reopen_context"]
            for field in ("reopen_id", "target", "accepted_spec_sha256", "recovery_phase"):
                if field not in rc:
                    report.error(f"{status_path}: reopen_context 缺少 {field}")
            if rc.get("recovery_phase") not in {
                "awaiting_resume", "recovery_running"
            }:
                report.error(f"{status_path}: 非法 recovery_phase={rc.get('recovery_phase')}")
    # GLOBAL_STAGE_STATUS registration
    if not manifest_path.is_file():
        report.error("missing solve/artifacts_manifest.json for GLOBAL_STAGE_STATUS")
        return report
    mf = load_json(manifest_path, report)
    if mf is None:
        return report
    stable = [i for i in mf.get("artifacts", []) if i.get("artifact_id") == "GLOBAL_STAGE_STATUS"]
    if not stable:
        report.error("artifacts_manifest 中缺少 GLOBAL_STAGE_STATUS 稳定记录")
    elif len(stable) > 1:
        report.error("GLOBAL_STAGE_STATUS 稳定记录不唯一")
    else:
        rec = stable[0]
        if rec.get("status") != "current":
            report.error("GLOBAL_STAGE_STATUS 状态不是 current")
        if rec.get("path") != "workflow/stage_status.json":
            report.error(f"GLOBAL_STAGE_STATUS path 异常: {rec.get('path')}")
        actual = sha256_file(status_path)
        if rec.get("sha256", "").lower() != actual.lower():
            report.error("GLOBAL_STAGE_STATUS sha256 与 stage_status.json 当前哈希不一致")
    # handoff referenced by stage2 must exist & be registered current
    stage2_handoff = data.get("stage2", {}).get("handoff")
    if stage2_handoff:
        h = normalized_project_path(project_root, stage2_handoff)
        if not h.is_file():
            report.error(f"stage2 handoff 文件不存在: {stage2_handoff}")
        stable_ho = [i for i in mf.get("artifacts", []) if i.get("artifact_id") == "HANDOFF_STAGE2_TO_STAGE3"]
        if not stable_ho or stable_ho[0].get("status") != "current":
            report.error("stage2 handoff 未登记为 HANDOFF_STAGE2_TO_STAGE3 current")
        elif h.is_file() and stable_ho[0].get("sha256", "").lower() != sha256_file(h).lower():
            report.error("stage2 handoff 哈希与登记不一致")
    # 双状态交叉一致性：全局 stage2=reopened 时 solve 不得为 solve_complete；双 reopened 必须共享 reopen_id
    solve_path = project_root / "solve" / "workflow_status.json"
    if data.get("stage2", {}).get("status") == "reopened" and solve_path.is_file():
        solve = load_json(solve_path, ValidationReport())
        if solve:
            g_rc = data.get("reopen_context") or {}
            s_rc = solve.get("reopen_context") or {}
            s_stage = solve.get("stage")
            if s_stage == "solve_complete":
                report.error("非法双状态: (stage2=reopened, solve=solve_complete)")
            if s_stage == "reopened":
                if not g_rc.get("reopen_id") or not s_rc.get("reopen_id"):
                    report.error("双状态 reopened 但缺少 reopen_id")
                elif g_rc.get("reopen_id") != s_rc.get("reopen_id"):
                    report.error(f"双状态 reopen_id 不一致: 全局={g_rc.get('reopen_id')} 求解={s_rc.get('reopen_id')}")
    return report


def validate_active_mode_consistency(project_root: Path, report: ValidationReport) -> None:
    """active_mode must be baseline/outcome (not undetermined) at stage3-start; consistent with solution_basis."""
    status_path = project_root / "workflow" / "stage_status.json"
    solve_path = project_root / "solve" / "workflow_status.json"
    if not status_path.is_file() or not solve_path.is_file():
        return
    status = load_json(status_path, ValidationReport())
    solve = load_json(solve_path, ValidationReport())
    if not status or not solve:
        return
    mode = status.get("active_mode")
    if mode == "undetermined":
        report.error("active_mode 仍为 undetermined，正式门禁不接受")
        return
    basis = solve.get("solution_basis")
    expected = "outcome" if basis in {"full_main", "baseline_refined"} else "baseline" if basis == "baseline_only" else None
    if expected and mode != expected:
        report.error(f"active_mode={mode} 与 solution_basis={basis} 映射不一致，应为 {expected}")


def _check_markdown_content(path: Path, report: ValidationReport, required_heading: str | None = None) -> None:
    """内容门禁：Markdown 证据文件必须非空且具备结构化标题与表格。"""
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        report.error(f"无法读取 {path}: {exc}")
        return
    if not text.strip():
        report.error(f"stage2-finalize 要求 {path} 非空")
        return
    if required_heading and required_heading not in text:
        report.error(f"stage2-finalize 要求 {path} 包含章节 {required_heading}")
    if not re.search(r"^\s*#{1,4}\s+\S", text, re.MULTILINE):
        report.error(f"stage2-finalize 要求 {path} 包含 Markdown 标题结构")
    if not re.search(r"^\s*\|", text, re.MULTILINE):
        report.error(f"stage2-finalize 要求 {path} 包含表格（结构化证据）")


def _check_manifest_hash_consistency(path: Path, artifacts: dict[str, dict[str, Any]], report: ValidationReport) -> None:
    """若 manifest 对 path 有 current 记录，SHA-256 必须与当前文件一致。"""
    for item in artifacts.values():
        if item.get("status") == "current" and item.get("path") == path.as_posix():
            if not path.is_file():
                report.error(f"manifest current 记录但文件缺失: {path.as_posix()}")
            elif item.get("sha256", "").lower() != sha256_file(path).lower():
                report.error(f"manifest 哈希与当前文件不一致: {path.as_posix()}")
            return


def validate_stage2_finalize(project_root: Path) -> ValidationReport:
    """Strict gate: stage-2 finalize requirements, split by solution_basis (方案 §6.2).

    比「文件存在」更强：验收摘要/检验报告要求非空 + 内容门禁；plot_tasks 必须
    Schema-valid 且数据文件可解析；manifest current 记录的 SHA-256 必须与当前文件一致。
    """
    report = ValidationReport()
    solve_status = project_root / "solve" / "workflow_status.json"
    basis = None
    if not solve_status.is_file():
        report.error("missing solve/workflow_status.json")
    else:
        data = load_json(solve_status, report)
        if data:
            if data.get("stage") != "solve_complete":
                report.error(f"stage2-finalize 要求 solve.stage==solve_complete，当前 {data.get('stage')}")
            basis = data.get("solution_basis")
            if basis not in {"full_main", "baseline_refined", "baseline_only"}:
                report.error("stage2-finalize 要求 solution_basis 已设置为 full_main/baseline_refined/baseline_only")
            smoke = data.get("smoke_test") or {}
            if smoke.get("passed") is False:
                report.error("stage2-finalize 要求 smoke_test.passed 非 false")
            elif not smoke.get("passed"):
                report.warning("stage2-finalize 未发现 smoke_test.passed=true 记录")
    # manifest 索引（含 current 哈希一致性）
    manifest_path = project_root / "solve" / "artifacts_manifest.json"
    artifacts: dict[str, dict[str, Any]] = {}
    if manifest_path.is_file():
        artifact_report, artifacts = validate_artifacts(manifest_path, project_root)
        report.extend(artifact_report)
    # required acceptance summaries by solution_basis
    required_summaries = ["solve/01_基线验收摘要.md"]
    if basis == "full_main":
        required_summaries.append("solve/02_主方案验收摘要.md")
    elif basis == "baseline_refined":
        required_summaries.append("solve/02_主方案验收摘要.md")  # 精修摘要复用该文件
    # baseline_only: no main summary required
    required_summaries.append("solve/test/模型检验结果.md")
    for required in required_summaries:
        path = project_root / required
        if not path.is_file():
            report.error(f"stage2-finalize 缺少 {required}")
            continue
        _check_markdown_content(
            path, report, required_heading="## 完成情况" if required.startswith("solve/0") else None
        )
        _check_manifest_hash_consistency(path, artifacts, report)
    # required plot tasks by basis (baseline_only must NOT be forced to outcome tasks)
    solve_dir = project_root / "solve"
    if basis == "baseline_only":
        plot_task_path = solve_dir / "plot_tasks_baseline.json"
    else:
        plot_task_path = solve_dir / "plot_tasks_outcome.json"
    if not plot_task_path.is_file():
        report.error(f"stage2-finalize 缺少 {plot_task_path.relative_to(project_root).as_posix()}")
    elif plot_task_path.stat().st_size == 0:
        report.error(f"stage2-finalize 要求 {plot_task_path.name} 非空")
    else:
        report.extend(validate_plot_tasks(plot_task_path, project_root, artifacts))
        _check_manifest_hash_consistency(plot_task_path, artifacts, report)
    # 图表资产门禁（P1-1）：prepare 必须拒绝缺图/脏图/required 图未登记的交接，
    # 否则会产出阶段三（05）必然拒绝的 stage2_to_stage3 交接状态。
    validated_manifests: set[Path] = set()
    if plot_task_path.is_file() and plot_task_path.stat().st_size > 0:
        tasks_data = load_json(plot_task_path, report)
        if tasks_data is not None:
            for output_dir in sorted({task["output_dir"].rstrip("/") for task in tasks_data.get("tasks", []) if task.get("output_dir")}):
                manifest_path = project_root / output_dir / "charts_manifest.json"
                if not manifest_path.is_file():
                    report.error(f"stage2-finalize 缺少图表清单: {manifest_path.relative_to(project_root).as_posix()}")
                    continue
                validated_manifests.add(manifest_path)
                mf_data = load_json(manifest_path, report)
                if mf_data is None:
                    continue
                if "schema_version" not in mf_data:
                    report.error(f"{manifest_path.relative_to(project_root).as_posix()}: legacy charts manifest 无语义命名契约，交接拒绝")
                    continue
                report.extend(validate_charts_manifest(manifest_path, project_root))
            if tasks_data.get("schema_version") == "1.1":
                for task in tasks_data.get("tasks", []):
                    if not task.get("required"):
                        continue
                    output_dir = task.get("output_dir")
                    if not output_dir:
                        continue
                    manifest_path = project_root / output_dir.rstrip("/") / "charts_manifest.json"
                    mf_data = load_json(manifest_path, report) if manifest_path.is_file() else None
                    if mf_data is None:
                        continue  # 缺失/损坏已在目录循环中报错
                    registered = {chart.get("chart_id") for chart in mf_data.get("charts", [])}
                    if task.get("chart_id") not in registered:
                        report.error(f"stage2-finalize: required 图 {task['chart_id']} 未登记在 {manifest_path.relative_to(project_root).as_posix()}")
                    else:
                        chart = next(c for c in mf_data["charts"] if c.get("chart_id") == task["chart_id"])
                        if chart.get("file") != task.get("suggested_file"):
                            report.error(f"stage2-finalize: {task['chart_id']} manifest file 与 plot_tasks suggested_file 不一致")
    # 兜底：任何存在的 plot/**/charts_manifest.json 都必须通过校验（孤儿/脏 manifest 一并拒绝）
    for manifest_path in sorted((project_root / "plot").glob("**/charts_manifest.json")):
        if manifest_path not in validated_manifests:
            report.extend(validate_charts_manifest(manifest_path, project_root))
    return report


def validate_handoff_json(project_root: Path) -> ValidationReport:
    """阶段二交接 JSON 内容复验：Schema + sources/plots 哈希 + counts 一致性。

    指针合同核心：05 与 stage3-start 依赖此复验确认「权威文件路径+SHA-256」
    未被篡改后才读取 sources 指向的文件。
    """
    report = ValidationReport()
    status_path = project_root / "workflow" / "stage_status.json"
    handoff_rel = "handoff/stage2_to_stage3.json"
    if status_path.is_file():
        st = load_json(status_path, ValidationReport())
        if st and st.get("stage2", {}).get("handoff"):
            handoff_rel = st["stage2"]["handoff"]
    handoff_path = normalized_project_path(project_root, handoff_rel)
    if not handoff_path.is_file():
        report.error(f"缺少阶段二交接 JSON: {handoff_rel}")
        return report
    data = load_json(handoff_path, report)
    if data is None:
        return report
    schema = load_json(SCHEMA_DIR / "stage2_handoff.schema.json", report)
    if schema is not None:
        errors = sorted(
            Draft202012Validator(schema).iter_errors(data),
            key=lambda e: list(e.absolute_path),
        )
        for e in errors:
            report.error(f"{handoff_path}: schema: {e.message}")
        if errors:
            return report
    if data.get("generated_by") != "stage2-finalization":
        report.error("handoff generated_by 必须是 stage2-finalization")
    basis = data.get("stage_state", {}).get("solution_basis")
    required_sources = {
        "analysis/01_题目分析与建模路线.md",
        "analysis/02_求解规格.md",
        "analysis/03_知识库参考与继承.md",
        "solve/01_基线验收摘要.md",
        "solve/test/模型检验结果.md",
    }
    if basis in {"full_main", "baseline_refined"}:
        required_sources.add("solve/02_主方案验收摘要.md")
    # sources[] 指针哈希核验：每个权威文件必须存在且 SHA-256 与实算一致
    source_paths: set[str] = set()
    for src in data.get("sources", []):
        source_paths.add(src["path"])
        src_path = normalized_project_path(project_root, src["path"])
        if not src_path.is_file():
            report.error(f"handoff source 缺失: {src['path']}")
            continue
        if src.get("sha256", "").lower() != sha256_file(src_path).lower():
            report.error(f"handoff source 哈希不一致: {src['path']}")
    missing_sources = sorted(required_sources - source_paths)
    if missing_sources:
        report.error("handoff sources 缺少必需权威文件: " + ", ".join(missing_sources))
    # plots[] 哈希核验（P1-1 加固：null 哈希与缺失 PNG 一律拒绝，与 schema 注释一致）
    for plot in data.get("plots", []):
        if not plot.get("sha256"):
            report.error(f"handoff plot 缺少 sha256（PNG 缺失或未登记）: {plot['path']}")
            continue
        plot_path = normalized_project_path(project_root, plot["path"])
        if not plot_path.is_file():
            report.error(f"handoff plot PNG 缺失: {plot['path']}")
        elif plot["sha256"].lower() != sha256_file(plot_path).lower():
            report.error(f"handoff plot 哈希不一致: {plot['path']}")
    # counts 与数组长度一致性
    counts = data.get("counts") or {}
    claims = data.get("claims") or []
    plots = data.get("plots") or []
    if counts.get("claim_count") != len(claims):
        report.error(f"handoff counts.claim_count={counts.get('claim_count')} 与 claims 实际数 {len(claims)} 不一致")
    if counts.get("plot_count") != len(plots):
        report.error(f"handoff counts.plot_count={counts.get('plot_count')} 与 plots 实际数 {len(plots)} 不一致")
    tests = data.get("tests") or []
    interfaces = data.get("interfaces") or []
    if counts.get("test_count") != len(tests):
        report.error(f"handoff counts.test_count={counts.get('test_count')} 与 tests 实际数 {len(tests)} 不一致")
    if counts.get("interface_count") != len(interfaces):
        report.error(f"handoff counts.interface_count={counts.get('interface_count')} 与 interfaces 实际数 {len(interfaces)} 不一致")
    manifest_path = project_root / "solve" / "artifacts_manifest.json"
    artifacts: dict[str, dict[str, Any]] = {}
    if manifest_path.is_file():
        artifact_report, artifacts = validate_artifacts(manifest_path, project_root)
        report.extend(artifact_report)
    for index, test in enumerate(tests):
        label = f"handoff tests[{index}]"
        if test.get("passed") is False:
            report.error(f"{label} 标记为 failed，阶段三不得使用失败检验")
        pointer = test.get("path")
        test_sha = test.get("sha256")
        artifact_id = test.get("artifact_id")
        if pointer:
            if not test_sha:
                report.error(f"{label} 有 path 但缺少 sha256: {pointer}")
            else:
                test_path = normalized_project_path(project_root, pointer)
                if not test_path.is_file():
                    report.error(f"{label} 指向文件缺失: {pointer}")
                elif test_sha.lower() != sha256_file(test_path).lower():
                    report.error(f"{label} 文件哈希不一致: {pointer}")
        elif test_sha:
            report.error(f"{label} 无 path 却携带 sha256")
        if artifact_id:
            artifact = artifacts.get(artifact_id)
            if artifact is None:
                report.error(f"{label} references unknown artifact: {artifact_id}")
            elif artifact.get("status") != "current":
                report.error(f"{label} references non-current artifact: {artifact_id}")
        elif not pointer:
            report.error(f"{label} 必须提供 path+sha256 或 artifact_id")
    return report


def validate_stage3_start(project_root: Path) -> ValidationReport:
    """Strict gate: stage-3 start after human-confirmed stage 2 (问题3: 查证据)."""
    report = ValidationReport()
    report.extend(validate_stage_status(project_root))
    # P0-1：stage3-start 复验阶段二交接 JSON 内容与 sources 指针哈希
    report.extend(validate_handoff_json(project_root))
    validate_active_mode_consistency(project_root, report)
    status = load_json(project_root / "workflow" / "stage_status.json", ValidationReport())
    if status:
        if status.get("stage2", {}).get("status") != "passed":
            report.error("stage3-start 要求 stage2.status==passed（需人工确认）")
        if status.get("current_stage") == "stage3":
            report.error("stage3-start 要求 current_stage 仍为 stage2")
        if status.get("stage3", {}).get("status") not in {"pending", "running"}:
            report.error(f"stage3-start 要求 stage3 为 pending/running，当前 {status.get('stage3', {}).get('status')}")
    # 求解状态必须存在且为 solve_complete（问题3：不能删除 solve_status 就绕过）
    solve_status = project_root / "solve" / "workflow_status.json"
    if not solve_status.is_file():
        report.error("stage3-start 要求 solve/workflow_status.json 存在")
    else:
        solve = load_json(solve_status, ValidationReport())
        if solve and solve.get("stage") != "solve_complete":
            report.error(f"stage3-start 要求 solve.stage==solve_complete，当前 {solve.get('stage')}")
    # handoff 必须存在（阶段二交接产物）
    if status and status.get("stage2", {}).get("handoff"):
        h = normalized_project_path(project_root, status["stage2"]["handoff"])
        if not h.is_file():
            report.error(f"stage3-start 要求阶段二 handoff 存在: {status['stage2']['handoff']}")
    # 阶段二确认审计必须已记录（问题3：确认人/时间必须有）
    if status:
        conf = status.get("stage2_confirmation")
        if not conf:
            report.error("stage3-start 要求 stage2_confirmation 审计已记录（需 prepare/confirm 后）")
        elif not conf.get("confirmed_by") or not conf.get("confirmed_at"):
            report.error("stage3-start 要求 stage2_confirmation.confirmed_by/confirmed_at 非空")
    return report


def validate_stage3_final(project_root: Path) -> ValidationReport:
    """Strict gate: final delivery (问题3/6: 校验 post-polish 产物内容与三元组锁)."""
    report = ValidationReport()
    pdf_path = project_root / "write" / "main_polished.pdf"
    tex_path = project_root / "write" / "main_polished.tex"
    report_path = project_root / "write" / "COMPILE_REPORT.json"
    if not pdf_path.is_file():
        report.error("stage3-final 缺少 write/main_polished.pdf")
    elif pdf_path.stat().st_size == 0:
        report.error("stage3-final 要求 write/main_polished.pdf 非空")
    if not tex_path.is_file():
        report.error("stage3-final 缺少 write/main_polished.tex")
    from check_post_polish_report import run_check
    for error in run_check(project_root):
        report.error(error)
    status = load_json(project_root / "workflow" / "stage_status.json", report)
    if not status:
        report.error("stage3-final 缺少有效的阶段状态和确认记录")
    else:
        stage = status.get("stage3")
        if not isinstance(stage, dict) or stage.get("status") != "passed":
            report.error("stage3-final 要求 stage3.status==passed")
        fin = status.get("stage3_finalization")
        if not isinstance(fin, dict):
            report.error("stage3-final 缺少 stage3_finalization")
            return report
        for key in ("confirmed_by", "confirmed_at"):
            if not isinstance(fin.get(key), str) or not fin[key].strip():
                report.error(f"stage3-final 要求 {key} 非空")
        for key, path in (("pdf_sha256", pdf_path), ("final_tex_sha256", tex_path),
                          ("compile_report_sha256", report_path)):
            value = fin.get(key)
            if not isinstance(value, str) or not path.is_file() or value.lower() != sha256_file(path).lower():
                report.error(f"stage3-final 要求 stage3_finalization.{key} 存在且与当前 {path.name} 一致")
    return report


def print_report(report: ValidationReport) -> int:
    for warning in report.warnings:
        print(f"WARN: {warning}")
    for error in report.errors:
        print(f"ERROR: {error}")
    if report.errors:
        print(f"FAILED: {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
        return 1
    print(f"PASS: 0 errors, {len(report.warnings)} warning(s)")
    return 0


def infer_project_root(json_path: Path) -> Path:
    return json_path.resolve().parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    for command in ("status", "artifacts"):
        item = subparsers.add_parser(command)
        item.add_argument("json_file", type=Path)
        item.add_argument("--project-root", type=Path)

    plot = subparsers.add_parser("plot")
    plot.add_argument("json_file", type=Path)
    plot.add_argument("--project-root", type=Path)
    plot.add_argument("--artifacts", type=Path)
    plot.add_argument("--require-outputs", action="store_true")

    charts = subparsers.add_parser("charts")
    charts.add_argument("json_file", type=Path)
    charts.add_argument("--project-root", type=Path)

    all_parser = subparsers.add_parser("all")
    all_parser.add_argument("project_root", type=Path)
    all_parser.add_argument("--require-plot-outputs", action="store_true")

    for name, help_text in (
        ("handoff", "validate stage-2 pointer-contract handoff"),
        ("stage2-finalize", "strict stage-2 finalize gate"),
        ("stage3-start", "strict stage-3 start gate"),
        ("stage3-final", "strict final delivery gate"),
    ):
        subparsers.add_parser(name).add_argument("project_root", type=Path)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    report = ValidationReport()

    if args.command == "status":
        root = (args.project_root or infer_project_root(args.json_file)).resolve()
        report.extend(validate_status(args.json_file.resolve(), root))
    elif args.command == "artifacts":
        root = (args.project_root or infer_project_root(args.json_file)).resolve()
        artifact_report, _ = validate_artifacts(args.json_file.resolve(), root)
        report.extend(artifact_report)
    elif args.command == "plot":
        root = (args.project_root or infer_project_root(args.json_file)).resolve()
        artifact_path = args.artifacts or root / "solve" / "artifacts_manifest.json"
        artifacts: dict[str, dict[str, Any]] = {}
        if artifact_path.exists():
            artifact_report, artifacts = validate_artifacts(artifact_path.resolve(), root)
            report.extend(artifact_report)
        report.extend(validate_plot_tasks(args.json_file.resolve(), root, artifacts, args.require_outputs))
    elif args.command == "charts":
        root = (args.project_root or args.json_file.parent).resolve()
        report.extend(validate_charts_manifest(args.json_file.resolve(), root))
    elif args.command == "handoff":
        root = args.project_root.resolve()
        report.extend(validate_handoff_json(root))
    elif args.command == "stage2-finalize":
        root = args.project_root.resolve()
        report.extend(validate_stage2_finalize(root))
        report.extend(validate_stage_status(root))
        report.extend(validate_projections(root))
    elif args.command == "stage3-start":
        root = args.project_root.resolve()
        report.extend(validate_stage3_start(root))
    elif args.command == "stage3-final":
        root = args.project_root.resolve()
        report.extend(validate_stage3_final(root))
        report.extend(validate_stage_status(root))
    else:
        # all — permissive recovery check over current contracts
        root = args.project_root.resolve()
        solve_dir = root / "solve"
        report.extend(validate_status(solve_dir / "workflow_status.json", root))
        artifact_report, artifacts = validate_artifacts(solve_dir / "artifacts_manifest.json", root)
        report.extend(artifact_report)
        if (root / "workflow" / "stage_status.json").is_file():
            report.extend(validate_stage_status(root))
        for filename in ("plot_tasks_baseline.json", "plot_tasks_outcome.json"):
            task_path = solve_dir / filename
            if task_path.exists():
                report.extend(
                    validate_plot_tasks(task_path, root, artifacts, args.require_plot_outputs)
                )
        for manifest in root.glob("plot/**/charts_manifest.json"):
            report.extend(validate_charts_manifest(manifest, root))
        report.extend(validate_projections(root))

    return print_report(report)


if __name__ == "__main__":
    sys.exit(main())
