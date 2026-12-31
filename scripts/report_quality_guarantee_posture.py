#!/usr/bin/env python3
"""质量保证姿态报表（Phase A2 / H）。

输出 G1–G5 相关可度量字段；``enforce=guard`` 占比**仅**统计 class=hard_invariant。
G3 分模式：有第二 write collaborator 才可能 ``g3_guaranteed``。
Phase H：``ci_gate_duration_seconds`` 读 ``AIPLAT_CI_GATE_DURATION_SECONDS``；
预算默认 1200s（``AIPLAT_CI_GATE_BUDGET_SECONDS``）；超预算默认 WARNING。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "scripts" / "norm_index.yaml"
MAP = ROOT / "scripts" / "arch_guard_norm_map.yaml"
GAPS = ROOT / "scripts" / "baselines" / "quality_guarantee_gaps.yaml"
REPLAY = ROOT / "scripts" / "baselines" / "quality_guarantee_replay_prs.yaml"
DEFAULT_BUDGET_S = 1200.0


def _ci_gate_duration_seconds() -> Optional[float]:
    """从环境读取 CI/arch_guard 门禁耗时（秒）。

    Returns:
        秒数；未设置或非法则 None。
    """
    raw = (os.environ.get("AIPLAT_CI_GATE_DURATION_SECONDS") or "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _ci_gate_budget_seconds() -> float:
    """门禁时长预算（秒）。

    Returns:
        预算秒数；默认 1200。
    """
    raw = (os.environ.get("AIPLAT_CI_GATE_BUDGET_SECONDS") or "").strip()
    if not raw:
        return DEFAULT_BUDGET_S
    try:
        return float(raw)
    except ValueError:
        return DEFAULT_BUDGET_S


def _break_glass_active() -> List[Dict[str, Any]]:
    """读取未过期 break-glass 摘要（修正 #5 / posture）。"""
    try:
        from check_break_glass import active_entries
    except ImportError:
        sys.path.insert(0, str(ROOT / "scripts"))
        from check_break_glass import active_entries  # type: ignore
    return active_entries()


def _load(path: Path) -> Any:
    if not path.is_file():
        return None
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _g3_mode() -> Dict[str, Any]:
    """推断独立审查模式（环境可覆盖）。

    Returns:
        g3_mode / g3_guaranteed / solo_self_approved 槽位。

    Notes:
        Phase I：``independent_review_mode``（≥2 write collaborator）即视为
        硬独立审查已启用（``defect_gate_independence`` 自动要求非作者 Approve），
        不再依赖手动 ``AIPLAT_DEFECT_GATE_REQUIRE_NON_AUTHOR_APPROVE=1``。
    """
    forced = (os.environ.get("AIPLAT_G3_MODE") or "").strip()
    if forced in ("independent_review_mode", "solo_maintainer_mode"):
        mode = forced
    else:
        # CI 可注入协作人数；本地默认保守标 solo（不算达标）
        collab = os.environ.get("AIPLAT_WRITE_COLLABORATOR_COUNT")
        try:
            n = int(collab) if collab is not None else 1
        except ValueError:
            n = 1
        mode = "independent_review_mode" if n >= 2 else "solo_maintainer_mode"
    require = os.environ.get("AIPLAT_DEFECT_GATE_REQUIRE_NON_AUTHOR_APPROVE", "").strip() in (
        "1",
        "true",
        "True",
    )
    # independent_review_mode → 自动 hard；env=1 在 collaborator 未知时仍可强制
    guaranteed = mode == "independent_review_mode"
    return {
        "g3_mode": mode,
        "g3_guaranteed": guaranteed,
        "solo_self_approved_slot": mode == "solo_maintainer_mode",
        "non_author_approve_env": require,
        "non_author_approve_auto": mode == "independent_review_mode",
    }


