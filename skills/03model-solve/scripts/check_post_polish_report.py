#!/usr/bin/env python3
"""Validate a post-polish COMPILE_REPORT.json against the compile_report contract.

Reads `write/COMPILE_REPORT.json` (machine factsource) and enforces the strict
post-polish gate:
  - schema-valid per compile_report.schema.json;
  - exact `mode == "post-polish"`, `status == "passed"`, `visual_review_status == "passed"`
    (exact match — eliminates `not-post-polish` / `not_passed` substring bypass);
  - real hash comparison: `final_tex_sha256` == sha256(write/main_polished.tex),
    `pdf_sha256` == sha256(write/main_polished.pdf);
  - schema-valid, completed `POLISH_REPORT.json` (`status=reviewed`,
    `post_polish_validation=passed`) and compile↔polish chain invariant:
    `source_tex_sha256` == `write/POLISH_REPORT.json.polished_tex_sha256`.
  - when passed, the Polish report records the SHA-256 of the current
    `COMPILE_REPORT.json`, preventing a hand-edited pending→passed flip.

Hash fields are ALWAYS enforced. `--require-hashes` is kept only for CLI
compatibility (previously an opt-in, now unconditional).

Usage:
  python check_post_polish_report.py <project-root>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

COMPILE_REPORT = "write/COMPILE_REPORT.json"
POLISH_REPORT = "write/POLISH_REPORT.json"
FINAL_TEX = "write/main_polished.tex"
FINAL_PDF = "write/main_polished.pdf"
SCHEMA_PATH = (
    Path(__file__).resolve().parents[2]
    / "_references" / "paper-contracts" / "compile_report.schema.json"
)
POLISH_SCHEMA_PATH = (
    Path(__file__).resolve().parents[2]
    / "_references" / "paper-contracts" / "polish_report.schema.json"
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def run_check(root: Path, *, require_passed_polish: bool = True) -> list[str]:
    """Return contract errors without changing any project file.

    The only non-strict mode accepts *pending* (not passed) and exists solely
    for 06paper-review's marker to establish its write preconditions.  It is
    never a stage-3 gate.
    """
    errors: list[str] = []
    report_path = root / COMPILE_REPORT
    if not report_path.is_file():
        return [f"缺少 {COMPILE_REPORT}"]

    try:
        data = load_json(report_path)
    except (json.JSONDecodeError, OSError) as exc:
        return [f"COMPILE_REPORT.json 无法解析: {exc}"]

    # --- schema-valid ---
    if not SCHEMA_PATH.is_file():
        errors.append(f"缺少 compile_report.schema.json（{SCHEMA_PATH}）")
    else:
        try:
            schema = load_json(SCHEMA_PATH)
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(schema)
            for verr in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
                errors.append(
                    f"COMPILE_REPORT.json 违反 schema: {'/'.join(map(str, verr.path))}: {verr.message}"
                )
        except (json.JSONDecodeError, OSError) as exc:
            errors.append(f"compile_report schema 加载失败: {exc}")

    # --- exact match (no substring bypass) ---
    if data.get("mode") != "post-polish":
        errors.append(f"COMPILE_REPORT mode 必须为 post-polish，当前 {data.get('mode')!r}")
    if data.get("status") != "passed":
        errors.append(f"COMPILE_REPORT status 必须为 passed，当前 {data.get('status')!r}")
    if data.get("visual_review_status") != "passed":
        errors.append(
            f"COMPILE_REPORT visual_review_status 必须为 passed，当前 {data.get('visual_review_status')!r}"
        )

    # --- real hash comparison against current files ---
    tex_path = root / FINAL_TEX
    pdf_path = root / FINAL_PDF
    if not tex_path.is_file():
        errors.append(f"缺少 {FINAL_TEX}")
    elif (data.get("final_tex_sha256") or "").lower() != sha256_file(tex_path).lower():
        errors.append("COMPILE_REPORT final_tex_sha256 与实际 main_polished.tex 不一致")
    if not pdf_path.is_file():
        errors.append(f"缺少 {FINAL_PDF}")
    elif (data.get("pdf_sha256") or "").lower() != sha256_file(pdf_path).lower():
        errors.append("COMPILE_REPORT pdf_sha256 与实际 main_polished.pdf 不一致")

    # --- compile↔polish chain invariant ---
    polish_path = root / POLISH_REPORT
    if not polish_path.is_file():
        errors.append(f"缺少 {POLISH_REPORT}（post-polish 链式不变量无法校验）")
        return errors
    try:
        polish = load_json(polish_path)
        if not POLISH_SCHEMA_PATH.is_file():
            errors.append(f"缺少 polish_report.schema.json（{POLISH_SCHEMA_PATH}）")
        else:
            polish_schema = load_json(POLISH_SCHEMA_PATH)
            Draft202012Validator.check_schema(polish_schema)
            polish_validator = Draft202012Validator(polish_schema)
            for verr in sorted(polish_validator.iter_errors(polish), key=lambda e: list(e.path)):
                errors.append(
                    f"POLISH_REPORT.json 违反 schema: {'/'.join(map(str, verr.path))}: {verr.message}"
                )
        if polish.get("status") != "reviewed":
            errors.append(f"POLISH_REPORT status 必须为 reviewed，当前 {polish.get('status')!r}")
        required_state = "passed" if require_passed_polish else "pending"
        if polish.get("post_polish_validation") != required_state:
            errors.append(
                f"POLISH_REPORT post_polish_validation 必须为 {required_state}，当前 "
                f"{polish.get('post_polish_validation')!r}"
            )
        if require_passed_polish:
            recorded_report_sha = polish.get("post_polish_compile_report_sha256") or ""
            if recorded_report_sha.lower() != sha256_file(report_path).lower():
                errors.append(
                    "POLISH_REPORT post_polish_compile_report_sha256 与当前 COMPILE_REPORT.json 不一致"
                )
        polished_sha = polish.get("polished_tex_sha256") or ""
        if (data.get("source_tex_sha256") or "").lower() != polished_sha.lower():
            errors.append(
                "compile↔polish 链式不变量失败："
                "COMPILE_REPORT.source_tex_sha256 != POLISH_REPORT.polished_tex_sha256"
            )
    except (json.JSONDecodeError, OSError) as exc:
        errors.append(f"POLISH_REPORT.json 无法解析，链式不变量未校验: {exc}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    parser.add_argument(
        "--require-hashes", action="store_true",
        help="已废弃：哈希校验无条件强制，保留该参数仅为 CLI 兼容",
    )
    parser.add_argument(
        "--prevalidate-pending", action="store_true",
        help="仅供 06 的验收写入器使用：验证 pending 的完整证据，不可作为 stage3 门禁",
    )
    args = parser.parse_args()
    root = args.project_root.resolve()

    errors = run_check(root, require_passed_polish=not args.prevalidate_pending)

    if errors:
        for e in errors:
            print(f"ERROR: {e}")
        print("FAILED")
        return 1
    print("POST_POLISH_REPORT_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
