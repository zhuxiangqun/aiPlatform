"""Q6/Q7 diag-hosts-ui-min：session-ttft 含 host_apm；edges 含 brain_hosts。"""

from __future__ import annotations

import os


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


def test_session_ttft_diag_includes_host_apm(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_HOST_ID", "hand-a")
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "remote_stub")
    from infra.exec import reset_exec_manager_for_tests
    from core.harness.execution import exec_adapter as ea
    from core.api.core_facade import get_session_ttft_markers, list_ttft_host_apm

    reset_exec_manager_for_tests()
    ea._clear_session_markers()
    sid = "sess_diag_hosts_ttft"
    ea.mark_session_first_token(sid)
    ea.ensure_exec_handle(sid, reason="diag_hosts")
    markers = get_session_ttft_markers(sid)
    assert markers.get("host_id") == "hand-a"
    assert markers.get("is_remote") is True
    rows = list_ttft_host_apm(sid)
    assert any(r.get("host_id") == "hand-a" for r in rows)


def test_session_edges_diag_includes_brain_hosts(tmp_path, monkeypatch):
    _reset_store(tmp_path)
    monkeypatch.setenv("AIPLAT_HOST_ID", "brain-ui")
    from core.api.core_facade import get_session_edges_diag
    from core.harness.execution.session_events import (
        record_child_summary,
        spawn_child_session,
    )

    parent = "sess_diag_hosts_edges"
    edge = spawn_child_session(parent, label="u")
    record_child_summary(parent, str(edge["child_session_id"]), "ui")
    view = get_session_edges_diag(parent)
    assert "brain-ui" in (view.get("brain_hosts") or [])
    assert any(e.get("host_id") == "brain-ui" for e in (view.get("edges") or []))
    assert view.get("q7_gold_path_satisfied") is True
