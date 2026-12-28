"""工厂改善方案迭代 B：test_contract / bindable API / 通用 gate / L1 降级。"""

from __future__ import annotations

import json

from types import SimpleNamespace


def test_parse_skill_test_contract_and_enrich_drops_out_of_allowlist():
    from core.harness.maintenance.asset_admit import (
        enrich_true_test_asserts_from_skill_contracts,
        parse_skill_test_contract,
    )

    skill_md = """---
name: demo_skill
test_contract:
  assert_allowlist: [keyframes, skipped_reason]
  require_fixture_kinds: [video]
---
body
"""
    c = parse_skill_test_contract(skill_md)
    assert "keyframes" in c["assert_allowlist"]
    assert "video" in c["require_fixture_kinds"]

    qs = [
        {
            "id": "TQ-1",
            "question": "画面分析",
            "invoke": {"skill": "demo_skill", "params": {}},
            "asserts": [
                {"type": "result.contains", "text": "keyframes"},
                {"type": "result.contains", "text": "ideal_field_xyz"},
                {"type": "platform.ssrf_block", "text": "x"},
            ],
        }
    ]
    out, meta = enrich_true_test_asserts_from_skill_contracts(
        qs, skill_bodies={"demo_skill": skill_md}
    )
    texts = [
        str(a.get("text"))
        for a in (out[0].get("asserts") or [])
        if isinstance(a, dict)
    ]
    assert "keyframes" in texts
    assert "ideal_field_xyz" not in texts
    assert any("platform.ssrf_block" in str(a.get("type")) for a in out[0]["asserts"])
    assert meta.get("dropped")
    assert any("fixture_kind_missing" in w for w in (meta.get("warnings") or []))


def test_list_factory_bindable_assets_ok_without_media_kinds_filter():
    from core.harness.maintenance.asset_admit import list_factory_bindable_assets

    # 非媒体冒烟：只请求 tool/mcp 也应 ok（媒体可空）
    out = list_factory_bindable_assets(kinds=["tool", "mcp"])
    assert out.get("ok") is True
    assert "items" in out and "counts" in out
    for it in out.get("items") or []:
        assert it.get("kind") in ("tool", "mcp")


def test_ensure_asset_consistency_gate_alias_triggers_normalize(monkeypatch):
    from core.harness.execution.factory_artifact_sanitize import apply_stage_output_sanitizers

    called = {"n": 0}

    def _fake_norm(raw: str):
        called["n"] += 1
        return raw, {"ok": True, "renamed": []}

    monkeypatch.setattr(
        "core.harness.execution.factory_artifact_sanitize.normalize_media_skill_names",
        _fake_norm,
    )
    stage = SimpleNamespace(
        quality_gate={"ensure_asset_consistency": True},
        architecture_mode="agent",
        test_execution_mode="",
        output_artifact="agent_app",
    )
    apply_stage_output_sanitizers(
        stage=stage, state={}, result="## FILE: x\n", elapsed_sec=0.0
    )
    assert called["n"] >= 1


def test_prereview_l1_judge_off_has_readable_note(monkeypatch):
    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "off")
    r = factory_hitl_prereview(
        artifact_key="prd",
        payload=json.dumps({"functional_requirements": [{"id": "FR-1"}]}),
        stage_id="pm",
    )
    assert r["level1"]["status"] == "skipped"
    assert r["level1"]["reason"] == "judge_off"
    assert "L0 only" in (r["level1"].get("note") or "")
