"""上游锚点 id 覆盖核对（通用生成契约，非业务角色硬编码）。

职责：按阶段 ``input_artifacts`` / ``quality_gate.upstream_coverage_keys`` 抽出上游
FR/US 等 id，对照本阶段产物是否字面出现；供同阶段打回（非 L0/L1 人审）。
非目标：不按 agent_id 分支；不编造应用特有故事名；基线缺失时不强制覆盖。
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)


def collect_upstream_id_coverage_gaps(
    state: Optional[Dict[str, Any]],
    *,
    stage: Any = None,
    artifact: Any = None,
    stages: Any = None,
    coverage_keys: Optional[Sequence[str]] = None,
    max_points: int = 12,
) -> List[str]:
    """列出「上游有锚点、本产物未覆盖」的确定性缺口。

    上游键为空/缺失时返回空（无基线则无覆盖义务）。不依赖 Ollaya。

    Args:
        state: pipeline state。
        stage: 当前阶段（读 input_artifacts）。
        artifact: 本阶段产物 dict / 字符串。
        stages: 团队 stages（解析 input 键）。
        coverage_keys: 显式上游键；缺省用 stage 解析结果。
        max_points: 最多条数。

    Returns:
        Short gap strings (may be empty).
    """
    if not isinstance(state, dict):
        return []
    keys: List[str] = []
    if coverage_keys:
        keys = [str(k).strip() for k in coverage_keys if str(k).strip()]
    else:
        try:
            from core.harness.execution.factory_hitl_prereview import (
                resolve_stage_input_artifact_keys,
            )

            keys = list(
                resolve_stage_input_artifact_keys(stage, stages=stages) or []
            )
        except Exception:
            logger.debug("resolve_stage_input_artifact_keys failed", exc_info=True)
            raw_in = getattr(stage, "input_artifacts", None) if stage is not None else None
            if isinstance(raw_in, (list, tuple)):
                keys = [str(k).strip() for k in raw_in if str(k).strip()]
    if not keys:
        return []

    # 无任何可用上游正文 → 不执法（例如尚未确认基线）
    has_upstream = False
    for uk in keys:
        v = state.get(uk)
        if isinstance(v, dict) and (
            v.get("raw_output")
            or v.get("functional_requirements")
            or v.get("user_stories")
            or v.get("title")
            or v.get("capability_bom")
        ):
            has_upstream = True
            break
        if isinstance(v, str) and v.strip():
            has_upstream = True
            break
    if not has_upstream:
        return []

    text = ""
    obj: Optional[Dict[str, Any]] = None
    if isinstance(artifact, dict):
        text = str(artifact.get("raw_output") or "")
        if artifact.get("functional_requirements") or artifact.get("user_stories"):
            obj = artifact
        elif artifact.get("title") or artifact.get("capability_bom"):
            obj = artifact
    elif isinstance(artifact, str):
        text = artifact

    try:
        from core.harness.execution.factory_hitl_prereview import (
            _GAP_MISSING_STATE_MARKER,
            _gaps_are_missing_baseline,
            list_upstream_coverage_gaps,
        )

        gaps = list_upstream_coverage_gaps(
            state,
            keys,
            artifact_text=text,
            artifact_obj=obj,
            max_points=max_points,
        )
        if _gaps_are_missing_baseline(gaps):
            return []
        # Drop missing-baseline diagnostics; keep real uncovered ids only.
        return [
            g for g in gaps if _GAP_MISSING_STATE_MARKER not in str(g or "")
        ]
    except Exception:
        logger.debug("collect_upstream_id_coverage_gaps failed", exc_info=True)
        return []


def format_upstream_coverage_feedback(
    gaps: Sequence[Any],
    *,
    attempt: int = 1,
    max_attempts: int = 1,
) -> str:
    """把上游覆盖缺口编成同阶段打回反馈（非 L0/L1）。

    Args:
        gaps: ``collect_upstream_id_coverage_gaps`` 结果。
        attempt: 当前打回序号（1-based）。
        max_attempts: 配置的最大打回次数。

    Returns:
        以 ``UPSTREAM_COVERAGE:`` 开头的反馈正文。
    """
    items: List[str] = []
    for x in gaps or []:
        s = str(x or "").strip()
        if s:
            items.append(s)
    body = "; ".join(items[:16]) if items else "upstream requirement ids not covered"
    return (
        f"UPSTREAM_COVERAGE: attempt {attempt}/{max_attempts}. "
        f"Every upstream FR/US (and other requirement ids) from input_artifacts "
        f"must appear verbatim in this stage output — no drop, no renumber. "
        f"Missing: {body}. Regenerate the full artifact covering all listed ids."
    )
