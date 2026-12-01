"""Q6-TTFT-file-receipt：标记持久化到 AIPLAT_HOME/session_ttft。"""

from __future__ import annotations

from pathlib import Path


def test_ttft_file_receipt_survives_process_marker_clear(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "remote_stub")
    from infra.exec import reset_exec_manager_for_tests
    from core.harness.execution import exec_adapter as ea
    from core.api.core_facade import get_session_ttft_markers

    reset_exec_manager_for_tests()
    ea._clear_session_markers()
    sid = "sess_ttft_receipt"
    ea.mark_session_first_token(sid)
    ea.ensure_exec_handle(sid, reason="receipt")
    receipt = Path(tmp_path) / "session_ttft" / f"{sid}.json"
    assert receipt.is_file()
    # clear in-memory only (keep file)
    ea._session_markers.clear()
    markers = get_session_ttft_markers(sid)
    assert markers.get("first_token_at") is not None
    assert markers.get("first_provision_at") is not None
    assert markers.get("provision_minus_first_token_s") is not None
    assert markers.get("receipt_path")
    assert Path(markers["receipt_path"]).is_file()
