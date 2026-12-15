#!/usr/bin/env python3
"""ModelFlow 发布门禁——一次跑通全树合约检查。

校验项：
  1. 全部 .py 可编译（用内置 compile()，不落盘 __pycache__）；
  2. 全部 .json 可解析；
  3. 全部 smoke 测试（PYTHONUTF8=1 环境）通过；
  4. 编码回归：check_forbidden_terms 在 GBK 控制台模拟下不抛 UnicodeEncodeError；
  5. 仅 --check-junctions 时执行四端 Junction 校验（check_junctions.py 真实树 + 自测）；
  6. 全部 SKILL.md frontmatter 合规（name 小写连字符、无 model 字段；_references 无 frontmatter）；
  7. 显式相对链接：SKILL.md 不含绝对 Windows 路径（C:\\ / D:\\ 等）；
  8. 无 __pycache__ / .pyc 残留（最后清理并断言清零）。

退出码：全部通过 = 0；任一项失败 = 1。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent   # .agent-skills
CONTRACTS = Path(__file__).resolve().parent             # _references/workflow-contracts

# 触发类 skill（应含 frontmatter）与索引目录（不应含 frontmatter）
INDEX_SKILLS = {"_references"}

SMOKES: list[tuple[str, str]] = [
    ("06paper-review/scripts/smoke_acceptance.py", "ACCEPTANCE_PASS"),
    ("04mind-plot/scripts/contract-negative-test.py", "MIND_NEGATIVE_CONTRACT_PASS"),
    # (脚本相对路径, 期望成功标记)
    ("05paper-write/scripts/smoke_paper_plan.py", "PAPER_PLAN_SMOKE_PASS"),
    ("03model-solve/scripts/smoke_plot_contract.py", "PLOT_CONTRACT_SMOKE_PASS"),
    ("06paper-review/scripts/smoke_revision_request.py", "REVISION_REQUEST_SMOKE_PASS"),
    ("_references/workflow-contracts/smoke_register_global_stage_status.py", "GLOBAL_STAGE_STATUS_SMOKE_PASS"),
    ("_references/workflow-contracts/smoke_stage2_finalize.py", "STAGE2_FINALIZE_SMOKE_PASS"),
    ("03model-solve/scripts/smoke_post_polish_report.py", "POST_POLISH_SMOKE_PASS"),
    ("_references/workflow-contracts/smoke_recovery_transaction.py", "RECOVERY_TRANSACTION_SMOKE_PASS"),
    ("02contest-analysis/scripts/smoke_adoption_closure.py", "ADOPTION_CLOSURE_SMOKE_PASS"),
    ("02contest-analysis/scripts/smoke_forbidden_terms.py", "FORBIDDEN_TERMS_SMOKE_PASS"),
    ("06paper-review/scripts/smoke_compile_command.py", "COMPILE_COMMAND_SMOKE_PASS"),
]

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ABSOLUTE_WIN_PATH = re.compile(r"[A-Za-z]:[\\/]")


def fail(step: str, detail: str) -> int:
    print(f"✗ [{step}] {detail}")
    return 1


def check_py_compile() -> int:
    bad = []
    for py in ROOT.rglob("*.py"):
        try:
            compile(py.read_bytes(), str(py), "exec")
        except SyntaxError as e:
            bad.append(f"{py}: {e}")
    if bad:
        return fail("py-compile", "; ".join(bad))
    return 0


def check_json_parse() -> int:
    bad = []
    for jf in ROOT.rglob("*.json"):
        try:
            json.loads(jf.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            bad.append(f"{jf}: {e}")
    if bad:
        return fail("json-parse", "; ".join(bad))
    return 0


def parse_frontmatter(text: str) -> tuple[dict | None, list[str]]:
    """返回 (frontmatter dict, 行列表)；无 frontmatter 返回 (None, [])."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, []
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return None, []
    fm: dict[str, str] = {}
    for ln in lines[1:end]:
        if ":" not in ln:
            continue
        k, _, v = ln.partition(":")
        fm[k.strip()] = v.strip()
    return fm, lines[1:end]


def check_skill_frontmatter() -> int:
    problems = []
    for md in ROOT.rglob("SKILL.md"):
        rel = md.relative_to(ROOT)
        top = rel.parts[0]
        fm, _ = parse_frontmatter(md.read_text(encoding="utf-8"))
        if top in INDEX_SKILLS:
            if fm is not None:
                problems.append(f"{rel}: _references 不应有 frontmatter")
            continue
        if fm is None:
            problems.append(f"{rel}: 缺少 frontmatter")
            continue
        name = fm.get("name", "")
        if not NAME_RE.match(name):
            problems.append(f"{rel}: name 非小写连字符命名: {name!r}")
        if "model" in fm:
            problems.append(f"{rel}: 含不被接受的 model 字段")
        if "description" not in fm:
            problems.append(f"{rel}: 缺少 description")
    if problems:
        return fail("frontmatter", "; ".join(problems))
    return 0


