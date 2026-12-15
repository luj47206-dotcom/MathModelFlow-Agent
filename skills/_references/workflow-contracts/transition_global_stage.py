#!/usr/bin/env python3
"""Project-level global stage transition engine.

The single write path for `workflow/stage_status.json`. It enforces an
allow-list of stage transitions, writes atomically, re-registers
GLOBAL_STAGE_STATUS on the artifacts manifest, and supports multi-file
transactions (global stage + solve status) for the reopen/resume paths.

Only writes global stage state. Solve-state transitions live in
`03model-solve/scripts/` — this script coordinates them transactionally
for the reopen/resume commands by invoking their helpers.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

STABLE_ID = "GLOBAL_STAGE_STATUS"
STATUS_PATH = "workflow/stage_status.json"
MANIFEST_PATH = "solve/artifacts_manifest.json"
SOLVE_STATUS_PATH = "solve/workflow_status.json"
TXL_LOG = "workflow/.stage_txlog.json"  # persistent write-ahead log (P1-1)

REGISTER_SCRIPT = Path(__file__).with_name("register_global_stage_status.py")

# 阶段二推进唯一路径是 finalize_stage2.py（prepare→严格门禁→confirm 写 stage2_confirmation）；
# 本脚本不再提供 stage2-review / stage2-confirm 子命令。

# multi-file transitions (coordinated in this script via solve helpers)
MULTI_TRANSITIONS = {
    "reopen-stage2": "reopen-stage2",
    "resume-analysis": "resume-analysis",
    "resume-solve": "resume-solve",
}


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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)

    start = sub.add_parser("start-stage2", help="init stage_status; deferred if no manifest")
    start.add_argument("--confirmed-by", default=None)
    start.add_argument("--confirmed-at", default=None)
    start.add_argument("--expected-status-sha256", default=None)

    s3s = sub.add_parser("start-stage3", help="stage3 running after stage3-start gate")
    s3s.add_argument("--expected-status-sha256", default=None)

    s3r = sub.add_parser("stage3-review", help="stage3 -> review (post-polish gate)")
    s3r.add_argument("--expected-status-sha256", default=None)

    s3a = sub.add_parser("stage3-accept", help="stage3 -> passed after final human confirmation")
    s3a.add_argument("--confirmed-by", required=True)
    s3a.add_argument("--confirmed-at", required=True)
    s3a.add_argument("--expected-status-sha256", default=None)

    ro = sub.add_parser("reopen-stage2", help="project-level reopen transaction")
    ro.add_argument("--target", required=True, choices=["analysis", "solve"])
    ro.add_argument("--confirmed-by", required=True)
    ro.add_argument("--confirmed-at", required=True)
    ro.add_argument("--reason", required=True)
    ro.add_argument("--expected-global-sha256", default=None)
    ro.add_argument("--expected-solve-sha256", default=None)
    ro.add_argument("--expected-manifest-sha256", default=None)

    ra = sub.add_parser("resume-analysis", help="analysis recovery: spec hash changed then recompute from entry")
    ra.add_argument("--entry", required=True, choices=["data", "baseline", "main"])
    ra.add_argument("--expected-global-sha256", default=None)
    ra.add_argument("--expected-solve-sha256", default=None)

    rs = sub.add_parser("resume-solve", help="solve recovery: spec hash unchanged then recompute from entry")
    rs.add_argument("--entry", required=True, choices=["data", "baseline", "main"])
    rs.add_argument("--confirmed-by", required=True)
    rs.add_argument("--confirmed-at", required=True)
    rs.add_argument("--expected-global-sha256", default=None)
    rs.add_argument("--expected-solve-sha256", default=None)
    rs.add_argument("--expected-manifest-sha256", default=None)

    return parser.parse_args(argv)


def now_iso() -> str:
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")


def check_expected(current: str, expected: str | None, what: str) -> None:
    if expected and current.lower() != expected.lower():
        raise RuntimeError(f"expected {what} sha256 {expected} does not match current {current}")


def ensure_parent(path: Path) -> None:
    """Create parent dirs for a JSON file path."""
    path.parent.mkdir(parents=True, exist_ok=True)


def validate_handoff_contract(handoff_path: Path) -> dict:
    """Validate select/selection_handoff.json against its formal schema."""
    from jsonschema import Draft202012Validator, FormatChecker

    if not handoff_path.is_file():
        raise RuntimeError(f"缺少 {handoff_path}")
    try:
        handoff = read_json(handoff_path)
    except Exception as e:
        raise RuntimeError(f"select/selection_handoff.json 不是合法 JSON: {e}")
    schema_path = Path(__file__).with_name("selection_handoff.schema.json")
    if not schema_path.is_file():
        raise RuntimeError("缺少 selection_handoff.schema.json，无法校验交接契约")
    schema = read_json(schema_path)
    errors = sorted(
        Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(handoff),
        key=lambda e: list(e.absolute_path),
    )
    if errors:
        details = "; ".join(e.message for e in errors[:5])
        raise RuntimeError(f"select/selection_handoff.json 未通过 Schema: {details}")
    # 附加人工确认语义
    if handoff.get("selection_status") != "human_confirmed" or handoff.get("handoff_status") != "ready":
        raise RuntimeError("selection_handoff.json 未达到 human_confirmed/ready，无法启动阶段二")
    if not handoff.get("selected_problem"):
        raise RuntimeError("selection_handoff.json 缺少 selected_problem，无法启动阶段二")
    return handoff


def _fsync(path: Path) -> None:
    """Best-effort fsync so the write-ahead journal is durable before use."""
    try:
        with path.open("a", encoding="utf-8") as handle:
            handle.flush()
            os.fsync(handle.fileno())
    except OSError:
        pass


class TxLog:
    """Persistent write-ahead transaction log for multi-file transitions.

    Each staged snapshot is durably written to `workflow/.stage_txlog.json`
    (fsync'd). `commit()` marks the journal committed (fsync) then clears it.
    `rollback()` restores the originals in reverse order. On startup
    `recover(root)` rolls back any uncommitted journal (crash consistency) and
    clears any committed-but-not-cleared one.
    """

    def __init__(self, journal: Path) -> None:
        self._journal = journal
        self._entries: list[dict] = []
        self._committed = False

    def stage(self, path: Path) -> None:
        """Snapshot original bytes of a file that will be overwritten."""
        if path.is_file():
            self._entries.append(
                {"path": str(path), "existed": True,
                 "data": base64.b64encode(path.read_bytes()).decode("ascii")}
            )
        else:
            self._entries.append({"path": str(path), "existed": False, "data": None})
        self._persist()

    def _persist(self) -> None:
        payload = json.dumps({"committed": self._committed, "entries": self._entries}, ensure_ascii=False)
        self._journal.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._journal.with_name(self._journal.name + ".tmp")
        tmp.write_text(payload, encoding="utf-8")
        _fsync(tmp)
        tmp.replace(self._journal)
        _fsync(self._journal)

    def commit(self) -> None:
        """Durably mark the transaction committed, then clear the journal."""
        self._committed = True
        self._persist()
        self._clear()

    def rollback(self) -> None:
        if self._committed:
            self._clear()
            return
        # restore originals in reverse order
        for entry in reversed(self._entries):
            path = Path(entry["path"])
            if entry.get("existed") and entry.get("data"):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(base64.b64decode(entry["data"]))
            elif path.exists():
                path.unlink()
        self._clear()

    def _clear(self) -> None:
        if self._journal.exists():
            self._journal.unlink()
        stale = self._journal.with_name(self._journal.name + ".tmp")
        if stale.exists():
            stale.unlink()

    @staticmethod
    def recover(root: Path) -> None:
        """Startup crash recovery: roll back an uncommitted journal, clear a committed one.

        An undecodable journal means the last transaction's pre-image is unknown;
        fail closed (raise) rather than silently proceed, since rolling forward on
        an unknown state could corrupt the project.
        """
        journal = root / TXL_LOG
        if not journal.is_file():
            return
        try:
            payload = json.loads(journal.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise RuntimeError(
                f"事务日志 {TXL_LOG} 损坏且无法解码（{exc}），已停止；请人工检查后删除该日志"
            )
        if payload.get("committed"):
            # the write reached its commit marker; journal is stale, just clear
            journal.unlink(missing_ok=True)
            return
        for entry in reversed(payload.get("entries") or []):
            path = Path(entry["path"])
            if entry.get("existed") and entry.get("data"):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(base64.b64decode(entry["data"]))
            elif path.exists():
                path.unlink()
        journal.unlink(missing_ok=True)


RUNNING_SOLVE_STAGES = {"data_running", "baseline_running", "baseline_review", "main_running", "main_review"}


def check_dual_state_consistency(status: dict, solve: dict) -> None:
    """Enforce reopen_id consistency and recovery combination invariants.

    target/recovery_phase are global-owned (single source of truth); solve only
    carries reopen_id for association. Combination invariants (P1-1):
      - a re-opened global stage must not sit on a completed solve;
      - if either side carries reopen_context, both must carry it and share the
        same reopen_id (covers `(stage2=running, solve=main_running)` with
        mismatched reopen_ids, which was previously accepted);
      - (stage2=running, solve=reopened) is illegal;
      - recovery_phase=recovery_running requires the solve side to be actively running.
    """
    g_rc = status.get("reopen_context")
    s_rc = solve.get("reopen_context")
    g_stage = status.get("stage2", {}).get("status")
    s_stage = solve.get("stage")
    # (stage2=reopened, solve=solve_complete) illegal
    if g_stage == "reopened" and s_stage == "solve_complete":
        raise RuntimeError("非法双状态: (stage2=reopened, solve=solve_complete)")
    # 任一携带 reopen_context 时两侧必须都携带且 reopen_id 一致（不限双方均为 reopened）
    if (g_rc is not None) != (s_rc is not None):
        raise RuntimeError("非法双状态: 仅一侧携带 reopen_context")
    if g_rc and s_rc and g_rc.get("reopen_id") != s_rc.get("reopen_id"):
        raise RuntimeError(f"reopen_id 不一致: 全局={g_rc.get('reopen_id')} 求解={s_rc.get('reopen_id')}")
    # (stage2=running, solve=reopened) illegal
    if g_stage == "running" and s_stage == "reopened":
        raise RuntimeError("非法双状态: (stage2=running, solve=reopened)")
    # recovery_phase=recovery_running 要求 solve 侧处于 running 态
    if g_rc and g_rc.get("recovery_phase") == "recovery_running":
        if s_stage not in RUNNING_SOLVE_STAGES:
            raise RuntimeError(
                f"非法双状态: recovery_phase=recovery_running 要求 solve 处于运行态，当前 {s_stage}"
            )


def append_solve_history(solve: dict, to_stage: str, code: str, label_zh: str, confirmed_by: str | None = None, confirmed_at: str | None = None) -> None:
    """Append a transition_history entry to solve workflow_status."""
    history = solve.setdefault("transition_history", [])
    last = history[-1].get("to") if history else "ready"
    entry = {
        "from": last,
        "to": to_stage,
        "at": now_iso(),
        "decision": {
            "code": code,
            "label_zh": label_zh,
            "at": now_iso(),
        },
    }
    if confirmed_by:
        entry["decision"]["confirmed_by"] = confirmed_by
    if confirmed_at:
        entry["decision"]["confirmed_at"] = confirmed_at
    history.append(entry)


def validate_against_schema(status: dict, schema_path: Path) -> None:
    from jsonschema import Draft202012Validator, FormatChecker

    schema = read_json(schema_path)
    errors = sorted(
        Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(status),
        key=lambda e: list(e.absolute_path),
    )
    if errors:
        details = "; ".join(e.message for e in errors[:5])
        raise ValueError(f"stage_status.json 未通过 Schema: {details}")


def register(status_path: Path, manifest_path: Path, producer: str, source_artifact: str | None = None) -> None:
    if not manifest_path.is_file():
        raise FileNotFoundError(f"缺少 {manifest_path}，无法登记 GLOBAL_STAGE_STATUS")
    cmd = [sys.executable, str(REGISTER_SCRIPT), str(status_path.parent.parent), "--producer", producer]
    if source_artifact:
        cmd += ["--source-artifact", source_artifact]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"GLOBAL_STAGE_STATUS 登记失败: {result.stdout}{result.stderr}")


def solve_set(path: Path, mutator) -> None:
    """Apply mutator to solve/workflow_status.json atomically."""
    data = read_json(path)
    mutator(data)
    atomic_json_write(path, data)


def main() -> int:
    args = parse_args()
    root = args.project_root.resolve()
    # P1-1: crash recovery — roll back any uncommitted transaction journal
    TxLog.recover(root)
    status_path = root / STATUS_PATH
    manifest_path = root / MANIFEST_PATH
    solve_path = root / SOLVE_STATUS_PATH
    schema_path = Path(__file__).with_name("stage_status.schema.json")
    producer = args.command

    # ---- commands that may run before manifest exists ----
    if args.command == "start-stage2":
        if status_path.is_file():
            raise RuntimeError(f"{STATUS_PATH} 已存在；不允许重复初始化")
        # 正式 Schema 校验交接契约（含 human_confirmed/ready 语义）
        handoff = validate_handoff_contract(root / "select" / "selection_handoff.json")
        status = {
            "current_stage": "stage2",
            "stage1": {"status": "passed", "handoff": "handoff/stage1_to_stage2.md"},
            "stage2": {"status": "running", "handoff": None},
            "stage3": {"status": "pending", "handoff": None},
            "active_mode": "undetermined",
            "updated_at": now_iso(),
        }
        validate_against_schema(status, schema_path)
        ensure_parent(status_path)  # 全新项目可能没有 workflow/
        has_manifest = manifest_path.is_file()
        # P1-2：登记失败即回滚，不允许留下已初始化但 GLOBAL_STAGE_STATUS 缺失的
        # 半完成状态（否则重试会被"不允许重复初始化"拒绝）。
        tx = TxLog(root / TXL_LOG)
        tx.stage(status_path)
        if has_manifest:
            tx.stage(manifest_path)
        try:
            atomic_json_write(status_path, status)
            if has_manifest:
                register(status_path, manifest_path, producer)
            tx.commit()
        except Exception:
            tx.rollback()
            raise
        if has_manifest:
            print(f"START_STAGE2_REGISTERED sha256={digest(status_path)}")
        else:
            print("STAGE_STATUS_REGISTRATION_DEFERRED")
            print("下一步: 03model-solve 首次初始化时创建空 solve/artifacts_manifest.json，"
                  "并立即补登 GLOBAL_STAGE_STATUS，之后才能进入求解。")
        return 0

    if not status_path.is_file():
        raise FileNotFoundError(f"缺少 {STATUS_PATH}")

    status = read_json(status_path)
    before_status = digest(status_path)
    check_expected(before_status, getattr(args, "expected_status_sha256", None) or getattr(args, "expected_global_sha256", None), "global stage")
    current = status["current_stage"]
    cur_stage = status[current]

    # ---- single-file global-only transitions (stage3 两个门禁) ----
    if args.command in {"stage3-review", "stage3-accept"}:
        # each: (from_current, from_stage, to_stage, target_stage_key)
        table = {
            "stage3-review": ("stage3", "running", "review", "stage3"),
            "stage3-accept": ("stage3", "review", "passed", "stage3"),
        }
        fc, fs, ts, target_key = table[args.command]
        if current != fc or cur_stage["status"] != fs:
            raise RuntimeError(f"非法转换: 当前为 ({current},{cur_stage['status']})，{args.command} 要求 ({fc},{fs})")
        # stage3-review: post-polish 编译报告必须存在且通过正式校验；冻结 TeX/PDF/report 三元组
        if args.command == "stage3-review":
            report_path = root / "write" / "COMPILE_REPORT.json"
            tex_path = root / "write" / "main_polished.tex"
            pdf_path = root / "write" / "main_polished.pdf"
            if not report_path.is_file():
                raise RuntimeError("stage3-review 要求 write/COMPILE_REPORT.json 存在（post-polish 06 输出）")
            if not tex_path.is_file():
                raise RuntimeError("stage3-review 要求 write/main_polished.tex 存在")
            if not pdf_path.is_file():
                raise RuntimeError("stage3-review 要求 write/main_polished.pdf 存在")
            # 调用正式校验脚本（compile_report JSON 合同运行时生效）
            checker = Path(__file__).parents[2] / "03model-solve" / "scripts" / "check_post_polish_report.py"
            if not checker.is_file():
                raise RuntimeError("缺少 check_post_polish_report.py")
            result = subprocess.run(
                [sys.executable, str(checker), str(root), "--require-hashes"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if result.returncode != 0:
                raise RuntimeError(f"stage3-review 编译报告校验失败: {result.stdout.strip()}{result.stderr.strip()}")
            # 冻结三元组：report JSON + 当前 final TeX + 当前 PDF；accept 必须逐项一致
            status["pending_compile_report_sha256"] = digest(report_path)
            status["pending_pdf_sha256"] = digest(pdf_path)
            status["pending_final_tex_sha256"] = digest(tex_path)
        # stage3-accept: 重新运行正式校验，并与 review 冻结三元组逐项比对
        if args.command == "stage3-accept":
            report_path = root / "write" / "COMPILE_REPORT.json"
            tex_path = root / "write" / "main_polished.tex"
            pdf_path = root / "write" / "main_polished.pdf"
            if not report_path.is_file():
                raise RuntimeError("stage3-accept 要求 write/COMPILE_REPORT.json 存在")
            if not tex_path.is_file():
                raise RuntimeError("stage3-accept 要求 write/main_polished.tex 存在")
            if not pdf_path.is_file():
                raise RuntimeError("stage3-accept 要求 write/main_polished.pdf 存在")
            # 重新运行正式校验（报告在当前文件上仍须通过）
            checker = Path(__file__).parents[2] / "03model-solve" / "scripts" / "check_post_polish_report.py"
            if not checker.is_file():
                raise RuntimeError("缺少 check_post_polish_report.py")
            result = subprocess.run(
                [sys.executable, str(checker), str(root), "--require-hashes"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if result.returncode != 0:
                raise RuntimeError(f"stage3-accept 编译报告校验失败: {result.stdout.strip()}{result.stderr.strip()}")
            # 校验暂存三元组与实际一致（review 后替换 PDF/TeX 或报告均拒绝）
            pending = status.get("pending_compile_report_sha256")
            if not pending or pending.lower() != digest(report_path).lower():
                raise RuntimeError("stage3-accept 要求先执行 stage3-review（编译报告哈希未锁定）")
            pending_pdf = status.get("pending_pdf_sha256")
            if not pending_pdf or pending_pdf.lower() != digest(pdf_path).lower():
                raise RuntimeError("stage3-accept 失败：main_polished.pdf 与 stage3-review 时不一致（PDF 被替换）")
            pending_tex = status.get("pending_final_tex_sha256")
            if not pending_tex or pending_tex.lower() != digest(tex_path).lower():
                raise RuntimeError("stage3-accept 失败：main_polished.tex 与 stage3-review 时不一致")
            status["stage3_finalization"] = {
                "confirmed_by": args.confirmed_by,
                "confirmed_at": args.confirmed_at,
                "pdf_sha256": pending_pdf,
                "final_tex_sha256": pending_tex,
                "compile_report_sha256": pending,
            }
            status.pop("pending_compile_report_sha256", None)
            status.pop("pending_pdf_sha256", None)
            status.pop("pending_final_tex_sha256", None)
        status[target_key] = {**status[target_key], "status": ts}
        status["updated_at"] = now_iso()
        validate_against_schema(status, schema_path)
        ensure_parent(status_path)
        # P1-2：单文件转换同样事务化——快照 status+manifest，登记失败即回滚，
        # 避免留下 (stage3=review/passed) 但 GLOBAL_STAGE_STATUS 陈旧的半完成状态。
        tx = TxLog(root / TXL_LOG)
        tx.stage(status_path)
        tx.stage(manifest_path)
        try:
            atomic_json_write(status_path, status)
            register(status_path, manifest_path, producer)
            tx.commit()
        except Exception:
            tx.rollback()
            raise
        print(f"TRANSITION_PASS cmd={args.command} sha256={digest(status_path)}")
        return 0

    # ---- start-stage3: only after stage2 passed + stage3-start gate ----
    if args.command == "start-stage3":
        if current != "stage2" or status["stage2"]["status"] != "passed":
            raise RuntimeError("start-stage3 要求 (stage2, passed)")
        if status["active_mode"] == "undetermined":
            raise RuntimeError("active_mode 仍为 undetermined，stage3-start 门禁未通过")
        # handoff must be registered & present
        handoff = status["stage2"].get("handoff")
        if not handoff or not (root / handoff).is_file():
            raise RuntimeError("stage2 handoff 缺失或未登记，stage3-start 门禁未通过")
        # 内联跑 stage3-start 门禁（与 stage3-review 自校验同模式）：
        # 强制 stage2_confirmation 审计、solve_complete、active_mode 一致性（05 SKILL 承诺"未过门禁被拒绝"）
        gate = Path(__file__).parents[2] / "03model-solve" / "scripts" / "validate_workflow_contracts.py"
        if not gate.is_file():
            raise RuntimeError("缺少 validate_workflow_contracts.py")
        result = subprocess.run(
            [sys.executable, str(gate), "stage3-start", str(root)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if result.returncode != 0:
            raise RuntimeError(f"start-stage3 未通过 stage3-start 门禁: {result.stdout.strip()}{result.stderr.strip()}")
        status["current_stage"] = "stage3"
        status["stage3"] = {**status["stage3"], "status": "running"}
        status["updated_at"] = now_iso()
        validate_against_schema(status, schema_path)
        # P1-2：与 stage3-review/accept 同款事务化，登记失败回滚到 (stage2, passed)。
        tx = TxLog(root / TXL_LOG)
        tx.stage(status_path)
        tx.stage(manifest_path)
        try:
            atomic_json_write(status_path, status)
            register(status_path, manifest_path, producer)
            tx.commit()
        except Exception:
            tx.rollback()
            raise
        print(f"START_STAGE3_PASS sha256={digest(status_path)}")
        return 0

    # ---- multi-file transitions (reopen / resume) ----
    solve = read_json(solve_path) if solve_path.is_file() else None
    before_solve = digest(solve_path) if solve else None
    before_manifest = digest(manifest_path) if manifest_path.is_file() else None
    if args.command == "reopen-stage2":
        # legal preconditions: (stage2=passed, current=stage2) or (stage3=running, stage2=passed)
        legal = (
            status["stage2"]["status"] == "passed"
            and current in {"stage2", "stage3"}
            and (current == "stage2" or status["stage3"]["status"] == "running")
        )
        if not legal:
            raise RuntimeError(
                f"reopen-stage2 仅允许从 stage2=passed 发起；当前 (current={current}, stage2={status['stage2']['status']}, stage3={status['stage3']['status']})"
            )
        # solve/manifest 存在性先于哈希校验（与 resume-solve 分支同序，避免 check_expected 遇 None 崩溃）
        if solve is None or solve.get("stage") != "solve_complete":
            raise RuntimeError("reopen-stage2 要求 solve/workflow_status.stage == solve_complete")
        if manifest_path.is_file():
            check_expected(before_manifest, args.expected_manifest_sha256, "manifest")
        if solve_path.is_file():
            check_expected(before_solve, args.expected_solve_sha256, "solve")
        reopen_id = f"RO-{now_iso()}"
        accepted_spec = None
        # freeze accepted spec sha256 from manifest artifacts: path analysis/02_求解规格.md
        if manifest_path.is_file():
            mf = read_json(manifest_path)
            for item in mf.get("artifacts", []):
                if item.get("path") == "analysis/02_求解规格.md" and item.get("status") == "current":
                    accepted_spec = item.get("sha256")
        status["current_stage"] = "stage2"
        status["stage2"] = {**status["stage2"], "status": "reopened"}
        status["stage3"] = {**status["stage3"], "status": "blocked"}
        status["reopen_context"] = {
            "reopen_id": reopen_id,
            "target": args.target,
            "accepted_spec_sha256": accepted_spec,
            "recovery_phase": "awaiting_resume",
            "reason": args.reason,
            "discovered_by": producer,
            "opened_at": now_iso(),
        }
        status["updated_at"] = now_iso()
        validate_against_schema(status, schema_path)
        # solve side: transition solve_complete -> reopened + append history;
        # solve only carries reopen_id for association (target/phase global-owned)
        append_solve_history(solve, "reopened", "reopen-stage2", "重开阶段二", args.confirmed_by, args.confirmed_at)
        solve["stage"] = "reopened"
        solve["reopen_context"] = {
            "reopen_id": reopen_id,
        }
        check_dual_state_consistency(status, solve)
        # transactional commit: stage snapshots, write both, register; rollback on failure
        tx = TxLog(root / TXL_LOG)
        tx.stage(solve_path)
        tx.stage(status_path)
        tx.stage(manifest_path)
        try:
            atomic_json_write(solve_path, solve)
            atomic_json_write(status_path, status)
            register(status_path, manifest_path, producer, source_artifact="HANDOFF_STAGE2_TO_STAGE3")
            tx.commit()
        except Exception:
            tx.rollback()
            raise
        print(f"REOPEN_PASS reopen_id={reopen_id} target={args.target}")
        return 0

    if args.command == "resume-analysis":
        rc = status.get("reopen_context")
        if not rc or rc.get("target") != "analysis" or rc.get("recovery_phase") != "awaiting_resume":
            raise RuntimeError("resume-analysis 要求 reopen_context.target=analysis 且 awaiting_resume")
        if solve is None or solve.get("stage") != "reopened":
            raise RuntimeError("resume-analysis 要求 solve.stage == reopened")
        check_expected(before_solve, args.expected_solve_sha256, "solve")
        check_dual_state_consistency(status, solve)
        # 02 修订规格完成后调用：校验当前规格哈希已相对 accepted 变化
        spec_path = root / "analysis" / "02_求解规格.md"
        if not spec_path.is_file():
            raise RuntimeError("resume-analysis 要求 analysis/02_求解规格.md 存在")
        real_spec_hash = digest(spec_path)
        accepted = rc.get("accepted_spec_sha256")
        if accepted and real_spec_hash.lower() == accepted.lower():
            raise RuntimeError(
                f"resume-analysis 要求规格已修订（accepted_spec_sha256 未变化）: {accepted[:12]}"
            )
        # 从 entry 触发重算：solve reopened -> running；全局 stage2 reopened -> running
        target = {"data": "data_running", "baseline": "baseline_running", "main": "main_running"}[args.entry]
        append_solve_history(solve, target, "resume-analysis", "分析修订后重求解")
        solve["stage"] = target
        status["stage2"]["status"] = "running"
        status["stage3"] = {**status["stage3"], "status": "pending"}  # reopen 时 blocked，恢复待续
        status["reopen_context"]["recovery_phase"] = "recovery_running"
        status["reopen_context"]["resolved_spec_sha256"] = real_spec_hash
        validate_against_schema(status, schema_path)
        tx = TxLog(root / TXL_LOG); tx.stage(solve_path); tx.stage(status_path); tx.stage(manifest_path)
        try:
            atomic_json_write(solve_path, solve)
            atomic_json_write(status_path, status)
            register(status_path, manifest_path, producer)
            tx.commit()
        except Exception:
            tx.rollback()
            raise
        print(f"RESUME_ANALYSIS_PASS entry={args.entry} resolved_spec_sha256={real_spec_hash[:12]}")
        return 0

    if args.command == "resume-solve":
        rc = status.get("reopen_context")
        if not rc or rc.get("target") != "solve" or rc.get("recovery_phase") != "awaiting_resume":
            raise RuntimeError("resume-solve 要求 reopen_context.target=solve 且 awaiting_resume")
        if solve is None or solve.get("stage") != "reopened":
            raise RuntimeError("resume-solve 要求 solve.stage == reopened")
        check_dual_state_consistency(status, solve)
        check_expected(before_solve, args.expected_solve_sha256, "solve")
        check_expected(before_manifest, args.expected_manifest_sha256, "manifest")
        # P0-4: 三方核对——当前规格实算哈希 == manifest current == accepted，任一缺失/不一致即拒绝
        spec_path = root / "analysis" / "02_求解规格.md"
        if not spec_path.is_file():
            raise RuntimeError("resume-solve 要求 analysis/02_求解规格.md 存在")
        real_spec_hash = digest(spec_path)
        mf = read_json(manifest_path)
        spec_hash = None
        for item in mf.get("artifacts", []):
            if item.get("path") == "analysis/02_求解规格.md" and item.get("status") == "current":
                spec_hash = item.get("sha256")
        accepted = rc.get("accepted_spec_sha256")
        if not accepted or not spec_hash:
            raise RuntimeError("resume-solve 缺少 accepted_spec_sha256 或 manifest current 规格哈希，拒绝")
        if real_spec_hash.lower() != spec_hash.lower():
            raise RuntimeError(
                "resume-solve 拒绝：当前 02 规格实算哈希不等于 manifest current 哈希（规格被修改而 manifest 未同步）"
            )
        if real_spec_hash.lower() != accepted.lower():
            raise RuntimeError("当前 02 规格实算哈希不等于 accepted_spec_sha256，resume-solve 拒绝；应走 resume-analysis")
        target = {"data": "data_running", "baseline": "baseline_running", "main": "main_running"}[args.entry]
        append_solve_history(solve, target, "resume-solve", "恢复求解", args.confirmed_by, args.confirmed_at)
        status["stage2"]["status"] = "running"
        status["stage3"] = {**status["stage3"], "status": "pending"}  # reopen 时 blocked，恢复待续
        status["reopen_context"]["recovery_phase"] = "recovery_running"
        solve["stage"] = target
        validate_against_schema(status, schema_path)
        tx = TxLog(root / TXL_LOG); tx.stage(solve_path); tx.stage(status_path); tx.stage(manifest_path)
        try:
            atomic_json_write(solve_path, solve)
            atomic_json_write(status_path, status)
            register(status_path, manifest_path, producer)
            tx.commit()
        except Exception:
            tx.rollback()
            raise
        print(f"RESUME_SOLVE_PASS entry={args.entry}")
        return 0

    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
