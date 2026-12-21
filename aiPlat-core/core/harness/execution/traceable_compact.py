"""OS traceable_compact — 可追溯压缩（P2）。

职责：超长 tool/assistant 正文外置落盘，prompt 只留锚点；失败则不压。
切点对齐完整工具交互；压后做装窗校验（摘要成功 ≠ 下次装得下）。
非目标：替代 ContextCompression 五级策略；摘要本身不调外部 LLM。
"""

from __future__ import annotations

import hashlib
import json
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
# 模型侧工具名（与 RetrieveCompactedTool / server 注册一致）
RETRIEVE_TOOL_NAME = "retrieve_compacted"
DEFAULT_THRESHOLD_CHARS = 2000
_PROTECTED_ROLES = frozenset({"system", "system_arch"})
_TOOL_RESULT_ROLES = frozenset({"tool", "function"})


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
    """外置正文并返回 content-addressed ref_id（写后触发 TTL/LRU 淘汰）。

    Args:
        content: 原文。
        session_id: 可选会话标签（写入 sidecar，不影响 hash）。

    Returns:
        hex digest（≥12 字符）。
    """
    from core.harness.execution.compact_store import (
        maybe_evict_compact_store,
        write_blob_meta,
    )

    raw = str(content or "")
    digest = hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()
    root = _store_dir()
    path = root / f"{digest}.txt"
    if not path.is_file():
        path.write_text(raw, encoding="utf-8")
    size = len(raw.encode("utf-8", errors="replace"))
    write_blob_meta(root, digest, session_id=session_id, size_bytes=size)
    try:
        maybe_evict_compact_store(root)
    except Exception:
        _log.debug("compact_store eviction skipped", exc_info=True)
    return digest


def retrieve_compacted(ref_id: str) -> Optional[str]:
    """按 ref_id 取回外置原文；缺失返回 None。

    Args:
        ref_id: store_compact_blob 返回的 digest，或完整锚点串
            （含 ``[compacted:…] | chars=…`` 后缀亦可）。
    """
    from core.harness.execution.compact_store import touch_blob_access

    rid = str(ref_id or "").strip()
    # 完整锚点或多字段串：先抽 [compacted:hex]
    m = re.search(r"\[compacted:([0-9a-f]{12,64})\]", rid, flags=re.IGNORECASE)
    if m:
        rid = m.group(1)
    elif _REF_RE.match(rid):
        rid = _REF_RE.match(rid).group(1)
    if not rid or not re.fullmatch(r"[0-9a-f]{12,64}", rid, flags=re.IGNORECASE):
        return None
    root = _store_dir()
    path = root / f"{rid}.txt"
    if not path.is_file():
        # 允许短前缀匹配（截断展示时）
        matches = list(root.glob(f"{rid}*.txt"))
        if len(matches) == 1:
            path = matches[0]
            rid = path.stem
        else:
            return None
    try:
        text = path.read_text(encoding="utf-8")
        touch_blob_access(root, rid)
        return text
    except OSError:
        _log.debug("retrieve_compacted failed for %s", rid, exc_info=True)
        return None


def make_compact_anchor(
    ref_id: str,
    *,
    preview: str = "",
    chars: int = 0,
    kind: str = "",
    crushed_view: str = "",
) -> str:
    """构造可追溯锚点文本（可附分型压缩视图）。

    Args:
        ref_id: 外置 digest。
        preview: 可选短预览（单行）。
        chars: 原文长度（观测用）。
        kind: 内容类型 json|code|prose。
        crushed_view: ContentRouter 分型压缩视图（多行可进 prompt）。
    """
    rid = str(ref_id or "").strip()
    head = f"{_REF_PREFIX}{rid}{_REF_SUFFIX}"
    # 为什么：明示可调工具名，便于 LLM 主动 sys_tool_call 取回原文（Headroom CCR 同构）
    bits = [
        head,
        f"chars={int(chars)}",
        f"tool={RETRIEVE_TOOL_NAME}",
        f"call={RETRIEVE_TOOL_NAME}(ref_id={rid[:16]}…)",
    ]
    if kind:
        bits.append(f"kind={kind}")
    prev = str(preview or "").strip().replace("\n", " ")[:120]
    if prev:
        bits.append(f"preview={prev}")
    header = " | ".join(bits)
    view = str(crushed_view or "").strip()
    if view:
        return f"{header}\n--- crushed ({kind or 'content'}) ---\n{view}"
    return header


def _msg_has_tool_calls(msg: Mapping[str, Any]) -> bool:
    """消息是否携带未完结的工具调用（assistant 侧）。"""
    if msg.get("tool_calls"):
        return True
    content = msg.get("content")
    if isinstance(content, list):
        for part in content:
            if isinstance(part, Mapping) and str(part.get("type") or "") in (
                "tool_use",
                "function_call",
            ):
                return True
    if isinstance(content, str) and content.strip().startswith("{"):
        try:
            parsed = json.loads(content)
        except Exception:
            return False
        if isinstance(parsed, dict) and str(parsed.get("type") or "") == "tool_use":
            return True
    return False


