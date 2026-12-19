"""确定性 Artifact Digest — 0 LLM 工作面（P0）。

从上游 artifact 抽取 schema/handoff/标题等字段，生成短 digest；
完整 raw 仅 JIT 引用提示，不默认灌入 prompt。
语义 digest（local_only）留 P1。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Mapping, Optional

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
