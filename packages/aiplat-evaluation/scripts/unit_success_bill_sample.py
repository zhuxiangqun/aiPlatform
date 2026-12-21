#!/usr/bin/env python3
"""单位成功任务账单样例 CLI（趋势 4 · 步骤 3）。

用法::

    cd packages/aiplat-evaluation
    export AIPLAT_EVAL_LLM_COST_PER_1K=0.002
    PYTHONPATH=. python3 scripts/unit_success_bill_sample.py
    PYTHONPATH=. python3 scripts/unit_success_bill_sample.py --with-tool 0.01 --with-hitl 0.05

未配置正单价时退出码 2（fail-closed，禁止伪装门生效）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.llm.client import assert_cost_pricing_configured  # noqa: E402
from app.scoring.unit_success_bill import (  # noqa: E402
    build_unit_success_bill,
    demo_audits_with_retry,
    demo_success_flags,
)


def main(argv: list[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 可选参数列表。

    Returns:
        0 成功；2 单价未配置。
    """
    p = argparse.ArgumentParser(description="Unit-success bill sample (cost_per_success)")
    p.add_argument(
        "--with-tool",
        type=float,
        action="append",
        default=None,
        help="optional tool cost (repeatable)",
    )
    p.add_argument(
        "--with-hitl",
        type=float,
        action="append",
        default=None,
        help="optional HITL cost (repeatable)",
    )
    p.add_argument(
        "--allow-ungated",
        action="store_true",
        help="skip assert_cost_pricing (demo only; not a gate)",
    )
    args = p.parse_args(argv)

    try:
        if not args.allow_ungated:
            assert_cost_pricing_configured(require_positive_rate=True)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc), "accuracy_claim": False}, ensure_ascii=False))
        return 2

    bill = build_unit_success_bill(
        demo_audits_with_retry(),
        success_flags=demo_success_flags(),
        tool_costs=args.with_tool,
        hitl_costs=args.with_hitl,
        require_gate=not args.allow_ungated,
    )
    # Demo audits use fixed cost_estimate; expected cps LLM-only = 0.1/3
    print(json.dumps({"ok": True, "bill": bill}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
