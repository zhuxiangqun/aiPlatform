"""OS CacheAligner — KV cache 前缀稳定化（P2）。

职责：把 system 消息里的 session/run/date/uuid 换成稳定占位符，
把真实绑定追加到 ephemeral 尾部 overlay，提高跨调用前缀命中。
非目标：改写 user 任务正文；破坏 Prompt Cache 约束（会话中途换工具集）。
"""

from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any, Dict, List, Mapping, MutableMapping, Optional, Sequence, Tuple

_log = logging.getLogger("aiplat.cache_aligner")

_PH_SESSION = "{{SESSION_ID}}"
_PH_RUN = "{{RUN_ID}}"
_PH_DATE = "{{DATE}}"
_PH_UUID = "{{UUID}}"

_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
_ISO_DATE_RE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
_OVERLAY_MARKER = "OS Envelope · CacheAlign bindings"


def align_system_prefix(
    text: str,
    *,
    session_id: str = "",
    run_id: str = "",
) -> Tuple[str, Dict[str, str]]:
    """对单段 system 文本做占位符替换。

    Args:
        text: system 正文。
        session_id: 已知会话 id（精确替换优先）。
        run_id: 已知 run id。

    Returns:
        (对齐后文本, 绑定表 session_id/run_id/date/...)。
    """
    src = str(text or "")
    bindings: Dict[str, str] = {}
    out = src

    sid = str(session_id or "").strip()
    rid = str(run_id or "").strip()
    if sid and sid in out:
        out = out.replace(sid, _PH_SESSION)
        bindings["session_id"] = sid
    if rid and rid in out and rid != sid:
        out = out.replace(rid, _PH_RUN)
        bindings["run_id"] = rid

    today = date.today().isoformat()
    if today in out:
        out = out.replace(today, _PH_DATE)
        bindings["date"] = today

    # 泛化：剩余 ISO 日期 / UUID（不覆盖已是占位符的）
    def _date_sub(m: re.Match) -> str:
        val = m.group(0)
        if val == _PH_DATE:
            return val
        bindings.setdefault("date", val)
        # 保留首次日期；其余也统一占位以稳前缀
        return _PH_DATE

    out = _ISO_DATE_RE.sub(_date_sub, out)

    uuid_n = 0

    def _uuid_sub(m: re.Match) -> str:
        nonlocal uuid_n
        val = m.group(0)
        if sid and val.lower() == sid.lower():
            return _PH_SESSION
        if rid and val.lower() == rid.lower():
            return _PH_RUN
        uuid_n += 1
        key = "uuid" if uuid_n == 1 else f"uuid_{uuid_n}"
        bindings[key] = val
        return _PH_UUID if uuid_n == 1 else f"{{{{UUID_{uuid_n}}}}}"

    out = _UUID_RE.sub(_uuid_sub, out)
    return out, bindings


def _merge_bindings(dst: MutableMapping[str, str], src: Mapping[str, str]) -> None:
    for k, v in src.items():
        if k not in dst and v:
            dst[k] = str(v)


def _bindings_overlay(bindings: Mapping[str, str]) -> str:
    if not bindings:
        return ""
    lines = [_OVERLAY_MARKER]
    for k in sorted(bindings.keys()):
        lines.append(f"{k}={bindings[k]}")
    return "\n".join(lines)


def cache_align_messages(
    messages: Sequence[Mapping[str, Any]],
    *,
    session_id: str = "",
    run_id: str = "",
    enabled: bool = True,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """对齐消息列表中的 system 前缀；绑定写入末尾 ephemeral user/system。

    Args:
        messages: LLM messages。
        session_id: 会话 id。
        run_id: run id。
        enabled: False 时原样返回。

    Returns:
        (新消息列表, stats)。
    """
    msgs = [dict(m) for m in messages if isinstance(m, Mapping)]
    stats: Dict[str, Any] = {"aligned": 0, "bindings": 0, "skipped": False}
    if not enabled or not msgs:
        stats["skipped"] = True
        return msgs, stats

    all_bindings: Dict[str, str] = {}
    if session_id:
        all_bindings["session_id"] = str(session_id)
    if run_id:
        all_bindings["run_id"] = str(run_id)

    out: List[Dict[str, Any]] = []
    for msg in msgs:
        role = str(msg.get("role") or "")
        content = msg.get("content")
        if role != "system" or not isinstance(content, str) or not content.strip():
            out.append(msg)
            continue
        if _OVERLAY_MARKER in content:
            out.append(msg)
            continue
        aligned, binds = align_system_prefix(
            content, session_id=session_id, run_id=run_id
        )
        _merge_bindings(all_bindings, binds)
        if aligned != content:
            cloned = dict(msg)
            cloned["content"] = aligned
            out.append(cloned)
            stats["aligned"] += 1
        else:
            out.append(msg)

    overlay = _bindings_overlay(all_bindings)
    stats["bindings"] = len(all_bindings)
    if overlay and stats["aligned"] > 0:
        # 尾部 ephemeral：不破坏 system 前缀 cache
        if out and str(out[-1].get("role") or "") == "user":
            last = dict(out[-1])
            body = str(last.get("content") or "")
            if _OVERLAY_MARKER not in body:
                last["content"] = (body + "\n\n" + overlay).strip()
                out[-1] = last
        else:
            out.append({"role": "user", "content": overlay})
    return out, stats


def cache_align_prompt(
    prompt: Any,
    *,
    session_id: str = "",
    run_id: str = "",
    enabled: bool = True,
) -> Any:
    """对 sys_llm_generate 的 prompt（list|str）做 cache 对齐。

    Args:
        prompt: 消息列表或纯字符串。
        session_id: 会话 id。
        run_id: run id。
        enabled: 开关。
    """
    if not enabled:
        return prompt
    if isinstance(prompt, list):
        aligned, stats = cache_align_messages(
            prompt, session_id=session_id, run_id=run_id, enabled=True
        )
        if stats.get("aligned"):
            _log.debug(
                "cache_align: aligned=%s bindings=%s",
                stats.get("aligned"),
                stats.get("bindings"),
            )
        return aligned
    if isinstance(prompt, str) and prompt.strip():
        aligned, binds = align_system_prefix(
            prompt, session_id=session_id, run_id=run_id
        )
        if binds and aligned != prompt:
            overlay = _bindings_overlay(binds)
            return aligned + ("\n\n" + overlay if overlay else "")
        return aligned
    return prompt
