"""default-path：eval.prompt_eval.test_case.delete Session note（kickoff 314 夹具）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest


def _ensure_platform_on_path() -> None:
    """Unit 夹具可直接 import apps.*（不依赖调用方 PYTHONPATH）。"""
    here = Path(__file__).resolve()
    for p in here.parents:
        platform = p / "aiPlat-platform"
        if platform.is_dir() and (platform / "apps").is_dir():
            sp = str(platform)
            if sp not in sys.path:
                sys.path.insert(0, sp)
            return


@pytest.mark.asyncio
async def test_prompt_eval_test_case_delete_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "pe-case-314"
    store.create_run(sid, sid, total_stages=1)

    _ensure_platform_on_path()
    from apps.eval.api import prompt_eval as pe
    from core.harness.execution.session_events import get_events

    async def _del(*, case_id: str):
        return {"ok": True, "case_id": case_id}

    monkeypatch.setattr(
        "core.api.core_facade.prompt_eval_delete_test_case",
        _del,
    )
    out = await pe.delete_test_case(sid)
    assert out.get("ok") is True
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "eval.prompt_eval.test_case.delete"
        for e in (evs or [])
    )
