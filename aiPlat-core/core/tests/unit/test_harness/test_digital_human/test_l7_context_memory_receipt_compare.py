"""L7：上下文/记忆回执 → 对照建议（禁热改 ControlProfile / 默认压缩）。"""
from __future__ import annotations

from core.apps.digital_human.service.context_memory_genomes import (
    compare_context_layer_budget,
    compare_memory_compression,
    probe_context_receipt_compare,
    probe_l7_context_memory_receipt_compare,
    probe_memory_receipt_compare,
    register_context_layer_budget_genome,
    register_memory_compression_policy_genome,
    write_context_layer_gene_receipt,
    write_memory_compression_gene_receipt,
)


def test_compare_context_and_memory_buckets():
    assert compare_context_layer_budget("slim")["suggested_context_layers"] == 2
    assert compare_context_layer_budget("deep")["suggested_context_layers"] == 6
    assert compare_context_layer_budget("unknown")["suggested_context_layers"] == 2
    assert (
        compare_memory_compression("aggressive")["suggested_compression_strictness"]
        == 0.8
    )
    assert (
        compare_memory_compression("unknown")["suggested_compression_strictness"]
        == 1.2
    )


def test_probe_context_receipt_compare_readonly(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    register_context_layer_budget_genome(persist=True)
    write_context_layer_gene_receipt(
        tenant_id="default",
        genes={
            "layer_budget_tier": "balanced",
            "truncate_policy": "soft",
            "apply_scope": "sandbox_probe",
        },
        proposal_id="l7-ctx",
    )
    out = probe_context_receipt_compare(tenant_id="default")
    assert out.get("ok") is True
    assert out.get("has_receipt") is True
    assert out.get("production_write") is False
    compare = out.get("compare") or {}
    assert compare.get("status") == "draft"
    assert compare.get("layer_budget_tier") == "balanced"
    assert compare.get("compare_hint", {}).get("suggested_context_layers") == 3
    assert compare.get("applied") is False
    assert compare.get("control_profile_touched") is False
    assert compare.get("context_bus_touched") is False
    assert compare.get("best_model_touched") is False


def test_probe_memory_receipt_compare_readonly(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    register_memory_compression_policy_genome(persist=True)
    write_memory_compression_gene_receipt(
        tenant_id="default",
        genes={
            "compression_aggressiveness": "aggressive",
            "apply_scope": "sandbox_probe",
        },
        proposal_id="l7-mem",
    )
    out = probe_memory_receipt_compare(tenant_id="default")
    assert out.get("ok") is True
    assert out.get("has_receipt") is True
    compare = out.get("compare") or {}
    assert compare.get("compression_aggressiveness") == "aggressive"
    assert compare.get("compare_hint", {}).get("suggested_compression_strictness") == 0.8
    assert compare.get("applied") is False
    assert compare.get("control_profile_touched") is False
    assert compare.get("default_compression_touched") is False


def test_probe_l7_bundle_without_receipts(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    out = probe_l7_context_memory_receipt_compare(tenant_id="default")
    assert out.get("ok") is True
    assert out.get("has_any_receipt") is False
    assert out.get("control_profile_touched") is False
    assert out.get("production_model_changed") is False
    assert len(out.get("items") or []) == 2
