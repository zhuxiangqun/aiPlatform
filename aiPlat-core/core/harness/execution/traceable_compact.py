"""OS traceable_compact — 可追溯压缩（P2）。

职责：超长 tool/assistant 正文外置落盘，prompt 只留锚点；失败则不压。
非目标：替代 ContextCompression 五级策略；摘要本身不调外部 LLM。
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_log = logging.getLogger("aiplat.traceable_compact")

# 锚点前缀（retrieve 依赖此格式）
_REF_PREFIX = "[compacted:"
_REF_SUFFIX = "]"
_REF_RE = re.compile(r"^\[compacted:([0-9a-f]{12,64})\]$", re.IGNORECASE)
DEFAULT_THRESHOLD_CHARS = 2000
_PROTECTED_ROLES = frozenset({"system", "system_arch"})


def _store_dir() -> Path:
    """压缩原文存储目录（~/.aiplat/compact_store）。"""
    try:
        from core.utils.paths import get_aiplat_data_dir

        root = Path(get_aiplat_data_dir("compact_store"))
    except Exception:
        root = Path(os.path.expanduser("~/.aiplat/compact_store"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def store_compact_blob(content: str, *, session_id: str = "") -> str:
    """外置正文并返回 content-addressed ref_id。

    Args:
        content: 原文。
        session_id: 可选会话标签（仅写 sidecar 元数据，不影响 hash）。

    Returns:
        hex digest（≥12 字符）。
    """
    raw = str(content or "")
    digest = hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()
    path = _store_dir() / f"{digest}.txt"
    if not path.is_file():
        path.write_text(raw, encoding="utf-8")
    if session_id:
        meta = _store_dir() / f"{digest}.meta"
        try:
            meta.write_text(f"session_id={session_id}\n", encoding="utf-8")
        except OSError:
            _log.debug("compact meta write skipped", exc_info=True)
    return digest


def retrieve_compacted(ref_id: str) -> Optional[str]:
    """按 ref_id 取回外置原文；缺失返回 None。

    Args:
        ref_id: store_compact_blob 返回的 digest，或完整锚点串。
    """
    rid = str(ref_id or "").strip()
    m = _REF_RE.match(rid)
    if m:
        rid = m.group(1)
    if not rid or not re.fullmatch(r"[0-9a-f]{12,64}", rid, flags=re.IGNORECASE):
        return None
    path = _store_dir() / f"{rid}.txt"
    if not path.is_file():
        # 允许短前缀匹配（截断展示时）
        matches = list(_store_dir().glob(f"{rid}*.txt"))
        if len(matches) == 1:
            path = matches[0]
        else:
            return None
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        _log.debug("retrieve_compacted failed for %s", rid, exc_info=True)
        return None


def make_compact_anchor(ref_id: str, *, preview: str = "", chars: int = 0) -> str:
    """构造可追溯锚点文本。

    Args:
        ref_id: 外置 digest。
        preview: 可选短预览。
        chars: 原文长度（观测用）。
    """
    rid = str(ref_id or "").strip()
    head = f"{_REF_PREFIX}{rid}{_REF_SUFFIX}"
    bits = [head, f"chars={int(chars)}", "retrieve=retrieve_compacted"]
    prev = str(preview or "").strip().replace("\n", " ")[:120]
    if prev:
        bits.append(f"preview={prev}")
    return " | ".join(bits)


def is_compact_anchor(content: str) -> bool:
    """判断内容是否已是压缩锚点。

    Args:
        content: 消息正文。
    """
    s = str(content or "").strip()
    return s.startswith(_REF_PREFIX) or bool(_REF_RE.match(s.split("|", 1)[0].strip()))


def externalize_oversized_content(
    content: str,
    *,
    threshold: int = DEFAULT_THRESHOLD_CHARS,
    session_id: str = "",
) -> Tuple[str, Optional[str]]:
    """超阈值则外置并返回锚点；否则原样返回。

    Args:
        content: 原文。
        threshold: 字符阈值；≤0 表示禁用。
        session_id: 会话标签。

    Returns:
        (prompt_text, ref_id_or_None)。失败时 fail-open 保留原文。
    """
    text = str(content or "")
    thr = int(threshold or 0)
    if thr <= 0 or len(text) <= thr or is_compact_anchor(text):
        return text, None
    try:
        rid = store_compact_blob(text, session_id=session_id)
        anchor = make_compact_anchor(rid, preview=text[:80], chars=len(text))
        return anchor, rid
    except Exception:
        _log.warning("externalize failed — keeping original", exc_info=True)
        return text, None


def traceable_compact_messages(
    messages: Sequence[Mapping[str, Any]],
    *,
    threshold: int = DEFAULT_THRESHOLD_CHARS,
    protect_last_n: int = 4,
    session_id: str = "",
    protect_roles: Optional[Sequence[str]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """对消息列表做可追溯外置压缩（0 LLM）。

    保护 system 与最近 N 条；仅压缩 tool / 过长 assistant。
    失败保持原消息（fail-open）。

    Args:
        messages: 对话消息列表。
        threshold: 单条外置阈值（字符）。
        protect_last_n: 尾部原样保留条数。
        session_id: 写入 sidecar。
        protect_roles: 额外保护的 role 集合。

    Returns:
        (新消息列表, stats)。
    """
    msgs = [dict(m) for m in messages if isinstance(m, Mapping)]
    stats: Dict[str, Any] = {
        "before": len(msgs),
        "externalized": 0,
        "skipped": 0,
        "refs": [],
    }
    if len(msgs) < 2:
        stats["after"] = len(msgs)
        return msgs, stats

    roles = set(_PROTECTED_ROLES)
    if protect_roles:
        roles.update(str(r) for r in protect_roles)
    keep_tail = max(0, min(int(protect_last_n or 0), len(msgs)))
    cut = len(msgs) - keep_tail if keep_tail else len(msgs)

    out: List[Dict[str, Any]] = []
    for i, msg in enumerate(msgs):
        role = str(msg.get("role") or "")
        content = msg.get("content")
        if i >= cut or role in roles or not isinstance(content, str):
            out.append(msg)
            stats["skipped"] += 1
            continue
        if role not in ("tool", "assistant", "function"):
            out.append(msg)
            stats["skipped"] += 1
            continue
        new_content, rid = externalize_oversized_content(
            content, threshold=threshold, session_id=session_id
        )
        if rid:
            cloned = dict(msg)
            cloned["content"] = new_content
            meta = dict(cloned.get("metadata") or {}) if isinstance(cloned.get("metadata"), dict) else {}
            meta["compact_ref"] = rid
            cloned["metadata"] = meta
            out.append(cloned)
            stats["externalized"] += 1
            stats["refs"].append(rid[:16])
        else:
            out.append(msg)
            stats["skipped"] += 1

    stats["after"] = len(out)
    return out, stats
