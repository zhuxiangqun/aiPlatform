#!/usr/bin/env python3
"""P0-G §2.4 生产开关探活（部署机只读）。

打印当前进程 env + PolicyGate fail-mode 快照 + 值班板 severity。
不写回设计表「生产实值」列；运维把输出贴进
``docs/architecture/plans/p0g-a3-approval-trust-design.md`` §2.4。

Exit 0 始终（报告向）；``--strict`` 时 severity=block → 1。
``--markdown`` 输出可贴回 §2.4「生产实值」列的表格行（本机实测，不发明）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]

# §2.4 表行顺序（开关 → switches key 或派生字段）
_MARKDOWN_ROWS: Tuple[Tuple[str, str], ...] = (
    ("AIPLAT_RBAC_MODE", "AIPLAT_RBAC_MODE"),
    ("AIPLAT_APPROVAL_REVIEWER", "AIPLAT_APPROVAL_REVIEWER"),
    ("AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS", "AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS"),
    ("AIPLAT_APPROVALS_DISABLED", "AIPLAT_APPROVALS_DISABLED"),
    ("AIPLAT_PROFILE / AIPLAT_ENV", "PROFILE_ENV"),
    ("AIPLAT_POLICY_FAIL_MODE", "AIPLAT_POLICY_FAIL_MODE"),
    ("AIPLAT_POLICY_FAIL_OPEN_UNTIL", "AIPLAT_POLICY_FAIL_OPEN_UNTIL"),
    ("AIPLAT_POLICY_FAIL_CRITICAL_MODE", "AIPLAT_POLICY_FAIL_CRITICAL_MODE"),
    ("AIPLAT_HARNESS_CHANGE_HARD", "AIPLAT_HARNESS_CHANGE_HARD"),
)


def _probe() -> Dict[str, Any]:
    sys.path.insert(0, str(ROOT / "aiPlat-core"))
    try:
        from core.harness.meta.org_harness_metrics import collect_p0g_switch_posture

        return dict(collect_p0g_switch_posture())
    except Exception as e:
        # Fallback: env-only when core import fails on bare host.
        # Still apply prodish + approvals_disabled → block (failure_as_success).
        keys = (
            "AIPLAT_PROFILE",
            "AIPLAT_ENV",
            "AIPLAT_RBAC_MODE",
            "AIPLAT_APPROVAL_REVIEWER",
            "AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS",
            "AIPLAT_APPROVALS_DISABLED",
            "AIPLAT_POLICY_FAIL_MODE",
            "AIPLAT_POLICY_FAIL_OPEN_UNTIL",
            "AIPLAT_POLICY_FAIL_CRITICAL_MODE",
            "AIPLAT_HARNESS_CHANGE_HARD",
        )
        switches = {
            k: ("(unset)" if not (os.getenv(k) or "").strip() else str(os.getenv(k)).strip())
            for k in keys
        }
        profile = (switches.get("AIPLAT_PROFILE") or "").strip().lower()
        env_v = (switches.get("AIPLAT_ENV") or "").strip().lower()
        prodish_vals = ("production", "prod", "staging", "stage", "preprod")
        prodish = profile in prodish_vals or env_v in prodish_vals
        approvals_disabled = switches["AIPLAT_APPROVALS_DISABLED"].lower() in (
            "1",
            "true",
            "yes",
            "on",
        )
        reasons = [f"core_import_failed:{type(e).__name__}"]
        severity = "watch"
        if prodish and approvals_disabled:
            severity = "block"
            reasons.append("approvals_disabled_in_prodish")
        return {
            "status": "degraded",
            "severity": severity,
            "prodish": bool(prodish),
            "profile": profile or env_v or "(unset)",
            "switches": switches,
            "approvals_disabled": approvals_disabled,
            "reasons": reasons,
            "import_error": str(e)[:200],
            "probe_hint": "PYTHONPATH=aiPlat-core python3 scripts/p0g_prod_switch_probe.py",
        }


def format_markdown_table(snap: Dict[str, Any]) -> str:
    """把本机 switches 格式化为可贴回 §2.4「生产实值」列的 markdown 片段。

    Args:
        snap: ``collect_p0g_switch_posture`` / fallback 快照。

    Returns:
        markdown 文本（含表头与实测注脚；值来自本进程 env，非发明生产 HA）。
    """
    switches = snap.get("switches") if isinstance(snap.get("switches"), dict) else {}
    lines: List[str] = [
        "<!-- p0g_prod_switch_probe --markdown; paste「生产实值」cells or replace rows -->",
        f"<!-- probed_at={datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ')} "
        f"severity={snap.get('severity')} profile={snap.get('profile')} "
        f"host=local-process -->",
        "",
        "| 开关 | 生产实值（本机探活） |",
        "|------|----------------------|",
    ]
    for label, key in _MARKDOWN_ROWS:
        if key == "PROFILE_ENV":
            prof = switches.get("AIPLAT_PROFILE", "(unset)")
            env_v = switches.get("AIPLAT_ENV", "(unset)")
            val = f"PROFILE={prof} / ENV={env_v}"
        else:
            val = str(switches.get(key, "(unset)"))
        lines.append(f"| `{label}` | `{val}` |")
    lines.append("")
    lines.append(
        f"_severity={snap.get('severity')} · rbac_mode={snap.get('rbac_mode')} · "
        f"harness_change_hard={snap.get('harness_change_hard')} · "
        f"drift_fail_open={snap.get('drift_fail_open_in_prodish')}_"
    )
    return "\n".join(lines)


def main() -> int:
    """CLI 入口。"""
    ap = argparse.ArgumentParser(description="P0-G production switch probe (read-only)")
    ap.add_argument("--json", action="store_true", help="machine-readable JSON only")
    ap.add_argument(
        "--markdown",
        action="store_true",
        help="print §2.4「生产实值」paste table from this process env",
    )
    ap.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 when severity=block (CI / pre-release)",
    )
    args = ap.parse_args()
    snap = _probe()
    if args.json:
        print(json.dumps(snap, ensure_ascii=False, indent=2, default=str))
    elif args.markdown:
        print(format_markdown_table(snap))
    else:
        print("P0-G switch posture (local process — not claimed production values)")
        print(f"  severity={snap.get('severity')} prodish={snap.get('prodish')} profile={snap.get('profile')}")
        print(f"  rbac_mode={snap.get('rbac_mode')} drift_fail_open={snap.get('drift_fail_open_in_prodish')}")
        print(f"  harness_change_hard={snap.get('harness_change_hard')}")
        reasons = snap.get("reasons") or []
        if reasons:
            print("  reasons:")
            for r in reasons:
                print(f"    - {r}")
        print("  switches:")
        for k, v in (snap.get("switches") or {}).items():
            print(f"    {k}={v!r}")
        fm = snap.get("fail_mode") if isinstance(snap.get("fail_mode"), dict) else {}
        if fm:
            print(
                "  fail_mode:"
                f" expected={fm.get('expected_default')}"
                f" effective_critical={fm.get('effective_critical')}"
                f" ok={fm.get('ok')}"
            )
        print(
            "  next: PYTHONPATH=aiPlat-core python3 scripts/p0g_prod_switch_probe.py "
            "--markdown → paste into §2.4「生产实值」"
        )
    sev = str(snap.get("severity") or "").lower()
    if args.strict and sev == "block":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
