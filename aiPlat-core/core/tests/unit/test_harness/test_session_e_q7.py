"""Phase E / Q7 gold path: independent child session + summary; shared must not pass."""

from __future__ import annotations

import os

import pytest


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


def test_q7_gold_path_independent_child_and_summary(tmp_path):
    _reset_store(tmp_path)
    from core.harness.execution.session_events import (
        get_events,
        list_session_edges,
        q7_gold_path_satisfied,
        record_child_summary,
        spawn_child_session,
    )

    parent = "sess_e_q7_parent"
    edge = spawn_child_session(parent, shared_session=False, label="worker_a")
    assert edge["shared_session"] is False
    assert edge["q7_eligible"] is True
    child = edge["child_session_id"]
    assert child != parent
    assert child.startswith(parent + "__child__")

    # Child has parent-linked event
    child_ev = get_events(child)
    assert any(e.event_type == "session_parent_linked" for e in child_ev)

    assert q7_gold_path_satisfied(parent) is False  # need summary
    record_child_summary(parent, child, "child done: ok")
    assert q7_gold_path_satisfied(parent) is True

    edges = list_session_edges(parent)
    kinds = {e["kind"] for e in edges}
    assert "spawn" in kinds and "summary" in kinds
    spawn = next(e for e in edges if e["kind"] == "spawn")
    assert spawn["child_session_id"] == child
    assert spawn["shared_session"] is False


def test_shared_session_does_not_satisfy_q7(tmp_path):
    _reset_store(tmp_path)
    from core.harness.execution.session_events import (
        q7_gold_path_satisfied,
        record_child_summary,
        spawn_child_session,
    )

    parent = "sess_e_shared"
    edge = spawn_child_session(parent, shared_session=True, label="sync")
    assert edge["child_session_id"] == parent
    assert edge["q7_eligible"] is False
    record_child_summary(parent, parent, "shared summary")
    assert q7_gold_path_satisfied(parent) is False


def test_resume_session_sees_child_summary_events(tmp_path):
    """Parent event log retains child summary for resume_session visibility."""
    _reset_store(tmp_path)
    from core.harness.execution.session_events import (
        get_events,
        record_child_summary,
        spawn_child_session,
    )

    parent = "sess_e_resume_vis"
    edge = spawn_child_session(parent, shared_session=False)
    record_child_summary(parent, edge["child_session_id"], "summary for parent")
    types = [e.event_type for e in get_events(parent)]
    assert "session_child_spawned" in types
    assert "session_child_summary" in types
