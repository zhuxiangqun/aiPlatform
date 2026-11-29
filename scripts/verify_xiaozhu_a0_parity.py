#!/usr/bin/env python3
"""A0 金标口令 → command_id 对照（退出标准字段集由单测覆盖回执）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "aiPlat-core"
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))

GOLDEN = [
    ("扫描领域进化", "evo.domain_scan"),
    ("扫描领域进化。", "evo.domain_scan"),
    ("准备试点提案", "evo.pilot_ensure"),
    ("申请绑定", "evo.purpose_bind_propose"),
    ("申请人格基因", "evo.persona_genome_propose"),
    ("批准第1条", "evo.approve_by_index"),
    ("拒绝第1条", "evo.approve_by_index"),
    ("进化得怎么样了", "evo.status_query"),
]


def main() -> int:
    """对照金标口令是否解析到预期 command_id，有 miss 返回 1。"""
    from core.harness.digital_human.consultant_command_dispatch import (
        load_commands,
        resolve_command_id,
    )

    load_commands(force=True)
    failed = 0
    for text, expect in GOLDEN:
        got = resolve_command_id(text)
        ok = got == expect
        print(f"{'OK' if ok else 'MISS'} {text!r} -> {got} (expect {expect})")
        if not ok:
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
