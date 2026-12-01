#!/usr/bin/env python3
"""F1 / Q3 余量计量：harness 顶层包 vs allowlist / migration_candidates。

用法::

  python3 scripts/check_f1_harness_residual.py
  python3 scripts/check_f1_harness_residual.py --json

退出码：0 恒为成功（计量）；``--fail-on-unlisted`` 时未登记包 → 1。
不宣称 Q3 达标；仅支撑 keep-observe / 季检证据。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
YAML_PATH = ROOT / "docs/architecture/plans/harness-f1-allowlist.yaml"
HARNESS = ROOT / "aiPlat-core/core/harness"


def _load_yaml(path: Path) -> Dict[str, Any]:
    try:
        import yaml  # type: ignore
    except ImportError:
        # 最小解析：仅本文件结构（无嵌套列表多行复杂值时够用）
        text = path.read_text(encoding="utf-8")
        data: Dict[str, Any] = {"allowlist_packages": [], "migration_candidates": []}
        section = None
        cur: Dict[str, str] | None = None
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].rstrip()
            if not line.strip():
                continue
            if line.startswith("q3_season_start:"):
                data["q3_season_start"] = line.split(":", 1)[1].strip().strip('"')
            elif line.startswith("season_days:"):
                data["season_days"] = int(line.split(":", 1)[1].strip())
            elif line.startswith("allowlist_packages:"):
                section = "allowlist"
            elif line.startswith("migration_candidates:"):
                section = "migration"
                cur = None
            elif section == "allowlist" and line.strip().startswith("- "):
                data["allowlist_packages"].append(line.strip()[2:].strip())
            elif section == "migration" and line.strip().startswith("- path:"):
                cur = {"path": line.split(":", 1)[1].strip().strip('"')}
                data["migration_candidates"].append(cur)
            elif section == "migration" and cur is not None and "disposition:" in line:
                cur["disposition"] = line.split(":", 1)[1].strip().split()[0]
        return data
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _top_level_packages(harness: Path) -> List[str]:
    """顶层目录（含无 __init__ 的残留包目录，便于计量 keep-observe）。"""
    out: List[str] = []
    if not harness.is_dir():
        return out
    skip = {"__pycache__", "tests", "testdata"}
    for p in sorted(harness.iterdir()):
        if p.name.startswith(".") or p.name in skip:
            continue
        if p.is_dir():
            out.append(p.name)
    return out


def measure(data: Dict[str, Any], packages: List[str]) -> Dict[str, Any]:
    """按 F1 yaml 分类顶层包并计算 allowlist_out_hits。

    Args:
        data: 已解析的 harness-f1-allowlist.yaml。
        packages: harness 顶层目录名列表。

    Returns:
        含 counts / keep_observe / unlisted_hits / season_day 的报告字典。
    """
    allow = set(data.get("allowlist_packages") or [])
    # allowlist 含 infrastructure/gates 等形式；顶层只比第一段
    allow_top = {a.split("/")[0] for a in allow}
    mig = {
        str(m.get("path")): str(m.get("disposition") or "")
        for m in (data.get("migration_candidates") or [])
        if isinstance(m, dict) and m.get("path") and "/" not in str(m.get("path"))
    }
    keep: List[str] = []
    done: List[str] = []
    listed_other: List[str] = []
    unlisted: List[str] = []
    allowlisted: List[str] = []
    for name in packages:
        if name in allow_top:
            allowlisted.append(name)
            continue
        disp = mig.get(name, "")
        if disp == "keep-observe":
            keep.append(name)
        elif disp.startswith("relocate") or disp == "retire":
            done.append(name)
        elif disp:
            listed_other.append(f"{name}:{disp}")
        else:
            unlisted.append(name)

    start_s = str(data.get("q3_season_start") or "")
    season_days = int(data.get("season_days") or 90)
    season_day = None
    try:
        start = datetime.strptime(start_s, "%Y-%m-%d").date()
        season_day = (date.today() - start).days
    except ValueError:
        season_day = None

    return {
        "q3_season_start": start_s,
        "season_days": season_days,
        "season_day": season_day,
        "counts": {
            "top_level_packages": len(packages),
            "allowlisted": len(allowlisted),
            "keep_observe": len(keep),
            "relocate_or_retire": len(done),
            "listed_other": len(listed_other),
            "unlisted_hits": len(unlisted),
        },
        "keep_observe": keep,
        "relocate_or_retire": done,
        "listed_other": listed_other,
        "unlisted_hits": unlisted,
        "allowlisted": allowlisted,
        # Q3「allowlist 外命中」工作定义：keep-observe + unlisted（未迁完/未登记）
        "allowlist_out_hits": len(keep) + len(unlisted),
    }


def main(argv: List[str] | None = None) -> int:
    """CLI 入口：打印余量或 JSON；可选对 unlisted 失败。

    Args:
        argv: 可选参数列表；默认读 sys.argv。

    Returns:
        进程退出码（0 成功；``--fail-on-unlisted`` 且有未登记包时为 1）。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    ap.add_argument(
        "--fail-on-unlisted",
        action="store_true",
        help="未登记顶层包时退出 1（默认只计量）",
    )
    args = ap.parse_args(argv)
    data = _load_yaml(YAML_PATH)
    packages = _top_level_packages(HARNESS)
    report = measure(data, packages)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        c = report["counts"]
        print(
            f"F1 residual: season_day={report['season_day']} "
            f"allowlist_out_hits={report['allowlist_out_hits']} "
            f"(keep_observe={c['keep_observe']} unlisted={c['unlisted_hits']})"
        )
        if report["keep_observe"]:
            print("  keep-observe:", ", ".join(report["keep_observe"]))
        if report["unlisted_hits"]:
            print("  UNLISTED:", ", ".join(report["unlisted_hits"]))
    if args.fail_on_unlisted and report["unlisted_hits"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
