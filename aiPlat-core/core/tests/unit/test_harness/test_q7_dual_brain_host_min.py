"""Q7-dual-brain-host-min：两 brain host 独立生子，金路径仍过且 host 可区分。"""

from __future__ import annotations

import os


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


def test_dual_brain_hosts_satisfy_q7_gold(tmp_path, monkeypatch):
    _reset_store(tmp_path)
    from core.api.core_facade import assert_q7_gold_path
    from core.harness.execution.session_events import (
        list_brain_hosts,
        record_child_summary,
        spawn_child_session,
    )

    parent = "sess_q7_dual_brain"
    monkeypatch.setenv("AIPLAT_HOST_ID", "brain-a")
    a = spawn_child_session(parent, label="a")
    assert a.get("host_id") == "brain-a"
    record_child_summary(parent, str(a["child_session_id"]), "from a")

    monkeypatch.setenv("AIPLAT_HOST_ID", "brain-b")
    b = spawn_child_session(parent, label="b")
    assert b.get("host_id") == "brain-b"
    assert a["child_session_id"] != b["child_session_id"]
    record_child_summary(parent, str(b["child_session_id"]), "from b")

    hosts = list_brain_hosts(parent)
    assert hosts == ["brain-a", "brain-b"]
    view = assert_q7_gold_path(parent)
    assert view.get("q7_gold_path_satisfied") is True
    assert view.get("brain_hosts") == ["brain-a", "brain-b"]
