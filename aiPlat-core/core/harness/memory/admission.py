"""MemoryAdmission — 记忆写前准入控制面（第一道门是准入，不是检索）。

职责：在写入 Semantic / MEMORY.md 之前判定：
  1) 拒收命令句/过程步骤（陈述事实才可持久）
  2) 寿命：session（仅本任务）vs durable（跨会话）
  3) 存储：structured（可覆盖关键事实）vs vector（仅非结构化+开放增长+模糊语义）

非目标：替代冲突引擎；不引入平行记忆库；不把检索相似度当写入门禁。

接线：MemoryManager.capture_to_semantic → admit_memory_write →
  durable → SemanticMemory.store；session_only → working+episodic（不进 durable）。
"""

from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Mapping, Optional

_log = logging.getLogger("aiplat.memory.admission")

# 寿命提示：出现则倾向 session，不进 durable semantic
_SESSION_LIFESPAN_MARKERS = (
    "这次任务",
    "本轮",
    "本次进度",
    "当前 run",
    "当前run",
    "this run",
    "this session only",
    "only for this task",
    "临时笔记",
    "scratch:",
)
# 显式 durable 标记
_DURABLE_MARKERS = (
    "长期",
    "偏好",
    "always",
    "every session",
    "跨会话",
    "永久",
)
# 结构化事实形态（短陈述 / key=value / X 是 Y）
_STRUCTURED_FACT_RE = re.compile(
    r"^[\w\u4e00-\u9fff][\w\u4e00-\u9fff\s\-_.]{0,40}\s*(是|=|:|：)\s*.{2,200}$"
)
_SHORT_STATEMENT_RE = re.compile(
    r"^[\w\u4e00-\u9fff].{4,180}[。.!！？]?$",
)


@dataclass
class MemoryAdmissionDecision:
    """单次记忆写入的准入裁决。

    Args:
        admit: 是否允许写入目标层。
        reason: 拒收/改道原因码。
        lifespan: reject | session | durable。
        storage: none | structured | vector。
        use_vector: 是否允许向量索引（仅 storage=vector）。
        cleaned: 清洗后可写正文；拒收时为 None。
        meta: 观测字段。
    """

    admit: bool
    reason: str
    lifespan: str
    storage: str
    use_vector: bool = False
    cleaned: Optional[str] = None
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """导出 JSON 兼容字典。"""
        return asdict(self)


def admit_memory_write(
    content: str,
    metadata: Optional[Mapping[str, Any]] = None,
    *,
    target: str = "semantic",
) -> MemoryAdmissionDecision:
    """记忆写前唯一准入入口。

    Args:
        content: 候选记忆正文。
        metadata: 调用方元数据（可含 lifespan / use_vector / topic / tag）。
        target: 目标层 semantic | file（MEMORY.md）；影响默认寿命。

    Returns:
        MemoryAdmissionDecision。admit=False 时调用方不得写入 durable 层。
    """
    meta = dict(metadata or {})
    raw = str(content or "").strip()
    if not raw:
        return MemoryAdmissionDecision(
            admit=False,
            reason="empty",
            lifespan="reject",
            storage="none",
        )

    from core.harness.memory.file_store import (
        durable_semantic_content,
        memory_content_is_fact,
    )

    # 1) 寿命门先于形态门：带「这次任务」的陈述是 session，不是 not_fact
    #    （file_store 的 ephemeral 前缀会误伤；准入层负责拆开寿命 vs 命令）
    lifespan_hint = _resolve_lifespan(raw, meta, target=target)
    if lifespan_hint == "session":
        session_body = _strip_session_markers(raw)
        cleaned_session = durable_semantic_content(session_body, meta) if session_body else None
        if cleaned_session and memory_content_is_fact(cleaned_session):
            body = cleaned_session
        elif session_body and _looks_structured(session_body):
            body = session_body
        else:
            body = session_body or raw
        return MemoryAdmissionDecision(
            admit=False,
            reason="session_only",
            lifespan="session",
            storage="none",
            cleaned=body,
            meta={
                "hint": "keep in working/episodic; do not write durable semantic",
            },
        )

    # 2) 形态门：命令/过程不得进 durable
    cleaned = durable_semantic_content(raw, meta)
    if not cleaned:
        return MemoryAdmissionDecision(
            admit=False,
            reason="not_fact",
            lifespan="reject",
            storage="none",
            meta={"hint": "commands/procedures/ephemeral counters rejected"},
        )
    if not memory_content_is_fact(cleaned):
        return MemoryAdmissionDecision(
            admit=False,
            reason="not_fact",
            lifespan="reject",
            storage="none",
        )

    # 3) 存储门：关键事实走 structured；仅开放模糊语义走 vector
    use_vector, storage, storage_reason = _resolve_storage(cleaned, meta)
    return MemoryAdmissionDecision(
        admit=True,
        reason="ok" if storage_reason == "ok" else storage_reason,
        lifespan="durable",
        storage=storage,
        use_vector=use_vector,
        cleaned=cleaned,
        meta={
            "chars": len(cleaned),
            "structured_shape": _looks_structured(cleaned),
        },
    )


