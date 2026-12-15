#!/usr/bin/env python3
"""Smoke-test the stage-2 finalize strict gate and pointer-contract handoff.

Covers P0-1 / P0-2 / P1-3 regressions in an isolated temp dir:
  - stage2-finalize gate rejects empty summaries / empty plot tasks / hash drift;
  - prepare/confirm share the strict gate and enforce the spec three-way hash;
  - the pointer-contract handoff JSON is schema-valid and source hashes are
    verified (tampering a source file breaks both prepare and stage3-start).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2]
VALIDATE = SKILL / "03model-solve" / "scripts" / "validate_workflow_contracts.py"
FINALIZE = SKILL / "_references" / "workflow-contracts" / "finalize_stage2.py"
REGISTER = SKILL / "_references" / "workflow-contracts" / "register_global_stage_status.py"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def run(*args) -> str:
    result = subprocess.run(
        [sys.executable, *args], text=True, capture_output=True,
        encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise SystemExit(f"command failed ({args[1]}):\n{result.stdout}{result.stderr}")
    return result.stdout


def must_fail(*args) -> None:
    result = subprocess.run(
        [sys.executable, *args], text=True, capture_output=True,
        encoding="utf-8", errors="replace",
    )
    if result.returncode == 0:
        raise SystemExit(f"expected failure but passed: {args}\n{result.stdout}")


def make_artifact(root: Path, aid: str, kind: str, phase: str, problem: str, path: str, src: list[str] | None = None) -> dict:
    return {
        "artifact_id": aid, "kind": kind, "phase": phase, "problem": problem,
        "path": path, "sha256": digest(root / path), "producer": "smoke",
        "source_artifacts": src or [], "created_at": "2026-08-13T00:00:00+08:00",
        "status": "current",
    }


def build_fixture(root: Path) -> None:
    write(root / "analysis/01_题目分析与建模路线.md", "# 题目分析与建模路线\n\n## 1. 题目概述\n\n概述。\n")
    spec = """# 求解规格

## 问题一

#### 最优性说明
- 允许使用的结果表述：可陈述“该算法在给定初值下收敛到最优解”
- 禁止使用的结果表述：不得宣称“全局最优”

## 全题论文准备

paper_preparation:
  strategy: data
  decision_basis: "存在跨问数据链"
  chapter_enabled: true
  shared_assets: []
  parent_model:
    reusable_kernel: "不适用"
    shared_variables: []
    shared_constraints: []
    shared_judgement: ""
  question_interfaces:
    - from: Q1
      to: Q2
      artifact_or_concept: "T1 处理后数据"
      role: "作为 Q2 输入"
      interface_type: data