def check_relative_links() -> int:
    """SKILL.md 正文不得含绝对路径导航；反引号代码段内的路径字面量（如 VAULT_ROOT 示例）除外。"""
    problems = []
    for md in ROOT.rglob("SKILL.md"):
        for line_no, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            # 剔除行内代码段（反引号包裹的内容视为字面量，非导航）
            prose = re.sub(r"`[^`]*`", "", line)
            m = ABSOLUTE_WIN_PATH.search(prose)
            if m:
                problems.append(
                    f"{md.relative_to(ROOT)}:{line_no} 正文含绝对路径 {m.group()!r}"
                )
    if problems:
        return fail("relative-links", "; ".join(problems))
    return 0


def run_smokes() -> int:
    env = {**os.environ, "PYTHONUTF8": "1"}
    for rel, marker in SMOKES:
        script = ROOT / rel
        if not script.is_file():
            return fail("smoke", f"缺失 smoke 脚本 {rel}")
        r = subprocess.run([sys.executable, str(script)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=env)
        if r.returncode != 0 or marker not in r.stdout:
            return fail("smoke",
                        f"{rel} 未通过（exit={r.returncode}）\n{r.stdout}{r.stderr}")
        print(f"  ✓ {rel.split('/')[-1]} ({marker})")
    return 0


def check_gbk_encoding() -> int:
    """GBK 控制台模拟：输出 ✓/✗ 的脚本不得抛 UnicodeEncodeError。"""
    with tempfile.TemporaryDirectory(prefix="rel-gbk-") as tmp:
        spec = Path(tmp) / "analysis" / "02_求解规格.md"
        spec.parent.mkdir(parents=True)
        spec.write_text(
            "# 求解规格\n\n## Q1\n\n- 主方案采用模拟退火或遗传算法求解。\n",
            encoding="utf-8",
        )
        env = {**os.environ, "PYTHONIOENCODING": "gbk"}
        env.pop("PYTHONUTF8", None)
        checker = ROOT / "02contest-analysis" / "scripts" / "check_forbidden_terms.py"
        r = subprocess.run([sys.executable, str(checker), str(spec)],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env)
        if r.returncode == 0:
            return fail("encoding", "GBK 环境下未决分支正例应非零退出")
        if "UnicodeEncodeError" in r.stderr:
            return fail("encoding", f"GBK 控制台仍抛 UnicodeEncodeError: {r.stderr}")
        print("  ✓ GBK 控制台回归（check_forbidden_terms 无 UnicodeEncodeError）")
    return 0


def check_junctions() -> int:
    script = CONTRACTS / "check_junctions.py"
    env = {**os.environ, "PYTHONUTF8": "1"}
    r = subprocess.run([sys.executable, str(script)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", env=env)
    if r.returncode != 0:
        return fail("junction", f"真实树校验失败: {r.stdout}{r.stderr}")
    r2 = subprocess.run([sys.executable, str(script), "--self-test"], capture_output=True,
                        text=True, encoding="utf-8", errors="replace", env=env)
    if r2.returncode != 0 or "JUNCTION_SELFTEST_PASS" not in r2.stdout:
        return fail("junction", f"自测失败: {r2.stdout}{r2.stderr}")
    print(f"  ✓ {r.stdout.strip()} / {r2.stdout.strip()}")
    return 0


def clean_and_check_pycache() -> int:
    import shutil
    for d in list(ROOT.rglob("__pycache__")):
        shutil.rmtree(d, ignore_errors=True)
    leftover = [p for p in ROOT.rglob("*.pyc")]
    if leftover:
        return fail("pycache", f"清理后仍有 .pyc: {leftover[:5]}")
    pycache_dirs = [d for d in ROOT.rglob("__pycache__") if d.is_dir()]
    if pycache_dirs:
        return fail("pycache", f"清理后仍有 __pycache__: {pycache_dirs[:5]}")
    print("  ✓ 无 __pycache__ / .pyc 残留")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-junctions", action="store_true", help="额外检查维护者主目录下四端安装及链接自测")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")
    steps = [
        ("py 编译", check_py_compile),
        ("json 解析", check_json_parse),
        ("SKILL frontmatter", check_skill_frontmatter),
        ("相对链接", check_relative_links),
    ]
    for name, fn in steps:
        rc = fn()
        if rc:
            return rc
        print(f"  ✓ {name}")

    print("smoke 套件（PYTHONUTF8=1）:")
    if run_smokes():
        return 1
    if check_gbk_encoding():
        return 1
    if args.check_junctions and check_junctions():
        return 1

    # 清理必须在所有 python 子进程之后，最后断言清零
    if clean_and_check_pycache():
        return 1

    print("RELEASE_CHECK_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
