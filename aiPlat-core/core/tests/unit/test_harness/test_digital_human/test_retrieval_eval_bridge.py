"""L2：RRF 回执 → 可选评测桥草稿（禁热改检索）。"""
from __future__ import annotations

from core.apps.digital_human.service.retrieval_rrf_fusion_genome import (
    probe_retrieval_eval_bridge,
    register_retrieval_rrf_fusion_genome,
    write_rrf_fusion_gene_receipt,
)


def test_probe_retrieval_eval_bridge_readonly(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    register_retrieval_rrf_fusion_genome(persist=True)
    write_rrf_fusion_gene_receipt(
        tenant_id="default",
        genes={
            "fusion_profile": "balanced",
            "rrf_k_tier": "standard",
            "apply_scope": "sandbox_probe",
        },
        proposal_id="l2-bridge",
    )
    out = probe_retrieval_eval_bridge(tenant_id="default")
    assert out.get("ok") is True
    assert out.get("has_receipt") is True
    assert out.get("eligible") is True
    assert out.get("production_write") is False
    bridge = out.get("eval_bridge") or {}
    assert bridge.get("status") == "draft"
    assert bridge.get("hot_path_changed") is False
    assert bridge.get("hybrid_retriever_touched") is False
    assert bridge.get("retrieval_params_hot_changed") is False
    assert bridge.get("applied") is False
    assert bridge.get("evaluation_ref") == "knowledge.citation_hit_rate.v1"


def test_probe_retrieval_eval_bridge_without_receipt(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    out = probe_retrieval_eval_bridge(tenant_id="default")
    assert out.get("ok") is True
    assert out.get("has_receipt") is False
    bridge = out.get("eval_bridge") or {}
    assert bridge.get("hot_path_changed") is False
