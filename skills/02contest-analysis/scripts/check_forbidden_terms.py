#!/usr/bin/env python3
"""检查 02_求解规格.md 中的模糊词和未决分支。

用法:
    python check_forbidden_terms.py <path/to/02_求解规格.md>

退出码:
    0 = 通过（无违规）
    1 = 发现违规项
"""

import re
import sys

# P1-8: Windows 默认 GBK 控制台无法输出 ✓/✗，强制 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


FORBIDDEN_TERMS = [
    "可考虑",
    "必要时",
    "适当",
    "酌情",
    "视情况",
    "优先考虑",
    "原则上",
    "一般地",
    "大致",
]

# 未决分支模式（带"选择/方法"语义）：
#  仅当"或"之前存在决策动词（采用/选择/可以/以…为…等）时才判为未决分支，
#  避免把 "0 或 1"（二元取值）、"模型或方法"（并列名词）、"数据或图表"（资产并列）误报。
_DECIDE = r"(?:采用|选用|选择|考虑|尝试|可以|可用|视|依|以|通过|借助|利用|基于|根据|依据)"
BRANCH_PATTERNS = [
    # 1) 决策动词 + "A 或 B"（"采用模拟退火或遗传算法求解"）
    re.compile(rf"{_DECIDE}.{{0,16}}或.{{1,20}}"),
    # 2) "可采用X，也可采用Y"
    re.compile(r"可采用.{1,30}也可采用"),
]


def check_file(filepath: str) -> list[dict]:
    """返回违规项列表，每项包含 line, col, term, context。"""
    violations = []

    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()

    for lineno, line in enumerate(lines, start=1):
        # 跳过标题行和代码块
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("#") or stripped.startswith("|"):
            continue
        if not stripped:
            continue
        # 跳过自检清单行（清单中的禁止词是示例，不是实际使用）
        if stripped.startswith("- [") or stripped.startswith("-["):
            continue
        # 跳过包含"无模糊词"或"禁止词"的行（自检清单说明行）
        if "无模糊词" in stripped or "禁止词" in stripped:
            continue

        # 检查禁止词
        for term in FORBIDDEN_TERMS:
            if term in line:
                violations.append({
                    "line": lineno,
                    "col": line.index(term) + 1,
                    "term": term,
                    "type": "forbidden_term",
                    "context": stripped[:120],
                })

        # 检查未决分支（跳过表格行）
        if "|" not in stripped:
            for pattern in BRANCH_PATTERNS:
                if pattern.search(line):
                    violations.append({
                        "line": lineno,
                        "col": 0,
                        "term": pattern.pattern,
                        "type": "unresolved_branch",
                        "context": stripped[:120],
                    })

    return violations


def main():
    if len(sys.argv) < 2:
        print("用法: python check_forbidden_terms.py <path/to/02_求解规格.md>")
        sys.exit(2)

    filepath = sys.argv[1]
    violations = check_file(filepath)

    if not violations:
        print(f"✓ {filepath} 通过禁止词扫描（0 命中）")
        sys.exit(0)

    print(f"✗ {filepath} 发现 {len(violations)} 项违规：\n")
    for v in violations:
        print(f"  行 {v['line']} [ {v['type']} ]: \"{v['term']}\"")
        print(f"    上下文: {v['context']}\n")

    sys.exit(1)


if __name__ == "__main__":
    main()
