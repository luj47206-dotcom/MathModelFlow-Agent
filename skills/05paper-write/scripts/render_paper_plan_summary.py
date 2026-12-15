#!/usr/bin/env python3
"""Render a deterministic human-readable projection of paper_plan.json v2.0.

Writes `write/01_论文写作方案.md`. Contains only structure, claims, assets,
chapter goals, and the writing contract — NO prose/body content. This is the
replacement for the removed old body-rendering logic.

Usage:
  python render_paper_plan_summary.py <project-root> <paper_plan.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def render(plan: dict) -> str:
    meta = plan.get("metadata", {})
    prep = plan.get("preparation", {})
    lines = [
        "# 论文写作方案",
        "",
        "> 本文件由 `render_paper_plan_summary.py` 从 `paper_plan.json` v2.0 确定性生成。",
        "> 仅包含结构、声明、图表资产、章节目标与写作合同，不含正文。",
        "",
        "## 元信息",
        f"- 模式：{meta.get('mode')}",
        f"- 竞赛类型：{meta.get('contest_type')}",
        f"- 语言：{meta.get('language')}",
        f"- 问题数量：{meta.get('question_count')}",
        f"- solve_scope：{meta.get('solve_scope')}",
        f"- solution_basis：{meta.get('solution_basis')}",
        f"- optimality_classification：{meta.get('optimality_classification')}",
        "",
        "## 准备章节",
        f"- strategy：{prep.get('strategy')}",
        f"- chapter_enabled：{prep.get('chapter_enabled')}",
        f"- decision_basis：{prep.get('decision_basis')}",
        f"- shared_assets：{', '.join(prep.get('shared_assets') or []) or '（空）'}",
        f"- question_interfaces：{len(prep.get('question_interfaces') or [])} 项",
        "",
        "## 章节结构",
    ]
    for ch in plan.get("chapters", []):
        wc = ch.get("writing_contract") or {}
        lines.append(f"- `{ch['chapter_id']}`（order {ch.get('order')}）《{ch.get('title')}》")
        lines.append(f"  - 章节目标：{wc.get('chapter_goal', '（未指定）')}")
        lines.append(f"  - 资产：{', '.join(ch.get('assets') or []) or '（无）'}")
        lines.append(f"  - 声明：{', '.join(ch.get('claims') or []) or '（无）'}")
    lines.extend([
        "",
        "## 声明",
    ])
    for claim in plan.get("claims", []):
        lines.append(
            f"- `{claim['claim_id']}`（{claim.get('claim_type')}/{claim.get('comparison_mode')}"
            f"/{claim.get('attribution_strength')}）：{claim.get('text')}"
        )
        lines.append(f"  - 证据资产：{', '.join(claim.get('evidence') or [])}")
    lines.extend([
        "",
        "## 图表与数据资产",
    ])
    for asset in plan.get("assets", []):
        lines.append(
            f"- `{asset['asset_id']}`（{asset.get('kind')}/{asset.get('scope')}）：{asset.get('caption')}"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: render_paper_plan_summary.py <project-root> <paper_plan.json>", file=sys.stderr)
        return 2
    root, plan_path = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    out_dir = root / "write"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "01_论文写作方案.md"
    target.write_text(render(plan), encoding="utf-8")
    print(f"RENDER_PAPER_PLAN_SUMMARY_PASS -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
