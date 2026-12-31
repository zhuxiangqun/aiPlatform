"""确定性 Artifact Digest — 0 LLM 工作面（P0）+ 语义 digest（local_only）。

从上游 artifact 抽取 schema/handoff/标题等字段，生成短 digest；
完整 raw 仅 JIT 引用提示，不默认灌入 prompt。
语义 digest 仅在确定性覆盖不足时走 ``best_model_for_purpose("clarify")``
且必须 ``local_only``；无本地模型则保留确定性 digest，禁止外发。
"""

from __future__ import annotations

import inspect
import json
import logging
import os
from typing import Any, Awaitable, Callable, Dict, Mapping, Optional, Union

GenerateFn = Callable[[str], Union[str, Awaitable[str]]]

_log = logging.getLogger("aiplat.artifact_digest")

# digest 正文默认上限（chars）
_DEFAULT_DIGEST_CHARS = 1800


def build_deterministic_digest(
    artifact_name: str,
    artifact: Any,
    *,
    max_chars: int = _DEFAULT_DIGEST_CHARS,
    include_jit_hint: bool = True,
) -> str:
    """构建确定性 digest 文本块（无 LLM）。

    Args:
        artifact_name: 上游 artifact 键名。
        artifact: state 中的 artifact 对象（dict 或其它）。
        max_chars: digest 正文最大字符数。
        include_jit_hint: 是否追加「按需拉取 raw」提示。

    Returns:
        可直接拼进 stage context 的 markdown 块；空 artifact 返回空串。
    """
    name = str(artifact_name or "artifact").strip() or "artifact"
    max_chars = max(200, int(max_chars or _DEFAULT_DIGEST_CHARS))

    structured: Optional[Dict[str, Any]] = None
    try:
        from core.harness.execution.stage_handoff import extract_structured_fields

        structured = extract_structured_fields(artifact)
    except Exception:
        _log.debug("extract_structured_fields failed for %s", name, exc_info=True)

    handoff: Any = None
    title = ""
    raw_len = 0
    if isinstance(artifact, Mapping):
        handoff = artifact.get("_handoff") or artifact.get("handoff")
        title = str(artifact.get("title") or "")[:200]
        raw = artifact.get("raw_output")
        if raw is not None:
            raw_len = len(str(raw))

    lines = [f"## {name} (deterministic_digest)", "0-LLM digest. Prefer fields below over re-reading prose."]
    if title:
        lines.append(f"- title: {title}")
    if raw_len:
        lines.append(f"- raw_output_chars: {raw_len}")

    body_obj: Dict[str, Any] = {}
    if structured:
        # 截断过大的叶子，保持确定性短面
        for k, v in structured.items():
            if isinstance(v, str) and len(v) > 400:
                body_obj[k] = v[:400] + "…"
            elif isinstance(v, list) and len(json.dumps(v, ensure_ascii=False, default=str)) > 600:
                body_obj[k] = v[:8]
                body_obj[f"{k}__truncated"] = True
            else:
                body_obj[k] = v
    if handoff is not None and not isinstance(handoff, (str, bytes)):
        try:
            body_obj["handoff"] = handoff if isinstance(handoff, (dict, list)) else str(handoff)[:300]
        except Exception:
            body_obj["handoff"] = str(type(handoff))
    elif isinstance(handoff, str) and handoff.strip():
        body_obj["handoff"] = handoff[:400]

    if body_obj:
        blob = json.dumps(body_obj, ensure_ascii=False, indent=2, default=str)
        if len(blob) > max_chars:
            blob = blob[:max_chars] + "\n…(digest truncated)"
        lines.append("```json")
        lines.append(blob)
        lines.append("```")
    elif isinstance(artifact, Mapping) and artifact.get("raw_output"):
        preview = str(artifact.get("raw_output"))[: min(400, max_chars)]
        lines.append(f"- preview: {preview}")
    else:
        return ""

    if include_jit_hint:
        lines.append(
            f"JIT: request full `{name}.raw_output` only if a field above is insufficient."
        )
    return "\n".join(lines) + "\n\n"


# 覆盖率低于此值才考虑 local_only 语义 digest
SEMANTIC_DIGEST_COVERAGE_MIN = 0.45
# 语义 digest 输出上限（chars）
_SEMANTIC_DIGEST_CHARS = 1200


def digest_coverage_score(digest: str, artifact: Any) -> float:
    """估计确定性 digest 对下游装配的覆盖（0–1，无 LLM）。

    大 raw 且几乎无结构化字段 → 低分；有 json 体 + 多字段 → 高分。
    空/极短 artifact 视为已覆盖，避免无意义的语义调用。

    Args:
        digest: ``build_deterministic_digest`` 输出。
        artifact: 上游产物。

    Returns:
        0.0–1.0。
    """
    raw_len = 0
    n_struct = 0
    if isinstance(artifact, Mapping):
        raw = artifact.get("raw_output")
        if raw is not None:
            raw_len = len(str(raw))
        for k, v in artifact.items():
            if str(k).startswith("_"):
                continue
            if k in ("raw_output", "elapsed_sec", "sanitize_sync"):
                continue
            if v not in (None, "", [], {}):
                n_struct += 1
    text = str(digest or "")
    if raw_len < 400 and n_struct == 0:
        return 1.0
    score = 0.0
    if "```json" in text:
        score += 0.35
    if n_struct >= 2:
        score += 0.4
    elif n_struct == 1:
        score += 0.2
    if "title:" in text or '"title"' in text:
        score += 0.1
    if raw_len >= 2500 and n_struct <= 1:
        score = min(score, 0.3)
    return max(0.0, min(1.0, score))


