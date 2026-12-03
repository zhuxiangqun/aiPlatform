"""Q6-production-handle-not-embedded-min：显式 backend=embedded 在生产下仍远程。"""

from __future__ import annotations


def test_ensure_handle_overrides_explicit_embedded(monkeypatch, tmp_path):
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
        "sess_prod_explicit_embedded",
        backend="embedded",
        reason="feo_handle",
    )
    assert handle.backend == "remote_stub"
    assert bool(handle.is_remote) is True
    markers = ea.session_ttft_markers("sess_prod_explicit_embedded")
    assert markers.get("is_remote") is True
    assert markers.get("backend") == "remote_stub"


def test_ensure_handle_allow_embedded_escape(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_ALLOW_EMBEDDED_EXEC", "1")
    monkeypatch.delenv("AIPLAT_SSH_HOST", raising=False)

    from infra.exec import reset_exec_manager_for_tests
    from core.harness.execution import exec_adapter as ea

    reset_exec_manager_for_tests()
    ea._clear_session_markers()
    handle = ea.ensure_exec_handle(
        "sess_allow_embedded",
        backend="embedded",
        reason="escape",
    )
    assert handle.backend == "embedded"
