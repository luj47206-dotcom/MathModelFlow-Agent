#!/usr/bin/env python3
"""Assert that Schema 2.1 rejects the regression paths that previously fell back silently."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path


HERE = Path(__file__).resolve().parent


def valid_spec() -> dict:
    return {
        "schema_version": "2.1",
        "diagram_id": "NEG",
        "mode": "planning",
        "title": "负例测试",
        "diagram_type": "overview",
        "visual_profile": "paper_modules_v1",
        "relation_pattern": "linear",
        "layout": {"profile": "auto"},
        "regions": [
            {"id": "a", "label": "输入", "tone": "gray", "style": "dashed"},
            {"id": "b", "label": "输出", "tone": "green", "style": "dashed"},
        ],
        "nodes": [
            {
                "id": "n1", "label": "读取输入", "type": "input", "role": "input", "region": "a",
                "method": "统一数据口径", "product": ["结构化输入"],
            },
            {
                "id": "n2", "label": "形成结论", "type": "output", "role": "output", "region": "b",
                "method": "复核模型结果", "product": ["论文结论"],
            },
        ],
        "edges": [{"from": "n1", "to": "n2", "label": "数学抽象", "relation": "abstracts_to"}],
    }


def run_case(name: str, mutate, expected: str) -> None:
    spec = valid_spec()
    mutate(spec)
    with tempfile.TemporaryDirectory(prefix=f"mind-neg-{name}-") as temp:
        root = Path(temp)
        source = root / "Mind" / "source" / "planning"
        source.mkdir(parents=True)
        (source / "NEG.mind.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(HERE / "validate_mind_contracts.py"), str(root), "planning", "--spec-only"],
            capture_output=True, text=True, encoding="utf-8",
        )
        output = f"{result.stdout}\n{result.stderr}"
        if result.returncode == 0 or expected not in output:
            raise AssertionError(f"{name} did not fail as expected ({expected!r}):\n{output}")


def main() -> int:
    cases = [
        ("invalid-layout", lambda spec: spec.__setitem__("layout", "obsolete"), "layout must be exactly"),
        ("missing-method", lambda spec: spec["nodes"][0].pop("method"), "requires method"),
        ("missing-product", lambda spec: spec["nodes"][0].pop("product"), "requires product"),
        ("unassigned-node", lambda spec: spec["nodes"][0].pop("region"), "must belong to a research module"),
        ("empty-region", lambda spec: spec["nodes"][1].__setitem__("region", "a"), "empty research modules"),
        ("solid-region", lambda spec: spec["regions"][0].__setitem__("style", "solid"), "must explicitly use dashed style"),
    ]
    for name, mutate, expected in cases:
        run_case(name, mutate, expected)
    print(f"MIND_NEGATIVE_CONTRACT_PASS cases={len(cases)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