def build_semantic_digest_prompt(artifact_name: str, artifact: Any, *, max_raw: int = 6000) -> str:
    """英文抽取 prompt（引擎层禁业务 CJK）。

    Args:
        artifact_name: 产物键名。
        artifact: 上游产物。
        max_raw: 送入模型的 raw 截断。

    Returns:
        英文抽取 prompt。
    """
    name = str(artifact_name or "artifact").strip() or "artifact"
    raw = ""
    title = ""
    if isinstance(artifact, Mapping):
        title = str(artifact.get("title") or "")[:200]
        raw = str(artifact.get("raw_output") or "")[: max(500, int(max_raw))]
    else:
        raw = str(artifact or "")[: max(500, int(max_raw))]
    return (
        "Summarize this pipeline artifact for a downstream stage. "
        "Output markdown with: key entities, decisions, interfaces, and open risks. "
        "Do not invent files or APIs. Max 80 lines.\n\n"
        f"artifact_key: {name}\n"
        f"title: {title}\n"
        f"body:\n{raw}\n"
    )


def _semantic_digest_enabled() -> bool:
    """AIPLAT_SEMANTIC_DIGEST=0 关闭语义档。"""
    raw = os.getenv("AIPLAT_SEMANTIC_DIGEST", "1").strip().lower()
    return raw not in ("0", "false", "no", "off")


async def maybe_semantic_digest(
    artifact_name: str,
    artifact: Any,
    *,
    det_digest: str,
    generate_fn: Optional[GenerateFn] = None,
    coverage_min: float = SEMANTIC_DIGEST_COVERAGE_MIN,
    state: Optional[Dict[str, Any]] = None,
) -> str:
    """覆盖不足时用 local_only 语义 digest；否则原样返回确定性 digest。

    为什么：语义档不是 0 外部 token；无本地模型或 route_class≠local 时必须跳过，
    禁止云端摘要。

    Args:
        artifact_name: 产物键名。
        artifact: 上游产物。
        det_digest: 已算好的确定性 digest。
        generate_fn: 测试注入；缺省走 clarify + sys_llm_generate。
        coverage_min: 低于此覆盖才调用语义档。
        state: 可选；用于 session_id / token 记账。

    Returns:
        工作面文本（语义块或原 det_digest）。
    """
    det = str(det_digest or "")
    if not det.strip():
        return det
    if not _semantic_digest_enabled():
        return det
    cov = digest_coverage_score(det, artifact)
    if cov >= float(coverage_min or 0):
        return det
    prompt = build_semantic_digest_prompt(artifact_name, artifact)
    text = ""
    try:
        if generate_fn is not None:
            got = generate_fn(prompt)
            if inspect.isawaitable(got):
                got = await got
            text = str(got or "")
        else:
            text = await _semantic_digest_local_only(prompt, state=state)
    except Exception:
        _log.debug("maybe_semantic_digest skipped", exc_info=True)
        return det
    text = text.strip()
    if not text:
        return det
    if len(text) > _SEMANTIC_DIGEST_CHARS:
        text = text[:_SEMANTIC_DIGEST_CHARS] + "\n…(semantic digest truncated)"
    name = str(artifact_name or "artifact").strip() or "artifact"
    return (
        f"## {name} (semantic_digest local_only)\n"
        f"coverage={cov:.2f} below {float(coverage_min):.2f}; deterministic digest kept below.\n\n"
        f"{text}\n\n"
        f"{det}"
    )


async def _semantic_digest_local_only(
    prompt: str, *, state: Optional[Dict[str, Any]] = None
) -> str:
    """选模 clarify；非 local 则空串（语义 digest 禁止外发）。

    Args:
        prompt: 抽取 prompt。
        state: 可选流水线 state。
    """
    from core.harness.assembly.budget_ledger import resolve_route_class
    from core.harness.utils.model_injection import (
        best_model_for_purpose,
        create_selected_adapter,
    )

    # 为什么：历史 factory_digest 已 alias→clarify；调用面直接写 canonical purpose
    model_name = best_model_for_purpose("clarify")
    adapter = create_selected_adapter(model_name=model_name)
    if adapter is None:
        return ""
    route = resolve_route_class(
        trace_context=None, model=adapter, model_name=model_name
    )
    # 为什么：语义 digest 禁止 external；unknown 同样不外发（不依赖已删的 factory_digest.local_only）
    if str(route or "") != "local":
        _log.debug("semantic digest skipped route_class=%s", route)
        return ""
    from core.harness.syscalls.llm import sys_llm_generate

    session_id = ""
    if isinstance(state, dict):
        session_id = str(state.get("session_id") or "")
    # 为什么：语义 digest 非澄清对话；走 slim + minimal，禁止 skip_claude_md（NORM-INJECT-001）
    trace: Dict[str, Any] = {
        "source": "artifact_digest",
        "purpose": "clarify",
        "route_class": "local",
    }
    # 为什么：语义 digest 是一次性抽取，不要 Memory/ContextBus 全信封（minimal-ok: semantic digest）
    resp = await sys_llm_generate(
        adapter,
        prompt,
        session_id=session_id or None,
        trace_context=trace,
        model_name=model_name,
        max_tokens=512,
        gate_mode="minimal",
        inject_context=False,
        purpose="clarify",
    )
    return str(getattr(resp, "content", None) or resp or "")
