"""default-path：workflow template save · packages install sid · capabilities guarantees Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_workflow_templates_save_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    name = "wf_tpl_1"
    store.create_run(name, name, total_stages=1)

    from core.api.routers import workflow_templates as wt
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(wt, "_templates_dir", lambda: tmp_path)
    monkeypatch.setattr(wt, "_sanitize", lambda x: str(x))
    body = SimpleNamespace(name=name, description="", stages=[])
    out = await wt.save_template(body)
    assert out.get("status") == "saved"
    evs = get_events(name, run_id=name, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workflow.templates.save"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_capabilities_guarantees_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "capabilities.guarantees"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import capability_admin as ca
    from core.harness.execution.session_events import get_events

    caps = tmp_path / "AIPLAT_CAPABILITIES.md"
    caps.write_text(
        "---\ncore_guarantees:\n  auto: []\n---\n# caps\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(ca, "SCRIPTS_DIR", str(tmp_path / "scripts"))
    (tmp_path / "scripts").mkdir(parents=True, exist_ok=True)
    # Path join SCRIPTS_DIR/../AIPLAT_CAPABILITIES.md → tmp_path/AIPLAT_CAPABILITIES.md
    payload = SimpleNamespace(auto=["a"], configurable=None)
    out = await ca.update_guarantees(payload)
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "capabilities.guarantees.update"
        for e in (evs or [])
    )
