"""default-path：cancel_pipeline 写入 pipeline_cancelled Session 事件。"""

from __future__ import annotations


def test_cancel_pipeline_emits_session_event(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()

    sid = "sess_cancel_emit"
    rid = "run_cancel_emit"
    store.create_run(rid, sid, total_stages=1)

    from core.api.core_facade import cancel_pipeline
    from core.harness.execution.session_events import get_events

    out = cancel_pipeline(rid)
    assert out.get("ok") is True
    evs = get_events(sid, run_id=rid)
    assert any(getattr(e, "event_type", "") == "pipeline_cancelled" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("action") == "cancel_requested"
        for e in (evs or [])
    )
