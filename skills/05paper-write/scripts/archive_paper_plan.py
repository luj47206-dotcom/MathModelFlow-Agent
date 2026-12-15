#!/usr/bin/env python3
"""Archive a frozen baseline or outcome paper plan without overwriting prior evidence.

Usage:
  python archive_paper_plan.py <project-root> <paper_plan.json>
  (unified arg order with validate and render scripts)
"""
from __future__ import annotations
import json, shutil, sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        print('Usage: archive_paper_plan.py <project-root> <paper_plan.json>')
        return 2

    root = Path(sys.argv[1]).resolve()
    source = Path(sys.argv[2]).resolve()
    write_dir = root / 'write'

    if not source.exists():
        print(f'ERROR: {source} not found')
        return 1

    mode = json.loads(source.read_text(encoding='utf-8'))['metadata']['mode']
    target = write_dir / 'history' / mode / 'paper_plan.json'
    target.parent.mkdir(parents=True, exist_ok=True)

    if target.exists() and target.read_bytes() != source.read_bytes():
        print(
            f'ERROR: frozen {mode} plan differs; retain it and resolve the revision explicitly.'
        )
        return 1

    shutil.copyfile(source, target)
    print(f'PAPER_PLAN_ARCHIVE_PASS {target}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
