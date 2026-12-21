"""Release scorecard.

Missing measurements stay unavailable. This module does not invent dimension
scores from an empty metrics dict.

阈值可选来自 ``duty_board.yaml`` 的 ``scorecard_*`` 键或
``AIPLAT_RELEASE_SCORECARD_*`` env。``release_decision`` 默认 ``advisory``；
仅 ``AIPLAT_RELEASE_SCORECARD_MODE=required`` 且有实测维时参与值班硬 block。
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Mapping, Optional, Tuple


_DEFAULT_BANDS: Dict[str, Tuple[float, float]] = {
    # dim: (block_below, watch_below) — higher is better
    "faithfulness": (0.5, 0.8),
    "online_pass_rate": (0.5, 0.8),
}


def metrics_from_duty_summary(summary: Mapping[str, Any] | None) -> Dict[str, Any]:
    """从值班摘要提取 release_metrics。

    Args:
        summary: duty / org-harness 摘要 Mapping。

    Returns:
        数值维 dict；无效输入返回空。
    """
    if not isinstance(summary, Mapping):
        return {}
    raw = summary.get("release_metrics")
    return dict(raw) if isinstance(raw, dict) else {}


def metrics_from_faithfulness_values(values: Optional[List[Any]]) -> Dict[str, Any]:
    """将 faithfulness 样本均值折叠为单一维。

    Args:
        values: 近期 faithfulness 数值列表。

    Returns:
        ``{"faithfulness": mean}`` 或空。
    """
    nums = []
    for val in values or []:
        try:
            if val is not None:
                nums.append(float(val))
        except (TypeError, ValueError):
            continue
    if not nums:
        return {}
    return {"faithfulness": sum(nums) / len(nums)}


def _load_scorecard_bands() -> Dict[str, Tuple[float, float]]:
    """从 duty_board 阈值加载 scorecard bands（失败则默认）。"""
    bands = dict(_DEFAULT_BANDS)
    try:
        from core.harness.meta.org_harness_metrics import load_duty_board_thresholds

        thr, _src = load_duty_board_thresholds()
    except Exception:
        thr = {}
    if not isinstance(thr, Mapping):
        thr = {}
    for dim in list(bands.keys()) + ["online_pass_rate", "faithfulness"]:
        block_k = f"scorecard_{dim}_block"
        watch_k = f"scorecard_{dim}_watch"
        try:
            if block_k in thr or watch_k in thr:
                block_v = float(thr.get(block_k, bands.get(dim, (0.5, 0.8))[0]))
                watch_v = float(thr.get(watch_k, bands.get(dim, (0.5, 0.8))[1]))
                bands[dim] = (block_v, watch_v)
        except (TypeError, ValueError):
            continue
    # env overrides
    for dim in list(bands.keys()):
        b_env = (os.getenv(f"AIPLAT_SCORECARD_{dim.upper()}_BLOCK") or "").strip()
        w_env = (os.getenv(f"AIPLAT_SCORECARD_{dim.upper()}_WATCH") or "").strip()
        try:
            block_v = float(b_env) if b_env else bands[dim][0]
            watch_v = float(w_env) if w_env else bands[dim][1]
            bands[dim] = (block_v, watch_v)
        except (TypeError, ValueError):
            continue
    return bands


def _classify_dim(name: str, value: float, bands: Mapping[str, Tuple[float, float]]) -> str:
    """Classify one higher-is-better dimension.

    Args:
        name: 维名。
        value: 测量值。
        bands: dim → (block_below, watch_below)。

    Returns:
        go / watch / block。
    """
    block_below, watch_below = bands.get(name, (0.5, 0.8))
    if value < block_below:
        return "block"
    if value < watch_below:
        return "watch"
    return "go"


def build_release_scorecard(
    metrics: Mapping[str, Any] | None = None,
    *,
    thresholds: Mapping[str, Any] | None = None,
) -> Dict[str, Any]:
    """构建 release_scorecard（无维 → unavailable）。

    Args:
        metrics: 已测数值维。
        thresholds: 可选覆盖 bands（``scorecard_<dim>_block/watch``）。

    Returns:
        dims/status/failed/unavailable；不含 accuracy 宣称。
    """
    data = dict(metrics or {})
    dims = {
        key: float(val)
        for key, val in data.items()
        if isinstance(val, (int, float)) and not isinstance(val, bool)
    }
    if not dims:
        return {
            "dims": {},
            "overall": None,
            "status": "unavailable",
            "failed": [],
            "unavailable": ["unmeasured"],
            "accuracy_claim": False,
        }

    bands = _load_scorecard_bands()
    if isinstance(thresholds, Mapping):
        for dim in list(dims.keys()):
            try:
                b = thresholds.get(f"scorecard_{dim}_block")
                w = thresholds.get(f"scorecard_{dim}_watch")
                if b is not None or w is not None:
                    cur = bands.get(dim, (0.5, 0.8))
                    bands[dim] = (
                        float(b) if b is not None else cur[0],
                        float(w) if w is not None else cur[1],
                    )
            except (TypeError, ValueError):
                continue

    # online_sampled 仅为计数，不参与 go/block
    score_dims = {k: v for k, v in dims.items() if k != "online_sampled"}
    failed: List[str] = []
    watched: List[str] = []
    statuses: List[str] = []
    for name, val in score_dims.items():
        st = _classify_dim(name, val, bands)
        statuses.append(st)
        if st == "block":
            failed.append(name)
        elif st == "watch":
            watched.append(name)

    if failed:
        status = "block"
    elif watched or not score_dims:
        status = "watch"
    else:
        status = "go"

    overall = None
    if score_dims:
        overall = sum(score_dims.values()) / float(len(score_dims))

    return {
        "dims": dims,
        "overall": overall,
        "status": status,
        "failed": failed,
        "unavailable": [],
        "watched": watched,
        "accuracy_claim": False,
    }


def scorecard_to_duty_check(scorecard: Mapping[str, Any] | None) -> str:
    """映射记分卡状态到值班 check。

    Args:
        scorecard: build_release_scorecard 结果。

    Returns:
        go/watch/block/unavailable。
    """
    if not isinstance(scorecard, Mapping):
        return "unavailable"
    status = str(scorecard.get("status") or "unavailable")
    if status in ("go", "watch", "block", "unavailable"):
        return status
    return "unavailable"


def release_scorecard_mode() -> str:
    """发布记分卡模式：advisory（默认）或 required。

    Returns:
        ``advisory`` 或 ``required``。
    """
    raw = (os.getenv("AIPLAT_RELEASE_SCORECARD_MODE") or "advisory").strip().lower()
    if raw in ("required", "enforce", "hard"):
        return "required"
    return "advisory"


def release_decision(
    scorecard: Mapping[str, Any] | None,
    profile: Optional[str] = None,
) -> Dict[str, Any]:
    """生成发布决策视图。

    Args:
        scorecard: 记分卡。
        profile: 可选评测 profile 名。

    Returns:
        mode/status/failed/untested；永不设 accuracy_claim。
    """
    view = scorecard if isinstance(scorecard, Mapping) else {}
    status = scorecard_to_duty_check(view)
    mode = release_scorecard_mode()
    # required 但无实测维 → 降为 advisory + unavailable（禁假绿硬拦）
    if mode == "required" and status == "unavailable":
        mode = "advisory"
    return {
        "mode": mode,
        "status": status,
        "profile": profile,
        "failed": list(view.get("failed") or []),
        "untested": list(view.get("unavailable") or []),
        "accuracy_claim": False,
    }
