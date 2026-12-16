#!/usr/bin/env python3
"""Weekly / on-demand post-merge repo health scan → duty-board JSONL.

Usage:
  python3 scripts/scan_repo_health.py
  python3 scripts/scan_repo_health.py --no-persist
  python3 scripts/scan_repo_health.py --summary
  python3 scripts/scan_repo_health.py --top 25 --no-persist
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _ensure_path() -> None:
    core = str(ROOT / "aiPlat-core")
    if core not in sys.path:
        sys.path.insert(0, core)


def _print_top(n: int) -> None:
    """打印 god / fanout Top N（偿还清单用）。"""
    from core.harness.meta.repo_health_scan import (
        _DEFAULT_THRESHOLDS,
        _count_loc,
        _iter_py_files,
        default_scan_roots,
        workspace_root,
    )

    ws = workspace_root()
    roots = default_scan_roots(ws)
    g_loc = int(_DEFAULT_THRESHOLDS["repo_health_god_loc"])
    fan_thr = int(_DEFAULT_THRESHOLDS["repo_health_high_fanout_imports"])
    mf = int(_DEFAULT_THRESHOLDS["repo_health_max_files"])
    gods: list[tuple[int, str]] = []
    fans: list[tuple[int, str]] = []
    for path in _iter_py_files(roots, max_files=mf):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        loc = _count_loc(text)
        try:
            rel = str(path.relative_to(ws))
        except ValueError:
            rel = str(path)
        if loc >= g_loc:
            gods.append((loc, rel))
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        imports = sum(
            1 for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
        )
        if imports >= fan_thr:
            fans.append((imports, rel))
    gods.sort(reverse=True)
    fans.sort(reverse=True)
    print(f"god_loc>={g_loc} count={len(gods)} (top {n})")
    for loc, rel in gods[:n]:
        print(f"  {loc:6d}  {rel}")
    print(f"fanout_imports>={fan_thr} count={len(fans)} (top {n})")
    for cnt, rel in fans[:n]:
        print(f"  {cnt:6d}  {rel}")


def main() -> int:
    """CLI：扫描 / 评估 / Top 偿还清单。"""
    ap = argparse.ArgumentParser(description="Scan repo health (post-merge boiling-frog metrics)")
    ap.add_argument("--summary", action="store_true", help="assess existing JSONL only")
    ap.add_argument("--no-persist", action="store_true", help="scan without appending JSONL")
    ap.add_argument("--json", action="store_true", help="print full assess JSON")
    ap.add_argument(
        "--top",
        type=int,
        default=0,
        metavar="N",
        help="print top-N god/fanout paths then exit (use with --no-persist)",
    )
    args = ap.parse_args()

    _ensure_path()

    if args.top and args.top > 0:
        _print_top(int(args.top))
        return 0

    from core.harness.meta.repo_health_scan import (
        append_health_snapshot,
        assess_repo_health,
        list_health_snapshots,
        scan_repo_health,
    )

    persisted = None
    if args.summary:
        result = assess_repo_health()
    else:
        metrics = scan_repo_health()
        if not args.no_persist:
            persisted = append_health_snapshot(metrics)
            result = assess_repo_health()
        else:
            prior = list_health_snapshots(limit=49)
            result = assess_repo_health(snapshots=list(prior) + [metrics])
        result["persisted"] = persisted

    sev = str(result.get("severity") or "unavailable")
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        latest = result.get("latest") or {}
        print(
            f"repo_health={sev} loc={latest.get('py_loc')} "
            f"god={latest.get('god_files')} multi_base={latest.get('multi_base_classes')} "
            f"fanout={latest.get('high_fanout_files')} deps={latest.get('dep_entries')} "
            f"snapshots={result.get('n_snapshots')}"
        )
        for r in (result.get("reasons") or [])[:5]:
            print(f"  · {r}")
        if persisted:
            print(f"  persisted: {persisted}")
    return 2 if sev == "block" else 0


if __name__ == "__main__":
    sys.exit(main())
