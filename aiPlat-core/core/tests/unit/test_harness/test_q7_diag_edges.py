"""Q7-diag-edges-min：CoreFacade / 诊断面暴露 session edges。"""

from __future__ import annotations

import os


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


def test_get_session_edges_diag_facade(tmp_path):
    _reset_store(tmp_path)
    from core.api.core_facade import get_session_edges_diag
    from core.harness.execution.session_events import (
        record_child_summary,
        spawn_child_session,
    )

    parent = "sess_q7_diag"
    edge = spawn_child_session(parent, shared_session=False, label="d")
    record_child_summary(parent, edge["child_session_id"], "diag summary")
    view = get_session_edges_diag(parent)
    assert view["session_id"] == parent
    assert view["q7_gold_path_satisfied"] is True
    assert any(e.get("kind") == "spawn" for e in view["edges"])
