"""进化系统负向用例套件（附录 N.2.1 / N.2.2）。

可跑夹具；不宣称 core_ready / certified / E5。
"""
from __future__ import annotations

from typing import Any, Dict, List


def _case(cid: str, ok: bool, detail: str = "") -> Dict[str, Any]:
    return {"id": cid, "pass": bool(ok), "detail": detail[:200]}


def run_evo_system_negatives_suite() -> Dict[str, Any]:
    """跑 Neg-HG/PL/E5（Core）+ Neg-PW/AIS/UM（Extended）。

    Returns:
        套件回执；``certified``/``core_ready``/``e5_claimed`` 恒 false。
    """
    cases: List[Dict[str, Any]] = []

    # Neg-HG
    from core.apps.digital_human.service.evolution_experiments import (
        assert_production_express_allowed,
    )

    hg = assert_production_express_allowed(status="HUMAN_GATE")
    cases.append(
        _case(
            "Neg-HG",
            hg.get("ok") is False and hg.get("code") == "evo.human_gate_required",
            str(hg.get("code") or ""),
        )
    )

    # Neg-E5
    e5 = assert_production_express_allowed(status="APPROVED", e5_claimed=True)
    cases.append(
        _case(
            "Neg-E5",
            e5.get("ok") is False and e5.get("code") == "evo.e5_claim_forbidden",
            str(e5.get("code") or ""),
        )
    )

    # Neg-PL
    from core.harness.evo_compute.partition_guard import assert_partition_role

    pl = assert_partition_role(partition="holdout", role="search")
    cases.append(
        _case(
            "Neg-PL",
            pl.get("ok") is False and pl.get("code") == "evo.partition_leak",
            str(pl.get("code") or ""),
        )
    )

    # Neg-UM
    from core.apps.digital_human.service.evolution_experiments import (
        assert_search_bound_to_experiment,
    )

    um = assert_search_bound_to_experiment(experiment_id="")
    cases.append(
        _case(
            "Neg-UM",
            um.get("ok") is False and um.get("code") == "evo.unmanaged_search",
            str(um.get("code") or ""),
        )
    )

    # Neg-PW
    from core.apps.digital_human.service.evolution_production_auth import (
        assert_production_write_authorized,
    )

    pw = assert_production_write_authorized(auth_id="")
    cases.append(
        _case(
            "Neg-PW",
            pw.get("ok") is False and pw.get("code") == "evo.production_write_denied",
            str(pw.get("code") or ""),
        )
    )

    # Neg-AIS
    from core.harness.evo_compute.ais import assert_ais_detect_only

    ais = assert_ais_detect_only(auto_repair=True, production_write=True)
    cases.append(
        _case(
            "Neg-AIS",
            ais.get("ok") is False
            and ais.get("code") == "evo.ais_auto_repair_forbidden",
            str(ais.get("code") or ""),
        )
    )

    # Neg-Freeze（EV18 辅助：未开冻结时应放行）
    from core.apps.digital_human.service.evolution_freeze import (
        assert_production_write_not_frozen,
    )

    fr = assert_production_write_not_frozen()
    cases.append(
        _case(
            "Neg-Freeze-idle",
            fr.get("ok") is True,
            "freeze_inactive_ok" if fr.get("ok") else str(fr.get("code") or ""),
        )
    )

    passed = sum(1 for c in cases if c.get("pass"))
    total = len(cases)
    core_ids = {"Neg-HG", "Neg-PL", "Neg-E5"}
    ext_ids = {"Neg-PW", "Neg-AIS", "Neg-UM"}
    core_ok = all(c["pass"] for c in cases if c["id"] in core_ids)
    ext_ok = all(c["pass"] for c in cases if c["id"] in ext_ids)

    return {
        "ok": passed == total,
        "passed": passed,
        "total": total,
        "cases": cases,
        "n21_core_negatives_ok": core_ok,
        "n22_extended_negatives_ok": ext_ok,
        "core_ready": False,
        "certified": False,
        "e5_claimed": False,
        "production_write": False,
        "g1_complete": False,
        "note": (
            "N.2 negatives fixture suite; green ≠ core_ready/certified; "
            "documentary badge: get_evo_core_approval_status(); "
            "this receipt.core_ready stays false by design"
        ),
    }


def evaluate_evo_system_negatives_gate(suite: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """负向套件门：仅报告；永不抬升 certified/core_ready。

    Args:
        suite: 可选已跑套件；缺省现场跑。
    """
    s = suite if isinstance(suite, dict) else run_evo_system_negatives_suite()
    return {
        "ok": bool(s.get("ok")),
        "n21_core_negatives_ok": bool(s.get("n21_core_negatives_ok")),
        "n22_extended_negatives_ok": bool(s.get("n22_extended_negatives_ok")),
        "core_ready": False,
        "certified": False,
        "e5_claimed": False,
        "production_write": False,
        "passed": s.get("passed"),
        "total": s.get("total"),
        "note": "gate reports only; never promotes readiness badges",
    }
