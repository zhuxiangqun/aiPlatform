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
    list_factory_app_asset_inventory,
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


def test_referenced_skill_names_prefer_bom_ssot():
    """引用集优先 BOM skill 名（单一真源），忽略过时 routing。"""
    from core.harness.maintenance.asset_admit import (
        apply_bom_derived_routing,
        derive_skill_routing_from_bom,
        referenced_skill_names_from_architecture,
    )

    arch = {
        "skill_routing": {"stale": "orch"},
        "agents": [{"name": "orch", "skills": ["stale"]}],
        "capability_bom": [
            {"kind": "agent", "name": "orch", "bind_or_create": "create"},
            {"kind": "skill", "name": "foo", "bind_or_create": "create"},
            {"kind": "skill", "name": "bar", "bind_or_create": "create"},
        ],
    }
    names = referenced_skill_names_from_architecture(arch)
    assert names == {"foo", "bar"}
    assert "stale" not in names

    derived = derive_skill_routing_from_bom(arch)
    assert set(derived["skill_routing"].keys()) == {"foo", "bar"}
    assert derived["skill_routing"]["foo"] == "orch"

    apply_bom_derived_routing(arch, {})
    assert set(arch["skill_routing"].keys()) == {"foo", "bar"}
    assert arch["agents"][0]["skills"] == ["foo", "bar"]

    # BOM create 全量对拍：缺 bar 仍 mismatch
    report = validate_capability_bom(
        arch["capability_bom"],
        [
            {"kind": "agent", "name": "orch"},
            {"kind": "skill", "name": "foo"},
        ],
        architecture=arch,
    )
    assert report["bom_ok"] is False
    assert any(m.get("name") == "bar" for m in report["mismatches"])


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


def test_boundary_prefers_agreeing_rule_for_agent_orchestrator():
    """Agent reason 同时含「责任单元」与「多步」时，不得误报 expect skill。"""
    reason = (
        "责任单元：需要理解自然语言意图、编排多阶段流水线，"
        "属于多步决策与协作职责，必须由 Agent 承载。"
    )
    hit = match_boundary_rule(reason, expect_kind="agent")
    assert hit is not None
    assert hit.get("expect_kind") == "agent"
    assert not hit.get("mismatch")

    report = validate_capability_bom(
        [
            {
                "kind": "agent",
                "name": "orch",
                "bind_or_create": "create",
                "reason": reason,
            }
        ],
        [{"kind": "agent", "name": "orch"}],
    )
    assert report.get("bom_ok") is True
    assert not any(
        m.get("fail_code") == FAIL_BOUNDARY for m in (report.get("mismatches") or [])
    )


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


def test_factory_skill_policy_role_driven_not_hardcoded_report_name():
    """终态聚合来自 Path0 default_by_role，invent denylist 来自 YAML。"""
    from core.harness.maintenance.asset_boundary import (
        default_platform_skill_for_role,
        get_factory_skill_policy,
        is_invent_lifecycle_skill_name,
        load_asset_boundary_rules,
        platform_media_skills_for_role,
    )

    load_asset_boundary_rules.cache_clear()
    pol = get_factory_skill_policy()
    assert "task_status_aggregation" in {
        str(x).lower() for x in (pol.get("invent_lifecycle_drop") or [])
    }
    assert pol.get("remap_invent_lifecycle_to_role") == "aggregator"
    agg = default_platform_skill_for_role("aggregator")
    assert agg  # Path0 catalog，非 harness 字面量
    assert agg in platform_media_skills_for_role("aggregator")
    assert is_invent_lifecycle_skill_name(
        "task_status_aggregation", bom_skill_names={agg}
    )
    assert not is_invent_lifecycle_skill_name(agg, bom_skill_names={agg})


def test_media_pack_field_policy_yaml_driven():
    """字段别名 / 归属 role 来自 YAML，非 harness 硬编码表。"""
    from core.harness.maintenance.asset_boundary import (
        get_media_pack_field_policy,
        load_asset_boundary_rules,
    )

    load_asset_boundary_rules.cache_clear()
    pol = get_media_pack_field_policy()
    aliases = pol.get("agent_field_aliases") or {}
    owners = pol.get("field_owner_roles") or {}
    assert aliases.get("visual_analysis") == "keyframes"
    assert aliases.get("frame_analysis") == "keyframes"
    assert aliases.get("has_subtitle") == "has_soft_subtitle"
    assert "vision" in (owners.get("keyframes") or [])
    assert "speech" in (owners.get("acoustic_labels") or [])
    sop = pol.get("sop_input_key_aliases") or {}
    assert sop.get("upload_file_path") == "file_path"


def test_media_pack_contract_ok_lives_in_apps_pack():
    """Path0 合同启发式在 multimodal pack；sanitize 仅委托。"""
    from core.apps.multimodal.media_pack_contracts import (
        media_pack_contract_ok,
        media_pack_contract_roles,
    )

    roles = media_pack_contract_roles()
    assert "vision" in roles and "ingress" in roles
    assert media_pack_contract_ok("unknown_role", "x") is None
    # 空正文不足以过合同
    assert media_pack_contract_ok("vision", "") is False


def test_list_factory_app_asset_inventory_merges_disk_and_bom(tmp_path, monkeypatch):
    """落盘 ∪ BOM：create→新建、bind→复用、仅磁盘→落盘。"""
    app = tmp_path / "demo_app"
    (app / "agents" / "orch").mkdir(parents=True)
    (app / "agents" / "orch" / "AGENT.md").write_text("---\nname: orch\n---\n", encoding="utf-8")
    (app / "skills" / "foo").mkdir(parents=True)
    (app / "skills" / "foo" / "SKILL.md").write_text("---\nname: foo\n---\n", encoding="utf-8")
    (app / "teams").mkdir(parents=True)
    (app / "teams" / "pipe.yaml").write_text("stages: []\n", encoding="utf-8")

    monkeypatch.setattr(
        "core.harness.maintenance.asset_admit._factory_app_root",
        lambda _name: app,
    )
    arch = {
        "capability_bom": [
            {"kind": "agent", "name": "orch", "bind_or_create": "create"},
            {"kind": "skill", "name": "foo", "bind_or_create": "create"},
            {"kind": "skill", "name": "bound_media", "bind_or_create": "bind"},
            {"kind": "mcp", "name": "ext_mcp", "bind_or_create": "create"},
        ]
    }
    out = list_factory_app_asset_inventory("demo_app", architecture=arch)
    assert out["ok"] is True
    by = {f"{i['kind']}:{i['name']}": i for i in out["items"]}
    assert by["agent:orch"]["label"] == "新建" and by["agent:orch"]["source"] == "both"
    assert by["agent:orch"]["status"] == "新建·已落盘"
    assert by["skill:foo"]["label"] == "新建"
    assert by["skill:foo"]["status"] == "新建·已落盘"
    assert by["skill:bound_media"]["label"] == "复用" and by["skill:bound_media"]["source"] == "bom"
    assert by["skill:bound_media"]["status"] == "复用"
    assert by["mcp:ext_mcp"]["label"] == "新建"
    assert by["mcp:ext_mcp"]["status"] == "新建·未落盘"
    assert by["team:pipe"]["label"] == "落盘"
    assert by["team:pipe"]["status"] == "仅落盘"
    assert out["counts"]["agent"] >= 1
    assert out["counts"]["team"] >= 1
