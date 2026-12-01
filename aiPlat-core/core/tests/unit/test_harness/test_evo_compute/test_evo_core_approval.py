"""实现侧 core_ready 批准文书只读 API。"""
from __future__ import annotations

from core.harness.evo_compute.core_approval import (
    assert_core_ready_documented,
    get_evo_core_approval_status,
)
from core.apps.evaluation.evo_compute_negatives_suite import run_evo_system_negatives_suite


def test_documentary_core_ready_not_suite_field():
    st = get_evo_core_approval_status()
    assert st["ok"] is True
    assert st["authority"] == "core_approval_record"
    assert st["core_ready"] is True
    assert st["certified"] is False
    assert st["e5_claimed"] is False
    assert st["suite_core_ready_field"] is False
    assert st["record_id"] == "CORE-EVO-SYS-v1.0-20261128"
    assert st.get("raci", {}).get("core_ready_eligible") is True

    suite = run_evo_system_negatives_suite()
    assert suite["core_ready"] is False
    assert suite.get("passed") == suite.get("total")

    gate = assert_core_ready_documented(require=True)
    assert gate["ok"] is True
    assert gate["core_ready"] is True
