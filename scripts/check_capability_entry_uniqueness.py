#!/usr/bin/env python3
"""NORM-API-001「同一能力入口唯一」机械投影。

扫描生产树中顶层 ``def name(…>≥3 形参``；若两文件同名且参数名重叠 ≥3，
且至少一侧落在 API/apps/builder 入口面，则视为平行入口候选。

排除 CoreFacade / ``facades/``（收敛路径本身）。存量对记入 baseline；
净增默认 STRICT（``AIPLAT_CAP_ENTRY_STRICT=0`` 降 WARNING）。

非目标：不裁决「业务上是否同一能力」的全部语义；只拦同签名平行入口蔓延。
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "scripts" / "baselines" / "capability_entry_parallel_baseline.yaml"
SCAN_ROOTS = [
    ROOT / "aiPlat-core" / "core",
    ROOT / "aiPlat-platform",
]
_SKIP_PARTS = ("/tests/", "/__pycache__/", "/.venv/", "/node_modules/")
_FACADE_MARKERS = ("/core_facade.py", "/facades/")
_ENTRY_MARKERS = ("/api/routers/", "/apps/", "/api/rest/", "/builder/")


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(p).replace("\\", "/")


def _is_skipped(rel: str) -> bool:
    return any(s in f"/{rel}" or s in rel for s in _SKIP_PARTS)


def _is_facade(rel: str) -> bool:
    return any(m in rel for m in _FACADE_MARKERS)


def _is_entry_surface(rel: str) -> bool:
    return any(m in rel for m in _ENTRY_MARKERS)


def collect_defs() -> Dict[str, List[Tuple[str, Tuple[str, ...]]]]:
    """name → [(rel_path, param_names), ...]。

    Returns:
        顶层公开函数（非 ``_`` 前缀）且形参 ≥3 的定义表。
    """
    out: Dict[str, List[Tuple[str, Tuple[str, ...]]]] = {}
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for p in root.rglob("*.py"):
            rel = _rel(p)
            if _is_skipped(rel) or _is_facade(rel):
                continue
            try:
                src = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            for node in tree.body:
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if node.name.startswith("_"):
                    continue
                args = [
                    a.arg
                    for a in node.args.args
                    if a.arg not in ("self", "cls")
                ]
                if len(args) < 3:
                    continue
                out.setdefault(node.name, []).append((rel, tuple(args)))
    return out


def pair_key(name: str, path_a: str, path_b: str) -> str:
    """稳定 pair 键（路径排序）。

    Args:
        name: 函数名。
        path_a: 文件 A。
        path_b: 文件 B。
    """
    a, b = sorted((path_a, path_b))
    return f"{name}|{a}|{b}"


def find_parallel_pairs(
    defs: Optional[Dict[str, List[Tuple[str, Tuple[str, ...]]]]] = None,
) -> List[Dict[str, Any]]:
    """找出同名 + 参数重叠≥3 的平行入口对。

    Args:
        defs: 可选预计算定义表；默认现场扫描。
    """
    table = defs if defs is not None else collect_defs()
    pairs: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    for name, locs in table.items():
        files = {p for p, _ in locs}
        if len(files) < 2:
            continue
        for i in range(len(locs)):
            for j in range(i + 1, len(locs)):
                pa, aa = locs[i]
                pb, ab = locs[j]
                if pa == pb:
                    continue
                overlap = sorted(set(aa) & set(ab))
                if len(overlap) < 3:
                    continue
                if not (_is_entry_surface(pa) or _is_entry_surface(pb)):
                    continue
                key = pair_key(name, pa, pb)
                if key in seen:
                    continue
                seen.add(key)
                pairs.append(
                    {
                        "key": key,
                        "name": name,
                        "overlap": overlap,
                        "path_a": sorted((pa, pb))[0],
                        "path_b": sorted((pa, pb))[1],
                    }
                )
    return sorted(pairs, key=lambda r: r["key"])


def load_baseline() -> Dict[str, Any]:
    """加载平行入口 baseline。"""
    if not BASELINE.is_file():
        return {"version": 1, "pairs": []}
    data = yaml.safe_load(BASELINE.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {"version": 1, "pairs": []}


def baseline_keys(data: Dict[str, Any]) -> Set[str]:
    """baseline 中的 pair key 集合。

    Args:
        data: baseline 字典。
    """
    keys: Set[str] = set()
    for row in data.get("pairs") or []:
        if isinstance(row, str):
            keys.add(row)
        elif isinstance(row, dict) and row.get("key"):
            keys.add(str(row["key"]))
    return keys


def rebuild_baseline() -> str:
    """按当前扫描重建 baseline YAML 文本。"""
    pairs = find_parallel_pairs()
    lines = [
        "# NORM-API-001：同名 def + 参数重叠≥3 的平行入口存量（ratchet）",
        "# 净增 pair 默认 STRICT；收敛后从此文件删除对应 key",
        "version: 1",
        "updated: '2026-12-31'",
        "pairs:",
    ]
    for p in pairs:
        lines.append(f"  - key: {p['key']}")
        lines.append(f"    name: {p['name']}")
        lines.append(f"    overlap: {p['overlap']}")
    return "\n".join(lines) + "\n"


def check(*, strict: bool = True, write_baseline: bool = False) -> int:
    """执行平行入口 ratchet。

    Args:
        strict: True 时净增 exit 1；False 仅 WARNING。
        write_baseline: 重建 baseline 后返回 0。
    """
    if write_baseline:
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(rebuild_baseline(), encoding="utf-8")
        print(f"OK wrote baseline {BASELINE} ({len(find_parallel_pairs())} pairs)")
        return 0

    live = find_parallel_pairs()
    base = baseline_keys(load_baseline())
    live_keys = {p["key"] for p in live}
    new_keys = sorted(live_keys - base)
    stale = sorted(base - live_keys)

    if not new_keys:
        print(
            f"OK capability-entry uniqueness "
            f"(live={len(live_keys)} baseline={len(base)} stale={len(stale)})"
        )
        if stale:
            print(
                f"NOTE: {len(stale)} baseline pair(s) no longer live "
                "(safe to prune with --write-baseline)"
            )
        return 0

    for key in new_keys:
        print(f"NEW_PARALLEL {key}")
    msg = (
        f"capability-entry uniqueness: {len(new_keys)} new parallel pair(s) "
        "(same def name + ≥3 overlapping params on API/apps surface; "
        "converge to one CoreFacade entry or extend baseline after review)"
    )
    if strict:
        print(f"ERROR: {msg}")
        return 1
    print(f"WARNING: {msg}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--strict",
        action="store_true",
        help="净增 exit 1（默认；与 AIPLAT_CAP_ENTRY_STRICT 配合）",
    )
    ap.add_argument(
        "--warn-only",
        action="store_true",
        help="仅 WARNING",
    )
    ap.add_argument(
        "--write-baseline",
        action="store_true",
        help="按当前扫描重建 baseline",
    )
    args = ap.parse_args(argv)
    strict = not bool(args.warn_only)
    if args.strict:
        strict = True
    return check(strict=strict, write_baseline=bool(args.write_baseline))


if __name__ == "__main__":
    sys.exit(main())
