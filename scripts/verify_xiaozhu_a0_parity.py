#!/usr/bin/env python3
"""A0 金标口令 → command_id 对照；通过时写入观察期证据（不宣称可退出）。

退出标准（方案 §3.3）：金标 100% + 负例 + 守卫 + 观察期
（≥3 自然日且覆盖金标全集）∨（≥50 次 dispatch 且覆盖金标全集）。
本脚本只保证金标命中，并累计观察证据；不删委托壳、不切 AGENT_REV=v2。
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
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

# 观察期起点（UTC 日）：双跑合入 PR 日起算；改日须 clause-sync
OBSERVATION_START_UTC = "2026-11-29"


def _observation_path() -> Path:
    try:
        from core.utils.paths import get_aiplat_home

        base = Path(get_aiplat_home())
    except Exception:
        base = Path.home() / ".aiplat"
    return base / "digital_human" / "a0_observation.jsonl"


def _append_observation(*, ok: bool, failed: int, total: int) -> None:
    """金标跑完写一行证据（通过/失败都记，退出时只计 ok=true 且覆盖全集）。"""
    path = _observation_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "ts": time.time(),
        "as_of": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "observation_start_utc": OBSERVATION_START_UTC,
        "ok": ok,
        "failed": failed,
        "total": total,
        "golden_ids": sorted({e for _, e in GOLDEN}),
        "agent_rev": "v1",
        "exit_claimed": False,
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> int:
    """对照金标口令是否解析到预期 command_id，有 miss 返回 1。"""
    from core.harness.digital_human.consultant_command_dispatch import (
        load_commands,
        resolve_command_id,
    )

    from core.harness.digital_human.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    load_commands(force=True)
    failed = 0
    for text, expect in GOLDEN:
        got = resolve_command_id(text)
        hit = got == expect
        print(f"{'OK' if hit else 'MISS'} {text!r} -> {got} (expect {expect})")
        if not hit:
            failed += 1

    # 对照字段集：无 actor 的 status_query 必须 denied + 诚实锁
    denied = dispatch(
        "evo.status_query",
        DispatchContext(tenant_id="parity", actor_id=""),
    )
    for key in (
        "tenant_id",
        "command_id",
        "result_code",
        "e5_claimed",
        "production_model_changed",
        "as_of",
    ):
        if key not in denied:
            print(f"MISS envelope field {key}")
            failed += 1
    if denied.get("result_code") != "denied" or denied.get("e5_claimed") is not False:
        print(
            f"MISS denied envelope result_code={denied.get('result_code')} "
            f"e5={denied.get('e5_claimed')}"
        )
        failed += 1
    else:
        print("OK envelope denied status_query fields")

    ok = failed == 0
    try:
        _append_observation(ok=ok, failed=failed, total=len(GOLDEN))
        print(f"observation_log={_observation_path()} start={OBSERVATION_START_UTC}")
    except Exception as e:
        print(f"WARN: observation log write failed: {e}", file=sys.stderr)
    if ok:
        print(
            "NOTE: A0 exit NOT claimed — keep AIPLAT_XIAOZHU_AGENT_REV=v1 until "
            "observation window + §3.3 checklist."
        )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
