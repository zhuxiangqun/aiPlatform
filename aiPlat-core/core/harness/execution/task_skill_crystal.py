"""OS task_skill_crystal — 跨 run 工作面晶体化（P2）。

职责：从 pipeline state 抽取 digest/handoff 骨架，供 TaskSkill 复用，
减少下次从零生成的理解税。非目标：替代 pipeline_engine._crystallize_skill
整段落盘逻辑。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Mapping, Optional, Sequence

_log = logging.getLogger("aiplat.task_skill_crystal")

DEFAULT_PASS_RATE_THRESHOLD = 0.85
_DIGEST_PREVIEW_CHARS = 400


def crystallize_enabled(pass_rate: float, *, threshold: float = DEFAULT_PASS_RATE_THRESHOLD) -> bool:
    """是否达到晶体化阈值。

    Args:
        pass_rate: 0–1。
        threshold: 默认 0.85（与 MemoryManager.save_task_skill 对齐）。
    """
    try:
        return float(pass_rate or 0.0) >= float(threshold)
    except (TypeError, ValueError):
        return False


def _artifact_digest_preview(artifact: Any, *, max_chars: int = _DIGEST_PREVIEW_CHARS) -> str:
    """优先读已有 deterministic digest / handoff，否则短截 raw。"""
    if not isinstance(artifact, Mapping):
        return str(artifact or "")[:max_chars]
    for key in ("_digest", "digest", "_deterministic_digest"):
        dig = artifact.get(key)
        if isinstance(dig, str) and dig.strip():
            return dig.strip()[:max_chars]
        if isinstance(dig, Mapping):
            text = str(dig.get("text") or dig.get("summary") or "").strip()
            if text:
                return text[:max_chars]
    handoff = artifact.get("_handoff") or artifact.get("handoff")
    if isinstance(handoff, Mapping):
        bits = []
        for k in ("summary", "next_hint", "contract", "schema_keys"):
            v = handoff.get(k)
            if v:
                bits.append(f"{k}={str(v)[:120]}")
        if bits:
            return "; ".join(bits)[:max_chars]
    raw = artifact.get("raw_output")
    if raw is not None:
        return str(raw)[:max_chars]
    return ""


def collect_worksurface_crystal(
    state: Mapping[str, Any],
    stages: Sequence[Any],
    *,
    max_artifacts: int = 12,
) -> Dict[str, Any]:
    """从 pipeline state 收集可跨 run 复用的工作面晶体。

    Args:
        state: PipelineState / dict。
        stages: PipelineStageConfig 序列（duck-type：output_artifact / id）。
        max_artifacts: 最多收录的 artifact 数。

    Returns:
        {artifacts: [...], digests: {name: preview}, handoff_keys: [...], keywords: [...]}。
    """
    crystal: Dict[str, Any] = {
        "artifacts": [],
        "digests": {},
        "handoff_keys": [],
        "keywords": [],
    }
    if not isinstance(state, Mapping):
        return crystal

    seen = 0
    for stage in stages or ():
        if seen >= max_artifacts:
            break
        name = str(getattr(stage, "output_artifact", "") or "").strip()
        if not name:
            continue
        art = state.get(name)
        if art is None:
            continue
        crystal["artifacts"].append(name)
        preview = _artifact_digest_preview(art)
        if preview:
            crystal["digests"][name] = preview
        if isinstance(art, Mapping):
            ho = art.get("_handoff") or art.get("handoff")
            if isinstance(ho, Mapping):
                crystal["handoff_keys"].extend(
                    f"{name}.{k}" for k in list(ho.keys())[:8]
                )
        seen += 1

    # 去重 handoff_keys
    crystal["handoff_keys"] = list(dict.fromkeys(crystal["handoff_keys"]))[:40]

    desc = str(state.get("description") or "")
    if desc:
        # 轻量关键词：空白切分，避免业务硬编码
        toks = [t.strip(".,;:()[]{}\"'") for t in desc.replace("\n", " ").split()]
        crystal["keywords"] = [t for t in toks if 2 <= len(t) <= 32][:24]
    return crystal


def merge_crystal_into_artifact_keys(
    artifact_keys: Optional[Dict[str, Any]],
    crystal: Mapping[str, Any],
) -> Dict[str, Any]:
    """把 digests 并入 TaskSkill.artifacts_keys（就地友好拷贝）。

    Args:
        artifact_keys: 现有 per-artifact 元数据。
        crystal: collect_worksurface_crystal 结果。
    """
    out: Dict[str, Any] = dict(artifact_keys or {})
    digests = crystal.get("digests") if isinstance(crystal, Mapping) else None
    if not isinstance(digests, Mapping):
        return out
    for name, preview in digests.items():
        slot = dict(out.get(name) or {}) if isinstance(out.get(name), Mapping) else {}
        slot["digest_preview"] = str(preview)[:_DIGEST_PREVIEW_CHARS]
        out[str(name)] = slot
    out["_crystal"] = {
        "handoff_keys": list(crystal.get("handoff_keys") or [])[:40],
        "artifact_count": len(crystal.get("artifacts") or []),
    }
    return out
