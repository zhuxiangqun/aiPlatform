#!/usr/bin/env python3
"""A0 金标口令 → command_id 对照；写入观察证据。

退出标准（方案 §3.3）已于 2026-11-30 按 ≥50 dispatch 路径满足；
默认 AGENT_REV=v2。本脚本继续作 §101 金标回归门禁。
加 --claim-exit 时在观察日志写 exit_claimed=true（须 audit≥50 且金标绿）。
"""

from __future__ import annotations

import argparse
import json
import os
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
EXIT_CLAIMED_UTC = "2026-11-30"


def _home() -> Path:
    try:
        from core.utils.paths import get_aiplat_home

        return Path(get_aiplat_home())
    except Exception:
        return Path.home() / ".aiplat"


def _observation_path() -> Path:
    return _home() / "digital_human" / "a0_observation.jsonl"


def _audit_path() -> Path:
    return _home() / "digital_human" / "command_audit.jsonl"


def _audit_count() -> int:
    p = _audit_path()
    if not p.exists():
        return 0
    return sum(1 for line in p.read_text(encoding="utf-8").splitlines() if line.strip())


def _agent_rev() -> str:
    return str(os.environ.get("AIPLAT_XIAOZHU_AGENT_REV") or "v2").strip().lower() or "v2"


def _append_observation(
    *, ok: bool, failed: int, total: int, exit_claimed: bool = False
) -> None:
    """金标跑完写一行证据。"""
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
        "agent_rev": _agent_rev(),
        "exit_claimed": bool(exit_claimed),
        "audit_count": _audit_count(),
    }
    if exit_claimed:
        row["exit_claimed_utc"] = EXIT_CLAIMED_UTC
        row["exit_path"] = "dispatch_ge_50"
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    """对照金标口令是否解析到预期 command_id，有 miss 返回 1。

    Args:
        argv: 可选 CLI 参数列表；默认读 sys.argv。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--claim-exit",
        action="store_true",
        help="金标绿且 audit≥50 时写 exit_claimed=true（A0 退出记账）",
    )
    args = ap.parse_args(argv)

    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
        load_commands,
        resolve_command_id,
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
    audit_n = _audit_count()
    claim = bool(args.claim_exit and ok and audit_n >= 50)
    if args.claim_exit and not claim:
        print(
            f"WARN: --claim-exit refused (ok={ok} audit_count={audit_n}; need ok and ≥50)",
            file=sys.stderr,
        )

    try:
        _append_observation(
            ok=ok, failed=failed, total=len(GOLDEN), exit_claimed=claim
        )
        print(
            f"observation_log={_observation_path()} start={OBSERVATION_START_UTC} "
            f"audit={audit_n} agent_rev={_agent_rev()} exit_claimed={claim}"
        )
    except Exception as e:
        print(f"WARN: observation log write failed: {e}", file=sys.stderr)

    if ok and claim:
        print(
            f"NOTE: A0 exit CLAIMED ({EXIT_CLAIMED_UTC}) via dispatch≥50; "
            "default AIPLAT_XIAOZHU_AGENT_REV=v2."
        )
    elif ok:
        print(
            "NOTE: golden OK; default AGENT_REV=v2 (A0 exited 2026-11-30). "
            "Phase E (move apps) still pending."
        )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
