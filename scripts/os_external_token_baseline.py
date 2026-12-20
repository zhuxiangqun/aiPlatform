#!/usr/bin/env python3
"""§F OS external-token 基线回执：N 次全量重建 → 中位数落盘（软目标，非合入硬门）。

用法：
  # 直接喂 N 个 external 合计
  python3 scripts/os_external_token_baseline.py --samples 12000,11500,13000 --label before

  # 从 pipeline state / tokens_json 文件提取（每文件一次 run）
  python3 scripts/os_external_token_baseline.py --from-state r1.json r2.json r3.json -o .aiplat/os_context_budget/baseline.json

  # 对比 before/after
  python3 scripts/os_external_token_baseline.py --compare before.json after.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _ensure_path() -> None:
    root = _repo_root()
    for p in (root / "aiPlat-core", root / "aiPlat-platform", root / "aiPlat-infra"):
        s = str(p)
        if s not in sys.path:
            sys.path.insert(0, s)


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_samples(raw: str) -> List[int]:
    out: List[int] = []
    for part in (raw or "").split(","):
        part = part.strip()
        if not part:
            continue
        out.append(int(part))
    return out


def main(argv=None) -> int:
    """CLI 入口：构造 / 对比 §F external token 软基线回执。

    Args:
        argv: 可选参数列表；默认读 ``sys.argv[1:]``。

    Returns:
        进程退出码（0=成功）。
    """
    ap = argparse.ArgumentParser(description="§F external token baseline receipt (soft)")
    ap.add_argument("--samples", help="comma-separated external token totals for N runs")
    ap.add_argument(
        "--from-state",
        nargs="+",
        metavar="JSON",
        help="pipeline state or {stage_tokens,budget_rollups} JSON files (one per run)",
    )
    ap.add_argument("--label", default="baseline", help="receipt label (before|after|...)")
    ap.add_argument("--team-id", default="default")
    ap.add_argument(
        "-o",
        "--output",
        default="",
        help="write receipt JSON (default: stdout; or .aiplat/os_context_budget/…)",
    )
    ap.add_argument(
        "--compare",
        nargs=2,
        metavar=("BEFORE", "AFTER"),
        help="compare two receipt JSON files",
    )
    args = ap.parse_args(argv)

    _ensure_path()
    from core.harness.assembly.budget_ledger import (
        build_external_baseline_receipt,
        compare_external_baselines,
        external_tokens_from_run_state,
    )

    if args.compare:
        before = _load_json(Path(args.compare[0]))
        after = _load_json(Path(args.compare[1]))
        report = compare_external_baselines(before, after)
        text = json.dumps(report, ensure_ascii=False, indent=2)
        print(text)
        return 0

    samples: List[Any] = []
    if args.samples:
        samples.extend(_parse_samples(args.samples))
    if args.from_state:
        for p in args.from_state:
            path = Path(p)
            data = _load_json(path)
            if not isinstance(data, dict):
                raise SystemExit(f"not an object: {path}")
            # 允许包一层 {state: …} / 直接 state
            state = data.get("state") if isinstance(data.get("state"), dict) else data
            n = external_tokens_from_run_state(state)
            if n <= 0:
                print(
                    f"WARN: {path}: external_tokens=0 "
                    "(need budget_rollups.external or stage_tokens.*.route_external; "
                    "tokens_used alone is invalid for §F)",
                    file=sys.stderr,
                )
            samples.append(
                {
                    "external_tokens": n,
                    "run_id": str(state.get("run_id") or path.stem),
                }
            )

    if not samples:
        ap.error("provide --samples and/or --from-state (or use --compare)")

    receipt: Dict[str, Any] = build_external_baseline_receipt(
        samples,
        label=args.label,
        team_id=args.team_id,
        force_full_rebuild=True,
    )
    text = json.dumps(receipt, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out} baseline_external_tokens={receipt['baseline_external_tokens']} n={receipt['n']}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
