#!/usr/bin/env python3
"""校验 tool_evolution 度量库脏数据（Phase 3 写库前置）。

用法::

    python3 scripts/check_tool_evolution_dirty.py
    python3 scripts/check_tool_evolution_dirty.py --db ~/.aiplat/tool_metrics.db
    python3 scripts/check_tool_evolution_dirty.py --ci   # 脏且未 ACK → exit 1

环境：
  AIPLAT_TOOL_EVOLUTION_DIRTY_ACK=1  — 人工确认后放行（仍打印 findings）
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "aiPlat-core"
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))

from core.harness.optimization.tool_evolution_dirty import (  # noqa: E402
    audit_tool_evolution_dirtiness,
)


def main() -> int:
    """CLI 入口。

    Returns:
        0 干净或已 ACK；``--ci`` 且脏未 ACK 时为 1。
    """
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--db",
        default="~/.aiplat/tool_metrics.db",
        help="tool_metrics SQLite 路径",
    )
    p.add_argument(
        "--ci",
        action="store_true",
        help="脏且未 ACK 时非零退出",
    )
    p.add_argument(
        "--json",
        action="store_true",
        help="打印 JSON 报告",
    )
    args = p.parse_args()
    report = audit_tool_evolution_dirtiness(args.db, honor_ack=True)
    if args.json:
        print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
    else:
        status = "CLEAN" if report.clean else "DIRTY"
        print(f"tool_evolution dirty gate: {status} db={report.db_path}")
        print(
            f"  legacy_metrics_without_events={report.legacy_metrics_without_events} "
            f"call_events={report.call_events} ack={report.ack}"
        )
        for f in report.findings[:20]:
            print(f"  - {f}")
        if len(report.findings) > 20:
            print(f"  … +{len(report.findings) - 20} more")
    if args.ci and not report.clean:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
