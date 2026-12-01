"""Q6：session TTFT 诊断面 / CoreFacade。"""

from __future__ import annotations


def test_get_session_ttft_markers_facade(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "remote_stub")
    from infra.exec import reset_exec_manager_for_tests
    from core.harness.execution import exec_adapter as ea
    from core.api.core_facade import get_session_ttft_markers

    reset_exec_manager_for_tests()
    ea._clear_session_markers()
    sid = "sess_ttft_diag"
    ea.mark_session_first_token(sid)
    ea.ensure_exec_handle(sid, reason="diag")
    markers = get_session_ttft_markers(sid)
    assert markers["is_remote"] is True
    assert markers["first_token_at"] is not None
    assert markers["first_provision_at"] is not None
    assert markers["provision_minus_first_token_s"] >= 0
