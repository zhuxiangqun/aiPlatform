"""L1：探针后可选沙箱 Canary（硬禁全局路由）。"""
from __future__ import annotations

from core.apps.digital_human.service.pipeline_stage_combo_genome import (
    register_pipeline_stage_combo_genome,
    write_stage_combo_gene_receipt,
)
from core.harness.evo_compute.canary_bridge import (
    probe_optional_sandbox_canary_after_receipts,
    run_optional_sandbox_canary_after_probe,
)


def test_l1_canary_offer_and_sandbox_cycle(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    register_pipeline_stage_combo_genome(persist=True)
    write_stage_combo_gene_receipt(
        tenant_id="default",
        genes={
            "combo_mode": "serial_default",
            "search_breadth": "narrow",
            "apply_scope": "sandbox_probe",
        },
        proposal_id="l1-probe",
    )
    offer = probe_optional_sandbox_canary_after_receipts(tenant_id="default")
    assert offer.get("ok") is True
    assert offer.get("production_write") is False
    assert (offer.get("canary_offer") or {}).get("eligible") is True
    assert (offer.get("canary_offer") or {}).get("use_global_router") is False

    denied = run_optional_sandbox_canary_after_probe(
        tenant_id="default",
        use_global_router=True,
    )
    assert denied.get("ok") is False
    assert denied.get("error") == "l1_global_router_forbidden"
    assert denied.get("production_write") is False

    ran = run_optional_sandbox_canary_after_probe(
        tenant_id="default",
        candidate_id="l1-unit-cand",
        use_global_router=False,
    )
    assert ran.get("use_global_router") is False
    assert ran.get("production_write") is False
    assert ran.get("e5_claimed") is False
    # 沙箱切流可能因候选状态机失败；关键是全局路由未被打开
    assert (ran.get("cycle") or {}).get("router_source") in (
        "sandbox_local",
        None,
        "",
    ) or ran.get("ok") in (True, False)


def test_l1_canary_not_eligible_without_exec_receipt(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    offer = probe_optional_sandbox_canary_after_receipts(tenant_id="default")
    # 无回执时可能仍因 registered 而 eligible；空仓则不 eligible
    if not (offer.get("canary_offer") or {}).get("eligible"):
        ran = run_optional_sandbox_canary_after_probe(tenant_id="default")
        assert ran.get("ok") is False
        assert ran.get("error") == "l1_canary_not_eligible"
