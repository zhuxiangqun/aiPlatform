"""L6：delivery-plan 读取附 evidence_completion_hint（只读，不改 status）。"""
from __future__ import annotations

from core.apps.fde.service.delivery_plan import (
    attach_evidence_completion_hint,
    get_delivery_plan,
    save_delivery_plan,
)
from core.apps.digital_human.service.fde_evidence_genome import write_fde_evidence_gene_receipt


def test_attach_evidence_completion_hint_orders_from_receipt(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    write_fde_evidence_gene_receipt(
        tenant_id="default",
        genes={
            "order_policy": "risk_first",
            "checklist_strictness": "advisory",
            "signoff_gate": "manual_only",
        },
        proposal_id="p-fde",
    )
    plan = {
        "customer_namespace": "ns_demo",
        "tenant_id": "default",
        "phases": [
            {
                "id": "p0",
                "steps": [
                    {"id": "gate0.scope", "status": "pending"},
                    {"id": "risk.deploy", "status": "pending"},
                    {"id": "gate0.done", "status": "done"},
                ],
            }
        ],
    }
    out = attach_evidence_completion_hint(plan, tenant_id="default")
    hint = out.get("evidence_completion_hint") or {}
    assert hint.get("plan_status_mutated") is False
    assert hint.get("production_write") is False
    assert hint.get("auto_deploy") is False
    assert hint.get("order_policy") == "risk_first"
    assert hint.get("checklist_strictness") == "advisory"
    steps = [x["step_id"] for x in (hint.get("completion_plan") or [])]
    assert "gate0.done" not in steps
    assert steps[0] == "risk.deploy"  # risk_first
    # 原步骤 status 未改
    assert plan["phases"][0]["steps"][0]["status"] == "pending"


def test_get_delivery_plan_hint_not_persisted(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    plan = {
        "customer_namespace": "ns_hint",
        "phases": [
            {
                "id": "p0",
                "steps": [{"id": "gate0.scope", "status": "pending", "title": "t"}],
            }
        ],
        "summary": {"delivery_type": "standard"},
        "progress": {"done": 0, "total": 1, "pct": 0},
    }
    save_delivery_plan(plan)
    loaded = get_delivery_plan("ns_hint")
    assert loaded is not None
    assert "evidence_completion_hint" in loaded
    # 磁盘文件不应含 hint
    from core.apps.fde.service.delivery_plan import load_delivery_plan

    disk = load_delivery_plan("ns_hint")
    assert disk is not None
    assert "evidence_completion_hint" not in disk
