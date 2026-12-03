"""Q6-exec-remap-markers-min：生产 remap 写入 requested_backend / remapped_from_local。"""

from __future__ import annotations


def test_production_remap_markers(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    monkeypatch.delenv("AIPLAT_ALLOW_EMBEDDED_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_SSH_HOST", raising=False)
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.delenv("AIPLAT_EXEC_FIXTURE", raising=False)

    from infra.exec import reset_exec_manager_for_tests
    from core.harness.execution import exec_adapter as ea

    reset_exec_manager_for_tests()
    ea._clear_session_markers()
    handle = ea.ensure_exec_handle(
        "sess_remap_markers",
        backend="embedded",
        reason="remap_audit",
    )
    assert handle.backend == "remote_stub"
    markers = ea.session_ttft_markers("sess_remap_markers")
    assert markers.get("requested_backend") == "embedded"
    assert markers.get("remapped_from_local") is True
    assert markers.get("backend") == "remote_stub"
    assert markers.get("is_remote") is True


def test_no_remap_when_allow_embedded(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_ALLOW_EMBEDDED_EXEC", "1")
    monkeypatch.delenv("AIPLAT_SSH_HOST", raising=False)

    from infra.exec import reset_exec_manager_for_tests
    from core.harness.execution import exec_adapter as ea

    reset_exec_manager_for_tests()
    ea._clear_session_markers()
    ea.ensure_exec_handle("sess_no_remap", backend="embedded", reason="allow")
    markers = ea.session_ttft_markers("sess_no_remap")
    assert markers.get("requested_backend") == "embedded"
    assert markers.get("remapped_from_local") is False
    assert markers.get("backend") == "embedded"
