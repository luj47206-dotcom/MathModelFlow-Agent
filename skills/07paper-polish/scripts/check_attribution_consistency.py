#!/usr/bin/env python3
"""归因一致性检查脚本。

读取 paper_plan.json 和 .tex 源文件，根据 comparison_mode 和 claim_type
自动扫描正文中的归因措辞模式，标记违规项。

用法:
  python check_attribution_consistency.py <project_root> [--report-json]

输出:
  - 默认：人类可读的违规列表
  - --report-json：JSON 格式，供 06paper-review 的 COMPILE_REPORT.json（机器事实源）消费；
    COMPILE_REPORT.md 仅为人工投影，不作为机器校验输入
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

# P1-8: Windows 默认 GBK 控制台无法输出 ✓/⚠，强制 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# --- 归因措辞检测模式 ---
MODEL_ATTRIBUTION_PATTERNS = [
    re.compile(r'由于新增'), re.compile(r'通过引入'),
    re.compile(r'约束.*改善'), re.compile(r'机理.*提升'),
    re.compile(r'目标函数.*降低'), re.compile(r'加入.*机制后'),
    re.compile(r'新增.*使'), re.compile(r'改进.*模型'),
    re.compile(r'优化了目标'), re.compile(r'重新定义.*后'),
]

SOLVER_ATTRIBUTION_PATTERNS = [
    re.compile(r'算法.*提升'), re.compile(r'改进.*算法'),
    re.compile(r'优化.*搜索'), re.compile(r'收敛.*更快'),
    re.compile(r'求解.*效率'), re.compile(r'搜索.*策略'),
    re.compile(r'启发式.*改善'), re.compile(r'算子.*改进'),
]

INDEPENDENT_CONTRIBUTION_PATTERNS = [
    re.compile(r'独立贡献'), re.compile(r'单独.*贡献'),
    re.compile(r'各自.*贡献'), re.compile(r'分别贡献了'),
]

# --- 求解范围措辞检测模式 (v1.1) ---
SOLUTION_SCOPE_PATTERNS = [
    (re.compile(r'完整主方案'), 'full_main_claim'),
    (re.compile(r'全局搜索完成'), 'global_search_claim'),
    (re.compile(r'全域联合优化'), 'global_joint_opt_claim'),
    (re.compile(r'主方案.*全局最优'), 'main_global_opt_claim'),
    (re.compile(r'主方案.*显著优于'), 'main_significantly_better'),
]

# 允许的 C3 措辞前缀
C3_REQUIRED_PREFIX_PATTERNS = [
    re.compile(r'在主方案模型基础上'),
    re.compile(r'在给定模型条件下'),
]


def load_paper_plan(project_root: str) -> dict:
    """加载 paper_plan.json。"""
    plan_path = Path(project_root) / 'write' / 'paper_plan.json'
    if not plan_path.exists():
        print(f"ERROR: {plan_path} not found", file=sys.stderr)
        sys.exit(1)
    with open(plan_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def build_claim_map(plan: dict) -> dict:
    """构建 claim_id -> {text, claim_type, comparison_mode, attribution_strength} 映射。"""
    claim_map = {}
    for claim in plan.get('claims', []):
        claim_map[claim['claim_id']] = {
            'text': claim.get('text', ''),
            'claim_type': claim.get('claim_type', 'overall_gain'),
            'comparison_mode': claim.get('comparison_mode', 'C0'),
            'attribution_strength': claim.get('attribution_strength', 'overall_only'),
        }
    return claim_map


def find_claim_paragraphs(tex_content: str, claim_text: str) -> list[tuple[int, str]]:
    """在 tex 内容中查找与 claim 文本相关的段落。返回 (行号, 段落文本) 列表。"""
    paragraphs = []
    lines = tex_content.split('\n')

    # 对 claim_text 取关键短词做模糊匹配
    keywords = claim_text[:30] if len(claim_text) > 30 else claim_text

    for i, line in enumerate(lines, 1):
        if keywords in line:
            paragraphs.append((i, line.strip()))

    return paragraphs


def scan_attribution_violations(tex_content: str, claim_map: dict) -> list[dict]:
    """扫描 .tex 文件中的归因违规项。"""
    violations = []
    lines = tex_content.split('\n')

    for claim_id, claim_info in claim_map.items():
        mode = claim_info['comparison_mode']
        claim_type = claim_info['claim_type']

        # 搜索与 claim 相关的行范围
        claim_keywords = claim_info['text'][:30] if len(claim_info['text']) > 30 else claim_info['text']
        context_start = 0
        for i, line in enumerate(lines):
            if claim_keywords in line:
                context_start = max(0, i - 3)
                break

        # 扫描附近 20 行作为该 claim 的上下文
        context_lines = lines[context_start:context_start + 30]
        context_text = '\n'.join(context_lines)
        context_start_line = context_start + 1  # 1-indexed

        for j, line in enumerate(context_lines):
            line_no = context_start_line + j
            line_stripped = line.strip()
            if not line_stripped or line_stripped.startswith('%'):
                continue

            # --- C0 模式检查 ---
            if mode == 'C0':
                for pat in MODEL_ATTRIBUTION_PATTERNS:
                    m = pat.search(line_stripped)
                    if m:
                        violations.append({
                            'line': line_no,
                            'claim_id': claim_id,
                            'mode': mode,
                            'original': line_stripped[:120],
                            'matched': m.group(),
                            'problem': 'C0 模式下禁止模型归因——应写为整体方案归因',
                            'suggestion': f'将归因措辞改为整体方案表述，或升级比较模式',
                            'severity': 'high',
                        })
                        break

                for pat in SOLVER_ATTRIBUTION_PATTERNS:
                    m = pat.search(line_stripped)
                    if m:
                        violations.append({
                            'line': line_no,
                            'claim_id': claim_id,
                            'mode': mode,
                            'original': line_stripped[:120],
                            'matched': m.group(),
                            'problem': 'C0 模式下禁止算法归因——应写为整体方案归因',
                            'suggestion': f'将归因措辞改为整体方案表述',
                            'severity': 'high',
                        })
                        break

            # --- C1 模式检查 ---
            elif mode == 'C1':
                for pat in SOLVER_ATTRIBUTION_PATTERNS:
                    m = pat.search(line_stripped)
                    if m:
                        violations.append({
                            'line': line_no,
                            'claim_id': claim_id,
                            'mode': mode,
                            'original': line_stripped[:120],
                            'matched': m.group(),
                            'problem': 'C1 模式下只允许模型归因，不允许算法归因',
                            'suggestion': '删除算法归因措辞，或将比较模式升级为 C2/C3',
                            'severity': 'high',
                        })
                        break

            # --- C2 模式检查 ---
            elif mode == 'C2':
                for pat in MODEL_ATTRIBUTION_PATTERNS:
                    m = pat.search(line_stripped)
                    if m:
                        violations.append({
                            'line': line_no,
                            'claim_id': claim_id,
                            'mode': mode,
                            'original': line_stripped[:120],
                            'matched': m.group(),
                            'problem': 'C2 模式下只允许算法归因，不允许模型归因',
                            'suggestion': '删除模型归因措辞，或将比较模式升级为 C3',
                            'severity': 'high',
                        })
                        break

            # --- C3 模式检查 ---
            elif mode == 'C3':
                # 检查"独立贡献"措辞
                for pat in INDEPENDENT_CONTRIBUTION_PATTERNS:
                    m = pat.search(line_stripped)
                    if m:
                        violations.append({
                            'line': line_no,
                            'claim_id': claim_id,
                            'mode': mode,
                            'original': line_stripped[:120],
                            'matched': m.group(),
                            'problem': 'C3 模式下禁止"独立贡献"措辞——路径增量不等于独立因果贡献',
                            'suggestion': '改为"在主方案模型基础上，算法改进带来了X的额外提升"',
                            'severity': 'high',
                        })
                        break

                # 检查 solo solver attribution 是否有 C3 必要前缀
                if claim_type == 'solver_gain':
                    has_prefix = any(
                        p.search(line_stripped) for p in C3_REQUIRED_PREFIX_PATTERNS
                    )
                    # 仅在有算法归因措辞但无前缀时才标记
                    has_solver_attribution = any(
                        p.search(line_stripped) for p in SOLVER_ATTRIBUTION_PATTERNS
                    )
                    if has_solver_attribution and not has_prefix:
                        violations.append({
                            'line': line_no,
                            'claim_id': claim_id,
                            'mode': mode,
                            'original': line_stripped[:120],
                            'matched': '算法归因缺少必要前缀',
                            'problem': 'C3 模式下算法归因须注明"在主方案模型基础上"或"在给定模型条件下"',
                            'suggestion': '在算法归因前加上限定条件',
                            'severity': 'medium',
                        })

    return violations


def scan_solution_scope_violations(
    tex_content: str, solution_basis: str, global_optimum_proven: bool
) -> list[dict]:
    """扫描 .tex 文件中求解范围措辞是否与 solution_basis 一致。

    solution_basis: full_main / baseline_refined / baseline_only
    """
    violations = []
    lines = tex_content.split('\n')

    for i, line in enumerate(lines, 1):
        line_stripped = line.strip()
        if not line_stripped or line_stripped.startswith('%'):
            continue

        for pat, claim_type in SOLUTION_SCOPE_PATTERNS:
            m = pat.search(line_stripped)
            if not m:
                continue

            # baseline_refined —— 不允许声称"完整主方案""全局搜索"等
            if solution_basis == 'baseline_refined' and claim_type in (
                'full_main_claim', 'global_search_claim',
                'global_joint_opt_claim', 'main_global_opt_claim',
            ):
                violations.append({
                    'line': i,
                    'claim_id': 'N/A',
                    'mode': solution_basis,
                    'original': line_stripped[:120],
                    'matched': m.group(),
                    'problem': (
                        f'最终采用方案为"基线局部精修方案"，'
                        f'正文不能使用"{m.group()}"措辞'
                    ),
                    'suggestion': '改为"在基线方案基础上得到的局部改良解"',
                    'severity': 'high',
                })

            # baseline_only —— 不允许任何主方案措辞
            if solution_basis == 'baseline_only' and claim_type in (
                'full_main_claim', 'global_search_claim',
                'main_global_opt_claim', 'main_significantly_better',
            ):
                violations.append({
                    'line': i,
                    'claim_id': 'N/A',
                    'mode': solution_basis,
                    'original': line_stripped[:120],
                    'matched': m.group(),
                    'problem': (
                        f'最终采用方案为"基线方案"，正文不能使用"{m.group()}"措辞'
                    ),
                    'suggestion': '删除此句或改写为基线方案相关表述',
                    'severity': 'high',
                })

            # global_optimum_proven=false —— 不允许"全局最优"措辞
            if not global_optimum_proven and claim_type == 'main_global_opt_claim':
                violations.append({
                    'line': i,
                    'claim_id': 'N/A',
                    'mode': solution_basis,
                    'original': line_stripped[:120],
                    'matched': m.group(),
                    'problem': '未证明全局最优时不能使用"全局最优"措辞',
                    'suggestion': '改为"多次独立运行所得最优可行解"',
                    'severity': 'high',
                })

    return violations


def scan_tex_files(
    sections_dir: str,
    claim_map: dict,
    solution_basis: str = 'full_main',
    global_optimum_proven: bool = False,
) -> tuple[list[dict], list[dict]]:
    """扫描所有 .tex 章节文件。返回 (归因违规, 求解范围违规)。"""
    attribution_violations: list[dict] = []
    scope_violations: list[dict] = []
    tex_files = sorted(Path(sections_dir).glob('*.tex'))

    if not tex_files:
        print(f"WARNING: No .tex files found in {sections_dir}")
        return attribution_violations, scope_violations

    for tex_file in tex_files:
        with open(tex_file, 'r', encoding='utf-8') as f:
            content = f.read()

        a_violations = scan_attribution_violations(content, claim_map)
        for v in a_violations:
            v['file'] = str(tex_file.relative_to(Path(sections_dir).parent))
        attribution_violations.extend(a_violations)

        s_violations = scan_solution_scope_violations(
            content, solution_basis, global_optimum_proven
        )
        for v in s_violations:
            v['file'] = str(tex_file.relative_to(Path(sections_dir).parent))
        scope_violations.extend(s_violations)

    return attribution_violations, scope_violations


def format_human_report(violations: list[dict]) -> str:
    """生成人类可读的报告。"""
    if not violations:
        return "归因一致性检查通过。未发现过度声明违规。\n"

    lines = [f"归因一致性检查发现 {len(violations)} 项违规：\n"]

    high_items = [v for v in violations if v['severity'] == 'high']
    medium_items = [v for v in violations if v['severity'] == 'medium']

    if high_items:
        lines.append(f"### ⚠️ 高严重度 ({len(high_items)} 项)")
        for i, v in enumerate(high_items, 1):
            lines.append(f"\n**{i}.** `{v['file']}` 行 {v['line']}")
            lines.append(f"  - 模式: {v['mode']} | claim: {v['claim_id']}")
            lines.append(f"  - 原文: {v['original']}")
            lines.append(f"  - 匹配: {v['matched']}")
            lines.append(f"  - 问题: {v['problem']}")
            lines.append(f"  - 建议: {v['suggestion']}")

    if medium_items:
        lines.append(f"\n### ⚠️ 中严重度 ({len(medium_items)} 项)")
        for i, v in enumerate(medium_items, 1):
            lines.append(f"\n**{i}.** `{v['file']}` 行 {v['line']}")
            lines.append(f"  - 模式: {v['mode']} | claim: {v['claim_id']}")
            lines.append(f"  - 原文: {v['original']}")
            lines.append(f"  - 建议: {v['suggestion']}")

    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description='归因一致性检查')
    parser.add_argument('project_root', help='比赛项目根目录路径')
    parser.add_argument('--report-json', action='store_true',
                        help='输出 JSON 格式，供 06 验收消费')
    args = parser.parse_args()

    project_root = args.project_root

    # 加载 paper_plan.json
    plan = load_paper_plan(project_root)
    claim_map = build_claim_map(plan)

    # --- v1.1: 读取求解范围字段 ---
    meta = plan.get('metadata', {})
    solution_basis = meta.get('solution_basis', 'full_main')
    global_optimum_proven = meta.get('global_optimum_proven', False)

    if not claim_map:
        print("WARNING: paper_plan.json 中未找到 claims，跳过归因检查")
        if args.report_json:
            print(json.dumps({'status': 'skipped', 'reason': 'no claims found',
                              'violations': [], 'total': 0, 'high': 0}))
        sys.exit(0)

    # 扫描 .tex 文件
    sections_dir = Path(project_root) / 'write' / 'sections'
    violations, scope_violations = scan_tex_files(
        str(sections_dir), claim_map, solution_basis, global_optimum_proven
    )

    # 去重 (同文件同行号同模式只保留一条)
    seen = set()
    unique_violations = []
    for v in violations + scope_violations:
        key = (v['file'], v['line'], v['mode'], v.get('matched', ''))
        if key not in seen:
            seen.add(key)
            unique_violations.append(v)

    high_count = sum(1 for v in unique_violations if v['severity'] == 'high')

    if args.report_json:
        result = {
            'status': 'pass' if not unique_violations else 'fail',
            'violations': unique_violations,
            'total': len(unique_violations),
            'high': high_count,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_human_report(unique_violations))

    # 有 high severity 违规时返回非零退出码
    sys.exit(1 if high_count > 0 else 0)


if __name__ == '__main__':
    main()
