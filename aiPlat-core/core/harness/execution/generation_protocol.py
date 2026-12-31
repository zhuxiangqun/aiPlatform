"""OS generation_protocol — 分卷/缺口补洞/completion 预算/指纹 skip（P1）。

职责：为 pipeline oneshot / completeness 提供配置驱动协议，不硬编码业务
artifact 名。非目标：语义 digest 的外部大模型调用（仅 local_only 可选）。
"""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_log = logging.getLogger("aiplat.generation_protocol")

# oneshot 默认 completion 硬顶（远低于历史 32000）
DEFAULT_MAX_COMPLETION_TOKENS = 8000
# 写文件 / 大产物阶段默认更高，仍低于 32k
DEFAULT_MAX_COMPLETION_TOKENS_WRITE = 12000
# completeness 默认每轮补洞条数
DEFAULT_GAP_FILL_MAX_PER_CALL = 3
# 分卷上限（配置超过此值会钳制）
DEFAULT_MAX_GENERATION_CHUNKS = 4
# 单卷 completion 下限，避免切得过碎
_MIN_CHUNK_COMPLETION_TOKENS = 1024
# 续写时带给下一卷的 prior 尾部 chars
_CHUNK_PRIOR_TAIL_CHARS = 1200


def resolve_stage_max_completion_tokens(stage: Any) -> int:
    """解析 stage 的 max_completion_tokens（配置优先）。

    Args:
        stage: PipelineStageConfig 或 duck-type。

    Returns:
        正整数 completion 上限。
    """
    raw = getattr(stage, "max_completion_tokens", None)
    if raw is None:
        gate = getattr(stage, "quality_gate", None) or {}
        if isinstance(gate, Mapping):
            raw = gate.get("max_completion_tokens")
    try:
        n = int(raw) if raw is not None else 0
    except (TypeError, ValueError):
        n = 0
    if n > 0:
        return max(256, min(n, 32000))
    if bool(getattr(stage, "uses_file_output", False)) or bool(
        getattr(stage, "deploy_files_to_disk", False)
    ):
        return DEFAULT_MAX_COMPLETION_TOKENS_WRITE
    return DEFAULT_MAX_COMPLETION_TOKENS


# 逻辑 purpose → llm_profile 已有 purpose（禁止为工厂另开选模分叉）
_PURPOSE_ALIAS = {
    "factory_codegen": "code_gen",
    "factory_scaffold": "skill_execution",
    "factory_digest": "clarify",
    # 为什么：agent_creation 与 agent 同职；overlay 仅 prefer_local，禁止平行 purpose_profiles
    "agent_creation": "agent",
}


def _alias_purpose(purpose: str) -> str:
    """把 factory_* 逻辑名映射到 llm_profile 已有 purpose。

    Args:
        purpose: 原始 purpose。
    """
    p = str(purpose or "").strip()
    return _PURPOSE_ALIAS.get(p, p) or "chat"


def resolve_stage_purpose(stage: Any) -> str:
    """解析选模 purpose：显式 skill_model_purpose 优先，否则按阶段形态推断。

    Args:
        stage: PipelineStageConfig 或 duck-type。

    Returns:
        已别名到 llm_profile 的 purpose（如 code_gen / skill_execution / chat）。
    """
    explicit = str(getattr(stage, "skill_model_purpose", "") or "").strip()
    if explicit:
        return _alias_purpose(explicit)
    if bool(getattr(stage, "uses_file_output", False)) or bool(
        getattr(stage, "deploy_files_to_disk", False)
    ):
        return _alias_purpose("factory_codegen")
    skill = str(getattr(stage, "skill_name", "") or "").strip().lower()
    # 配置驱动：仅用 skill_name 后缀启发式映射通用目的，不绑业务角色
    if skill.endswith("_design") or skill.endswith("_analysis"):
        return _alias_purpose("factory_scaffold")
    if "test" in skill or "generation" in skill:
        return _alias_purpose("factory_scaffold")
    return "chat"


