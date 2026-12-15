"""交付计划骨架 pass_when：每步非空、实例化透传、刷新回填、LLM 填空不改删。"""
from __future__ import annotations

from core.apps.fde.service.delivery_plan import (
    _apply_llm_fill,
    _instantiate_skeleton,
    load_delivery_plan_skeleton,
    refresh_delivery_plan_progress,
)


def _all_steps(skel: dict):
    for ph in skel.get("phases") or []:
        for st in ph.get("steps") or []:
            yield st


def test_skeleton_every_step_has_pass_when():
    skel = load_delivery_plan_skeleton()
    steps = list(_all_steps(skel))
    assert len(steps) >= 10
    missing = [st.get("id") for st in steps if not str(st.get("pass_when") or "").strip()]
    assert missing == [], f"steps missing pass_when: {missing}"


def test_instantiate_copies_pass_when():
    plan = _instantiate_skeleton(
        "ns_pw",
        "t",
        "req",
        "new_domain",
    )
    by_id = {
        str(st.get("id")): st
        for ph in plan.get("phases") or []
        for st in ph.get("steps") or []
    }
    assert by_id["gate0.deploy_mode"].get("pass_when")
    assert "部署模式" in by_id["gate0.deploy_mode"]["pass_when"]
    assert by_id["fde3.diagnosis"].get("pass_when")


def test_refresh_backfills_pass_when_on_legacy_plan():
    plan = {
        "summary": {"delivery_type": "new_domain"},
        "phases": [
            {
                "id": "gate0",
                "steps": [
                    {
                        "id": "gate0.deploy_mode",
                        "title": "锁定部署模式",
                        "manual_done": False,
                        "status": "pending",
                        # 故意无 pass_when（存量落盘）
                    }
                ],
            }
        ],
    }
    out = refresh_delivery_plan_progress(plan, {"customer": False})
    st = out["phases"][0]["steps"][0]
    assert st.get("pass_when")
    assert "部署模式" in st["pass_when"]


def test_llm_fill_does_not_overwrite_pass_when():
    plan = _instantiate_skeleton("ns_pw2", "t", "req", "standard")
    gate = next(
        st
        for ph in plan["phases"]
        for st in ph["steps"]
        if st.get("id") == "gate0.scope"
    )
    before = gate.get("pass_when")
    assert before
    _apply_llm_fill(
        plan,
        {
            "delivery_type": "standard",
            "step_fills": {
                "gate0.scope": {
                    "title": "客户化范围标题",
                    "ops": ["看诚实锁"],
                    "pass_when": "LLM 伪造的过关句",
                }
            },
        },
    )
    assert gate["title"] == "客户化范围标题"
    assert gate["ops"] == ["看诚实锁"]
    assert gate.get("pass_when") == before
