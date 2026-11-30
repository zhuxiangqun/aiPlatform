"""L3/L4：人格 / 工厂回执 → 对照白名单（只读；禁改选模 / ControlProfile）。"""
from __future__ import annotations

from core.apps.digital_human.service.consultant_persona_genome import (
    compare_persona_tool_whitelist,
    probe_persona_receipt_whitelist,
    register_consultant_persona_genome,
    write_persona_gene_receipt,
)
from core.apps.digital_human.service.factory_agent_genome import (
    compare_factory_tool_whitelist,
    probe_factory_receipt_whitelist,
    register_factory_agent_profile_genome,
    write_factory_profile_receipt,
)


def test_compare_persona_tool_whitelist_buckets():
    assert compare_persona_tool_whitelist("none") == []
    assert "dh.status_brief" in compare_persona_tool_whitelist("status_readonly")
    assert "evo.list_proposals" in compare_persona_tool_whitelist("evolution_ops")
    assert compare_persona_tool_whitelist("unknown_tier") == []


def test_probe_persona_receipt_whitelist_readonly(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    register_consultant_persona_genome(persist=True)
    write_persona_gene_receipt(
        tenant_id="default",
        genes={
            "answer_style": "concise",
            "name_preference": "menu_first",
            "speech_register": "plain_speech",
            "tool_policy": "status_readonly",
        },
        proposal_id="l3-wl",
    )
    out = probe_persona_receipt_whitelist(tenant_id="default")
    assert out.get("ok") is True
    assert out.get("has_receipt") is True
    assert out.get("eligible") is True
    assert out.get("production_write") is False
    assert out.get("production_model_changed") is False
    compare = out.get("compare") or {}
    assert compare.get("status") == "draft"
    assert compare.get("tool_policy") == "status_readonly"
    assert "dh.status_brief" in (compare.get("compare_whitelist") or [])
    assert compare.get("applied") is False
    assert compare.get("control_profile_touched") is False
    assert compare.get("best_model_touched") is False
    assert compare.get("hot_path_changed") is False


def test_probe_persona_receipt_whitelist_without_receipt(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    out = probe_persona_receipt_whitelist(tenant_id="default")
    assert out.get("ok") is True
    assert out.get("has_receipt") is False
    compare = out.get("compare") or {}
    assert compare.get("control_profile_touched") is False
    assert compare.get("applied") is False


def test_compare_factory_tool_whitelist_buckets():
    assert compare_factory_tool_whitelist("platform_default") is None
    assert compare_factory_tool_whitelist("whitelist_strict") == [
        "factory.declared_skills"
    ]
    assert "factory.inspect" in (compare_factory_tool_whitelist("readonly") or [])
    assert compare_factory_tool_whitelist("unknown_tier") is None


def test_probe_factory_receipt_whitelist_readonly(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    register_factory_agent_profile_genome(persist=True)
    write_factory_profile_receipt(
        agent_id="demo_agent",
        genes={
            "tool_policy": "readonly",
            "skill_assembly_mode": "declared_only",
            "hitl_default": "require_human_gate",
        },
        skill_ids=["skill_a"],
        proposal_id="l4-wl",
    )
    out = probe_factory_receipt_whitelist(agent_id="demo_agent")
    assert out.get("ok") is True
    assert out.get("has_receipt") is True
    assert out.get("eligible") is True
    assert out.get("production_write") is False
    assert out.get("production_model_changed") is False
    compare = out.get("compare") or {}
    assert compare.get("status") == "draft"
    assert compare.get("tool_policy") == "readonly"
    assert "factory.inspect" in (compare.get("compare_whitelist") or [])
    assert compare.get("skill_ids") == ["skill_a"]
    assert compare.get("applied") is False
    assert compare.get("runtime_hot_reloaded") is False
    assert compare.get("control_profile_touched") is False
    assert compare.get("best_model_touched") is False


def test_probe_factory_receipt_whitelist_empty_agent(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    out = probe_factory_receipt_whitelist(agent_id="")
    assert out.get("ok") is True
    assert out.get("has_receipt") is False
    assert out.get("eligible") is False
    compare = out.get("compare") or {}
    assert compare.get("status") == "unavailable"
    assert compare.get("applied") is False
