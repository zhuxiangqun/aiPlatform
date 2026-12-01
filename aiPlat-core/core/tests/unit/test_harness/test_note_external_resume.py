"""default-path：note_external_resume best-effort 登记。"""

from __future__ import annotations


def test_note_external_resume_false_without_session():
    from core.harness.execution.session_events import note_external_resume

    assert note_external_resume("", source="t") is False


def test_note_external_resume_emits_when_run_exists(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    from core.harness.execution.pipeline_run_store import get_pipeline_run_store
    from core.harness.execution.session_events import get_events, note_external_resume

    store = get_pipeline_run_store()
    sid = "sess_ext_resume"
    rid = "run_ext_resume"
    store.create_run(rid, sid, total_stages=1)
    assert note_external_resume(sid, source="agents.http", extra={"execution_id": "e1"}) is True
    evs = get_events(sid)
    assert any(getattr(e, "event_type", "") == "external_resume" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "agents.http"
        for e in (evs or [])
    )
