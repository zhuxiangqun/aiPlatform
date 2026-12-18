"""OS Capability Envelope — 标准 LLM/Agent 入口默认装配契约。

非目标：不替代 ControlProfile；不把离线 Optimizer 塞进热路径；
不强制 Episodic。应用只声明 profile + ephemeral。

读序：envelope_matrix.yaml → resolve_envelope_session_id →
record_envelope_event → retrieval_budget_for_profile /
build_context_bus_overlay。
"""
from __future__ import annotations

import json
import logging
import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple

logger = logging.getLogger("aiplat.os_envelope")

_MATRIX: Optional[Dict[str, Any]] = None
_DIAG_RING: Deque[Dict[str, Any]] = deque(maxlen=100)
_COUNTERS: Dict[str, int] = {
    "envelope_hit": 0,
    "missing_session": 0,
    "session_resolved": 0,
    "memory_injected": 0,
    "assembler_used": 0,
    "context_bus_ok": 0,
    "context_bus_skip": 0,
}


def _matrix_path() -> Path:
    return Path(__file__).resolve().parent / "envelope_matrix.yaml"


def load_envelope_matrix(*, reload: bool = False) -> Dict[str, Any]:
    """加载信封矩阵 SSOT。

    Args:
        reload: True 时强制重读磁盘。
    """
    global _MATRIX
    if _MATRIX is not None and not reload:
        return _MATRIX
    path = _matrix_path()
    data: Dict[str, Any] = {"version": "0", "families": []}
    try:
        import yaml

        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if isinstance(raw, dict):
            data = raw
    except Exception:
        logger.debug("load envelope_matrix failed", exc_info=True)
    _MATRIX = data
    return data


def list_envelope_families(*, plane: Optional[str] = None) -> List[Dict[str, Any]]:
    """列出能力族；可按 plane 过滤。

    Args:
        plane: always|gated|offline；空=全部。
    """
    fams = load_envelope_matrix().get("families") or []
    out = [f for f in fams if isinstance(f, dict)]
    if plane:
        out = [f for f in out if str(f.get("plane") or "") == plane]
    return out


def resolve_envelope_session_id(
    session_id: Optional[str] = None,
    *,
    trace_context: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[str], str]:
    """解析会话 id：显式参数 → trace → ActiveRequestContext。

    Args:
        session_id: 调用方传入。
        trace_context: 可选 trace 字典。

    Returns:
        ``(session_id_or_none, source)``；source 为 arg|trace|request_ctx|missing。
    """
    sid = (session_id or "").strip() if session_id else ""
    if sid:
        return sid, "arg"
    tc = trace_context if isinstance(trace_context, dict) else {}
    for key in ("session_id", "run_id"):
        raw = tc.get(key)
        if isinstance(raw, str) and raw.strip():
            return raw.strip(), "trace"
    try:
        from core.harness.kernel.execution_context import get_active_request_context

        ctx = get_active_request_context()
        if ctx is not None:
            cand = str(getattr(ctx, "session_id", "") or "").strip()
            if cand:
                return cand, "request_ctx"
    except Exception:
        logger.debug("ActiveRequestContext session resolve failed", exc_info=True)
    return None, "missing"


def retrieval_budget_for_profile() -> str:
    """按 ControlProfile 决定 Memory retrieval_budget。

    Returns:
        ``working_only`` 或 ``full``。
    """
    try:
        from core.harness.meta.profile_registry import get_active_profile

        profile = get_active_profile()
        epi = bool(getattr(profile, "episodic_injection", True))
        sem = bool(getattr(profile, "semantic_injection", True))
        if not epi and not sem:
            return "working_only"
        if not epi:
            return "working_only"
        return "full"
    except Exception:
        logger.debug("retrieval_budget_for_profile fallback working_only", exc_info=True)
        return "working_only"


