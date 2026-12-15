#!/usr/bin/env python3
"""Stage-2 finalization: prepare + confirm.

`prepare` runs the strict `stage2-finalize` gate, builds the pointer-contract
handoff `handoff/stage2_to_stage3.json` (+ Markdown projection), registers it
as `HANDOFF_STAGE2_TO_STAGE3`, sets `stage2.status=review` (and derives stable
`active_mode`), then stops.
`confirm` re-runs the same strict gate, checks the handoff hash and the human
gate, then sets `stage2.status=passed` (current_stage stays stage2).
Neither auto-starts stage 3; 05 must be invoked explicitly.

Handoff contract (pointer contract):
  - machine-readable facts (stage_state / claims / plots / tests / interfaces)
    are inlined in the JSON;
  - pure-Markdown content (每问方案/核心结果/未改善指标/局限) is carried by
    `sources[]` pointers: authoritative file path + SHA-256. Consumers must
    read the JSON and verify each source hash before using the file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

STATUS_PATH = "workflow/stage_status.json"
MANIFEST_PATH = "solve/artifacts_manifest.json"
SOLVE_STATUS_PATH = "solve/workflow_status.json"
HANDOFF_PATH = "handoff/stage2_to_stage3.json"
HANDOFF_MD_PATH = "handoff/stage2_to_stage3.md"
SPEC_PATH = "analysis/02_求解规格.md"

SKILL_ROOT = Path(__file__).resolve().parents[2]
VALIDATE_SCRIPT = SKILL_ROOT / "03model-solve" / "scripts" / "validate_workflow_contracts.py"
TRANSITION_SCRIPT = Path(__file__).with_name("transition_global_stage.py")

# P1-2/加固 B：复用 transition 引擎的持久事务日志与回滚（同目录导入）。
from transition_global_stage import TXL_LOG, TxLog  # noqa: E402

STABLE_ID = "HANDOFF_STAGE2_TO_STAGE3"


def now_iso() -> str:
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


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


def atomic_text_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def derive_active_mode(solve_status: dict) -> str:
    basis = solve_status.get("solution_basis")
    if basis not in {"full_main", "baseline_refined", "baseline_only"}:
        raise RuntimeError(f"solution_basis 缺失或非法: {basis}（必须为 full_main/baseline_refined/baseline_only）")
    return "outcome" if basis in {"full_main", "baseline_refined"} else "baseline"


# ---------------------------------------------------------------------------
# strict gate + spec three-way hash
# ---------------------------------------------------------------------------

def run_strict_gate(root: Path) -> None:
    """调用严格 stage2-finalize 门禁（prepare 与 confirm 共用同一验证器）。"""
    result = subprocess.run(
        [sys.executable, str(VALIDATE_SCRIPT), "stage2-finalize", str(root)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"stage2-finalize 严格校验未通过:\n{result.stdout}{result.stderr}")


def run_handoff_gate(root: Path) -> None:
    """复验刚生成的交接 JSON；失败仍处于事务内，全部文件会回滚。"""
    result = subprocess.run(
        [sys.executable, str(VALIDATE_SCRIPT), "handoff", str(root)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"stage2 handoff 严格校验未通过:\n{result.stdout}{result.stderr}")


def check_spec_sha256(root: Path, manifest: dict, expected: str | None, label: str) -> None:
    """三方核对 02 规格哈希：当前文件实算 == manifest current == expected。"""
    spec_path = root / SPEC_PATH
    if not spec_path.is_file():
        raise RuntimeError(f"{label} 要求 {SPEC_PATH} 存在")
    real = digest(spec_path)
    mf_spec = None
    for item in manifest.get("artifacts", []):
        if item.get("path") == SPEC_PATH and item.get("status") == "current":
            mf_spec = item.get("sha256")
    if not mf_spec:
        raise RuntimeError(f"{label} 要求 artifacts_manifest 登记 {SPEC_PATH} 为 current")
    if mf_spec.lower() != real.lower():
        raise RuntimeError(f"{label} manifest 登记规格哈希与当前 02 规格不一致（需重新登记或修订）")
    if expected and expected.lower() != real.lower():
        raise RuntimeError(f"{label} expected_spec_sha256 与当前 02 规格哈希不一致")


# ---------------------------------------------------------------------------
# pointer-contract handoff builder
# ---------------------------------------------------------------------------

def _yaml_scalar(value: str):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    if value in ("true", "True"):
        return True
    if value in ("false", "False"):
        return False
    if value in ("null", "None", "~"):
        return None
    if value == "[]":
        return []
    if value == "{}":
        return {}
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    return value


def _yaml_clean(line: str) -> tuple[int, str]:
    s = line.rstrip()
    if not s.strip():
        return (0, "")
    s2 = re.sub(r"\s+#.*$", "", s)
    return (len(s2) - len(s2.lstrip()), s2.strip())


def _yaml_parse(cleaned: list[tuple[int, str]], i: int):
    """Minimal YAML-subset recursive descent over (indent, content) lines.

    Handles nested maps, lists of maps (with multi-key items), scalar values,
    inline `#` comments and empty collections. Not a general YAML parser.
    """
    indent, content = cleaned[i]
    if content.startswith("- "):
        result = []
        while i < len(cleaned):
            ind, con = cleaned[i]
            if ind < indent or not con.startswith("- "):
                break
            item_text = con[2:].strip()
            if ":" in item_text:
                key, _, val = item_text.partition(":")
                key, val = key.strip(), val.strip()
                item: dict = {}
                if val:
                    item[key] = _yaml_scalar(val)
                    i += 1
                else:
                    child, i = _yaml_parse(cleaned, i + 1)
                    item[key] = child
                # continuation lines: deeper-indent keys belonging to this item map
                while i < len(cleaned):
                    cind, ccon = cleaned[i]
                    if cind <= ind or ccon.startswith("- "):
                        break
                    k2, _, v2 = ccon.partition(":")
                    if not k2.strip():
                        i += 1
                        continue
                    k2, v2 = k2.strip(), v2.strip()
                    if v2:
                        item[k2] = _yaml_scalar(v2)
                        i += 1
                    else:
                        child, i = _yaml_parse(cleaned, i + 1)
                        item[k2] = child
                result.append(item)
            else:
                result.append(_yaml_scalar(item_text))
                i += 1
        return result, i
    result: dict = {}
    while i < len(cleaned):
        ind, con = cleaned[i]
        if ind < indent or con.startswith("- "):
            break
        key, _, val = con.partition(":")
        key, val = key.strip(), val.strip()
        if not key:
            i += 1
            continue
        if val:
            result[key] = _yaml_scalar(val)
            i += 1
        else:
            if i + 1 < len(cleaned) and cleaned[i + 1][0] > ind:
                child, i = _yaml_parse(cleaned, i + 1)
            else:
                child, i = {}, i + 1
            result[key] = child
    return result, i


def parse_interfaces(root: Path) -> list[dict]:
    """从 02_求解规格.md 的 paper_preparation 块提取 question_interfaces[]。"""
    spec_path = root / SPEC_PATH
    if not spec_path.is_file():
        return []
    lines = read_text(spec_path).splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip() == "paper_preparation:"), None)
    if start is None:
        return []
    block = []
    for line in lines[start:]:
        if re.match(r"^\s*#{1,4}\s", line) or line.strip().startswith("```"):
            break
        block.append(line)
    parsed = parse_yaml_subset(block)
    pp = parsed.get("paper_preparation")
    if not isinstance(pp, dict):
        return []
    interfaces: list[dict] = []
    for item in pp.get("question_interfaces") or []:
        if isinstance(item, dict):
            interfaces.append({
                "from": str(item.get("from") or ""),
                "to": str(item.get("to") or ""),
                "artifact_or_concept": str(item.get("artifact_or_concept") or ""),
                "role": str(item.get("role") or ""),
                "interface_type": str(item.get("interface_type") or "") or None,
            })
    return interfaces


def parse_yaml_subset(raw_lines: list[str]) -> dict:
    cleaned = []
    for raw in raw_lines:
        indent, content = _yaml_clean(raw)
        if content:
            cleaned.append((indent, content))
    if not cleaned:
        return {}
    value, _ = _yaml_parse(cleaned, 0)
    return value if isinstance(value, dict) else {}


def extract_optimality_boundary(spec_path: Path) -> tuple[list[str], list[str]]:
    """从 02 规格各问 §最优性说明 提取允许/禁止表述。"""
    allowed: list[str] = []
    banned: list[str] = []
    if not spec_path.is_file():
        return allowed, banned
    in_optimality = False
    for line in read_text(spec_path).splitlines():
        s = line.strip()
        if re.match(r"^#{1,6}\s*最优性", s):
            in_optimality = True
            continue
        if not in_optimality:
            continue
        if re.match(r"^#{1,6}\s", s):
            in_optimality = False
            continue
        m = re.match(r"-\s*允许使用的结果表述[：:]\s*(.*)$", s)
        if m and m.group(1).strip():
            allowed.append(m.group(1).strip())
        m = re.match(r"-\s*禁止使用的结果表述[：:]\s*(.*)$", s)
        if m and m.group(1).strip():
            banned.append(m.group(1).strip())
    return allowed, banned


def build_claims_and_plots(root: Path) -> tuple[list[dict], list[dict]]:
    claims: list[dict] = []
    plots: list[dict] = []
    for manifest_path in sorted(root.glob("plot/**/charts_manifest.json")):
        mf = read_json(manifest_path)
        chart_dir = manifest_path.parent
        for chart in mf.get("charts", []):
            chart_file = chart_dir / chart["file"]
            claims.append({
                "chart_id": chart["chart_id"],
                "core_claim": chart.get("core_claim", ""),
                "evidence_role": chart.get("evidence_role", ""),
                "argument_role": chart.get("argument_role", ""),
                "source": manifest_path.relative_to(root).as_posix(),
            })
            plots.append({
                "asset_id": chart["chart_id"],
                "path": chart_file.relative_to(root).as_posix(),
                "sha256": digest(chart_file) if chart_file.is_file() else None,
                "argument_role": chart.get("argument_role", ""),
                "core_claim": chart.get("core_claim", ""),
                "mode": mf.get("mode"),
            })
    return claims, plots


def build_tests(root: Path, solve: dict) -> list[dict]:
    tests: list[dict] = []
    smoke = solve.get("smoke_test") or {}
    if smoke:
        tests.append({
            "kind": "smoke_test",
            "passed": smoke.get("passed"),
            "artifact_id": smoke.get("artifact_id"),
            "performed_at": smoke.get("performed_at"),
            "path": None,
            "sha256": None,
        })
    for p in sorted(root.glob("solve/q*/process/*smoke*.json")):
        tests.append({
            "kind": "smoke_test_detail",
            "passed": None,
            "artifact_id": None,
            "performed_at": None,
            "path": p.relative_to(root).as_posix(),
            "sha256": digest(p),
        })
    val = root / "solve" / "test" / "模型检验结果.md"
    if val.is_file():
        tests.append({
            "kind": "validation_report",
            "passed": None,
            "artifact_id": None,
            "performed_at": None,
            "path": val.relative_to(root).as_posix(),
            "sha256": digest(val),
        })
    return tests


def build_sources(root: Path, solve: dict) -> list[dict]:
    basis = solve.get("solution_basis")
    sources: list[dict] = []
    entries = [
        ("analysis/01_题目分析与建模路线.md", "题目分析与建模路线（全文叙事与推进逻辑）"),
        (SPEC_PATH, "数学事实、声明边界、paper_preparation（权威建模事实源）"),
        ("analysis/03_知识库参考与继承.md", "知识继承与局限（写作/验证/解释结构）"),
        ("solve/01_基线验收摘要.md", "基线验收摘要（核心结果/未改善/检验）"),
        ("solve/test/模型检验结果.md", "模型检验结果"),
    ]
    if basis in {"full_main", "baseline_refined"}:
        entries.append(("solve/02_主方案验收摘要.md", "主方案验收摘要（核心结果/未改善指标与限制）"))
    for rel, purpose in entries:
        p = root / rel
        if p.is_file():
            sources.append({"purpose": purpose, "path": rel, "sha256": digest(p)})
    for p in sorted(root.glob("solve/q*/问题*结果.md")):
        sources.append({"purpose": "每问最终方案与核心结果", "path": p.relative_to(root).as_posix(), "sha256": digest(p)})
    return sources


def _count_table_rows_after_heading(text: str, heading_keyword: str) -> int:
    """统计某章节下表格的数据行数（表头行紧随分隔行 `|---|`，跳过）。"""
    count = 0
    in_section = False
    pending_skip_header = False
    for line in text.splitlines():
        s = line.strip()
        if re.match(r"^#{1,4}\s+", s):
            in_section = heading_keyword in s
            pending_skip_header = False
            continue
        if not in_section:
            continue
        if re.match(r"^\|[\s:\-\|]+\|$", s):
            pending_skip_header = True
            continue
        if re.match(r"^\|.+\|$", s):
            if not pending_skip_header:
                count += 1
            pending_skip_header = False
    return count


def count_unimproved_metrics(root: Path, basis: str | None) -> int:
    total = 0
    files = []
    if basis in {"full_main", "baseline_refined"}:
        files.append(root / "solve" / "02_主方案验收摘要.md")
    files.append(root / "solve" / "01_基线验收摘要.md")
    for f in files:
        if f.is_file():
            total += _count_table_rows_after_heading(read_text(f), "未改善")
    return total


def count_limitations(root: Path) -> int:
    path = root / "analysis" / "03_知识库参考与继承.md"
    if not path.is_file():
        return 0
    count = 0
    in_section = False
    pending_skip_header = False
    for line in read_text(path).splitlines():
        s = line.strip()
        if re.match(r"^#{1,4}\s+", s):
            in_section = "局限" in s
            pending_skip_header = False
            continue
        if not in_section:
            continue
        if re.match(r"^\|[\s:\-\|]+\|$", s):
            pending_skip_header = True
            continue
        if re.match(r"^\|.+\|$", s):
            if not pending_skip_header:
                count += 1
            pending_skip_header = False
        elif re.match(r"^[-*]\s+\S", s) and "局限" not in s:
            count += 1
    return count


def build_handoff(root: Path, status: dict, solve: dict, manifest: dict) -> dict:
    """Deterministic pointer-contract handoff from authoritative files."""
    mode = derive_active_mode(solve)
    allowed, banned = extract_optimality_boundary(root / SPEC_PATH)
    claims, plots = build_claims_and_plots(root)
    tests = build_tests(root, solve)
    interfaces = parse_interfaces(root)
    sources = build_sources(root, solve)
    basis = solve.get("solution_basis")
    counts = {
        "claim_count": len(claims),
        "plot_count": len(plots),
        "unimproved_metric_count": count_unimproved_metrics(root, basis),
        "limitation_count": count_limitations(root),
        "interface_count": len(interfaces),
        "test_count": len(tests),
    }
    return {
        "schema_version": "1.0",
        "generated_by": "stage2-finalization",
        "generated_at": now_iso(),
        "stage_state": {
            "solve_stage": solve.get("stage"),
            "solution_basis": basis,
            "active_mode": mode,
            "optimality_classification": solve.get("optimality_classification"),
            "decision_domain_audit": solve.get("decision_domain_audit") or {},
            "optimality_boundary": {"allowed_phrasings": allowed, "banned_phrasings": banned},
        },
        "claims": claims,
        "plots": plots,
        "tests": tests,
        "interfaces": interfaces,
        "sources": sources,
        "counts": counts,
    }


def render_handoff_md(handoff: dict) -> str:
    """从 JSON 事实源渲染 Markdown 人工投影（05 仍必须读 JSON）。"""
    ss = handoff["stage_state"]
    boundary = ss["optimality_boundary"]
    lines = [
        "# 阶段二→三移交",
        "",
        "> 本文件是 `stage2_to_stage3.json` 的人工投影。机器事实源为 JSON，本投影仅供人工审阅。",
        "> 05 必须读取 JSON 并核验 `sources[]` 哈希后才使用各权威文件。",
        "",
        "## 阶段状态",
        f"- 求解状态：{ss['solve_stage']}",
        f"- solution_basis：{ss['solution_basis']}",
        f"- 写作模式：{ss['active_mode']}",
        f"- 最优性分类：{ss['optimality_classification']}",
        f"- 主方案是否验收：{ss['solution_basis'] in {'full_main', 'baseline_refined'}}",
        "",
        "## 最优性边界",
        f"- 允许表述（{len(boundary['allowed_phrasings'])}）：{'；'.join(boundary['allowed_phrasings']) or '（无）'}",
        f"- 禁止表述（{len(boundary['banned_phrasings'])}）：{'；'.join(boundary['banned_phrasings']) or '（无）'}",
        "",
        "## 核心声明与证据",
        "| chart_id | 允许声明 | 允许强度 | 证据文件 |",
        "|---|---|---|---|",
    ]
    for claim in handoff["claims"]:
        lines.append(f"| {claim['chart_id']} | {claim['core_claim']} | {claim['evidence_role']} | {claim['source']} |")
    lines += ["", "## 图表资产", "| asset_id | 文件 | 论证角色 | 模式 |", "|---|---|---|---|"]
    for plot in handoff["plots"]:
        lines.append(f"| {plot['asset_id']} | {plot['path']} | {plot['argument_role']} | {plot['mode']} |")
    lines += ["", "## 模型检验", "| kind | passed | 指针 |", "|---|---|---|"]
    for test in handoff["tests"]:
        lines.append(f"| {test['kind']} | {test.get('passed')} | {test.get('path') or test.get('artifact_id') or ''} |")
    lines += ["", "## 跨问接口", "| 前问 | 后问 | 传递对象 | 使用方式 |", "|---|---|---|---|"]
    for itf in handoff["interfaces"]:
        lines.append(f"| {itf['from']} | {itf['to']} | {itf['artifact_or_concept']} | {itf['role']} |")
    lines += ["", "## 阶段三权威输入（sources 指针）", "| 用途 | 文件 | SHA-256 |", "|---|---|---|"]
    for src in handoff["sources"]:
        lines.append(f"| {src['purpose']} | {src['path']} | {src['sha256'][:12]}… |")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("project_root", type=Path)
    prep.add_argument("--expected-spec-sha256", required=True)
    conf = sub.add_parser("confirm")
    conf.add_argument("project_root", type=Path)
    conf.add_argument("--expected-handoff-sha256", required=True)
    conf.add_argument("--confirmed-by", required=True)
    conf.add_argument("--confirmed-at", required=True)
    conf.add_argument("--expected-spec-sha256", required=True)
    return parser.parse_args()


def register_handoff(manifest: dict, handoff_path: Path) -> None:
    artifacts = manifest.setdefault("artifacts", [])
    existing = next((i for i in artifacts if i.get("artifact_id") == STABLE_ID), None)
    new_hash = digest(handoff_path)
    if existing and existing.get("status") == "current" and existing.get("sha256") != new_hash:
        history = dict(existing)
        history["artifact_id"] = f"{STABLE_ID}_HISTORY_{existing['sha256'][:12].upper()}"
        history["status"] = "stale"
        artifacts.append(history)
        existing["status"] = "stale"
    record = {
        "artifact_id": STABLE_ID,
        "kind": "report",
        "phase": "main",
        "problem": "GLOBAL",
        "path": HANDOFF_PATH,
        "sha256": new_hash,
        "producer": "stage2-finalization",
        "status": "current",
        "role": "pipeline",
        "source_artifacts": [],
        "created_at": now_iso(),
    }
    if existing:
        existing.update(record)
    else:
        artifacts.append(record)


def _register(status_path: Path, manifest_path: Path, producer: str) -> None:
    script = Path(__file__).with_name("register_global_stage_status.py")
    result = subprocess.run(
        [sys.executable, str(script), str(status_path.parent.parent), "--producer", producer],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"GLOBAL_STAGE_STATUS 登记失败: {result.stdout}{result.stderr}")


def main() -> int:
    args = parse_args()
    root = args.project_root.resolve()
    TxLog.recover(root)  # P1-2: 启动即回滚未提交事务（与 transition 引擎同语义）
    status_path = root / STATUS_PATH
    manifest_path = root / MANIFEST_PATH
    solve_path = root / SOLVE_STATUS_PATH
    handoff_path = root / HANDOFF_PATH
    handoff_md_path = root / HANDOFF_MD_PATH

    if not status_path.is_file():
        raise FileNotFoundError(f"缺少 {STATUS_PATH}")
    if not solve_path.is_file():
        raise FileNotFoundError(f"缺少 {SOLVE_STATUS_PATH}")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"缺少 {MANIFEST_PATH}")

    status = read_json(status_path)
    solve = read_json(solve_path)
    manifest = read_json(manifest_path)

    if solve.get("stage") != "solve_complete":
        raise RuntimeError(f"finalize 要求 solve.stage==solve_complete，当前为 {solve.get('stage')}")

    if args.command == "prepare":
        if status["current_stage"] != "stage2" or status["stage2"]["status"] not in {"running", "review"}:
            raise RuntimeError(f"prepare 要求 stage2 running/review，当前 ({status['current_stage']},{status['stage2']['status']})")
        # P1-3：规格哈希三方核对（expected == manifest current == 当前文件）
        check_spec_sha256(root, manifest, args.expected_spec_sha256, "prepare")
        # P0-2：prepare 与 confirm 共用同一严格验证器
        run_strict_gate(root)
        mode = derive_active_mode(solve)
        handoff = build_handoff(root, status, solve, manifest)
        handoff_path.parent.mkdir(parents=True, exist_ok=True)
        # 加固 B：prepare 事务化——handoff/manifest/status 任一写失败或登记失败
        # 一律回滚，避免留下 GLOBAL_STAGE_STATUS 与 stage2=review 不一致的半完成状态。
        tx = TxLog(root / TXL_LOG)
        tx.stage(handoff_path)
        tx.stage(handoff_md_path)
        tx.stage(manifest_path)
        tx.stage(status_path)
        try:
            atomic_json_write(handoff_path, handoff)
            atomic_text_write(handoff_md_path, render_handoff_md(handoff))
            register_handoff(manifest, handoff_path)
            manifest["generated_at"] = now_iso()
            atomic_json_write(manifest_path, manifest)
            # manifest 已与新 handoff 同步，但 stage2 尚未推进；若此复验失败，
            # 当前事务会同时恢复 handoff、投影、manifest 与状态。
            run_handoff_gate(root)
            status["stage2"] = {**status["stage2"], "status": "review"}
            status["stage2"]["handoff"] = HANDOFF_PATH
            status["active_mode"] = mode
            status["updated_at"] = now_iso()
            atomic_json_write(status_path, status)
            _register(status_path, manifest_path, "stage2-finalization")
            tx.commit()
        except Exception:
            tx.rollback()
            raise
        c = handoff["counts"]
        print(f"PREPARE_PASS active_mode={mode} handoff_sha256={digest(handoff_path)}")
        print("HANDOFF_SHA256=" + digest(handoff_path))
        print(f"核心声明数={c['claim_count']} 图表资产数={c['plot_count']} "
              f"未改善指标数={c['unimproved_metric_count']} 局限条数={c['limitation_count']}")
        return 0

    if args.command == "confirm":
        if status["current_stage"] != "stage2" or status["stage2"]["status"] != "review":
            raise RuntimeError(f"confirm 要求 stage2=review，当前 ({status['current_stage']},{status['stage2']['status']})")
        check_spec_sha256(root, manifest, args.expected_spec_sha256, "confirm")
        run_strict_gate(root)
        if not handoff_path.is_file():
            raise FileNotFoundError(f"缺少 {HANDOFF_PATH}")
        actual = digest(handoff_path)
        if actual.lower() != args.expected_handoff_sha256.lower():
            raise RuntimeError(f"handoff sha256 不匹配：期望 {args.expected_handoff_sha256}，实际 {actual}")
        expected_mode = derive_active_mode(solve)
        if status.get("active_mode") != expected_mode:
            raise RuntimeError(
                f"active_mode 漂移：status={status.get('active_mode')}，solution_basis={solve.get('solution_basis')} 应为 {expected_mode}"
            )
        status["stage2"] = {**status["stage2"], "status": "passed"}
        status["stage3"] = {**status["stage3"], "status": "pending"}
        status["stage2_confirmation"] = {
            "confirmed_by": args.confirmed_by,
            "confirmed_at": args.confirmed_at,
            "handoff_sha256": actual,
            "active_mode": expected_mode,
        }
        status["updated_at"] = now_iso()
        # 加固 B：confirm 事务化——登记失败回滚到 stage2=review，可直接重试。
        tx = TxLog(root / TXL_LOG)
        tx.stage(status_path)
        tx.stage(manifest_path)
        try:
            atomic_json_write(status_path, status)
            _register(status_path, manifest_path, "stage2-finalization")
            tx.commit()
        except Exception:
            tx.rollback()
            raise
        print("CONFIRM_PASS — 阶段二已确认，未进入阶段三。用户需显式调用 05。")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
