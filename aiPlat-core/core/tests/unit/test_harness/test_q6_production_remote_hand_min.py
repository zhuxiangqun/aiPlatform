"""Q6-production-remote-hand-min：production/FORBID 默认远程 hand（非 embedded）。"""

from __future__ import annotations


def test_default_exec_backend_production_prefers_remote_stub(monkeypatch):
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.delenv("AIPLAT_EXEC_FIXTURE", raising=False)
    monkeypatch.delenv("AIPLAT_SSH_HOST", raising=False)
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.delenv("AIPLAT_FORBID_LEGACY_EXEC", raising=False)

    from core.harness.execution.exec_adapter import default_exec_backend

    assert default_exec_backend() == "remote_stub"


def test_default_exec_backend_forbid_prefers_remote_stub(monkeypatch):
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.delenv("AIPLAT_EXEC_FIXTURE", raising=False)
    monkeypatch.delenv("AIPLAT_SSH_HOST", raising=False)
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")

    from core.harness.execution.exec_adapter import default_exec_backend

    assert default_exec_backend() == "remote_stub"


def test_production_ensure_handle_is_remote(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.delenv("AIPLAT_EXEC_FIXTURE", raising=False)
    monkeypatch.delenv("AIPLAT_SSH_HOST", raising=False)

    from infra.exec import reset_exec_manager_for_tests
    from core.harness.execution import exec_adapter as ea

    reset_exec_manager_for_tests()
    ea._clear_session_markers()
    assert ea.default_exec_backend() == "remote_stub"
    handle = ea.ensure_exec_handle("sess_prod_remote", reason="prod_remote_min")
    assert handle.backend == "remote_stub"
    assert bool(handle.is_remote) is True
    markers = ea.session_ttft_markers("sess_prod_remote")
    assert markers.get("is_remote") is True
    assert markers.get("first_provision_at") is not None
