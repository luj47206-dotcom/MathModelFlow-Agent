#!/usr/bin/env python3
"""Render write/main.tex from the template skeleton + paper_plan.json.

Fills the allowed \input list: abstract, restatement, analysis, assumptions,
symbols, optional preparation, per-question chapters (by question_count),
validation, evaluation, bibliography, appendix.

Usage:
  python render_main_tex.py <project-root> <paper_plan.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "latex" / "main.tex"

SECTION_HEAD = [
    ("01_abstract.tex", "摘要"),
    ("02_restatement.tex", "问题的重述"),
    ("03_analysis.tex", "问题的分析"),
    ("04_assumptions.tex", "模型的假设"),
    ("05_symbols.tex", "符号说明"),
]


def render(plan: dict) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    question_count = plan.get("metadata", {}).get("question_count", 3)
    prep_enabled = plan.get("preparation", {}).get("chapter_enabled", False)

    inputs = SECTION_HEAD
    if prep_enabled:
        inputs.append(("06_preparation.tex", "模型的准备"))
    for i in range(1, question_count + 1):
        num = i + 6
        inputs.append((f"{num:02d}_problem{i}.tex", f"问题{i}模型的建立与求解"))
    inputs.append(("validation.tex", "模型的检验"))
    inputs.append(("evaluation.tex", "模型的评价"))

    input_block = "\n".join(
        f"\t\\input{{sections/{name}}}     % {desc}"
        for name, desc in inputs
    )
    appendix = "\t\\input{sections/appendix.tex}" if question_count else ""

    # Split template at the document body: keep preamble (before \begin{document})
    # and rebuild the body entirely. Template default \input lines are dropped.
    begin_marker = "\\begin{document}"
    end_marker = "\\end{document}"
    if begin_marker not in template or end_marker not in template:
        raise RuntimeError("模板缺少 begin/end document 标记")
    preamble = template.split(begin_marker)[0]
    body = "\n".join([
        "\\begin{document}",
        "\t% ---------- 标题页 ----------",
        "\t\\maketitle",
        "\t\\thispagestyle{fancy}",
        "\t\\pagenumbering{arabic}",
        "",
        "\t% ---------- 正文各章（sections/ 由 05 生成） ----------",
        input_block,
        "",
        "\t% ---------- 参考文献（BibTeX：xelatex → bibtex → xelatex × 2） ----------",
        "\t\\bibliographystyle{unsrt}",
        "\t\\bibliography{references}",
        "",
        "\t% ---------- 附录代码（可选） ----------",
        appendix,
        "\\end{document}",
        "",
    ])
    return preamble + body


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: render_main_tex.py <project-root> <paper_plan.json>", file=sys.stderr)
        return 2
    root, plan_path = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    out_dir = root / "write"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "sections").mkdir(parents=True, exist_ok=True)
    target = out_dir / "main.tex"
    target.write_text(render(plan), encoding="utf-8")
    print(f"RENDER_MAIN_TEX_PASS -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