def build_posture() -> Dict[str, Any]:
    """汇总姿态字典。"""
    idx = _load(INDEX) or {}
    norms: List[Dict[str, Any]] = list(idx.get("norms") or [])
    by_enforce = Counter(str(n.get("enforce")) for n in norms)
    by_class = Counter(str(n.get("class")) for n in norms)
    hi = [n for n in norms if n.get("class") == "hard_invariant"]
    hi_guard = [n for n in hi if n.get("enforce") == "guard"]
    hi_ratio = (len(hi_guard) / len(hi)) if hi else 0.0
    no_touch = [n["id"] for n in norms if not n.get("touch_globs")]
    checklist = [n["id"] for n in norms if n.get("enforce") == "agent_checklist"]
    m = (_load(MAP) or {}).get("map") or {}
    legacy = sum(1 for v in m.values() if v == "legacy_unmapped")
    gaps = _load(GAPS) or {}
    replay = _load(REPLAY) or {}
    replay_prs = list(replay.get("prs") or [])
    replay_filled = sum(1 for p in replay_prs if p.get("number"))
    g3 = _g3_mode()
    dur = _ci_gate_duration_seconds()
    budget = _ci_gate_budget_seconds()
    over = dur is not None and dur > budget
    return {
        "schema": "aiplat.quality_guarantee_posture.v1",
        "norms_total": len(norms),
        "enforce_counts": dict(by_enforce),
        "class_counts": dict(by_class),
        "hard_invariant_guard_ratio": round(hi_ratio, 4),
        "hard_invariant_guard_ratio_note": "only class=hard_invariant; process/intent excluded",
        "hard_invariant_total": len(hi),
        "hard_invariant_guard": len(hi_guard),
        "checklist_count": len(checklist),
        "checklist_ids": checklist,
        "touch_globs_missing": no_touch,
        "legacy_unmapped": legacy,
        "arch_guard_map_rules": len(m),
        "gaps_mechanize": [
            {"id": i.get("id"), "mechanize": i.get("mechanize")}
            for i in (gaps.get("items") or [])
        ],
        "replay_filled": f"{replay_filled}/{len(replay_prs)}",
        "replay_incomplete": replay_filled < len(replay_prs),
        "ci_gate_duration_seconds": dur,
        "ci_gate_budget_seconds": budget,
        "ci_gate_over_budget": over,
        "break_glass_active": _break_glass_active(),
        **g3,
    }


def check_budget(*, strict: bool = False) -> int:
    """检查门禁时长是否超预算（Phase H）。

    Args:
        strict: True 时超预算 exit 1；默认 WARNING exit 0。
            亦可 ``AIPLAT_CI_GATE_DURATION_STRICT=1``。
    """
    strict = strict or os.environ.get("AIPLAT_CI_GATE_DURATION_STRICT", "0") == "1"
    posture = build_posture()
    dur = posture.get("ci_gate_duration_seconds")
    budget = posture.get("ci_gate_budget_seconds")
    if dur is None:
        print("OK ci_gate_duration (unset; skip budget)")
        return 0
    if not posture.get("ci_gate_over_budget"):
        print(f"OK ci_gate_duration duration={dur}s budget={budget}s")
        return 0
    prefix = "ERROR" if strict else "WARNING"
    print(
        f"{prefix}: ci_gate_duration {dur}s > budget {budget}s "
        "(optimize arch_guard/CI before STRICT)"
    )
    return 1 if strict else 0


def main(argv: Optional[List[str]] = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="机器可读 JSON")
    ap.add_argument(
        "--check-budget",
        action="store_true",
        help="检查 ci_gate_duration 相对预算（默认 WARNING）",
    )
    ap.add_argument("--strict", action="store_true", help="与 --check-budget 联用硬拦")
    args = ap.parse_args(argv)
    if args.check_budget:
        return check_budget(strict=bool(args.strict))
    posture = build_posture()
    if args.json:
        print(json.dumps(posture, ensure_ascii=False, indent=2))
    else:
        print("=== quality guarantee posture ===")
        for k in (
            "norms_total",
            "hard_invariant_guard_ratio",
            "checklist_count",
            "touch_globs_missing",
            "legacy_unmapped",
            "g3_mode",
            "g3_guaranteed",
            "replay_filled",
            "replay_incomplete",
            "ci_gate_duration_seconds",
            "ci_gate_budget_seconds",
            "ci_gate_over_budget",
        ):
            print(f"{k}: {posture.get(k)}")
        print("enforce_counts:", posture.get("enforce_counts"))
        print("gaps_mechanize:", posture.get("gaps_mechanize"))
    # 无 touch_globs 视为 Phase A 未完成
    if posture.get("touch_globs_missing"):
        print("ERROR: touch_globs still missing", posture["touch_globs_missing"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
