#!/usr/bin/env python3
"""存量团队接线 dry-run / 可选写回（任意团队，无 team_id 特判）。

用法：
  python3 scripts/rewire_team_stages.py              # 默认 dry-run
  python3 scripts/rewire_team_stages.py --apply      # 按 auto_wire 写回 ~/.aiplat/teams.json
  python3 scripts/rewire_team_stages.py --file path  # 指定 teams.json

非目标：不改 AGENT.md；不静默改未 --apply 的盘。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List


def _workspace_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _ensure_path() -> None:
    root = _workspace_root()
    for p in (root / "aiPlat-core", root / "aiPlat-platform", root / "aiPlat-infra"):
        s = str(p)
        if s not in sys.path:
            sys.path.insert(0, s)


def _default_teams_file() -> Path:
    from core.utils.paths import get_aiplat_home

    return Path(get_aiplat_home()) / "teams.json"


def main(argv: List[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 可选参数列表。

    Returns:
        进程退出码。
    """
    parser = argparse.ArgumentParser(description="Rewire team stages (Agent contract ∪ prior outputs)")
    parser.add_argument(
        "--file",
        default="",
        help="teams.json 路径（默认 ~/.aiplat/teams.json）",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="写回变更；默认仅 dry-run 打印 diff",
    )
    args = parser.parse_args(argv)

    _ensure_path()
    from core.api.core_facade import auto_wire_team_stages, diff_team_stage_wiring

    path = Path(args.file).expanduser() if args.file else _default_teams_file()
    if not path.is_file():
        print(f"error: teams file not found: {path}", file=sys.stderr)
        return 2

    raw = json.loads(path.read_text(encoding="utf-8"))
    teams = raw.get("teams") if isinstance(raw, dict) else None
    if not isinstance(teams, list):
        print("error: invalid teams.json (missing teams[])", file=sys.stderr)
        return 2

    changed_teams = 0
    total_diffs = 0
    for team in teams:
        if not isinstance(team, dict):
            continue
        tid = str(team.get("team_id") or "")
        name = str(team.get("name") or "")
        stages = team.get("stages")
        if not isinstance(stages, list):
            continue
        diffs = diff_team_stage_wiring(stages)
        if not diffs:
            continue
        changed_teams += 1
        total_diffs += len(diffs)
        print(f"\n=== {tid or '?'} | {name} | {len(diffs)} stage(s) ===")
        for d in diffs:
            print(
                f"  [{d.get('index')}] {d.get('agent_id')}: "
                f"{d.get('before')} → {d.get('after')}"
            )
        if args.apply:
            team["stages"] = list(auto_wire_team_stages([dict(s) for s in stages if isinstance(s, dict)]))

    if args.apply and changed_teams:
        import time

        out = {
            "teams": teams,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        tmp = str(path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        print(f"\napplied: teams={changed_teams} stage_diffs={total_diffs} file={path}")
    else:
        mode = "dry-run" if not args.apply else "apply(no changes)"
        print(f"\n{mode}: teams_with_diff={changed_teams} stage_diffs={total_diffs} file={path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
