#!/usr/bin/env python3
"""Compile-time lint for longtable environments in LaTeX section files.

Detects the systematic double-\bottomrule bug and other longtable pattern
violations BEFORE XeLaTeX compilation.

Usage:
  python lint_longtable.py <sections-dir>
"""

from __future__ import annotations
import re, sys
from pathlib import Path

# Patterns
END_FOOT = re.compile(r'\\endfoot')
END_LONGTABLE = re.compile(r'\\end\{longtable\}')
BOTTOMRULE = re.compile(r'\\bottomrule')
END_FIRSTHEAD = re.compile(r'\\endfirsthead')
END_HEAD = re.compile(r'\\endhead')


def lint_file(filepath: Path) -> list[dict]:
    """Lint a single .tex file for longtable violations."""
    violations = []
    content = filepath.read_text(encoding='utf-8')
    lines = content.split('\n')

    # Find all longtable blocks
    in_longtable = False
    in_endfoot = False
    longtable_start = 0
    endfoot_line = 0

    for i, line in enumerate(lines, 1):
        if r'\begin{longtable}' in line:
            in_longtable = True
            longtable_start = i
            in_endfoot = False
            continue

        if not in_longtable:
            continue

        if r'\end{longtable}' in line:
            # Check: if \endfoot was seen and there's a \bottomrule
            # between \endfoot and \end{longtable}, it's a double rule
            if in_endfoot:
                for j in range(endfoot_line, i):
                    if BOTTOMRULE.search(lines[j - 1]):  # lines is 0-indexed
                        violations.append({
                            'line': j,
                            'file': str(filepath),
                            'severity': 'ERROR',
                            'problem': 'double \bottomrule: \endfoot already provides \bottomrule, '
                                       'extra \bottomrule before \end{longtable} creates double line',
                            'fix': 'remove the \bottomrule before \end{longtable}',
                        })
            in_longtable = False
            in_endfoot = False
            continue

        if END_FOOT.search(line):
            endfoot_line = i
            in_endfoot = True
            continue

        # Check: \bottomrule inside \endfirsthead or \endhead
        if END_FIRSTHEAD.search(line) or END_HEAD.search(line):
            # Look backward from this line to find if \bottomrule appears in the header
            for j in range(i - 1, longtable_start, -1):
                if BOTTOMRULE.search(lines[j - 1]):
                    violations.append({
                        'line': j,
                        'file': str(filepath),
                        'severity': 'ERROR',
                        'problem': '\bottomrule found inside table header (\endfirsthead/\endhead block)',
                        'fix': 'move \bottomrule to \endfoot block instead',
                    })
                    break

    return violations


def main() -> int:
    if len(sys.argv) != 2:
        print('Usage: lint_longtable.py <sections-dir>')
        return 2

    sections_dir = Path(sys.argv[1])
    if not sections_dir.is_dir():
        print(f'ERROR: {sections_dir} is not a directory')
        return 2

    tex_files = sorted(sections_dir.glob('*.tex'))
    if not tex_files:
        print(f'WARNING: No .tex files found in {sections_dir}')
        return 0

    all_violations = []
    for tex_file in tex_files:
        violations = lint_file(tex_file)
        for v in violations:
            v['file'] = str(tex_file.name)  # use short name for readability
        all_violations.extend(violations)

    if all_violations:
        print(f'LONGTABLE_LINT_FAIL: {len(all_violations)} violation(s) found:\n')
        for v in all_violations:
            print(f'  [{v["severity"]}] {v["file"]}:{v["line"]}')
            print(f'         {v["problem"]}')
            print(f'         Fix: {v["fix"]}\n')
        return 1

    print(f'LONGTABLE_LINT_PASS: {len(tex_files)} file(s) checked, 0 violations')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
