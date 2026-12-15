#!/usr/bin/env python3
"""Smoke-test revision_request.json contract: 19 issue types pass schema, unknown types fail."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = (
    Path(__file__).resolve().parents[2]
    / "_references" / "paper-contracts" / "revision_request.schema.json"
)

ALL_TYPES = [
    "missing_figure_interpretation",
    "thin_section",
    "missing_formula_context",
    "abstract_mismatch",
    "generic_content",
    "claim_evidence_gap",
    "missing_transition",
    "result_laundry_list",
    "template_placeholder",
    "forbidden_bullet_points",
    "forbidden_bold",
    "mathematical_expression_coverage_gap",
    "broken_derivation_chain",
    "body_appendix_dependency",
    "inline_key_formula",
    "nonstandard_image_width",
    "missing_direct_answer",
    "overclaim_statement",
    "assumption_without_evidence",
]


def make_request(issue_type: str, version: str = "1.1") -> dict:
    return {
        "schema_version": version,
        "status": "revision_required",
        "target_skill": "05paper-write",
        "round": 1,
        "generated_by": "06paper-review",
        "generated_at": "2026-08-04T00:00:00+08:00",
        "issues": [
            {
                "issue_id": "WR-001",
                "type": issue_type,
                "severity": "high",
                "file": "sections/05_problem1.tex",
                "location": "§2.1 第 3 段",
                "description": "测试问题",
                "required_action": "修复该问题",
                "allowed_scope": "仅修改§2.1第3段",
            }
        ],
    }


def main() -> int:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    passed = 0
    for t in ALL_TYPES:
        req = make_request(t)
        errors = list(validator.iter_errors(req))
        if errors:
            print(f"FAIL: issue type {t} rejected by schema: {[e.message for e in errors]}")
            return 1
        passed += 1
    # unknown type must fail
    unknown = make_request("unknown_type")
    if not list(validator.iter_errors(unknown)):
        print("FAIL: unknown issue type was accepted")
        return 1
    # round=4 must fail (max 3)
    over = make_request("thin_section")
    over["round"] = 4
    if not list(validator.iter_errors(over)):
        print("FAIL: round=4 was accepted")
        return 1
    # 1.0 legacy still accepted
    legacy = make_request("thin_section", version="1.0")
    if list(validator.iter_errors(legacy)):
        print("FAIL: legacy 1.0 request rejected")
        return 1
    print(f"REVISION_REQUEST_SMOKE_PASS: {passed} types ok, negatives rejected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
