"""default-path：builder.projects.files_upload Session note（kickoff 299 夹具）。"""

from __future__ import annotations

from io import BytesIO

import pytest
from starlette.datastructures import UploadFile


@pytest.mark.asyncio
async def test_builder_files_upload_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "proj_upload_1"
    store.create_run(pid, pid, total_stages=1)

    from api.routers import builder as bd
    from core.harness.execution.session_events import get_events

    uf = UploadFile(filename="note.txt", file=BytesIO(b"hello"))
    out = await bd.project_file_upload(pid, uf, _auth="t")
    assert out.get("ok") is True
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.projects.files_upload"
        for e in (evs or [])
    )