def _strip_session_markers(text: str) -> str:
    """去掉寿命前缀，留下可陈述的事实体。

    Args:
        text: 可能带「这次任务…」的原文。
    """
    s = str(text or "").strip()
    # 按长度降序，避免短前缀误切
    markers = sorted(_SESSION_LIFESPAN_MARKERS, key=len, reverse=True)
    low = s.lower()
    for m in markers:
        ml = m.lower()
        if low.startswith(ml):
            rest = s[len(m) :].lstrip(" ：:，,的是")
            return rest.strip() or s
        # 文中嵌入：「…这次任务…」→ 保留整句但去掉标记词便于事实判定
        idx = low.find(ml)
        if idx == 0:
            continue
        if idx > 0:
            # 仅当标记在句首词附近
            if idx < 8:
                rest = s[idx + len(m) :].lstrip(" ：:，,的是")
                return rest.strip() or s
    return s


def apply_admission_to_metadata(
    decision: MemoryAdmissionDecision,
    metadata: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """把准入裁决写回 metadata，供 SemanticMemory.store 消费。

    Args:
        decision: 准入裁决。
        metadata: 原 metadata。
    """
    out = dict(metadata or {})
    out["admission"] = decision.reason
    out["lifespan"] = decision.lifespan
    out["storage"] = decision.storage
    out["use_vector"] = bool(decision.use_vector)
    return out


def _resolve_lifespan(
    text: str, meta: Mapping[str, Any], *, target: str
) -> str:
    """推断寿命：显式 metadata > 正文标记 > 默认 durable。"""
    explicit = str(meta.get("lifespan") or meta.get("memory_lifespan") or "").strip().lower()
    if explicit in ("reject", "session", "durable"):
        return explicit
    if explicit in ("ephemeral", "task", "run"):
        return "session"
    if explicit in ("long", "permanent", "pinned"):
        return "durable"

    low = text.lower()
    if any(m.lower() in low for m in _SESSION_LIFESPAN_MARKERS):
        # 同时带 durable 标记时 durable 优先
        if not any(m.lower() in low for m in _DURABLE_MARKERS):
            return "session"
    stability = str(meta.get("stability") or "").strip().lower()
    if stability == "low":
        return "session"
    if target == "file":
        return "durable"
    return "durable"


def _looks_structured(text: str) -> bool:
    """短陈述 / 键值 /「X 是 Y」视为结构化可覆盖事实。"""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return False
    if len(lines) == 1:
        line = lines[0]
        if _STRUCTURED_FACT_RE.match(line) or _SHORT_STATEMENT_RE.match(line):
            return len(line) <= 240
        return len(line) <= 120 and ("是" in line or "=" in line or ":" in line or "：" in line)
    # 多行：每行都像事实且总长有限 → structured
    if len(text) <= 400 and all(
        _STRUCTURED_FACT_RE.match(ln) or _SHORT_STATEMENT_RE.match(ln) or len(ln) <= 80
        for ln in lines
    ):
        return True
    return False


def _resolve_storage(
    text: str, meta: Mapping[str, Any]
) -> tuple:
    """返回 (use_vector, storage, reason)。

    判据（wiki 可合并规则）：
    只有「非结构化 + 开放增长 + 模糊语义」才用向量；
    关键事实走可覆盖 structured。
    """
    forced = meta.get("use_vector")
    if forced is False or str(meta.get("storage") or "").lower() == "structured":
        return False, "structured", "forced_structured"
    if forced is True or str(meta.get("storage") or "").lower() == "vector":
        return True, "vector", "forced_vector"

    if _looks_structured(text):
        return False, "structured", "structured_fact"

    # 开放增长：长文本 / 叙事 / 无清晰键值
    open_ended = len(text) >= 280 or text.count("\n") >= 3
    fuzzy = not _looks_structured(text)
    unstructured = not (
        text.strip().startswith("{") or text.strip().startswith("[")
    )
    if unstructured and open_ended and fuzzy:
        return True, "vector", "ok"
    # 中等长度非结构化但仍可当事实：默认 structured（可覆盖），避免滥用向量
    return False, "structured", "default_structured"
