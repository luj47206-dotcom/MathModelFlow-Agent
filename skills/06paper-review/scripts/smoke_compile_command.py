#!/usr/bin/env python3
"""Smoke-test the 06 paper-review compile block (P1-6).

Guards against regression to a hardcoded `xelatex ... main.tex` last pass that
would silently compile the pre-polish file in post-polish mode. Verifies, by
statically reading `06paper-review/SKILL.md`:

  - the post-polish mode sets `TEXFILE=main_polished.tex`;
  - every `xelatex -interaction=nonstopmode` invocation passes `"$TEXFILE"`
    (no bare `main.tex` / `main_polished.tex` hardcoded argument anywhere);
  - the bibliography pass uses `bibtex "${TEXFILE%.tex}"` (mode-agnostic);
  - the compile sequence is multi-pass (>= 2 xelatex invocations) so cross-refs
    and citations resolve in both modes.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"

XELATEX = re.compile(r"xelatex\s+-interaction=nonstopmode\s+\"?\$TEXFILE\"?")
HARDCODED = re.compile(r"xelatex\s+-interaction=nonstopmode\s+\"?main(?:_polished)?\.tex\"?")
BIBTEX = re.compile(r"bibtex\s+\"\$\{TEXFILE%\.tex\}\"")
TEXFILE_POLISHED = re.compile(r"TEXFILE\s*=\s*main_polished\.tex")
TEXFILE_MAIN = re.compile(r"TEXFILE\s*=\s*main\.tex")


def bash_blocks(text: str) -> list[str]:
    """Extract all fenced bash code blocks."""
    blocks: list[str] = []
    in_block = False
    buf: list[str] = []
    for line in text.splitlines():
        if line.strip().startswith("```"):
            if in_block:
                blocks.append("\n".join(buf))
                buf = []
                in_block = False
            else:
                in_block = True
            continue
        if in_block:
            buf.append(line)
    if in_block:
        blocks.append("\n".join(buf))
    return blocks


def main() -> int:
    text = SKILL.read_text(encoding="utf-8")

    blocks = [b for b in bash_blocks(text) if "TEXFILE" in b and "xelatex" in b]
    if not blocks:
        print("FAIL: no compile block found in 06 SKILL.md")
        return 1
    compile_block = blocks[0]

    # 1) both mode targets are declared
    if not TEXFILE_POLISHED.search(compile_block):
        print("FAIL: post-polish target `TEXFILE=main_polished.tex` missing")
        return 1
    if not TEXFILE_MAIN.search(compile_block):
        print("FAIL: pre-polish target `TEXFILE=main.tex` missing")
        return 1

    # 2) every xelatex call uses "$TEXFILE"
    all_xelatex = re.findall(r"^\s*xelatex\s.*$", compile_block, flags=re.M)
    if not all_xelatex:
        print("FAIL: no xelatex invocations found")
        return 1
    for line in all_xelatex:
        if HARDCODED.search(line):
            print(f"FAIL: hardcoded compile target: {line.strip()}")
            return 1
        if not XELATEX.search(line):
            print(f"FAIL: xelatex not driven by $TEXFILE: {line.strip()}")
            return 1

    # 3) bibliography pass is mode-agnostic
    if not BIBTEX.search(compile_block):
        print("FAIL: expected `bibtex \"${TEXFILE%.tex}\"` in compile block")
        return 1

    # 4) multi-pass (>= 2 passes) for both modes
    passes = len(all_xelatex)
    if passes < 2:
        print(f"FAIL: only {passes} xelatex pass(es); need multi-pass for refs")
        return 1

    # 5) the prose above the block drives TEXFILE by mode (post-polish note present)
    if "main_polished.tex" not in text.split("Step 2")[1].split("Step 3")[0]:
        print("FAIL: post-polish compile mode not described in Step 2 prose")
        return 1

    print(f"COMPILE_COMMAND_SMOKE_PASS: {passes} passes, all driven by $TEXFILE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
