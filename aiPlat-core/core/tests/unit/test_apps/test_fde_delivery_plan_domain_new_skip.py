"""domain_new 插段跳过：standard 或已绑域。"""
from __future__ import annotations

from core.apps.fde.service.delivery_plan import refresh_delivery_plan_progress


def _plan(delivery_type: str) -> dict:
    return {
        "summary": {"delivery_type": delivery_type},
        "phases": [
            {
                "id": "domain_new",
                "steps": [
                    {"id": "domain_new.yaml", "auto_check": None, "manual_done": False},
                    {"id": "domain_new.seed", "auto_check": None, "manual_done": False},
                ],
            },
            {
                "id": "fde2",
                "steps": [
                    {"id": "fde2.domain", "auto_check": "domain"},
                ],
            },
        ],
    }


def test_standard_skips_domain_new_even_unbound():
    plan = _plan("standard")
    refresh_delivery_plan_progress(plan, {"domain": False})
    dn = next(p for p in plan["phases"] if p["id"] == "domain_new")
    assert all(s["status"] == "skipped" for s in dn["steps"])
    fde2 = next(p for p in plan["phases"] if p["id"] == "fde2")
    assert fde2["steps"][0]["status"] == "pending"


def test_new_domain_unbound_keeps_domain_new_pending():
    plan = _plan("new_domain")
    refresh_delivery_plan_progress(plan, {"domain": False})
    dn = next(p for p in plan["phases"] if p["id"] == "domain_new")
    assert all(s["status"] == "pending" for s in dn["steps"])


def test_new_domain_bound_skips_domain_new_and_marks_fde2_done():
    plan = _plan("new_domain")
    refresh_delivery_plan_progress(plan, {"domain": True})
    dn = next(p for p in plan["phases"] if p["id"] == "domain_new")
    assert all(s["status"] == "skipped" for s in dn["steps"])
    fde2 = next(p for p in plan["phases"] if p["id"] == "fde2")
    assert fde2["steps"][0]["status"] == "done"


def test_refresh_rewrites_stale_domain_new_ops_from_skeleton():
    plan = _plan("new_domain")
    yaml_step = plan["phases"][0]["steps"][0]
    yaml_step["ops"] = ["/knowledge/business 建域"]
    refresh_delivery_plan_progress(plan, {"domain": False})
    ops = " ".join(yaml_step.get("ops") or [])
    assert "tab=domains" in ops or "action=generate" in ops or "手动画类" in ops
    assert "/knowledge/business 建域" not in ops