def compute_worksurface_fingerprint(
    state: Mapping[str, Any],
    keys: Sequence[str],
) -> str:
    """对上游 artifact 的确定性 digest 做指纹（比 raw[:500] 更稳）。

    Args:
        state: 流水线 state。
        keys: 参与指纹的 artifact 键。

    Returns:
        16 位 hex 指纹；无键时返回空串。
    """
    parts: Dict[str, str] = {}
    for k in keys:
        ks = str(k or "").strip()
        if not ks:
            continue
        blob = state.get(ks) if isinstance(state, Mapping) else None
        if blob is None:
            parts[ks] = ""
            continue
        try:
            from core.harness.execution.artifact_digest import build_deterministic_digest

            dig = build_deterministic_digest(ks, blob, include_jit_hint=False)
            parts[ks] = dig or str(type(blob))
        except Exception:
            _log.debug("digest fingerprint fallback for %s", ks, exc_info=True)
            parts[ks] = str(blob)[:800]
    if not parts:
        return ""
    payload = json.dumps(parts, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def fingerprint_skip_enabled(stage: Any) -> bool:
    """stage 是否启用指纹跳过。

    Args:
        stage: PipelineStageConfig 或 duck-type。
    """
    if bool(getattr(stage, "fingerprint_skip", False)):
        return True
    gate = getattr(stage, "quality_gate", None) or {}
    if isinstance(gate, Mapping) and gate.get("fingerprint_skip"):
        return True
    return False


def gap_fill_slice(
    expected_items: Sequence[Any],
    covered_count: int,
    *,
    max_per_call: int = DEFAULT_GAP_FILL_MAX_PER_CALL,
) -> Tuple[List[Any], str]:
    """按已覆盖条数切下一批缺口项（定向补洞，避免整表重生成）。

    Args:
        expected_items: 期望完整列表（如 FR / test_questions）。
        covered_count: 已累计条数。
        max_per_call: 本轮最多补几条。

    Returns:
        ``(remaining_slice, feedback_prefix)``；无需再补时 slice 为空。
    """
    items = list(expected_items or [])
    expected = len(items)
    covered = max(0, int(covered_count or 0))
    cap = max(1, int(max_per_call or DEFAULT_GAP_FILL_MAX_PER_CALL))
    if expected <= covered:
        return [], ""
    start = covered
    end = min(start + cap, expected)
    remaining = items[start:end]
    prefix = (
        f"[gap_fill {start + 1}-{end}/{expected}] "
        f"Emit ONLY the missing items below; do not regenerate completed ones. "
    )
    return remaining, prefix


def build_gap_fill_feedback(
    remaining: Sequence[Any],
    *,
    covered: int,
    expected: int,
    attempt: int,
    max_attempts: int,
) -> str:
    """拼 completeness 重试用的短反馈（控制 prompt 膨胀）。

    Args:
        remaining: 本轮缺口切片。
        covered: 已覆盖数。
        expected: 期望总数。
        attempt: 当前轮次（1-based）。
        max_attempts: 最大轮次。
    """
    try:
        blob = json.dumps(list(remaining), ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        blob = str(list(remaining))
    if len(blob) > 600:
        blob = blob[:600] + "…"
    return (
        f"[gap_fill {attempt}/{max_attempts}] covered {covered}/{expected}. "
        f"Continue ONLY these items: {blob}"
    )


def try_fingerprint_skip(
    state: Dict[str, Any],
    stage: Any,
) -> bool:
    """若上游指纹未变且本 stage 已有产出，标记 skip 并返回 True。

    为什么：指纹只在成功产出后由 ``record_worksurface_fingerprint`` 写入，
    避免生成失败后误 skip。

    Args:
        state: 流水线 state（原地更新 ``_fingerprint_skip``）。
        stage: 当前 stage。

    Returns:
        True 表示应跳过本 stage 的 LLM 生成。
    """
    if not fingerprint_skip_enabled(stage):
        return False
    artifact_key = str(getattr(stage, "output_artifact", "") or "").strip()
    if not artifact_key:
        return False
    existing = state.get(artifact_key) if isinstance(state, dict) else None
    if existing is None:
        return False
    # 已有失败/空产出不跳过
    if isinstance(existing, dict):
        raw = str(existing.get("raw_output") or "")
        if existing.get("status") == "failed" or not raw.strip():
            return False
    keys = list(getattr(stage, "input_artifacts", None) or [])
    if not keys:
        return False
    fp = compute_worksurface_fingerprint(state, keys)
    if not fp:
        return False
    cache = state.get("_artifact_fingerprints")
    if not isinstance(cache, dict):
        return False
    prev = str(cache.get(artifact_key) or "")
    if prev and prev == fp:
        state["_fingerprint_skip"] = {
            "stage": str(getattr(stage, "id", "") or artifact_key),
            "fingerprint": fp,
            "artifact": artifact_key,
        }
        _log.info(
            "fingerprint_skip stage=%s artifact=%s fp=%s",
            getattr(stage, "id", ""),
            artifact_key,
            fp,
        )
        return True
    return False


def resolve_generation_chunks(stage: Any) -> int:
    """解析分卷数；``<=1`` 表示 oneshot。

    Args:
        stage: PipelineStageConfig 或 duck-type（``generation_chunks`` /
            ``quality_gate.generation_chunks``）。

    Returns:
        1..DEFAULT_MAX_GENERATION_CHUNKS；未配置时为 1。
    """
    raw = getattr(stage, "generation_chunks", None)
    if raw is None:
        gate = getattr(stage, "quality_gate", None) or {}
        if isinstance(gate, Mapping):
            raw = gate.get("generation_chunks")
    try:
        n = int(raw) if raw is not None else 0
    except (TypeError, ValueError):
        n = 0
    if n <= 1:
        return 1
    return max(2, min(n, DEFAULT_MAX_GENERATION_CHUNKS))


def resolve_chunk_completion_tokens(stage: Any, chunks: int) -> int:
    """单卷 completion 上限 = 总硬顶 / 卷数（不低于下限）。

    Args:
        stage: 当前 stage。
        chunks: ``resolve_generation_chunks`` 结果。

    Returns:
        正整数单卷 max_tokens。
    """
    total = resolve_stage_max_completion_tokens(stage)
    n = max(1, int(chunks or 1))
    return max(_MIN_CHUNK_COMPLETION_TOKENS, total // n)


def build_chunk_prompt_suffix(
    chunk_idx: int,
    total: int,
    *,
    prior_tail: str = "",
) -> str:
    """分卷 user 后缀（英文，引擎层禁业务 CJK）。

    Args:
        chunk_idx: 1-based 卷号。
        total: 总卷数。
        prior_tail: 上一卷输出尾部，供续写对齐。

    Returns:
        追加到 user content 的后缀；oneshot 时为空串。
    """
    i = max(1, int(chunk_idx or 1))
    n = max(1, int(total or 1))
    if n <= 1:
        return ""
    lines = [
        f"[generation_chunk {i}/{n}]",
        "Emit complete units only (whole ## FILE blocks or whole JSON values).",
        "Do not leave truncated files. Prefer new units over rewriting prior ones.",
    ]
    if i > 1 and prior_tail.strip():
        tail = prior_tail.strip()
        if len(tail) > _CHUNK_PRIOR_TAIL_CHARS:
            tail = "…" + tail[-_CHUNK_PRIOR_TAIL_CHARS:]
        lines.append("Prior volume ended with:")
        lines.append(tail)
        lines.append("Continue with remaining units; do not repeat completed ## FILE paths.")
    return "\n".join(lines) + "\n"


def merge_generation_chunks(parts: Sequence[str]) -> str:
    """合并多卷原文（按顺序拼接，去空卷）。

    Args:
        parts: 各卷 ``content``。

    Returns:
        合并后的原文；全空时为空串。
    """
    out: List[str] = []
    for p in parts or []:
        s = str(p or "").strip()
        if s:
            out.append(s)
    return "\n\n".join(out)


def record_worksurface_fingerprint(state: Dict[str, Any], stage: Any) -> str:
    """成功产出后写入上游工作面指纹，供下次 ``try_fingerprint_skip``。

    Args:
        state: 流水线 state。
        stage: 当前 stage。

    Returns:
        写入的指纹；未写入时为空串。
    """
    if not fingerprint_skip_enabled(stage):
        return ""
    artifact_key = str(getattr(stage, "output_artifact", "") or "").strip()
    if not artifact_key or not isinstance(state, dict):
        return ""
    keys = list(getattr(stage, "input_artifacts", None) or [])
    if not keys:
        return ""
    fp = compute_worksurface_fingerprint(state, keys)
    if not fp:
        return ""
    cache = state.get("_artifact_fingerprints")
    if not isinstance(cache, dict):
        cache = {}
        state["_artifact_fingerprints"] = cache
    cache[artifact_key] = fp
    cache[f"{artifact_key}__inputs"] = fp
    return fp


__all__ = [
    "DEFAULT_GAP_FILL_MAX_PER_CALL",
    "DEFAULT_MAX_COMPLETION_TOKENS",
    "DEFAULT_MAX_COMPLETION_TOKENS_WRITE",
    "DEFAULT_MAX_GENERATION_CHUNKS",
    "build_chunk_prompt_suffix",
    "build_gap_fill_feedback",
    "compute_worksurface_fingerprint",
    "fingerprint_skip_enabled",
    "gap_fill_slice",
    "merge_generation_chunks",
    "record_worksurface_fingerprint",
    "resolve_chunk_completion_tokens",
    "resolve_generation_chunks",
    "resolve_stage_max_completion_tokens",
    "resolve_stage_purpose",
    "try_fingerprint_skip",
]
