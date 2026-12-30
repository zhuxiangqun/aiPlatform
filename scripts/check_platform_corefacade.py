#!/usr/bin/env python3
"""NORM-API-001 机械投影：platform 经 CoreFacade，禁直访 harness / 直构引擎。

扫描 ``aiPlat-platform/`` 生产 .py：
- ``from core.harness.`` / ``import core.harness`` → ERROR（注释里的「via CoreFacade」说明除外）
- ``PipelineEngine(`` → ERROR

「是否同一能力」语义仍属 agent_checklist，本脚本不裁决。
已有 arch_guard ``platform_harness_direct_import`` / ``platform_no_direct_engine``；
本脚本提供独立可测入口 + §99i / pre-commit 接线。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
PLATFORM = ROOT / "aiPlat-platform"

_HARNESS_IMPORT = re.compile(
    r"^\s*(?:from\s+core\.harness(?:\.|\s+import)|import\s+core\.harness)\b"
)
_ENGINE_NEW = re.compile(r"\bPipelineEngine\s*\(")
_SKIP_PARTS = ("/tests/", "/__pycache__/", "/.venv/")


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def iter_platform_py() -> List[Path]:
    """枚举 platform 生产 .py。"""
    if not PLATFORM.is_dir():
        return []
    out: List[Path] = []
    for p in PLATFORM.rglob("*.py"):
        rel = _rel(p)
        if any(s in f"/{rel}" or s in rel for s in _SKIP_PARTS):
            continue
        out.append(p)
    return sorted(out)


def scan_file(path: Path) -> List[Tuple[int, str, str]]:
    """返回 (lineno, kind, line) 违规列表。

    Args:
        path: 文件路径。
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    hits: List[Tuple[int, str, str]] = []
    for i, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if _HARNESS_IMPORT.search(line):
            hits.append((i, "harness_import", stripped[:120]))
        if _ENGINE_NEW.search(line):
            hits.append((i, "pipeline_engine", stripped[:120]))
    return hits


def check(*, warn_only: bool = False) -> int:
    """执行 CoreFacade 机械门。

    Args:
        warn_only: 仅 WARNING、永不 exit 1。
    """
    errors: List[str] = []
    for p in iter_platform_py():
        for ln, kind, snippet in scan_file(p):
            errors.append(f"{_rel(p)}:{ln}: {kind}: {snippet}")

    if not errors:
        print("OK platform→CoreFacade mechanical gate (0 violations)")
        return 0

    for e in errors:
        print(f"VIOLATION {e}")
    msg = (
        f"platform CoreFacade gate: {len(errors)} violation(s) "
        "(use core.api.core_facade; do not import core.harness or new PipelineEngine)"
    )
    if warn_only:
        print(f"WARNING: {msg}")
        return 0
    print(f"ERROR: {msg}")
    return 1


def main(argv: List[str] | None = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--warn-only",
        action="store_true",
        help="永不 exit 1（仅打印）",
    )
    args = ap.parse_args(argv)
    return check(warn_only=bool(args.warn_only))


if __name__ == "__main__":
    sys.exit(main())