"""
    write(root / "analysis/02_求解规格.md", spec)
    write(root / "analysis/03_知识库参考与继承.md",
          "# 知识库参考与继承\n\n## 2. 建模知识继承\n| 知识来源 | 内容 | 处理方式 | 落点 |\n|---|---|---|---|\n\n"
          "## 5. 局限\n| 局限项 | 说明 |\n|---|---|\n| 数据局限 | 样本有限 |\n| 模型局限 | 简化假设 |\n")
    write(root / "solve/01_基线验收摘要.md",
          "# 基线验收摘要\n\n## 完成情况\n| 项 | 结果 |\n|---|---|\n| 基线 | 通过 |\n")
    write(root / "solve/02_主方案验收摘要.md",
          "# 主方案验收摘要\n\n## 完成情况\n| 项 | 结果 |\n|---|---|\n| 主方案 | 通过 |\n\n"
          "## 未改善指标与限制\n| 问题 | 指标 | 结果 | 原因 | 论文处理建议 |\n|---|---|---|---|---|\n"
          "| Q1 | 成本 | 略高 | 简化 | 如实陈述 |\n")
    write(root / "solve/test/模型检验结果.md", "# 模型检验结果\n\n## 检验\n| 检验 | 范围 | 结果 |\n|---|---|---|\n| 拟合 | Q1 | 通过 |\n")
    write(root / "solve/data/outcome/T1.csv", "x,cost\n1,2\n2,3\n")
    naming = {"subject": "不同运输方式", "relation": "对单位配送成本的影响", "core_metric": "单位配送成本",
              "caption": "不同运输方式对单位配送成本的影响", "file_slug": "运输方式对单位成本的影响"}
    chart_file = "F1_1_运输方式对单位成本的影响.png"
    task = {"task_id": "Q1_F1", "chart_id": "F1_1", "problem": "Q1",
            "data_artifact_id": "DATA_OUTCOME", "data_file": "solve/data/outcome/T1.csv",
            "required_columns": ["x", "cost"], "recommended_chart": "comparison",
            "purpose": "比较成本", "argument_role": "支持方案比较",
            "core_claim": "运输方式影响单位配送成本。", "evidence_role": "comparison",
            "comparison_scope": ["baseline"], "required": True,
            "output_dir": "plot/outcome/q1", "suggested_file": chart_file, "naming": naming}
    write(root / "solve/plot_tasks_outcome.json",
          json.dumps({"schema_version": "1.1", "mode": "outcome",
                      "generated_from": "solve/report.md", "generated_at": "2026-08-13T00:00:00+08:00",
                      "tasks": [task]}, ensure_ascii=False))
    write(root / "solve/q1/process/problem1_main_smoke_test.json",
          json.dumps({"problem": "Q1", "smoke_test": "passed"}, ensure_ascii=False))
    chart_dir = root / "plot/outcome/q1"
    write_bytes(chart_dir / chart_file, b"png")
    chart = {"chart_id": "F1_1", "file": chart_file, "type": "bar", "caption": naming["caption"],
             "argument_role": task["argument_role"], "core_claim": task["core_claim"],
             "evidence_role": task["evidence_role"], "data_source": "T1.csv",
             "width_hint": "wide", "naming": naming}
    write(chart_dir / "charts_manifest.json",
          json.dumps({"schema_version": "1.1", "question": 1, "mode": "outcome",
                      "generated_at": "2026-08-13T00:00:00+08:00", "charts": [chart], "tables": []},
                     ensure_ascii=False))
    wf = {
        "schema_version": "1.2", "run_id": "RUN1", "selected_problem": "Q1", "stage": "solve_complete",
        "questions": {"Q1": {"baseline": "passed", "main": "passed", "tests": "passed"}},
        "input_hashes": {
            "analysis/01_题目分析与建模路线.md": digest(root / "analysis/01_题目分析与建模路线.md"),
            "analysis/02_求解规格.md": digest(root / "analysis/02_求解规格.md"),
            "analysis/03_知识库参考与继承.md": digest(root / "analysis/03_知识库参考与继承.md"),
        },
        "last_decision": {"code": "accept_main", "label_zh": "接受主方案", "at": "2026-08-13T00:00:00+08:00"},
        "blockers": [],
        "transition_history": [
            {"from": "ready", "to": "data_running", "at": "2026-08-13T00:00:00+08:00", "decision": {"code": "t1", "label_zh": "1", "at": "2026-08-13T00:00:00+08:00"}},
            {"from": "data_running", "to": "baseline_running", "at": "2026-08-13T00:00:00+08:00", "decision": {"code": "t2", "label_zh": "2", "at": "2026-08-13T00:00:00+08:00"}},
            {"from": "baseline_running", "to": "baseline_review", "at": "2026-08-13T00:00:00+08:00", "decision": {"code": "t3", "label_zh": "3", "at": "2026-08-13T00:00:00+08:00"}},
            {"from": "baseline_review", "to": "main_running", "at": "2026-08-13T00:00:00+08:00", "decision": {"code": "t4", "label_zh": "4", "at": "2026-08-13T00:00:00+08:00"}},
            {"from": "main_running", "to": "main_review", "at": "2026-08-13T00:00:00+08:00", "decision": {"code": "t5", "label_zh": "5", "at": "2026-08-13T00:00:00+08:00"}},
            {"from": "main_review", "to": "solve_complete", "at": "2026-08-13T00:00:00+08:00", "decision": {"code": "t6", "label_zh": "6", "at": "2026-08-13T00:00:00+08:00"}},
        ],
        "updated_at": "2026-08-13T00:00:00+08:00",
        "solution_basis": "full_main",
        "decision_domain_audit": {"audit_passed": True},
        "optimality_classification": "global_optimum",
        "smoke_test": {"passed": True, "artifact_id": "SMOKE", "performed_at": "2026-08-13T00:00:00+08:00"},
    }
    write(root / "solve/workflow_status.json", json.dumps(wf, ensure_ascii=False))
    ss = {"current_stage": "stage2", "stage1": {"status": "passed", "handoff": "handoff/stage1_to_stage2.md"},
          "stage2": {"status": "running", "handoff": None}, "stage3": {"status": "pending", "handoff": None},
          "active_mode": "undetermined", "updated_at": "2026-08-13T00:00:00+08:00"}
    write(root / "workflow/stage_status.json", json.dumps(ss, ensure_ascii=False))
    mf = {"schema_version": "1.1", "run_id": "RUN1", "generated_at": "2026-08-13T00:00:00+08:00", "artifacts": [
        make_artifact(root, "SPEC_02", "report", "data", "GLOBAL", "analysis/02_求解规格.md"),
        make_artifact(root, "SUMMARY_BASE", "report", "baseline", "GLOBAL", "solve/01_基线验收摘要.md"),
        make_artifact(root, "SUMMARY_MAIN", "report", "main", "GLOBAL", "solve/02_主方案验收摘要.md"),
        make_artifact(root, "VALIDATION", "report", "test", "GLOBAL", "solve/test/模型检验结果.md"),
        make_artifact(root, "PLOT_TASKS", "plot_task", "plot", "GLOBAL", "solve/plot_tasks_outcome.json", ["DATA_OUTCOME"]),
        make_artifact(root, "DATA_OUTCOME", "csv", "data", "Q1", "solve/data/outcome/T1.csv"),
        make_artifact(root, "SMOKE", "smoke_test", "main", "GLOBAL", "solve/q1/process/problem1_main_smoke_test.json"),
    ]}
    write(root / "solve/artifacts_manifest.json", json.dumps(mf, ensure_ascii=False))
    result = subprocess.run([sys.executable, str(REGISTER), str(root), "--producer", "smoke"],
                            text=True, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise SystemExit("GLOBAL_STAGE_STATUS 登记失败: " + result.stdout + result.stderr)


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        build_fixture(root)
        spec_sha = digest(root / "analysis/02_求解规格.md")

        # --- P0-2: strict gate positives / negatives ---
        run(str(VALIDATE), "stage2-finalize", str(root))  # positive
        empty_summary = root / "solve/01_基线验收摘要.md"
        empty_summary.write_text("", encoding="utf-8")
        must_fail(str(VALIDATE), "stage2-finalize", str(root))  # empty acceptance summary
        write(empty_summary, "# 基线验收摘要\n\n## 完成情况\n| 项 | 结果 |\n|---|---|\n| 基线 | 通过 |\n")
        run(str(VALIDATE), "stage2-finalize", str(root))
        plot_tasks = root / "solve/plot_tasks_outcome.json"
        plot_tasks.write_text("", encoding="utf-8")
        must_fail(str(VALIDATE), "stage2-finalize", str(root))  # empty plot tasks
        build_fixture(root)  # rewrite valid fixture (hash mismatch cleanup too)
        run(str(VALIDATE), "stage2-finalize", str(root))
        write(root / "solve/data/outcome/T1.csv", "x,cost\n1,9\n2,9\n")  # manifest hash drift
        must_fail(str(VALIDATE), "stage2-finalize", str(root))
        write(root / "solve/data/outcome/T1.csv", "x,cost\n1,2\n2,3\n")
        run(str(VALIDATE), "stage2-finalize", str(root))

        # --- P1-1: charts_manifest 资产门禁负例 ---
        chart_manifest = root / "plot/outcome/q1/charts_manifest.json"
        chart_manifest.unlink()
        must_fail(str(VALIDATE), "stage2-finalize", str(root))  # 缺图表清单
        write(chart_manifest, '{"schema_version": "1.1", "mode": "outcome", "charts": [], "tables": []}')
        must_fail(str(VALIDATE), "stage2-finalize", str(root))  # Schema 违规 manifest
        write(chart_manifest, json.dumps({"schema_version": "1.1", "question": 1, "mode": "outcome",
              "generated_at": "2026-08-13T00:00:00+08:00", "charts": [], "tables": []}, ensure_ascii=False))
        must_fail(str(VALIDATE), "stage2-finalize", str(root))  # required 图未登记
        build_fixture(root)  # 恢复合法 fixture
        chart_png = root / "plot/outcome/q1/F1_1_运输方式对单位成本的影响.png"
        chart_png.unlink()
        must_fail(str(VALIDATE), "stage2-finalize", str(root))  # required PNG 缺失
        build_fixture(root)
        run(str(VALIDATE), "stage2-finalize", str(root))  # 恢复后正例

        # --- P1-3: prepare/confirm require the spec three-way hash ---
        must_fail(str(FINALIZE), "prepare", str(root), "--expected-spec-sha256", "0" * 64)
        spec = digest(root / "analysis/02_求解规格.md")
        run(str(FINALIZE), "prepare", str(root), "--expected-spec-sha256", spec)
        handoff_path = root / "handoff/stage2_to_stage3.json"
        if not handoff_path.is_file():
            raise SystemExit("prepare 未生成 handoff/stage2_to_stage3.json")
        handoff = json.loads(handoff_path.read_text(encoding="utf-8"))
        assert handoff["counts"]["claim_count"] == 1, handoff["counts"]
        assert handoff["counts"]["plot_count"] == 1
        assert handoff["counts"]["unimproved_metric_count"] == 1
        assert handoff["counts"]["limitation_count"] == 2
        assert len(handoff["stage_state"]["optimality_boundary"]["allowed_phrasings"]) == 1
        assert len(handoff["interfaces"]) == 1
        assert (root / "handoff/stage2_to_stage3.md").is_file()  # MD projection

        # --- P0-1: handoff JSON schema + source/test pointer hash verification ---
        sys.path.insert(0, str(VALIDATE.parent))
        import validate_workflow_contracts as vwc
        rep = vwc.validate_handoff_json(root)
        if rep.errors:
            raise SystemExit("handoff JSON 校验失败: " + "; ".join(rep.errors))
        write(root / "solve/01_基线验收摘要.md",
              "# 基线验收摘要\n\n## 完成情况\n| 项 | 结果 |\n|---|---|\n| 基线 | 通过 |\n| 额外 | 篡改 |\n")
        rep = vwc.validate_handoff_json(root)
        if not rep.errors:
            raise SystemExit("篡改 source 后 handoff 校验仍通过（指针哈希未生效）")
        write(root / "solve/01_基线验收摘要.md",
              "# 基线验收摘要\n\n## 完成情况\n| 项 | 结果 |\n|---|---|\n| 基线 | 通过 |\n")
        smoke_detail = root / "solve/q1/process/problem1_main_smoke_test.json"
        write(smoke_detail, json.dumps({"problem": "Q1", "smoke_test": "tampered"}, ensure_ascii=False))
        rep = vwc.validate_handoff_json(root)
        if not rep.errors:
            raise SystemExit("篡改 tests[] 指针文件后 handoff 校验仍通过（测试哈希未生效）")
        build_fixture(root)
        spec = digest(root / "analysis/02_求解规格.md")
        run(str(FINALIZE), "prepare", str(root), "--expected-spec-sha256", spec)
        handoff_path = root / "handoff/stage2_to_stage3.json"
        handoff = json.loads(handoff_path.read_text(encoding="utf-8"))
        handoff["sources"] = []
        write(handoff_path, json.dumps(handoff, ensure_ascii=False))
        rep = vwc.validate_handoff_json(root)
        if not rep.errors:
            raise SystemExit("清空 sources[] 后 handoff 校验仍通过（来源覆盖未生效）")
        build_fixture(root)
        spec = digest(root / "analysis/02_求解规格.md")
        run(str(FINALIZE), "prepare", str(root), "--expected-spec-sha256", spec)
        handoff_path = root / "handoff/stage2_to_stage3.json"

        # --- P1-3 / P0-1: confirm + stage3-start regression ---
        must_fail(str(FINALIZE), "confirm", str(root),
                  "--expected-handoff-sha256", digest(handoff_path),
                  "--confirmed-by", "tester", "--confirmed-at", "2026-08-13T00:00:00+08:00",
                  "--expected-spec-sha256", "0" * 64)
        run(str(FINALIZE), "confirm", str(root),
            "--expected-handoff-sha256", digest(handoff_path),
            "--confirmed-by", "tester", "--confirmed-at", "2026-08-13T00:00:00+08:00",
            "--expected-spec-sha256", spec)
        run(str(VALIDATE), "stage3-start", str(root))
        write(root / "analysis/03_知识库参考与继承.md",
              "# 知识库参考与继承\n\n## 2. 建模知识继承\n| 知识来源 | 内容 | 处理方式 | 落点 |\n|---|---|---|---|\n\n"
              "## 5. 局限\n| 局限项 | 说明 |\n|---|---|\n| 数据局限 | 篡改 |\n")
        must_fail(str(VALIDATE), "stage3-start", str(root))  # tampered source blocks stage3-start
        # restore by rewriting fixture + re-prepare + re-confirm is unnecessary for the smoke;
        # the tamper-proof handoff source verification is already proven.
        print("STAGE2_FINALIZE_SMOKE_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
