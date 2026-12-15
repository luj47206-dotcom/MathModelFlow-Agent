#!/usr/bin/env python3
"""校验四端技能 Junction 布局（P1-7）。

对每个消费端（.claude/.codex/.qoder/.workbuddy 的 skills/）逐一校验：
  1. 每个权威 skill 目录在端下都有对应链接（Junction 或符号链接）；
  2. 链接目标解析后 == 权威源 `.agent-skills/<skill>`（大小写不敏感、规范化比较）；
  3. 端下每个 skill 的 `SKILL.md` 与权威源 `SKILL.md` SHA-256 一致
     —— 防止「目标存在但指向错误目录」或「目标被替换为副本」的漂移。

权威源与四端默认取自调用者主目录；可通过 --root 覆盖（发布门禁用）。

退出码：全部通过 = 0；任一缺失/断链/错链/哈希不一致 = 1。
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

AUTHORITATIVE_DIR = ".agent-skills"
ENDS = (".claude", ".codex", ".qoder", ".workbuddy")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def norm(p: Path) -> str:
    """Windows 路径大小写不敏感，统一 casefold + 规范化比较。"""
    return os_path_resolve(p).casefold()


def os_path_resolve(p: Path) -> str:
    # resolve() 在 Windows 上会跟随 Junction/符号链接到真实位置
    return str(p.resolve())


def _mklink_junction(link: Path, target: Path) -> None:
    """在 Windows 上创建目录 Junction（mklink /J），与 New-Item -ItemType Junction 等价。"""
    import subprocess
    r = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"mklink /J 失败: {r.stderr.strip() or r.stdout.strip()}")


def self_test() -> int:
    """在隔离临时目录中验证通过/失败两条路径（不触碰真实四端）。"""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="junc-selftest-") as tmp:
        root = Path(tmp)
        auth = root / ".agent-skills" / "00doctor"
        auth.mkdir(parents=True)
        marker = f"selftest-{len(tmp)}"  # 唯一内容，防与真实源混淆
        (auth / "SKILL.md").write_text(marker, encoding="utf-8")

        # 阶段 1：副本目录（非 Junction）→ 应判"错链"
        copy = root / ".claude" / "skills" / "00doctor"
        copy.mkdir(parents=True)
        (copy / "SKILL.md").write_text(marker, encoding="utf-8")
        if self_run(root) == 0:
            print("FAIL: 非 Junction 的副本目录未被识别为错链")
            return 1

        # 阶段 2：四端全部换成真 Junction → 应通过
        import shutil
        shutil.rmtree(copy)
        for end in ENDS:
            link = root / end / "skills" / "00doctor"
            link.parent.mkdir(parents=True, exist_ok=True)
            _mklink_junction(link, auth)
        if self_run(root) != 0:
            print("FAIL: 全 Junction 布局应通过")
            return 1

        # 阶段 3：删除一个链接 → 应判"缺失链接"
        broken = root / ".workbuddy" / "skills" / "00doctor"
        broken.rmdir()  # junction 空目录可安全删除
        if self_run(root) == 0:
            print("FAIL: 删除链接后未被识别为缺失")
            return 1

    print("JUNCTION_SELFTEST_PASS")
    return 0


def self_run(root: Path) -> int:
    """以指定 root 调用检查逻辑（不经 argparse，吞掉内部输出）。"""
    import io
    old_out = sys.stdout
    try:
        sys.stdout = io.StringIO()
        return _check_root(root)
    finally:
        sys.stdout = old_out


def _check_failures(root: Path, auth_root: Path, skills: list[str]) -> list[str]:
    """对四端逐一校验链接存在性、目标正确性、SKILL.md 哈希一致性，返回失败清单。"""
    failures: list[str] = []
    for end in ENDS:
        end_dir = root / end / "skills"
        if not end_dir.is_dir():
            failures.append(f"{end}/skills 目录不存在: {end_dir}")
            continue
        for skill in skills:
            link = end_dir / skill
            # 1) 链接必须存在（Junction 断链在 Get-Item 上仍可见，但 is_dir() 为 False）
            if not link.exists():
                failures.append(f"缺失链接: {link}")
                continue
            if not link.is_dir():
                failures.append(f"非目录链接: {link}")
                continue
            # 2) 目标解析 == 权威源目录
            if norm(link) != norm(auth_root / skill):
                failures.append(f"错链: {link} 解析到 {os_path_resolve(link)}")
                continue
            # 3) SKILL.md 哈希一致
            if sha256(auth_root / skill / "SKILL.md") != sha256(link / "SKILL.md"):
                failures.append(f"SKILL.md 哈希不一致: {link / 'SKILL.md'}")
                continue
    return failures


def _check_root(root: Path) -> int:
    auth_root = root / AUTHORITATIVE_DIR
    if not auth_root.is_dir():
        print(f"FAIL: 缺少四端安装源 {auth_root}，普通仓库检查无需 --check-junctions")
        return 1
    skills = sorted(
        d.name for d in auth_root.iterdir()
        if d.is_dir() and (d / "SKILL.md").is_file()
    )
    if not skills:
        return 1
    return 0 if not _check_failures(root, auth_root, skills) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home(),
                        help="主目录（默认取调用者主目录）")
    parser.add_argument("--self-test", action="store_true",
                        help="在隔离临时目录验证通过/失败路径后退出")
    args = parser.parse_args()

    if args.self_test:
        return self_test()

    root: Path = args.root
    auth_root = root / AUTHORITATIVE_DIR

    if not auth_root.is_dir():
        print(f"FAIL: 缺少四端安装源 {auth_root}，普通仓库检查无需 --check-junctions")
        return 1
    skills = sorted(
        d.name for d in auth_root.iterdir()
        if d.is_dir() and (d / "SKILL.md").is_file()
    )
    if not skills:
        print(f"FAIL: 权威源 {auth_root} 下未找到任何含 SKILL.md 的 skill 目录")
        return 1

    failures = _check_failures(root, auth_root, skills)
    if failures:
        print(f"✗ Junction 校验失败（{len(failures)} 项）:")
        for f in failures:
            print(f"  - {f}")
        return 1

    checked = len(ENDS) * len(skills)
    print(f"JUNCTION_CHECK_PASS: {len(ENDS)} 端 × {len(skills)} skill 全部一致（{checked} 项）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
