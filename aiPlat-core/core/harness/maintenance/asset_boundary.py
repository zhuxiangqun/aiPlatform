"""读取 asset_boundary_rules.yaml（P0 最小集；P1 三处消费：Hint / BOM / admit）。"""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_RULES_PATH = Path(__file__).resolve().parent / "asset_boundary_rules.yaml"

_KIND_TITLES = {
    "agent": "Agent = 数字员工（编排层）",
    "skill": "Skill = 可复用流程/能力模块",
    "tool": "Tool = 原子外部能力",
    "mcp": "MCP = 外部服务协议接入",
    "team": "Team = Agent 流水线组装",
}


@lru_cache(maxsize=1)
def load_asset_boundary_rules(*, path: str | None = None) -> Dict[str, Any]:
    """加载边界规则 YAML。

    Args:
        path: 可选覆盖路径；默认同目录 asset_boundary_rules.yaml。
    """
    p = Path(path) if path else _RULES_PATH
    try:
        import yaml

        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("load_asset_boundary_rules failed path=%s", p, exc_info=True)
        return {"version": 0, "rules": [], "error": "load_failed", "path": str(p)}
    if not isinstance(raw, dict):
        return {"version": 0, "rules": [], "error": "not_mapping", "path": str(p)}
    rules = raw.get("rules") if isinstance(raw.get("rules"), list) else []
    cleaned: List[Dict[str, Any]] = []
    for r in rules:
        if isinstance(r, dict) and r.get("id") and r.get("expect_kind") and r.get("fail_code"):
            cleaned.append(dict(r))
    return {
        "version": raw.get("version", 1),
        "rules": cleaned,
        "path": str(p),
    }


def list_boundary_fail_codes() -> List[str]:
    """返回规则中声明的 fail_code 列表。

    Returns:
        去重后的 fail_code。
    """
    data = load_asset_boundary_rules()
    codes: List[str] = []
    seen: set[str] = set()
    for r in data.get("rules") or []:
        c = str(r.get("fail_code") or "").strip()
        if c and c not in seen:
            seen.add(c)
            codes.append(c)
    return codes


def hints_for_kind(kind: str, *, text: str = "") -> List[str]:
    """按 kind + 可选描述从 YAML 规则生成 UX 提示（Hint 消费方）。

    Args:
        kind: agent|skill|tool|mcp|team。
        text: 可选描述；命中 signals 时优先返回对应规则 note。
    """
    k = str(kind or "").strip().lower()
    blob = str(text or "")
    out: List[str] = []
    data = load_asset_boundary_rules()
    for rule in data.get("rules") or []:
        if not isinstance(rule, dict):
            continue
        expect = str(rule.get("expect_kind") or "").strip().lower()
        note = str(rule.get("note") or "").strip()
        if not note:
            continue
        signals = rule.get("signals_any") if isinstance(rule.get("signals_any"), list) else []
        hit = bool(blob) and any(str(s) in blob for s in signals)
        if expect == k:
            if hit or not blob:
                out.append(note)
        elif hit and expect and expect != k:
            # 描述像另一类资产 → 提醒改 kind
            anti = str(rule.get("anti_kind") or "")
            if not anti or anti == k:
                out.append(f"描述更像 {expect}：{note}")
    # 去重保序
    seen: set[str] = set()
    uniq: List[str] = []
    for h in out:
        if h not in seen:
            seen.add(h)
            uniq.append(h)
    return uniq[:4]


def static_copy_for_kind(kind: str) -> Dict[str, Any]:
    """AssetBoundaryHint 静态文案：title + 来自 YAML 的 bullets。

    Args:
        kind: 资产 kind。
    """
    k = str(kind or "").strip().lower()
    bullets = hints_for_kind(k)
    if not bullets:
        bullets = [f"边界规则见 asset_boundary_rules.yaml（kind={k or 'unknown'}）"]
    return {
        "kind": k,
        "title": _KIND_TITLES.get(k, k),
        "bullets": bullets,
        "source": "asset_boundary_rules.yaml",
    }
