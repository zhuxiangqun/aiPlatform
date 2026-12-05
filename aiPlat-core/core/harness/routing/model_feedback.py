"""Model quality feedback — 审计结果写入选模质量回路。

用法::

  from core.harness.routing.model_feedback import record_model_quality
  record_model_quality("qwen2.5-coder:7b", "agent_creation", audit_issues)

流程:
  1. 由 audit issues 算 raw / normalized（[-1, 1]）
  2. 盘上 EMA 写入 ``~/.aiplat/model_quality/``（审计台账，ModelManager **不读**）
  3. 同进程将 **normalized**（非盘上 EMA 值）推入 ``QualityTracker.update``，
     供 ``ModelManager._score_model`` 经 ``get_quality_tracker().get`` 消费

诚实边界：同进程内存偏置；非 production_write / 非 canary / 非磁盘选模 SSOT。
"""

from __future__ import annotations

import json as _json
import logging
from pathlib import Path as _Path
from typing import Any, Dict, List

from core.utils.paths import get_aiplat_home

_log = logging.getLogger(__name__)


def _quality_dir() -> _Path:
    """质量台账目录 ``~/.aiplat/model_quality``。"""
    d = _Path(get_aiplat_home()) / "model_quality"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _quality_path(model_name: str, purpose: str) -> _Path:
    """单模型/purpose 的 JSON 路径。

    Args:
        model_name: 模型名。
        purpose: 用途键。
    """
    safe_name = model_name.replace("/", "_").replace(":", "_")
    return _quality_dir() / f"{safe_name}_{purpose}.json"


def _read_quality(model_name: str, purpose: str) -> float:
    """读取盘上 EMA 质量分；缺失或损坏时 0.0。

    Args:
        model_name: 模型名。
        purpose: 用途键。
    """
    p = _quality_path(model_name, purpose)
    if not p.exists():
        return 0.0
    try:
        data = _json.loads(p.read_text())
        return float(data.get("quality", 0.0))
    except Exception:
        return 0.0


def _write_quality(model_name: str, purpose: str, quality: float, samples: int = 1) -> None:
    """落盘审计台账（非选模权威）。

    Args:
        model_name: 模型名。
        purpose: 用途键。
        quality: EMA 后的质量分。
        samples: 累计样本数。
    """
    p = _quality_path(model_name, purpose)
    data = {
        "model_name": model_name,
        "purpose": purpose,
        "quality": round(quality, 4),
        "samples": samples,
        "last_updated": int(__import__("time").time()),
    }
    p.write_text(_json.dumps(data, ensure_ascii=False, indent=2))


def compute_raw_quality(audit_issues: List[Dict[str, Any]]) -> float:
    """由 audit issues 计算 raw 质量分（0.0 ~ 1.0）。

    Args:
        audit_issues: 审计问题列表（含 severity）。
    """
    penalty = 0.0
    for issue in audit_issues:
        sev = str(issue.get("severity", "")).lower()
        if sev == "error":
            penalty += 0.4
        elif sev == "warning":
            penalty += 0.2
        elif sev == "info":
            penalty += 0.05
    return max(0.0, 1.0 - penalty)


def raw_to_normalized(raw: float) -> float:
    """将 raw（0–1）映射为 QualityTracker delta（-1 ~ 1）。

    Args:
        raw: raw 质量分。
    """
    sign = 1.0 if raw >= 0.5 else -1.0
    return sign * abs(raw - 0.5) * 2.0


def record_model_quality(model_name: str, purpose: str, audit_issues: List[Dict[str, Any]]) -> float:
    """记录模型质量：盘上台账 + 推入 QualityTracker（选模读取）。

    Args:
        model_name: 模型名。
        purpose: 用途键（如 agent_creation）。
        audit_issues: 审计问题列表。

    Returns:
        盘上 EMA 后的质量分；参数无效时 0.0。
    """
    if not model_name or not purpose:
        return 0.0

    raw = compute_raw_quality(audit_issues)
    normalized = raw_to_normalized(raw)

    old = _read_quality(model_name, purpose)
    new = max(-1.0, min(1.0, old * 0.7 + normalized * 0.3))

    p = _quality_path(model_name, purpose)
    samples = 1
    if p.exists():
        try:
            old_data = _json.loads(p.read_text())
            samples = old_data.get("samples", 0) + 1
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    _write_quality(model_name, purpose, new, samples)

    # 神经层：推入选模已读的 QualityTracker；传 normalized 避免与盘上 EMA 双重平滑
    try:
        from infra.management.model.quality_validator import get_quality_tracker

        get_quality_tracker().update(model_name, purpose, normalized)
    except Exception:
        _log.debug("QualityTracker bridge skipped", exc_info=True)

    return new
