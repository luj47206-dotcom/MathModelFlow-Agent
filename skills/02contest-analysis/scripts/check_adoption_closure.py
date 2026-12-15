#!/usr/bin/env python3
"""验证知识采用闭环：03_知识库参考与继承.md 中标记为"采用"/"部分采用"的项
必须在 02_求解规格.md 中存在对应落点。

用法:
    python check_adoption_closure.py <项目根目录>

退出码:
    0 = 通过（闭环完整）
    1 = 发现未闭合的采用项
    2 = 输入文件缺失
"""

import re
import sys
import os

# P1-8: Windows 默认 GBK 控制台无法输出 ✓/✗/⚠，强制 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def parse_adopted_items(keepsake_path: str) -> list:
    """从 03_知识库参考与继承.md 中提取"采用"/"部分采用"的知识项及其落点。"""
    items = []
    in_table = False

    with open(keepsake_path, "r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, start=1):
            stripped = line.strip()

            # 检测表格章节
            if stripped.startswith("## 2. 建模知识继承"):
                in_table = True
                continue
            if stripped.startswith("## 3. 求解知识继承"):
                in_table = False
                continue

            if in_table and stripped.startswith("|") and not stripped.startswith("|---"):
                cells = [c.strip() for c in stripped.split("|")[1:-1]]
                if len(cells) >= 4:
                    knowledge_id = cells[0]
                    treatment_raw = cells[2] if len(cells) > 2 else ""
                    landing = cells[3] if len(cells) > 3 else ""

                    # 跳过表头行
                    if knowledge_id in ("知识来源", "---", ""):
                        continue

                    # 精确匹配处理方式（避免"采用"匹配到"不采用"）
                    treatment = ""
                    if treatment_raw == "采用" or treatment_raw.startswith("采用"):
                        treatment = "采用"
                        items.append({
                            "knowledge_id": knowledge_id,
                            "treatment": treatment,
                            "landing": landing,
                            "line": lineno,
                        })
                    elif treatment_raw == "部分采用" or treatment_raw.startswith("部分采用"):
                        treatment = "部分采用"
                        items.append({
                            "knowledge_id": knowledge_id,
                            "treatment": treatment,
                            "landing": landing,
                            "line": lineno,
                        })

    return items


def verify_landings(items: list, spec_path: str) -> list:
    """验证每个采用项在 02_求解规格.md 中是否有落点。"""
    with open(spec_path, "r", encoding="utf-8") as f:
        spec_content = f.read()

    failures = []
    for item in items:
        landing = item["landing"]
        if not landing or landing == "-":
            failures.append({
                **item,
                "reason": "未填写落点",
            })
            continue

        # 提取问题编号 (Q1, Q2, ...)
        section_match = re.search(r"(Q\d|GLOBAL)", landing)
        found = False
        if section_match:
            problem = section_match.group(1)
            if problem in spec_content:
                found = True

        if not found:
            failures.append({
                **item,
                "reason": '落点 "{}" 在规格文件中未找到对应内容'.format(landing),
            })

    return failures


def main():
    if len(sys.argv) < 2:
        project_root = os.getcwd()
    else:
        project_root = sys.argv[1]

    keepsake_path = os.path.join(project_root, "analysis", "03_知识库参考与继承.md")
    spec_path = os.path.join(project_root, "analysis", "02_求解规格.md")

    if not os.path.exists(keepsake_path):
        print("✗ 未找到: {}".format(keepsake_path))
        sys.exit(2)

    if not os.path.exists(spec_path):
        print("✗ 未找到: {}".format(spec_path))
        sys.exit(2)

    items = parse_adopted_items(keepsake_path)

    if not items:
        print("⚠ 未在 03_知识库参考与继承.md 中发现任何采用/部分采用项")
        print("  请检查建模知识继承表是否已正确填写")
        sys.exit(0)

    failures = verify_landings(items, spec_path)

    print("知识采用闭环检查: {} 项采用, {} 项未闭合\n".format(len(items), len(failures)))

    if not failures:
        print("✓ 所有采用项均在 02_求解规格.md 中有落点")
        sys.exit(0)

    print("✗ 以下采用项未闭合：\n")
    for f in failures:
        print("  行 {}: {} ({})".format(f["line"], f["knowledge_id"], f["treatment"]))
        print("    落点: {}".format(f["landing"]))
        print("    原因: {}\n".format(f["reason"]))

    sys.exit(1)


if __name__ == "__main__":
    main()
