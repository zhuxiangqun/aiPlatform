"""四档任务完成率（eval.task_outcome.v0）— 工程归类，非准确率。

Honesty: accuracy_claim 恒 false；complete 率不得单独对外冒充业务达标。
code_review_gold match-only：软键（file basename + severity）集合相等 ≈ runner
precision=1 且 recall=1 的工程代理（非 ReviewBench 公开榜）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

TASK_OUTCOME_SCHEMA = "eval.task_outcome.v0"
TASK_OUTCOME_TIERS: Tuple[str, ...] = (
    "complete",
    "partial",
    "correct_failure",
    "incorrect_failure",
)


def _norm_finding(item: Any) -> str:
    """Normalize a finding/gold item to a soft comparable key.

    Soft key = ``basename(file)|SEVERITY`` so fixture line/desc drift still
    aligns with ReviewBench-style greedy match for typical seeds.

    Args:
        item: finding dict or scalar from gold/predicted lists.
    """
    if isinstance(item, Mapping):
        file_ = str(item.get("file") or item.get("path") or "").strip().replace("\\", "/")
        base = Path(file_).name if file_ else ""
        sev = str(item.get("severity") or "").strip().upper()
        return f"{base}|{sev}"
    return str(item).strip().lower()


def _norm_set(items: Optional[Iterable[Any]]) -> Set[str]:
    return {_norm_finding(x) for x in (items or []) if x is not None and str(x).strip() != ""}


def classify_set_match_outcome(
    *,
    predicted: Optional[Sequence[Any]],
    gold: Optional[Sequence[Any]],
    expected_failure: bool = False,
) -> str:
    """Classify match-only code-review outcome into one of four tiers.

    Args:
        predicted: model/tool findings (or seed ``predicted``).
        gold: gold_findings list.
        expected_failure: when True, empty/failed prediction is ``correct_failure``.
    """
    if expected_failure:
        return "correct_failure"
    g = _norm_set(gold)
    p = _norm_set(predicted)
    tp = len(p & g)
    fp = len(p - g)
    fn = len(g - p)
    return classify_from_match_counts(tp=tp, fp=fp, fn=fn, expected_failure=False)


def classify_from_match_counts(
    *,
    tp: int,
    fp: int,
    fn: int,
    expected_failure: bool = False,
) -> str:
    """Map runner-style tp/fp/fn into four tiers.

    Args:
        tp: true positives (matched gold).
        fp: unmatched predictions.
        fn: unmatched gold.
        expected_failure: when True → ``correct_failure``.
    """
    if expected_failure:
        return "correct_failure"
    tp_i, fp_i, fn_i = int(tp), int(fp), int(fn)
    if tp_i == 0 and fp_i == 0 and fn_i == 0:
        return "complete"
    if tp_i > 0 and fp_i == 0 and fn_i == 0:
        return "complete"
    if tp_i > 0 and (fp_i > 0 or fn_i > 0):
        return "partial"
    return "incorrect_failure"


def tally_task_outcomes(outcomes: Sequence[str]) -> Dict[str, Any]:
    """Aggregate four-tier counts; enforces known tier names.

    Args:
        outcomes: per-case tier strings from ``classify_set_match_outcome``.
    """
    counts = {t: 0 for t in TASK_OUTCOME_TIERS}
    unknown: List[str] = []
    for raw in outcomes:
        key = str(raw or "").strip()
        if key in counts:
            counts[key] += 1
        else:
            unknown.append(key)
    n = sum(counts.values())
    return {
        "schema_version": TASK_OUTCOME_SCHEMA,
        "accuracy_claim": False,
        "n": n,
        "counts": counts,
        "complete_rate": round(counts["complete"] / n, 4) if n else 0.0,
        "unknown_tiers": unknown,
    }