def build_context_bus_overlay(
    *,
    tenant_id: str = "",
    route: str = "",
) -> Tuple[str, Dict[str, Any]]:
    """按 ControlProfile.context_layers 组装 ContextBus slim 文本到 ephemeral。

    Args:
        tenant_id: 租户 hint。
        route: 弱 domain hint。

    Returns:
        ``(overlay_text, diagnostics)``。
    """
    diagnostics: Dict[str, Any] = {"_source": "os_envelope"}
    try:
        from core.harness.meta.profile_registry import get_active_profile

        layers = int(getattr(get_active_profile(), "context_layers", 3) or 3)
    except Exception:
        layers = 3
    if layers <= 0:
        diagnostics["_skip"] = "context_layers_0"
        _bump("context_bus_skip")
        return "", diagnostics

    params: Dict[str, Any] = {}
    if (tenant_id or "").strip():
        params["tenant_id"] = tenant_id.strip()
    if (route or "").strip():
        params.setdefault("industry", route.strip()[:80])

    parts: List[str] = []
    try:
        from core.harness.knowledge.context_bus import (
            assemble_agent_context,
            record_context_bus_diagnostics,
        )

        # slim 档：assemble_agent_context（3 层）；更深档仍先走 slim，避免 field-assessment 业务耦合
        assemble_agent_context(params, parts)
        diagnostics.update(
            {
                "term_dictionary": "ok",
                "digital_employees": "ok",
                "solution_archetypes": "ok",
                "context_layers": layers,
            }
        )
        try:
            record_context_bus_diagnostics(diagnostics)
        except Exception:
            logger.debug("record_context_bus_diagnostics failed", exc_info=True)
        _bump("context_bus_ok")
    except Exception as e:
        diagnostics["assemble_agent_context"] = f"error: {str(e)[:80]}"
        _bump("context_bus_skip")
        return "", diagnostics

    text = "\n".join(str(p).strip() for p in parts if str(p or "").strip()).strip()
    if not text:
        return "", diagnostics
    clipped = text[:2000]
    if len(text) > 2000:
        clipped = clipped.rstrip() + "…"
    overlay = (
        "=== OS Envelope · ContextBus slim（术语/本体参考；"
        "不得盖过本轮 ephemeral 事实）===\n"
        + clipped
    )
    return overlay, diagnostics


def record_envelope_event(
    *,
    family: str = "",
    status: str = "ok",
    detail: str = "",
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    """记录一次信封事件到 ring（供诊断/进化读取）。

    Args:
        family: 能力族 id。
        status: ok|skip|error|missing。
        detail: 短说明。
        extra: 附加字段。
    """
    entry: Dict[str, Any] = {
        "ts": int(time.time()),
        "family": family or "envelope",
        "status": status,
        "detail": (detail or "")[:160],
    }
    if isinstance(extra, dict):
        entry.update({k: v for k, v in extra.items() if not str(k).startswith("_")})
    _DIAG_RING.append(entry)
    if status == "missing" and family in ("session_binding", "session"):
        _bump("missing_session")
    if family == "envelope" and status == "ok":
        _bump("envelope_hit")


def _bump(key: str) -> None:
    _COUNTERS[key] = int(_COUNTERS.get(key, 0) or 0) + 1


def note_envelope_hit() -> None:
    """标记一次完整信封命中。"""
    _bump("envelope_hit")


def note_memory_injected() -> None:
    """标记 Memory 注入成功。"""
    _bump("memory_injected")


def note_assembler_used() -> None:
    """标记 PromptAssembler 使用。"""
    _bump("assembler_used")


def note_session_resolved(source: str) -> None:
    """标记 session 解析来源。

    Args:
        source: arg|trace|request_ctx|missing。
    """
    if source == "missing":
        _bump("missing_session")
        record_envelope_event(
            family="session_binding",
            status="missing",
            detail="no session_id",
        )
    else:
        _bump("session_resolved")
        record_envelope_event(
            family="session_binding",
            status="ok",
            detail=f"source={source}",
        )


def get_envelope_diagnostics_samples(*, limit: int = 50) -> List[Dict[str, Any]]:
    """读取信封诊断样本（新→旧再升序）。

    Args:
        limit: 最多条数。
    """
    lim = max(1, min(200, int(limit)))
    return list(_DIAG_RING)[-lim:]


def get_envelope_counters() -> Dict[str, int]:
    """返回信封计数器快照。"""
    return dict(_COUNTERS)


def envelope_status_summary() -> Dict[str, Any]:
    """诊断摘要：矩阵版本 + 计数 + 近样本。"""
    matrix = load_envelope_matrix()
    fams = list_envelope_families()
    return {
        "matrix_version": matrix.get("version"),
        "family_count": len(matrix.get("families") or []),
        "family_ids": [str(f.get("id") or "") for f in fams if isinstance(f, dict)],
        "counters": get_envelope_counters(),
        "recent": get_envelope_diagnostics_samples(limit=10),
    }


def _clear_envelope_diagnostics_for_tests() -> None:
    """测试用清空 ring/计数（非生产公共 API）。"""
    _DIAG_RING.clear()
    for k in list(_COUNTERS.keys()):
        _COUNTERS[k] = 0