def _is_tool_result_msg(msg: Mapping[str, Any]) -> bool:
    """是否为工具结果消息。"""
    role = str(msg.get("role") or "")
    if role in _TOOL_RESULT_ROLES:
        return True
    content = msg.get("content")
    if isinstance(content, str) and content.strip().startswith("{"):
        try:
            parsed = json.loads(content)
        except Exception:
            return False
        return isinstance(parsed, dict) and str(parsed.get("type") or "") == "tool_result"
    return False


def align_cut_to_tool_boundary(
    messages: Sequence[Mapping[str, Any]], cut: int
) -> int:
    """把压缩/保护切点移到完整工具交互边界。

    ``cut`` 含义：``messages[:cut]`` 可压缩，``messages[cut:]`` 保护。
    若切点落在 assistant(tool_calls) 与 tool_result 之间，向左收切点，
    使整对交互进入保护区。

    Args:
        messages: 对话消息。
        cut: 初始切点索引。

    Returns:
        对齐后的切点（0..len）。
    """
    n = len(messages)
    if n == 0:
        return 0
    c = max(0, min(int(cut), n))
    # 切点右侧若是 tool_result，且左侧是带 tool_calls 的 assistant → 左移
    while c > 0 and c < n:
        left = messages[c - 1] if isinstance(messages[c - 1], Mapping) else {}
        right = messages[c] if isinstance(messages[c], Mapping) else {}
        if _msg_has_tool_calls(left) and _is_tool_result_msg(right):
            c -= 1
            continue
        break
    # 切点落在连续 tool_result 中间：继续左移到调用之前
    while c > 0 and c < n:
        right = messages[c] if isinstance(messages[c], Mapping) else {}
        if not _is_tool_result_msg(right):
            break
        left = messages[c - 1] if isinstance(messages[c - 1], Mapping) else {}
        if _is_tool_result_msg(left) or _msg_has_tool_calls(left):
            c -= 1
            continue
        break
    return c


def estimate_messages_tokens(messages: Sequence[Mapping[str, Any]]) -> int:
    """粗估消息列表 token（chars/4，与 BudgetLedger 同口径）。

    Args:
        messages: 对话消息。
    """
    total = 0
    for m in messages:
        if not isinstance(m, Mapping):
            continue
        content = m.get("content")
        if isinstance(content, str):
            total += len(content)
        elif content is not None:
            total += len(str(content))
        if m.get("tool_calls"):
            total += len(str(m.get("tool_calls")))
    return max(0, total // 4)


def compact_fit_check(
    messages: Sequence[Mapping[str, Any]],
    *,
    max_tokens: float,
    target_ratio: float = 0.85,
) -> Dict[str, Any]:
    """压后装窗校验：摘要/外置成功不代表下次请求装得下。

    Args:
        messages: 压缩后的消息列表。
        max_tokens: 上下文上限。
        target_ratio: 目标占用比（默认 0.85，留 completion 余量）。

    Returns:
        fits / est_tokens / limit_tokens / ratio。
    """
    est = estimate_messages_tokens(messages)
    budget = float(max_tokens or 0)
    if budget <= 0:
        return {
            "fits": True,
            "est_tokens": est,
            "limit_tokens": 0,
            "ratio": 0.0,
            "skipped": True,
        }
    limit = int(budget * max(0.1, min(float(target_ratio or 0.85), 0.99)))
    ratio = est / budget if budget else 0.0
    return {
        "fits": est <= limit,
        "est_tokens": est,
        "limit_tokens": limit,
        "ratio": round(ratio, 4),
        "skipped": False,
    }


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
    force: bool = False,
) -> Tuple[str, Optional[str]]:
    """经 ContentRouter 分型压缩；超阈值则 CCR 外置并返回锚点。

    Args:
        content: 原文。
        threshold: 字符阈值；≤0 禁用外置（仍可能就地 crush json/code）。
        session_id: 会话标签。
        force: 强制外置（装窗重试）。

    Returns:
        (prompt_text, ref_id_or_None)。失败时 fail-open 保留原文。
    """
    from core.harness.execution.content_router import route_and_externalize

    result = route_and_externalize(
        content,
        threshold=threshold,
        session_id=session_id,
        force_externalize=force,
    )
    return result.prompt_text, result.ref_id


