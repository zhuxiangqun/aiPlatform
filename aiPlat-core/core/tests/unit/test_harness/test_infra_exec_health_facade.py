"""default-path：CoreFacade.get_infra_exec_health 可调用。"""

from __future__ import annotations


def test_get_infra_exec_health_shape(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "remote_stub")
    from infra.exec import reset_exec_manager_for_tests
    from core.api.core_facade import get_infra_exec_health

    reset_exec_manager_for_tests()
    h = get_infra_exec_health()
    assert isinstance(h, dict)
    assert "ok" in h or "backends" in h or "error" in h


def test_note_external_resume_facade(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    from core.api.core_facade import note_external_resume
    from core.harness.execution.pipeline_run_store import get_pipeline_run_store

    store = get_pipeline_run_store()
    store.create_run("run_facade_ext", "sess_facade_ext", total_stages=1)
    assert note_external_resume("sess_facade_ext", source="builder.http") is True
