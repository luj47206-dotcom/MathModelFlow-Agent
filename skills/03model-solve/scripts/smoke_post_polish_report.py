#!/usr/bin/env python3
"""Smoke-test the post-polish COMPILE_REPORT.json strict checker + triple lock.

Covers P0-3 / P1-5 regressions in an isolated temp dir:
  - check_post_polish_report.py rejects not-post-polish / not_passed / failed
    visual review / forged hashes / replaced PDF / broken compile↔polish chain;
  - 07-created pending POLISH_REPORT.json is marked passed only by the 06
    marker after complete evidence prevalidation; failed marking rolls back;
  - strict stage3-review then freezes the report + TeX + PDF triple;
  - stage3-accept re-runs the checker and rejects replacement of the PDF, the
    final TeX, or the report itself after review.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2]
CHECKER = SKILL / "03model-solve" / "scripts" / "check_post_polish_report.py"
MARKER = SKILL / "06paper-review" / "scripts" / "mark_post_polish_validated.py"
TRANSITION = SKILL / "_references" / "workflow-contracts" / "transition_global_stage.py"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def run(*args) -> str:
    result = subprocess.run(
        [sys.executable, *args], text=True, capture_output=True,
        encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise SystemExit(f"command failed ({args[1]}):\n{result.stdout}{result.stderr}")
    return result.stdout


def must_fail(*args) -> None:
    result = subprocess.run(
        [sys.executable, *args], text=True, capture_output=True,
        encoding="utf-8", errors="replace",
    )
    if result.returncode == 0:
        raise SystemExit(f"expected failure but passed: {args}\n{result.stdout}")


def make_polish_report(root: Path) -> dict:
    return {
        "schema_version": "1.0", "status": "reviewed", "generated_by": "07paper-polish",
        "generated_at": "2026-08-13T00:00:00+08:00",
        "source_tex_sha256": digest(root / "write" / "main.tex"),
        "polished_tex_sha256": digest(root / "write" / "main_polished.tex"),
        "post_polish_validation": "pending",
    }


def make_compile_report(root: Path, *, mode="post-polish", status="passed",
                        visual="passed", final_sha=None, pdf_sha=None, source_sha=None) -> dict:
    tex = root / "write" / "main_polished.tex"
    pdf = root / "write" / "main_polished.pdf"
    return {
        "schema_version": "1.1", "mode": mode, "status": status,
        "generated_by": "06paper-review", "generated_at": "2026-08-13T00:00:00+08:00",
        "source_tex_sha256": source_sha or digest(tex),
        "final_tex_sha256": final_sha or digest(tex),
        "pdf_sha256": pdf_sha or digest(pdf),
        "visual_review_status": visual,
    }


def write_compile(root: Path, **kw) -> None:
    write(root / "write" / "COMPILE_REPORT.json",
          json.dumps(make_compile_report(root, **kw), ensure_ascii=False))


def build_fixture(root: Path) -> None:
    write(root / "write/main.tex", r"\documentclass{ctexart}\begin{document}原文\end{document}")
    write(root / "write/main_polished.tex", r"\documentclass{ctexart}\begin{document}润色版\end{document}")
    write_bytes(root / "write/main_polished.pdf", b"%PDF-1.7 final")
    write(root / "write/POLISH_REPORT.json",
          json.dumps(make_polish_report(root), ensure_ascii=False))
    write_compile(root)
    write(root / "workflow/stage_status.json", json.dumps({
        "current_stage": "stage3",
        "stage1": {"status": "passed", "handoff": "handoff/stage1_to_stage2.md"},
        "stage2": {"status": "passed", "handoff": "handoff/stage2_to_stage3.json"},
        "stage3": {"status": "running", "handoff": None},
        "active_mode": "outcome",
        "updated_at": "2026-08-13T00:00:00+08:00",
    }, ensure_ascii=False))
    write(root / "solve/artifacts_manifest.json", json.dumps({
        "schema_version": "1.1", "run_id": "RUN1",
        "generated_at": "2026-08-13T00:00:00+08:00", "artifacts": [],
    }, ensure_ascii=False))


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        build_fixture(root)
        tex = root / "write" / "main_polished.tex"
        pdf = root / "write" / "main_polished.pdf"
        report = root / "write" / "COMPILE_REPORT.json"
        polish = root / "write" / "POLISH_REPORT.json"

        # --- real 07 -> 06 transition: pending cannot enter stage3 directly ---
        must_fail(str(CHECKER), str(root))
        original_pending = polish.read_bytes()
        # A failed 06 report cannot mark the 07 report and must preserve bytes.
        write_compile(root, status="revision_required")
        must_fail(str(MARKER), str(root))
        assert polish.read_bytes() == original_pending, "失败 marker 改写了 pending POLISH_REPORT"
        write_compile(root)
        run(str(MARKER), str(root))
        marked = json.loads(polish.read_text(encoding="utf-8"))
        assert marked["post_polish_validation"] == "passed"
        assert marked["post_polish_compile_report_sha256"].lower() == digest(report).lower()
        assert marked.get("post_polish_validated_at")
        run(str(CHECKER), str(root))

        # exact-mode bypasses rejected (P0-3)
        write_compile(root, mode="pre-polish")
        must_fail(str(CHECKER), str(root))
        write_compile(root, status="revision_required")
        must_fail(str(CHECKER), str(root))
        write_compile(root, visual="failed")
        must_fail(str(CHECKER), str(root))

        # forged / drifting hashes rejected
        write_compile(root, final_sha="0" * 64)
        must_fail(str(CHECKER), str(root))
        write_compile(root, pdf_sha="0" * 64)
        must_fail(str(CHECKER), str(root))
        write_compile(root, source_sha="0" * 64)  # compile↔polish chain invariant
        must_fail(str(CHECKER), str(root))

        # replaced PDF on disk rejected (real hash comparison)
        write_compile(root)
        write_bytes(pdf, b"%PDF-1.7 replaced")
        must_fail(str(CHECKER), str(root))
        write_bytes(pdf, b"%PDF-1.7 final")
        run(str(CHECKER), str(root))

        # schema violation rejected
        bad = make_compile_report(root)
        del bad["final_tex_sha256"]
        write(report, json.dumps(bad, ensure_ascii=False))
        must_fail(str(CHECKER), str(root))
        write_compile(root)

        # missing POLISH_REPORT.json breaks the chain
        polish.unlink()
        must_fail(str(CHECKER), str(root))
        write(polish, json.dumps(make_polish_report(root), ensure_ascii=False))
        must_fail(str(CHECKER), str(root))
        run(str(MARKER), str(root))
        run(str(CHECKER), str(root))

        # POLISH_REPORT.json must itself be a completed, schema-valid machine fact.
        write(polish, "{}")
        must_fail(str(CHECKER), str(root))
        pending_polish = make_polish_report(root)
        pending_polish["post_polish_validation"] = "pending"
        write(polish, json.dumps(pending_polish, ensure_ascii=False))
        must_fail(str(CHECKER), str(root))
        write(polish, json.dumps(make_polish_report(root), ensure_ascii=False))
        run(str(MARKER), str(root))
        run(str(CHECKER), str(root))

        # --- triple lock: review freezes, accept rejects any replacement ---
        build_fixture(root)  # reset stage status to (stage3, running)
        run(str(MARKER), str(root))
        run(str(TRANSITION), str(root), "stage3-review")
        ss = json.loads((root / "workflow/stage_status.json").read_text(encoding="utf-8"))
        for key in ("pending_compile_report_sha256", "pending_pdf_sha256", "pending_final_tex_sha256"):
            assert key in ss, key
        assert ss["stage3"]["status"] == "review", ss["stage3"]

        # PDF replaced after review (report updated to match → checker passes,
        # triple lock must still reject)
        write_bytes(pdf, b"%PDF-1.7 swapped")
        write_compile(root)
        must_fail(str(TRANSITION), str(root), "stage3-accept",
                  "--confirmed-by", "tester", "--confirmed-at", "2026-08-13T00:00:00+08:00")
        write_bytes(pdf, b"%PDF-1.7 final")
        write_compile(root)

        # final TeX replaced after review
        write(tex, r"\documentclass{ctexart}\begin{document}被替换\end{document}")
        write_compile(root)
        must_fail(str(TRANSITION), str(root), "stage3-accept",
                  "--confirmed-by", "tester", "--confirmed-at", "2026-08-13T00:00:00+08:00")
        write(tex, r"\documentclass{ctexart}\begin{document}润色版\end{document}")
        write_compile(root)

        # report rewritten after review (checker still passes, hash must differ)
        mod = make_compile_report(root)
        mod["generated_at"] = "2026-08-13T00:00:01+08:00"
        write(report, json.dumps(mod, ensure_ascii=False))
        must_fail(str(TRANSITION), str(root), "stage3-accept",
                  "--confirmed-by", "tester", "--confirmed-at", "2026-08-13T00:00:00+08:00")
        write_compile(root)

        # untouched triple → accept passes, finalization records frozen hashes
        run(str(TRANSITION), str(root), "stage3-accept",
            "--confirmed-by", "tester", "--confirmed-at", "2026-08-13T00:00:00+08:00")
        ss = json.loads((root / "workflow/stage_status.json").read_text(encoding="utf-8"))
        assert ss["stage3"]["status"] == "passed", ss["stage3"]
        fin = ss["stage3_finalization"]
        assert fin["pdf_sha256"].lower() == digest(pdf).lower(), fin
        assert fin["final_tex_sha256"].lower() == digest(tex).lower(), fin
        assert fin["compile_report_sha256"].lower() == digest(report).lower(), fin
        for key in ("pending_compile_report_sha256", "pending_pdf_sha256", "pending_final_tex_sha256"):
            assert key not in ss, key
        from validate_workflow_contracts import validate_stage3_final
        final = validate_stage3_final(root)
        assert not final.errors, final.errors
        state = root / "workflow/stage_status.json"
        for key in ("pdf_sha256", "final_tex_sha256", "compile_report_sha256"):
            saved = fin.pop(key)
            write(state, json.dumps(ss))
            assert validate_stage3_final(root).errors
            fin[key] = saved
        write(state, "{}")
        assert validate_stage3_final(root).errors
        write(state, json.dumps(ss))
        write(root / "write/POLISH_REPORT.json", "{}")
        assert validate_stage3_final(root).errors
        print("POST_POLISH_SMOKE_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
