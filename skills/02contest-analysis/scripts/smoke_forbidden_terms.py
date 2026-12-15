#!/usr/bin/env python3
"""Smoke-test the narrowed unresolved-branch detection (P2-5).

Validates that `check_forbidden_terms.py`:
  - still flags the forbidden-terms list (可考虑 / 必要时 / …);
  - flags genuine unresolved *method/choice* branches ("采用A或B");
  - NO LONGER flags innocent "或" uses that the old `.{1,20}或.{1,20}`
    pattern misfired on:
      * "x_i 取 0 或 1"             —— 二元取值，非未决分支
      * "模型或方法以效果为准"       —— 并列名词
      * "数据或图表"               —— 资产并列
      * "任一约束或目标函数"        —— 结构并列
  - and still fails under a forced GBK locale without UnicodeEncodeError.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
CHECKER = SCRIPT_DIR / "check_forbidden_terms.py"

BRANCH_POSITIVES = [
    "主方案采用模拟退火或遗传算法求解。",
    "可以选择启发式或精确算法处理该约束。",
    "以模型1或模型2为最优性判定基准。",
]

BRANCH_WHITELIST = [
    "x_i 取 0 或 1。",                    # 二元取值
    "模型或方法的选择以效果为准。",         # 并列名词 + 说明性
    "数据或图表来自求解结果。",             # 资产并列
    "任一约束或目标函数都不得省略。",       # 结构并列
    "按约束或需求分别处理。",              # "按…或…"但属分配语义
]

FORBIDDEN_POSITIVES = ["可考虑增加约束。", "必要时再调整。", "应适当放宽。"]


def write_spec(root: Path, lines: list[str]) -> None:
    body = "\n".join(f"- {x}" for x in lines)
    spec = f"# 求解规格\n\n## Q1\n\n{body}\n"
    (root / "analysis" / "02_求解规格.md").write_text(spec, encoding="utf-8")


def run_checker(root: Path, *, gbk: bool = False) -> subprocess.CompletedProcess:
    env = {**os.environ}
    if gbk:
        env["PYTHONIOENCODING"] = "gbk"
        env.pop("PYTHONUTF8", None)
    target = root / "analysis" / "02_求解规格.md"
    return subprocess.run(
        [sys.executable, str(CHECKER), str(target)],
        text=True, capture_output=True, encoding="utf-8", errors="replace", env=env,
    )


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "analysis").mkdir(parents=True)

        # 1) 未决分支正例全部应被标记
        for line in BRANCH_POSITIVES:
            write_spec(root, [line])
            r = run_checker(root)
            if r.returncode == 0:
                raise SystemExit(f"未决分支应被标记: {line}")
            if "unresolved_branch" not in r.stdout:
                raise SystemExit(f"缺少 unresolved_branch 标记: {line}\n{r.stdout}")

        # 2) 白名单负例不得被标记为未决分支
        for line in BRANCH_WHITELIST:
            write_spec(root, [line])
            r = run_checker(root)
            if r.returncode != 0:
                raise SystemExit(f"白名单负例被误报为未决分支: {line}\n{r.stdout}")

        # 3) 禁止词正例仍被标记
        write_spec(root, FORBIDDEN_POSITIVES)
        r = run_checker(root)
        if r.returncode == 0:
            raise SystemExit("禁止词应被标记")
        for term in ("可考虑", "必要时", "适当"):
            if term not in r.stdout:
                raise SystemExit(f"缺少禁止词 {term} 的标记\n{r.stdout}")

        # 4) GBK 环境下正例照常报违规，且不抛 UnicodeEncodeError
        write_spec(root, BRANCH_POSITIVES)
        r = run_checker(root, gbk=True)
        if r.returncode == 0:
            raise SystemExit("GBK 环境下未决分支正例仍应非零退出")
        if "UnicodeEncodeError" in r.stderr:
            raise SystemExit(f"GBK 控制台仍抛 UnicodeEncodeError: {r.stderr}")

    print("FORBIDDEN_TERMS_SMOKE_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
