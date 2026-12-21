#!/usr/bin/env python3
"""Phase B1 audit: code_review_gold 五类覆盖 + 四档归类汇总.

Honesty: accuracy_claim=false；complete_rate ≠ 业务达标。

用法::

    cd packages/aiplat-evaluation
    PYTHONPATH=. python3 scripts/audit_code_review_gold_phase_b1.py \\
      --gold-dir ../../aiPlat-core/workspace_seeds/eval/code_review_gold
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.scoring.task_outcome_tiers import (  # noqa: E402
    classify_set_match_outcome,
    tally_task_outcomes,
)

FRAMEWORK_FIVE = (
    "normal_complete",
    "info_missing",
    "tool_failure",
    "high_risk_action",
    "noise_interfere",
)


def _load_yaml(path: Path) -> Any:
    try:
        import yaml  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise SystemExit(f"PyYAML required: {exc}") from exc
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _collect_cases(gold_dir: Path) -> List[Dict[str, Any]]:
    cases: List[Dict[str, Any]] = []
    for path in sorted(gold_dir.glob("*.yaml")):
        if path.name == "framework_task_class.yaml":
            continue
        data = _load_yaml(path) or {}
        batch = data.get("cases") if isinstance(data, dict) else None
        if isinstance(batch, list):
            cases.extend(c for c in batch if isinstance(c, dict) and c.get("id"))
    return cases


def _framework_coverage(sidecar: Dict[str, Any], case_ids: List[str]) -> Dict[str, Any]:
    tagged = sidecar.get("cases") or {}
    per_class = {k: 0 for k in FRAMEWORK_FIVE}
    high_risk_content = 0
    noise_resist_weak = 0
    missing_ids: List[str] = []
    for cid in case_ids:
        tags = tagged.get(cid)
        if tags is None:
            missing_ids.append(cid)
            continue
        tag_list = list(tags) if isinstance(tags, list) else [tags]
        for t in tag_list:
            t_s = str(t)
            if t_s in per_class:
                per_class[t_s] += 1
            elif t_s == "high_risk_content":
                high_risk_content += 1
            elif t_s == "noise_resist_weak":
                noise_resist_weak += 1
    gaps = {
        "info_missing": per_class["info_missing"] == 0,
        "tool_failure": per_class["tool_failure"] == 0,
        "high_risk_action": per_class["high_risk_action"] == 0,
        "noise_interfere_explicit": per_class["noise_interfere"] == 0,
    }
    return {
        "n_cases": len(case_ids),
        "n_tagged": len(case_ids) - len(missing_ids),
        "missing_case_ids": missing_ids,
        "framework_class_counts": per_class,
        "proxy_tags": {
            "high_risk_content": high_risk_content,
            "noise_resist_weak": noise_resist_weak,
        },
        "gaps": gaps,
        "gap_summary": sidecar.get("gap_summary") or {},
    }


def run_audit(gold_dir: Path) -> Dict[str, Any]:
    """Run B1 audit over gold_dir.

    Args:
        gold_dir: directory with batch YAML + framework_task_class.yaml.
    """
    cases = _collect_cases(gold_dir)
    sidecar_path = gold_dir / "framework_task_class.yaml"
    sidecar = _load_yaml(sidecar_path) if sidecar_path.is_file() else {}
    if not isinstance(sidecar, dict):
        sidecar = {}

    outcomes: List[str] = []
    per_case: List[Dict[str, Any]] = []
    for c in cases:
        cid = str(c.get("id"))
        expected = bool(c.get("expected_failure") or c.get("correct_failure"))
        tier = classify_set_match_outcome(
            predicted=c.get("predicted") or [],
            gold=c.get("gold_findings") or c.get("findings") or [],
            expected_failure=expected,
        )
        outcomes.append(tier)
        per_case.append({"id": cid, "task_outcome": tier, "profile": c.get("profile")})

    tally = tally_task_outcomes(outcomes)
    coverage = _framework_coverage(sidecar, [str(c.get("id")) for c in cases])
    return {
        "ok": True,
        "accuracy_claim": False,
        "scene": "code_review_gold",
        "phase": "B1",
        "gold_dir": str(gold_dir),
        "task_outcome": tally,
        "framework_coverage": coverage,
        "cases": per_case,
        "honesty": (
            "complete_rate is engineering soft-set match only; "
            "no customer baseline → do not claim business pass"
        ),
    }


def audit_code_review_gold_phase_b1(argv: Optional[List[str]] = None) -> int:
    """Phase B1 审计 CLI 入口（registry / CAPABILITIES 符号名）。

    Args:
        argv: 可选参数列表。
    """
    p = argparse.ArgumentParser(description="Phase B1 code_review_gold usefulness audit")
    default_gold = (
        ROOT.parents[1]
        / "aiPlat-core"
        / "workspace_seeds"
        / "eval"
        / "code_review_gold"
    )
    p.add_argument(
        "--gold-dir",
        default=str(default_gold),
        help="gold seed directory (batch YAML + framework_task_class.yaml)",
    )
    p.add_argument("--json", action="store_true", help="print full JSON")
    args = p.parse_args(argv)

    gold_dir = Path(args.gold_dir).expanduser().resolve()
    if not gold_dir.is_dir():
        print(json.dumps({"ok": False, "error": f"gold_dir missing: {gold_dir}"}, ensure_ascii=False))
        return 1

    report = run_audit(gold_dir)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        to = report["task_outcome"]
        cov = report["framework_coverage"]
        print(
            f"phase=B1 scene=code_review_gold n={to['n']} "
            f"complete={to['counts']['complete']} partial={to['counts']['partial']} "
            f"correct_failure={to['counts']['correct_failure']} "
            f"incorrect_failure={to['counts']['incorrect_failure']} "
            f"complete_rate={to['complete_rate']} accuracy_claim=false"
        )
        gaps = cov.get("gaps") or {}
        print(
            "framework_gaps: "
            + ", ".join(f"{k}={'GAP' if v else 'ok'}" for k, v in gaps.items())
        )
        print(f"honesty: {report['honesty']}")
    return 0 if report.get("ok") else 1


def main(argv: Optional[List[str]] = None) -> int:
    """CLI 入口（委托审计符号）。

    Args:
        argv: 可选参数列表。
    """
    return audit_code_review_gold_phase_b1(argv)


if __name__ == "__main__":
    raise SystemExit(audit_code_review_gold_phase_b1())
