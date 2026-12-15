#!/usr/bin/env python3
"""Smoke-test the v2.0 paper-plan contract: four strategies, schema, projection, chapter order."""
from __future__ import annotations
import json, os, subprocess, sys, tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
VALIDATE = SCRIPT_DIR / "validate_paper_plan.py"
RENDER = SCRIPT_DIR / "render_paper_plan_summary.py"
RENDER_TEX = SCRIPT_DIR / "render_main_tex.py"


def run(*args: str) -> subprocess.CompletedProcess:
    # P1-8: 显式传递 UTF-8 环境，避免子进程在默认 Windows locale 下输出 CP936 触发解码失败
    env = {**os.environ, "PYTHONUTF8": "1"}
    return subprocess.run([sys.executable, *args], text=True, capture_output=True,
                          encoding="utf-8", env=env)


def base_plan(strategy: str, extra_assets: list[dict]) -> dict:
    meta = {
        "mode": "baseline", "contest_type": "smoke", "language": "中文", "question_count": 1,
        "solve_scope": "full_domain_independent", "solution_basis": "full_main",
        "optimality_classification": "multi_start_best",
    }
    shared = ["DATA"] if strategy in {"data", "hybrid"} else []
    interfaces = [{"from": "P1", "to": "Q1", "artifact_or_concept": "母模型内核", "role": "基础求解"}] if strategy in {"parent_model", "hybrid"} else []
    prep = {"strategy": strategy, "chapter_enabled": strategy != "none", "decision_basis": "smoke"}
    if strategy in {"data", "hybrid"}:
        prep["shared_assets"] = ["DATA"]
    if strategy in {"parent_model", "hybrid"}:
        prep["question_interfaces"] = [{"from": "P1", "to": "Q1", "artifact_or_concept": "内核", "role": "复用"}]
    assets = [
        {"asset_id": "F1_1", "kind": "png", "scope": "baseline", "path": "plot/baseline/q1/F1_1.png", "caption": "不同方案对单位成本的影响", "chart_id": "F1_1", "core_claim": "方案选择会影响单位成本。", "argument_role": "支持方案比较", "evidence_role": "comparison"},
    ] + extra_assets
    chapters = [
        {"chapter_id": "P1", "order": 1, "title": "全局章节", "assets": shared, "claims": []},
        {"chapter_id": "P2_Q1", "order": 2, "title": "问题一模型", "assets": ["F1_1"], "claims": ["C1"]},
        {"chapter_id": "P3", "order": 3, "title": "收尾章节", "assets": [], "claims": []},
    ]
    claims = [{"claim_id": "C1", "text": "方案选择会影响单位成本。", "evidence": ["F1_1"], "claim_type": "overall_gain", "comparison_mode": "C0", "attribution_strength": "overall_only"}]
    return {"schema_version": "2.0", "metadata": meta, "preparation": prep, "assets": assets, "claims": claims, "chapters": chapters}


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="paper-plan-") as directory:
        root = Path(directory)
        (root / "solve" / "data" / "shared").mkdir(parents=True)
        (root / "solve" / "data" / "shared" / "data.csv").write_text("x\n1\n", encoding="utf-8")
        (root / "plot" / "baseline" / "q1").mkdir(parents=True)
        (root / "plot" / "baseline" / "q1" / "F1_1.png").write_bytes(b"png")
        data_asset = {"asset_id": "DATA", "kind": "csv", "scope": "shared", "path": "solve/data/shared/data.csv", "caption": "共享数据"}
        for strategy in ("none", "data", "parent_model", "hybrid"):
            extra = [data_asset] if strategy in {"data", "hybrid"} else []
            plan = base_plan(strategy, extra)
            source = root / f"{strategy}.json"
            source.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            # schema validation must pass
            result = run(str(VALIDATE), str(root), str(source))
            if result.returncode:
                print(result.stdout + result.stderr)
                return result.returncode
            # projection must render
            result = run(str(RENDER), str(root), str(source))
            if result.returncode or "PASS" not in result.stdout:
                print("render failed for", strategy, result.stdout + result.stderr)
                return 1
            proj = root / "write" / "01_论文写作方案.md"
            if not proj.is_file() or not proj.read_text(encoding="utf-8").strip():
                print("projection missing or empty for", strategy)
                return 1
            if ("策略" not in proj.read_text(encoding="utf-8")) and ("preparation" not in proj.read_text(encoding="utf-8")):
                pass  # projection structure check via chapter lines below
            content = proj.read_text(encoding="utf-8")
            for expected in ("P1", "P2_Q1", "P3"):
                if expected not in content:
                    print(f"projection for {strategy} missing chapter {expected}")
                    return 1
            # chapters order invariant
            order = [content.index(x) for x in ("P1", "P2_Q1", "P3")]
            if order != sorted(order):
                print(f"projection for {strategy} has wrong chapter order")
                return 1
            # P2-4: render_main_tex.py must emit write/main.tex driven by the plan
            result = run(str(RENDER_TEX), str(root), str(source))
            if result.returncode:
                print(f"render_main_tex failed for {strategy}: {result.stdout + result.stderr}")
                return 1
            main_tex = root / "write" / "main.tex"
            if not main_tex.is_file() or not main_tex.read_text(encoding="utf-8").strip():
                print(f"main.tex missing or empty for {strategy}")
                return 1
            tex = main_tex.read_text(encoding="utf-8")
            for expected_input in ("\\input{sections/01_abstract.tex}", "\\input{sections/07_problem1.tex}"):
                if expected_input not in tex:
                    print(f"main.tex for {strategy} missing {expected_input}")
                    return 1
            if "\\bibliography{references}" not in tex:
                print(f"main.tex for {strategy} missing bibliography")
                return 1
    print("PAPER_PLAN_SMOKE_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
