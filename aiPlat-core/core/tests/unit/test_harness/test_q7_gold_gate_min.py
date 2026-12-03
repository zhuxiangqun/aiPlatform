"""Q7-gold-gate-min：assert_q7_gold_path 独立过 / 共享不过。"""

from __future__ import annotations

import os

import pytest


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


def test_assert_q7_gold_path_independent_ok(tmp_path):
    _reset_store(tmp_path)
    from core.api.core_facade import assert_q7_gold_path
    from core.harness.execution.session_events import (
        record_child_summary,
        spawn_child_session,
    )

    parent = "sess_q7_gate_ok"
    child = spawn_child_session(parent, label="g1")
    assert child.get("shared_session") is False
    cid = str(child.get("child_session_id") or "")
    assert cid and cid != parent
    record_child_summary(parent, cid, summary="gate ok")
    view = assert_q7_gold_path(parent)
    assert view.get("q7_gold_path_satisfied") is True


def test_assert_q7_gold_path_shared_raises(tmp_path):
    _reset_store(tmp_path)
    from core.api.core_facade import assert_q7_gold_path
    from core.harness.execution.session_events import (
        record_child_summary,
        spawn_child_session,
    )

    parent = "sess_q7_gate_shared"
    child = spawn_child_session(parent, label="g_shared", shared_session=True)
    assert child.get("shared_session") is True
    cid = str(child.get("child_session_id") or parent)
    record_child_summary(parent, cid, summary="shared must fail")
    with pytest.raises(ValueError, match="q7_gold_path_not_satisfied"):
        assert_q7_gold_path(parent)
