#!/usr/bin/env python3
"""Smoke-test recovery-state invariants, persistent TxLog, and P0-4 three-way hash.

Covers P1-1 / P0-4 regressions in an isolated temp dir:
  - check_dual_state_consistency rejects mismatched reopen_id across the global
    and solve sides (the audit's `(stage2=running, solve=main_running)` negative),
    single-sided reopen_context, (stage2=running, solve=reopened), and
    recovery_running without an actively-running solve;
  - TxLog persists a write-ahead journal: uncommitted journals roll back on
    startup recovery, committed journals clear without rolling back, and staged
    files are restored even after unlink/create;
  - resume-solve rejects when the current spec file digest disagrees with the
    manifest current hash or the accepted spec hash (three-way check).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2]
TRANSITION = SKILL / "_references" / "workflow-contracts" / "transition_global_stage.py"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import transition_global_stage as tgs  # noqa: E402


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(*args) -> str:
    result = subprocess.run(
        [sys.executable, *args], text=True, capture_output=True,
        encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise SystemExit(f"command failed ({args[1]}):\n{result.stdout}{result.stderr}")
    return result.stdout


def must_fail(*args) -> str:
    result = subprocess.run(
        [sys.executable, *args], text=True, capture_output=True,
        encoding="utf-8", errors="replace",
    )
    if result.returncode == 0:
        raise SystemExit(f"expected failure but passed: {args}\n{result.stdout}")
    return result.stdout + result.stderr


def base_status(**kw) -> dict:
    status = {
        "current_stage": "stage2",
        "stage1": {"status": "passed", "handoff": "handoff/stage1_to_stage2.md"},
        "stage2": {"status": "running", "handoff": None},
        "stage3": {"status": "pending", "handoff": None},
        "active_mode": "undetermined",
        "updated_at": "2026-08-13T00:00:00+08:00",
    }
    status.update(kw)
    return status


def base_solve(**kw) -> dict:
    solve = {
        "schema_version": "1.2", "run_id": "RUN1", "selected_problem": "Q1", "stage": "main_running",
        "questions": {}, "input_hashes": {}, "last_decision": {}, "blockers": [],
        "transition_history": [{"from": "ready", "to": "main_running", "at": "2026-08-13T00:00:00+08:00",
                                "decision": {"code": "t", "label_zh": "t", "at": "2026-08-13T00:00:00+08:00"}}],
        "updated_at": "2026-08-13T00:00:00+08:00",
    }
    solve.update(kw)
    return solve


def test_dual_state() -> None:
    # audit negative: (stage2=running, solve=main_running) with mismatched reopen_id → reject
    try:
        tgs.check_dual_state_consistency(
            base_status(reopen_context={"reopen_id": "RO-A", "target": "solve",
                                        "accepted_spec_sha256": "x", "recovery_phase": "awaiting_resume"}),
            base_solve(reopen_context={"reopen_id": "RO-B"}),
        )
        raise SystemExit("期望拒绝 mismatched reopen_id，但通过了")
    except RuntimeError:
        pass

    # single-sided reopen_context → reject
    try:
        tgs.check_dual_state_consistency(
            base_status(reopen_context={"reopen_id": "RO-A", "target": "solve",
                                        "accepted_spec_sha256": "x", "recovery_phase": "awaiting_resume"}),
            base_solve(stage="reopened"),
        )
        raise SystemExit("期望拒绝单侧 reopen_context，但通过了")
    except RuntimeError:
        pass

    # (stage2=running, solve=reopened) → reject
    try:
        tgs.check_dual_state_consistency(
            base_status(stage2={"status": "running", "handoff": None}),
            base_solve(stage="reopened", reopen_context={"reopen_id": "RO-A"}),
        )
        raise SystemExit("期望拒绝 (stage2=running, solve=reopened)，但通过了")
    except RuntimeError:
        pass

    # recovery_phase=recovery_running 而 solve 处于 reopened → reject
    try:
        tgs.check_dual_state_consistency(
            base_status(reopen_context={"reopen_id": "RO-A", "target": "solve",
                                        "accepted_spec_sha256": "x", "recovery_phase": "recovery_running"}),
            base_solve(stage="reopened", reopen_context={"reopen_id": "RO-A"}),
        )
        raise SystemExit("期望拒绝 recovery_running + solve=reopened，但通过了")
    except RuntimeError:
        pass

    # legal: both reopened, same id
    tgs.check_dual_state_consistency(
        base_status(stage2={"status": "reopened", "handoff": None},
                    reopen_context={"reopen_id": "RO-A", "target": "solve",
                                    "accepted_spec_sha256": "x", "recovery_phase": "awaiting_resume"}),
        base_solve(stage="reopened", reopen_context={"reopen_id": "RO-A"}),
    )
    # legal: recovery_running with actively-running solve
    tgs.check_dual_state_consistency(
        base_status(reopen_context={"reopen_id": "RO-A", "target": "solve",
                                    "accepted_spec_sha256": "x", "recovery_phase": "recovery_running"}),
        base_solve(stage="main_running", reopen_context={"reopen_id": "RO-A"}),
    )


def test_txlog(root: Path) -> None:
    # uncommitted journal → recover rolls back
    f = root / "data.txt"
    write(f, "original")
    log = tgs.TxLog(root / tgs.TXL_LOG)
    log.stage(f)
    write(f, "modified")
    tgs.TxLog.recover(root)
    assert f.read_text(encoding="utf-8") == "original", "uncommitted journal 未回滚"
    assert not (root / tgs.TXL_LOG).exists()

    # file created by a transaction that never committed → recover removes it
    g = root / "created.txt"
    assert not g.exists()
    log = tgs.TxLog(root / tgs.TXL_LOG)
    log.stage(g)  # existed=False
    write(g, "created by tx")
    tgs.TxLog.recover(root)
    assert not g.exists(), "未提交事务创建的临时文件未清除"

    # committed journal → no rollback, journal cleared
    write(f, "v2")
    log = tgs.TxLog(root / tgs.TXL_LOG)
    log.stage(f)
    write(f, "v3")
    log.commit()
    assert not (root / tgs.TXL_LOG).exists()
    assert f.read_text(encoding="utf-8") == "v3"

    # crash between commit marker and journal clear → recover clears, no rollback
    write(f, "v4")
    log = tgs.TxLog(root / tgs.TXL_LOG)
    log.stage(f)
    write(f, "v5")
    log._committed = True
    log._persist()  # leave committed journal on disk (simulated crash)
    tgs.TxLog.recover(root)
    assert f.read_text(encoding="utf-8") == "v5", "已提交日志不应回滚"
    assert not (root / tgs.TXL_LOG).exists()

    # corrupt journal → fail closed (raise), never silently proceed
    write(f, "v6")
    log = tgs.TxLog(root / tgs.TXL_LOG)
    log.stage(f)
    write(f, "v7")
    (root / tgs.TXL_LOG).write_text("{corrupt", encoding="utf-8")
    try:
        tgs.TxLog.recover(root)
        raise SystemExit("期望损坏日志触发 fail-closed，但通过了")
    except RuntimeError:
        pass
    (root / tgs.TXL_LOG).unlink()  # clean up for the CLI tests below


def build_resume_fixture(root: Path, spec_text: str = "规格A") -> tuple[str, str]:
    """Build a reopened (target=solve) project; returns (reopen_id, spec_sha)."""
    write(root / "analysis/02_求解规格.md", spec_text)
    spec_sha = digest(root / "analysis/02_求解规格.md")
    reopen_id = "RO-CLI-1"
    mf = {
        "schema_version": "1.1", "run_id": "RUN1", "generated_at": "2026-08-13T00:00:00+08:00",
        "artifacts": [
            {"artifact_id": "SPEC_02", "kind": "report", "phase": "data", "problem": "GLOBAL",
             "path": "analysis/02_求解规格.md", "sha256": spec_sha, "producer": "smoke",
             "source_artifacts": [], "created_at": "2026-08-13T00:00:00+08:00", "status": "current"},
        ],
    }
    write(root / "solve/artifacts_manifest.json", json.dumps(mf, ensure_ascii=False))
    write(root / "workflow/stage_status.json", json.dumps({
        "current_stage": "stage2",
        "stage1": {"status": "passed", "handoff": "handoff/stage1_to_stage2.md"},
        "stage2": {"status": "reopened", "handoff": "handoff/stage2_to_stage3.json"},
        "stage3": {"status": "blocked", "handoff": None},
        "active_mode": "undetermined",
        "reopen_context": {
            "reopen_id": reopen_id, "target": "solve", "accepted_spec_sha256": spec_sha,
            "recovery_phase": "awaiting_resume", "reason": "smoke", "discovered_by": "smoke",
            "opened_at": "2026-08-13T00:00:00+08:00",
        },
        "updated_at": "2026-08-13T00:00:00+08:00",
    }, ensure_ascii=False))
    write(root / "solve/workflow_status.json", json.dumps(base_solve(
        stage="reopened",
        reopen_context={"reopen_id": reopen_id},
    ), ensure_ascii=False))
    return reopen_id, spec_sha


def test_resume_solve(root: Path) -> None:
    build_resume_fixture(root)
    args = ("--entry", "main", "--confirmed-by", "tester",
            "--confirmed-at", "2026-08-13T00:00:00+08:00")
    # legal resume → pass
    run(str(TRANSITION), str(root), "resume-solve", *args)

    # spec file modified but manifest not synced → reject (P0-4 three-way)
    build_resume_fixture(root)
    write(root / "analysis/02_求解规格.md", "规格A-改")  # file changed, manifest stale
    must_fail(str(TRANSITION), str(root), "resume-solve", *args)

    # manifest current hash != accepted (manifest updated, reopen frozen hash differs) → reject
    build_resume_fixture(root)
    mf_path = root / "solve/artifacts_manifest.json"
    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    mf["artifacts"][0]["sha256"] = "0" * 64
    write(mf_path, json.dumps(mf, ensure_ascii=False))
    must_fail(str(TRANSITION), str(root), "resume-solve", *args)

    # spec file missing → reject
    build_resume_fixture(root)
    (root / "analysis/02_求解规格.md").unlink()
    must_fail(str(TRANSITION), str(root), "resume-solve", *args)


def test_normal_transition_rollback(root: Path) -> None:
    """P1-2：普通单文件推进登记失败必须回滚到写入前状态，修复后可同命令直接重试。"""
    sub = root / "sub"
    write(sub / "select/selection_handoff.json", json.dumps({
        "schema_version": "1.0", "selection_run_id": "select_20260813_001",
        "selection_status": "human_confirmed", "handoff_status": "ready",
        "selected_problem": {"problem_id": "A", "problem_title": "测试题"},
        "human_confirmation": {"confirmed": True, "confirmed_by": ["tester"],
                               "confirmed_at": "2026-08-13T00:00:00+08:00"},
        "selection_rationale": ["理由"],
        "method_ecology": {"task_types": ["优化"], "baseline_feasibility": "可行",
                           "homogeneity_risk": "低", "knowledge_queries": []},
        "baseline_direction": {"objective": "基线目标", "route_summary": "基线路线"},
        "main_direction_candidates": [{"objective": "主方向", "route_summary": "主路线"}],
        "fallback_direction": {"trigger": "失败时", "route_summary": "兜底路线"},
        "known_risks": [], "unverified_assumptions": [],
        "analysis_mandatory_checks": ["核验数据"], "rejected_problems": [],
    }, ensure_ascii=False))
    # manifest 存在但 artifacts 不是数组 → 登记必然失败
    write(sub / "solve/artifacts_manifest.json", json.dumps(
        {"schema_version": "1.1", "run_id": "RUN1", "generated_at": "2026-08-13T00:00:00+08:00",
         "artifacts": "oops"}, ensure_ascii=False))
    out = must_fail(str(TRANSITION), str(sub), "start-stage2")
    assert "登记失败" in out, f"期望登记失败，实际输出: {out}"
    # 回滚断言：状态文件不得残留，事务日志必须清除
    assert not (sub / "workflow/stage_status.json").exists(), \
        "登记失败后 start-stage2 未回滚，残留半完成状态（重试将被“不允许重复初始化”拒绝）"
    assert not (sub / "workflow/.stage_txlog.json").exists()
    # 修复 manifest 后同命令直接重试必须成功
    write(sub / "solve/artifacts_manifest.json", json.dumps(
        {"schema_version": "1.1", "run_id": "RUN1", "generated_at": "2026-08-13T00:00:00+08:00",
         "artifacts": []}, ensure_ascii=False))
    run(str(TRANSITION), str(sub), "start-stage2")
    status = json.loads((sub / "workflow/stage_status.json").read_text(encoding="utf-8"))
    assert status["stage2"]["status"] == "running"
    mf = json.loads((sub / "solve/artifacts_manifest.json").read_text(encoding="utf-8"))
    assert any(item.get("artifact_id") == "GLOBAL_STAGE_STATUS" and item.get("status") == "current"
               for item in mf["artifacts"]), "重试成功后 GLOBAL_STAGE_STATUS 未登记"


def main() -> int:
    test_dual_state()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        test_txlog(root)
        test_resume_solve(root)
        test_normal_transition_rollback(root)
    print("RECOVERY_TRANSACTION_SMOKE_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
