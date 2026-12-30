#!/usr/bin/env python3
"""NORM-RUNTIME-002：``ReActLoop(`` 实例化须落在允许文件清单。

编排入口应走 PipelineEngine；孤立 ``ReActLoop(`` 仅允许登记文件
（定义/facade/已知优化器等）。平行 Agent 框架依赖由 NORM-RUNTIME-001
arch_guard 覆盖，本脚本不重复。

- 未登记文件出现 ``ReActLoop(`` → 默认 WARNING
- ``--strict`` / ``AIPLAT_REACTLOOP_STRICT=1`` → ERROR
- ``--rebuild`` 按当前扫描重写 allowlist（保留 reason）
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / "scripts" / "baselines" / "reactloop_allowlist.yaml"
SCAN_ROOTS = [
    ROOT / "aiPlat-core" / "core",
    ROOT / "aiPlat-platform",
]
_SKIP_PARTS = ("/tests/", "/__pycache__/", "/.venv/")
_REACT_CALL = re.compile(r"\bReActLoop\s*\(")
_CLASS_DEF = re.compile(r"^\s*class\s+ReActLoop\b")


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def scan_file(path: Path) -> List[int]:
    """返回实例化 ReActLoop( 的行号（排除 class 定义行）。

    Args:
        path: 文件路径。
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    lines: List[int] = []
    for i, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if _CLASS_DEF.search(line):
            continue
        if _REACT_CALL.search(line):
            lines.append(i)
    return lines


def collect_sites() -> Dict[str, List[int]]:
    """path → 行号。"""
    sites: Dict[str, List[int]] = {}
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for p in root.rglob("*.py"):
            rel = _rel(p)
            if any(s in f"/{rel}" or s in rel for s in _SKIP_PARTS):
                continue
            if "/tests/" in rel:
                continue
            hits = scan_file(p)
            if hits:
                sites[rel] = hits
    return sites


def load_allowlist() -> Dict[str, Any]:
    """加载 allowlist YAML。"""
    if not ALLOWLIST.is_file():
        return {"version": 1, "files": []}
    data = yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {"version": 1, "files": []}


def allowed_paths(data: Dict[str, Any]) -> Set[str]:
    """允许路径集合。

    Args:
        data: allowlist 根。
    """
    out: Set[str] = set()
    for item in data.get("files") or []:
        if isinstance(item, str):
            out.add(item)
        elif isinstance(item, dict) and item.get("path"):
            out.add(str(item["path"]))
    return out


def rebuild_allowlist(sites: Dict[str, List[int]], prev: Dict[str, Any]) -> str:
    """重建 YAML。

    Args:
        sites: 当前命中。
        prev: 旧 allowlist。
    """
    old_reason: Dict[str, str] = {}
    for item in prev.get("files") or []:
        if isinstance(item, dict) and item.get("path"):
            old_reason[str(item["path"])] = str(item.get("reason") or "")
    lines = [
        "# NORM-RUNTIME-002：允许实例化 ReActLoop( 的生产文件",
        "# reason: definition_facade | pipeline | optimizer | trainer | other",
        "# 新增须论证为何不走 PipelineEngine；LangGraph 仅透明化。",
        "version: 1",
        "updated: '2026-12-30'",
        "files:",
    ]
    for path in sorted(sites.keys()):
        reason = old_reason.get(path) or "other"
        if reason == "other":
            if "_facade.py" in path or path.endswith("interfaces/loop.py"):
                reason = "definition_facade"
            elif "pipeline" in path or "stage_runner" in path:
                reason = "pipeline"
            elif "optimizer" in path or "profile_builder" in path:
                reason = "optimizer"
            elif "rl_trainer" in path or "finetune" in path:
                reason = "trainer"
        lines.append(f"  - path: {path}")
        lines.append(f"    reason: {reason}")
        lines.append(f"    lines: {sites[path]}")
    return "\n".join(lines) + "\n"


def check(*, strict: bool = False, warn_only: bool = False) -> int:
    """对照 allowlist。

    Args:
        strict: 未登记 → ERROR。
        warn_only: 永不 exit 1。
    """
    sites = collect_sites()
    allow = allowed_paths(load_allowlist())
    extras: List[Tuple[str, List[int]]] = []
    for path, lines in sorted(sites.items()):
        tag = "OK" if path in allow else "EXTRA"
        print(f"{tag} {path} lines={lines}")
        if path not in allow:
            extras.append((path, lines))

    if not extras:
        print(f"OK reactloop allowlist (files={len(sites)} extras=0)")
        return 0

    msg = (
        f"ReActLoop( outside allowlist: {len(extras)} file(s) "
        f"{[p for p, _ in extras]}"
    )
    if warn_only:
        print(f"WARNING: {msg}")
        return 0
    if strict:
        print(f"ERROR: {msg}")
        print(
            "ERROR: prefer PipelineEngine; or register in "
            "scripts/baselines/reactloop_allowlist.yaml with reason"
        )
        return 1
    print(f"WARNING: {msg} (set --strict / AIPLAT_REACTLOOP_STRICT=1 to hard-fail)")
    return 0


def main(argv: List[str] | None = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--warn-only", action="store_true")
    ap.add_argument("--rebuild", action="store_true")
    args = ap.parse_args(argv)
    if args.rebuild:
        sites = collect_sites()
        ALLOWLIST.parent.mkdir(parents=True, exist_ok=True)
        ALLOWLIST.write_text(rebuild_allowlist(sites, load_allowlist()), encoding="utf-8")
        print(f"rebuilt {ALLOWLIST} files={len(sites)}")
        return 0
    return check(strict=bool(args.strict), warn_only=bool(args.warn_only))


if __name__ == "__main__":
    sys.exit(main())