def traceable_compact_messages(
    messages: Sequence[Mapping[str, Any]],
    *,
    threshold: int = DEFAULT_THRESHOLD_CHARS,
    protect_last_n: int = 4,
    session_id: str = "",
    protect_roles: Optional[Sequence[str]] = None,
    max_tokens: float = 0,
    fit_target_ratio: float = 0.85,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """对消息列表做可追溯外置压缩（0 LLM）。

    保护 system 与最近 N 条；仅压缩 tool / 过长 assistant。
    切点对齐完整工具交互；可选压后装窗校验。
    失败保持原消息（fail-open）。

    Args:
        messages: 对话消息列表。
        threshold: 单条外置阈值（字符）。
        protect_last_n: 尾部原样保留条数。
        session_id: 写入 sidecar。
        protect_roles: 额外保护的 role 集合。
        max_tokens: >0 时做 compact_fit_check；装不下则再压一轮更低阈值。
        fit_target_ratio: 装窗目标占用比。

    Returns:
        (新消息列表, stats)。
    """
    msgs = [dict(m) for m in messages if isinstance(m, Mapping)]
    stats: Dict[str, Any] = {
        "before": len(msgs),
        "externalized": 0,
        "inplace_crushed": 0,
        "skipped": 0,
        "refs": [],
        "kinds": {"json": 0, "code": 0, "prose": 0},
        "cut_aligned": False,
    }
    if len(msgs) < 2:
        stats["after"] = len(msgs)
        return msgs, stats

    from core.harness.execution.content_router import route_and_externalize

    roles = set(_PROTECTED_ROLES)
    if protect_roles:
        roles.update(str(r) for r in protect_roles)
    keep_tail = max(0, min(int(protect_last_n or 0), len(msgs)))
    raw_cut = len(msgs) - keep_tail if keep_tail else len(msgs)
    cut = align_cut_to_tool_boundary(msgs, raw_cut)
    if cut != raw_cut:
        stats["cut_aligned"] = True
        stats["cut_before"] = raw_cut
        stats["cut_after"] = cut

    def _pass(
        src: List[Dict[str, Any]], thr: int, *, force: bool = False
    ) -> Tuple[List[Dict[str, Any]], int, int]:
        out_local: List[Dict[str, Any]] = []
        ext = 0
        inplace = 0
        for i, msg in enumerate(src):
            role = str(msg.get("role") or "")
            content = msg.get("content")
            if i >= cut or role in roles or not isinstance(content, str):
                out_local.append(msg)
                continue
            if role not in ("tool", "assistant", "function"):
                out_local.append(msg)
                continue
            # 为什么：带 tool_calls 的 assistant 不外置 content，避免破坏工具对
            if role == "assistant" and _msg_has_tool_calls(msg):
                out_local.append(msg)
                continue
            if is_compact_anchor(content) and not force:
                out_local.append(msg)
                continue
            crushed = route_and_externalize(
                content,
                threshold=thr,
                session_id=session_id,
                force_externalize=force,
            )
            kind = str(crushed.kind or "prose")
            if kind in stats["kinds"]:
                stats["kinds"][kind] += 1
            if crushed.externalized and crushed.ref_id:
                cloned = dict(msg)
                cloned["content"] = crushed.prompt_text
                meta = (
                    dict(cloned.get("metadata") or {})
                    if isinstance(cloned.get("metadata"), dict)
                    else {}
                )
                meta["compact_ref"] = crushed.ref_id
                meta["content_kind"] = kind
                cloned["metadata"] = meta
                out_local.append(cloned)
                ext += 1
                stats["refs"].append(crushed.ref_id[:16])
            elif crushed.prompt_text != content:
                cloned = dict(msg)
                cloned["content"] = crushed.prompt_text
                meta = (
                    dict(cloned.get("metadata") or {})
                    if isinstance(cloned.get("metadata"), dict)
                    else {}
                )
                meta["content_kind"] = kind
                meta["inplace_crush"] = True
                cloned["metadata"] = meta
                out_local.append(cloned)
                inplace += 1
            else:
                out_local.append(msg)
        return out_local, ext, inplace

    out, ext_n, inplace_n = _pass(msgs, int(threshold))
    stats["externalized"] = ext_n
    stats["inplace_crushed"] = inplace_n
    stats["skipped"] = len(out) - ext_n - inplace_n
    stats["after"] = len(out)

    if float(max_tokens or 0) > 0:
        fit = compact_fit_check(
            out, max_tokens=float(max_tokens), target_ratio=fit_target_ratio
        )
        stats["fit"] = fit
        # 装不下：强制外置 + 更低阈值再压一轮
        if not fit.get("fits") and not fit.get("skipped"):
            thr2 = max(400, int(threshold) // 2)
            out2, ext2, inplace2 = _pass(out, thr2, force=True)
            fit2 = compact_fit_check(
                out2, max_tokens=float(max_tokens), target_ratio=fit_target_ratio
            )
            stats["externalized"] = ext_n + ext2
            stats["inplace_crushed"] = inplace_n + inplace2
            stats["fit_retry"] = {"threshold": thr2, "force": True, "fit": fit2}
            stats["fit"] = fit2
            out = out2
            stats["after"] = len(out)

    return out, stats
