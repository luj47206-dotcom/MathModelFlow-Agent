#!/usr/bin/env python3
"""Smoke-test the adoption-closure checker and its Windows-encoding guard.

Covers P1-2 / P1-8 regressions in an isolated temp dir:
  - an "采用" item with no landing is now REJECTED (was silently accepted);
  - a "部分采用" item with no landing is REJECTED;
  - a landing not present in the spec is REJECTED;
  - a "不采用" item is never checked (empty landing is legal);
  - a spec with no adopted items exits 0 with a warning;
  - under a forced GBK locale, the ✓/✗ output no longer raises UnicodeEncodeError.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
CHECKER = SCRIPT_DIR / "check_adoption_closure.py"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def keepsake(*rows: tuple[str, str, str]) -> str:
    body = "\n".join(f"| {k} | 知识内容 | {t} | {landing} |" for k, t, landing in rows)
    return (
        "# 知识库参考与继承\n\n## 2. 建模知识继承\n\n"
        "| 知识来源 | 内容 | 处理方式 | 落点 |\n|---|---|---|---|\n"
        f"{body}\n\n## 3. 求解知识继承\n"
    )


SPEC = "# 求解规格\n\n## Q1\n\n## Q2\n"


def run_checker(root: Path, *, encoding_env: bool = False) -> subprocess.CompletedProcess:
    env = {**os.environ}
    if encoding_env:
        env["PYTHONIOENCODING"] = "gbk"  # simulate default Windows console
        env.pop("PYTHONUTF8", None)
    return subprocess.run(
        [sys.executable, str(CHECKER), str(root)],
        text=True, capture_output=True, encoding="utf-8", errors="replace", env=env,
    )


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1) legal: both adopted items have landings present in the spec → PASS
        write(root / "analysis/03_知识库参考与继承.md", keepsake(("K1", "采用", "Q1"), ("K2", "部分采用", "Q2")))
        write(root / "analysis/02_求解规格.md", SPEC)
        r = run_checker(root)
        if r.returncode != 0:
            raise SystemExit(f"合法夹具应通过: {r.stdout}{r.stderr}")

        # 2) "采用" item with no landing → REJECT (P1-2 fix)
        write(root / "analysis/03_知识库参考与继承.md", keepsake(("K1", "采用", "")))
        r = run_checker(root)
        if r.returncode == 0:
            raise SystemExit("期望拒绝『采用但无落点』，但通过了")
        assert "K1" in r.stdout, r.stdout

        # 3) "部分采用" item with no landing → REJECT
        write(root / "analysis/03_知识库参考与继承.md", keepsake(("K2", "部分采用", "-")))
        r = run_checker(root)
        if r.returncode == 0:
            raise SystemExit("期望拒绝『部分采用但无落点』，但通过了")

        # 4) adopted landing not present in the spec → REJECT
        write(root / "analysis/03_知识库参考与继承.md", keepsake(("K1", "采用", "Q9")))
        r = run_checker(root)
        if r.returncode == 0:
            raise SystemExit("期望拒绝『落点不在规格中』，但通过了")

        # 5) "不采用" item with empty landing → NOT checked → PASS
        write(root / "analysis/03_知识库参考与继承.md", keepsake(("K3", "不采用", "")))
        r = run_checker(root)
        if r.returncode != 0:
            raise SystemExit(f"不采用项不应被检查: {r.stdout}{r.stderr}")

        # 6) no adopted items at all → exit 0 with warning
        write(root / "analysis/03_知识库参考与继承.md", keepsake(("K3", "不采用", "")))
        r = run_checker(root)
        if r.returncode != 0 or "未在" not in r.stdout:
            raise SystemExit(f"无采用项应退出 0 并告警: {r.stdout}{r.stderr}")

        # 7) P1-8: forced GBK locale must not raise UnicodeEncodeError
        write(root / "analysis/03_知识库参考与继承.md", keepsake(("K1", "采用", "Q9")))
        r = run_checker(root, encoding_env=True)
        if r.returncode == 0:
            raise SystemExit("GBK 环境下失败用例仍应非零退出")
        if "UnicodeEncodeError" in r.stderr:
            raise SystemExit(f"GBK 控制台仍抛 UnicodeEncodeError: {r.stderr}")
        write(root / "analysis/03_知识库参考与继承.md", keepsake(("K1", "采用", "Q1")))
        r = run_checker(root, encoding_env=True)
        if r.returncode != 0:
            raise SystemExit(f"GBK 环境合法用例应通过: {r.stdout}{r.stderr}")
        if "UnicodeEncodeError" in r.stderr:
            raise SystemExit(f"GBK 控制台仍抛 UnicodeEncodeError: {r.stderr}")

    print("ADOPTION_CLOSURE_SMOKE_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
