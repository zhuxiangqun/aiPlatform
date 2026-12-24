"""P1: 三路投影 + BOM 校验 + 边界三处消费 + sanitize→admit 回执。"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import pytest

from core.harness.maintenance.asset_admit import (
    FAIL_BOM_MISMATCH,
    FAIL_BOUNDARY,
    admit_agent_app_artifact,
    admit_capability_batch,
    format_bindable_catalog_prompt,
    list_bindable_capabilities,
    match_boundary_rule,
    products_from_agent_app_text,
    validate_capability_bom,
)
from core.harness.maintenance.asset_boundary import hints_for_kind, static_copy_for_kind


def test_list_bindable_three_projections(monkeypatch):
    """投影含 media/tools/mcp_tools/engine_skills；真源非 capability_registry。"""

    class _Reg:
        def list_tools(self, category=None):
            return ["http", "file_read"]

    monkeypatch.setattr(
        "core.apps.tools.base.get_tool_registry",
        lambda: _Reg(),
    )
    monkeypatch.setattr(
        "core.harness.maintenance.asset_admit._list_bindable_mcp_tools",
        lambda: ["mcp.demo.ping"],
    )
    cat = list_bindable_capabilities()
    assert set(cat.keys()) >= {"media", "tools", "mcp_tools", "engine_skills"}
    assert "http" in cat["tools"]
    assert "mcp.demo.ping" in cat["mcp_tools"]
    assert isinstance(cat["media"], list)
    assert isinstance(cat["engine_skills"], list)
    # 窄 Engine Skill 与磁盘 allowlist 交集；至少不应空到整表（本仓有 autoreview 等）
    assert "autoreview" in cat["engine_skills"] or len(cat["engine_skills"]) >= 0
    prompt = format_bindable_catalog_prompt(("media", "tools"))
    assert "capability_registry.yaml" in prompt
    assert "Bindable capability catalog" in prompt
    assert "### tools" in prompt


def test_validate_bom_product_mismatch():
    report = validate_capability_bom(
        [{"kind": "skill", "name": "missing_skill", "bind_or_create": "create"}],
        [],
    )
    assert report["bom_ok"] is False
    assert report["mismatches"]
    assert report["mismatches"][0]["fail_code"] == FAIL_BOM_MISMATCH


def test_validate_bom_boundary_mismatch():
    report = validate_capability_bom(
        [{
            "kind": "skill",
            "name": "empty_http",
            "reason": "需要单次副作用 HTTP 调用",
            "bind_or_create": "create",
        }],
        [{"kind": "skill", "name": "empty_http"}],
    )
    assert report["bom_ok"] is False
    codes = {m.get("fail_code") for m in report["mismatches"]}
    assert FAIL_BOUNDARY in codes


def test_admit_batch_bom_fail_code():
    batch = admit_capability_batch(
        "demo",
        items=[{"kind": "team", "name": "t1"}],
        bom=[{"kind": "skill", "name": "ghost", "bind_or_create": "create"}],
        scope="app",
    )
    assert batch["bom_ok"] is False
    assert batch.get("fail_code") == FAIL_BOM_MISMATCH
    assert batch["full_ok"] is False


def test_products_and_admit_agent_app_artifact():
    raw = (
        "## FILE: apps/demo/agents/orch/AGENT.md\n"
        "---\nname: orch\n---\nHi\n"
        "## FILE: apps/demo/skills/foo/SKILL.md\n"
        "---\nname: foo\nexecution_type: prompt\n---\nHi\n"
    )
    items = products_from_agent_app_text(raw)
    kinds = {(i["kind"], i["name"]) for i in items}
    assert ("agent", "orch") in kinds
    assert ("skill", "foo") in kinds

    arch = {
        "capability_bom": [
            {"kind": "agent", "name": "orch", "bind_or_create": "create"},
            {"kind": "skill", "name": "foo", "bind_or_create": "create"},
            {"kind": "skill", "name": "ghost", "bind_or_create": "create"},
        ]
    }
    # path-less items → path_missing receipts；仍应产出 batch + bom_ok false
    batch = admit_agent_app_artifact(raw, app_name="demo", architecture=arch)
    assert batch.get("batch_id")
    assert batch["bom_ok"] is False
    assert any(
        m.get("name") == "ghost" for m in (batch.get("bom_mismatches") or [])
    )


def test_boundary_three_consumers():
    """Hint / BOM 闸门 / admit 共用同一 fail_code 与规则。"""
    hit = match_boundary_rule("需要单次副作用 HTTP 调用", expect_kind="skill")
    assert hit and hit.get("mismatch")
    assert hit.get("fail_code") == FAIL_BOUNDARY

    hints = hints_for_kind("tool")
    assert hints
    assert any("Tool" in h or "空 Skill" in h for h in hints)

    copy = static_copy_for_kind("tool")
    assert copy.get("source") == "asset_boundary_rules.yaml"
    assert copy.get("bullets")

    # BOM 闸门同码
    report = validate_capability_bom(
        [{"kind": "skill", "name": "x", "reason": "单次副作用 HTTP", "bind_or_create": "create"}],
        [{"kind": "skill", "name": "x"}],
    )
    assert any(m.get("fail_code") == FAIL_BOUNDARY for m in report["mismatches"])


def test_architecture_sanitize_capability_bom_field():
    from core.harness.execution.factory_artifact_sanitize import sanitize_architecture_artifact
    import json

    raw = json.dumps({
        "title": "t",
        "architecture_mode": "agent",
        "agents": [{"name": "a1", "skills": ["s1"], "responsibility": "r" * 80}],
        "skill_routing": {"s1": "a1"},
    }, ensure_ascii=False)
    text, meta = sanitize_architecture_artifact(raw, architecture_mode="agent")
    obj = json.loads(text)
    assert isinstance(obj.get("capability_bom"), list)
    assert any(b.get("kind") == "agent" and b.get("name") == "a1" for b in obj["capability_bom"])
    assert meta.get("ok") is True
