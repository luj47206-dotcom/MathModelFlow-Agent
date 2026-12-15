"""Check acceptance invariants in both compile modes."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator

schema = Path(__file__).resolve().parents[2] / "_references/paper-contracts/compile_report.schema.json"
validator = Draft202012Validator(json.loads(schema.read_text(encoding="utf-8")))
for mode in ("pre-polish", "post-polish"):
    report = dict(schema_version="1.1", mode=mode, generated_by="06paper-review",
                  generated_at="2026-01-01T00:00:00Z", source_tex_sha256="a"*64,
                  final_tex_sha256="b"*64, pdf_sha256="c"*64)
    for status, visual, errors, expected in [
        ("passed", "passed", 0, True), ("passed", "not_run", 0, False),
        ("passed", "failed", 0, False), ("passed", "passed", 1, False),
        ("blocked", "not_run", 0, True), ("blocked", "failed", 0, True),
    ]:
        report.update(status=status, visual_review_status=visual, error_count=errors)
        if validator.is_valid(report) != expected:
            raise SystemExit(f"Unexpected validation result {report}")
print("ACCEPTANCE_PASS")
