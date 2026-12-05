"""Operational intent → governed handoff (not free-chat completion).

When the user asks to deploy / approve / start a pipeline / create a factory
project, the digital human must not pretend to execute. It appends an
``[ACTION:handoff:<path>]`` marker so the UI shows a confirm card that routes
into Factory / HITL surfaces.

匹配范围：长粘贴正文只扫**末行用户追问**（避免「部署分期」等需求词误触发）。
部署类关键词用动作短语，禁止裸「部署」子串。
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

# (keywords substring, route, short label for UI card)
_HANDOFF_RULES: Tuple[Tuple[Tuple[str, ...], str, str], ...] = (
    (
        (
            "帮我部署",
            "请部署",
            "去部署",
            "要部署",
            "部署上线",
            "部署到",
            "执行部署",
            "现在部署",
            "立刻部署",
            "可以部署",
            "deploy",
            "上线",
            "发布到",
            "deploy-to-app",
        ),
        "/app/factory",
        "应用工厂 · 部署/签收",
    ),
    (
        ("审批", "approve", "驳回", "reject", "待审批", "HITL"),
        "/governance",
        "治理 · 审批确认",
    ),
    (
        (
            "启动流水线",
            "跑流水线",
            "开始构建",
            "确认并构建",
            "pipeline.start",
            "创建项目",
            "一键构建",
            "打开应用工厂",
            "去应用工厂",
            "进应用工厂",
        ),
        "/app/factory",
        "应用工厂 · 确认并构建",
    ),
    (
        ("取消运行", "cancel run", "停止 pipeline", "中止运行"),
        "/core/runs",
        "执行记录 · 取消运行",
    ),
)

_LONG_PASTE_CHARS = 200


def _intent_span(question: str) -> str:
    """长粘贴时只取末行追问，避免需求正文里的业务词误触发 handoff。

    Args:
        question: 用户完整问句（可含大段粘贴）。
    """
    q = (question or "").strip()
    if not q:
        return ""
    if len(q) <= _LONG_PASTE_CHARS:
        return q
    lines = [ln.strip() for ln in q.splitlines() if ln.strip()]
    if lines:
        return lines[-1]
    return q[-_LONG_PASTE_CHARS:]


def classify_operational_handoff(question: str) -> Optional[Dict[str, str]]:
    """Return handoff dict if question is operational; else None.

    Args:
        question: 用户问句（可含粘贴正文）。
    """
    span = _intent_span(question)
    if not span:
        return None
    sl = span.lower()
    for keys, route, label in _HANDOFF_RULES:
        for k in keys:
            if k.lower() in sl or k in span:
                return {"route": route, "label": label, "matched": k}
    return None


def handoff_card_payload(question: str) -> Optional[Dict[str, Any]]:
    """Structured payload for APIs/UI (route + label).

    Args:
        question: 用户问句。
    """
    info = classify_operational_handoff(question)
    if not info:
        return None
    return {
        "kind": "operational_handoff",
        "route": info["route"],
        "label": info["label"],
        "matched": info["matched"],
    }


def append_handoff_action(answer: str, question: str) -> str:
    """Ensure operational Q&A ends with a handoff ACTION (idempotent).

    Args:
        answer: 顾问答句。
        question: 用户问句。
    """
    text = answer or ""
    if re.search(r"\[ACTION:handoff:", text):
        return text
    info = handoff_card_payload(question)
    if not info:
        return text
    route = info["route"]
    label = info["label"]
    # Prefer handoff over silent navigate for the same path
    text = re.sub(r"\s*\[ACTION:navigate:[^\]]+\]\s*", "\n", text).rstrip()
    suffix = (
        f"\n\n下一步请到「{label}」由你确认后再执行（我不会代点部署/审批/启动）。"
        f"\n[ACTION:handoff:{route}]"
    )
    return text + suffix
