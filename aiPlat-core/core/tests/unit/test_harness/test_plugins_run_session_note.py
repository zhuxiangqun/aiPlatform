"""default-path：plugins.run Session 登记（Pipeline project 上 external_resume）。"""

from __future__ import annotations


def test_plugins_run_session_note_on_pipeline_project(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    pstore = prs.get_pipeline_run_store()
    sid = "sess_plugin_run"
    rid = "run_pipe_for_plugin"
    pstore.create_run(rid, sid, total_stages=1)

    from core.api.core_facade import note_external_resume
    from core.harness.execution.session_events import emit_session_event, get_events

    # 与 plugins.run 成功路径相同的 Session 登记语义
    note_external_resume(
        sid,
        source="plugins.run",
        run_id="plugin-run-1",
        extra={"plugin_id": "p1", "status": "completed"},
    )
    emit_session_event(
        session_id=sid,
        run_id=rid,
        event_type="external_resume",
        payload={
            "source": "plugins.run",
            "plugin_id": "p1",
            "plugin_run_id": "plugin-run-1",
        },
        non_progress=True,
    )
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(getattr(e, "event_type", "") == "external_resume" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "plugins.run"
        for e in (evs or [])
    )
